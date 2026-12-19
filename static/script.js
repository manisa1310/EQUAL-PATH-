
const sportSelect = document.getElementById("sportSelect");
const sportsGrid = document.getElementById("sportsGrid");
const eventsGrid = document.getElementById("eventsGrid");

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[c]);
}

async function loadSports() {
  try {
    const response = await fetch("/api/sports");
    const sports = await response.json();

    sportSelect.innerHTML = '<option value="">Choose your sport</option>';

    sports.forEach(sport => {
      const option = document.createElement("option");
      option.value = sport.id;
      option.textContent = sport.name;
      sportSelect.appendChild(option);
    });

    sportsGrid.innerHTML = sports.map(sport => `
      <div class="sport-card">
        <h3>${escapeHTML(sport.name)}</h3>
        <p>Open to every interested student.</p>
      </div>
    `).join("");
  } catch {
    sportsGrid.textContent = "Unable to load sports.";
  }
}

document.getElementById("registrationForm").addEventListener("submit", async function(e) {
  e.preventDefault();

  const resultBox = document.getElementById("registrationResult");
  const data = Object.fromEntries(new FormData(this).entries());

  resultBox.textContent = "Submitting registration...";

  try {
    const response = await fetch("/api/register", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(data)
    });

    const result = await response.json();
    if (!response.ok) throw new Error(result.error);

    resultBox.innerHTML = `
      <div class="result-box">
        <strong>${escapeHTML(result.message)}</strong><br>
        Your registration reference:
        <strong>${escapeHTML(result.reference)}</strong><br>
        Save this reference. You will need it to check your application status.
      </div>`;

    this.reset();
  } catch (error) {
    resultBox.innerHTML = `<div class="result-box">${escapeHTML(error.message || "Registration failed.")}</div>`;
  }
});

document.getElementById("checkStatusButton").addEventListener("click", async () => {
  const reference = document.getElementById("reference").value.trim();
  const email = document.getElementById("statusEmail").value.trim();
  const resultBox = document.getElementById("statusResult");

  if (!reference || !email) {
    resultBox.innerHTML = '<div class="result-box">Please enter both your registration reference and email.</div>';
    return;
  }

  resultBox.textContent = "Checking application...";

  try {
    const url = `/api/status?reference=${encodeURIComponent(reference)}&email=${encodeURIComponent(email)}`;
    const response = await fetch(url);
    const result = await response.json();

    if (!response.ok) throw new Error(result.error);

    resultBox.innerHTML = `
      <div class="result-box">
        <strong>Application Details</strong><br>
        Student: ${escapeHTML(result.student_name)}<br>
        Institution: ${escapeHTML(result.institution)}<br>
        Sport: ${escapeHTML(result.sport)}<br>
        Application Status: <strong>${escapeHTML(result.status)}</strong>
      </div>`;
  } catch (error) {
    resultBox.innerHTML = `<div class="result-box">${escapeHTML(error.message || "Unable to check status.")}</div>`;
  }
});

async function loadEvents() {
  try {
    const response = await fetch("/api/opportunities");
    const events = await response.json();

    if (!events.length) {
      eventsGrid.innerHTML = '<p>No sports events announced yet. Please check again later.</p>';
      return;
    }

    eventsGrid.innerHTML = events.map(event => `
      <div class="event-card">
        <h3>${escapeHTML(event.title)}</h3>
        <p><strong>Sport:</strong> ${escapeHTML(event.sport)}</p>
        <p><strong>Venue:</strong> ${escapeHTML(event.venue)}</p>
        <p><strong>Date:</strong> ${escapeHTML(event.event_date)}</p>
        <p>${escapeHTML(event.description || "Sports opportunity for students.")}</p>
      </div>
    `).join("");
  } catch {
    eventsGrid.textContent = "Unable to load event announcements.";
  }
}

loadSports();
loadEvents();
