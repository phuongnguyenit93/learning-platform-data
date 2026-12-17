# Creating, Saving, and Reopening a Minimal Dashboard

In Grafana, seeing a chart on an editing screen **does not mean the dashboard has been saved**. This exercise builds the smallest usable dashboard: **a clear title, one panel querying real data, a sensible time range, and a saved copy you can locate and reopen after refreshing the page**.

This lesson belongs to the **Practice Environment** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Across the module, Grafana queries and visualizes **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; later you will use Explore, panels, variables, transformations, signal correlation, permissions, and provisioning to investigate incidents. Here, we intentionally use **only one Prometheus metric panel** to master the create → test → save → locate → reopen lifecycle before building complex dashboards.

> **Expected outcome:** After completing the practice, learners can point to a saved dashboard in Grafana, reopen it via its URL or from the Dashboards list, and demonstrate that the **saved title, panel, query, and configuration** remain intact after a page reload.

## 1. Objectives and Deliverables

After this lesson, learners can:

1. Distinguish **data source**, **dashboard**, **panel**, and **query** in hands-on practice.
2. Create a new dashboard, add a **Time series** panel, and run a simple PromQL query.
3. Name the panel, choose a time range, and save the dashboard into a writable folder.
4. Locate and reopen the saved dashboard, distinguishing temporary browser state from saved configuration.
5. Handle common issues: missing permissions, missing data source, empty query results, or forgetting to save.

**Deliverable:** a dashboard named e.g. **Lab - Prometheus Targets**, containing **one** panel named **Successful Scrape Targets** with the query **sum(up)**. Exact titles and displayed values may vary in real environments; the workflow structure stays the same.

### How Do Dashboard, Panel, and Data Source Differ?

| Component | Purpose | Example in This Lesson |
|---|---|---|
| **Data source** | Connects Grafana to a storage and query backend | Configured Prometheus instance |
| **Query** | Expression fetching data from a data source | PromQL: **sum(up)** |
| **Panel** | Visual component rendering query output | Time series: "Successful Scrape Targets" |
| **Dashboard** | Page grouping one or more panels, filters, and settings | "Lab - Prometheus Targets" |
| **Folder** | Organizational and permission container for dashboards | Practice folder or assigned writable folder |

A panel can hold multiple queries, though this lesson uses **one query**. A dashboard can hold multiple panels, though we create **one panel** for straightforward save verification.

## 2. Prerequisites

You need:

- A browser-accessible Grafana instance, such as **http://localhost:3000** if running locally; remote environments may use a different URL.
- An account with permissions to **create and save dashboards** in at least one folder. Read-only accounts can view but cannot save dashboards.
- A pre-configured **Prometheus or Prometheus-compatible** data source containing data. The sample query uses the **up** metric emitted by Prometheus when scraping targets.
- A working browser; in multi-organization setups, select your assigned organization before creating a dashboard.

You do not need extra dashboard plugins, Loki/Tempo setup, or provisioning files for this lesson—those belong to later lessons. Nor does this exercise require creating alerts or modifying system permissions.

### 2.1. Quick Check of Permissions and Data Sources

1. Log in to Grafana.
2. From the navigation menu, locate **Connections → Data sources** or the equivalent **Data sources** page in your version.
3. Confirm a **Prometheus** (or compatible) data source exists and your user can query it. Seeing the name without being able to run queries may indicate missing data source permissions.
4. If **Explore** is available, select Prometheus and run **up** over the last 15 minutes or 1 hour to see whether any targets are being scraped.

**No permission to view Data sources?** If a Prometheus data source is pre-selected in the panel editor, you can still verify it by running a query there. If neither panels nor Explore can run queries, ask the lab administrator to provision an accessible source before continuing data steps.

**No Prometheus visible?** This exercise needs a prepared data source. You can use a compatible PromQL source exposing **up**, or pick a known metric from your assigned source and adjust the query and panel title accordingly. Never fabricate dummy URLs/tokens or guess credentials.

### 2.2. Understanding the Query Used Here

~~~promql
sum(up)
~~~

- **up** is a gauge reporting the latest scrape status of each Prometheus-managed target; typically **1** means scrape succeeded and **0** means scrape failed.
- **sum(up)** sums current values across **up** time series, commonly interpreted as **the count of targets successfully scraped at each timestamp**.
- If Prometheus monitors 4 targets where 3 succeed and 1 fails, **sum(up)** typically returns **3** at that timestamp.
- If no matching **up** series exist in the query window, the result may be **No data**, which is not equivalent to **0**. A target removed from scrape configs may also drop out of this sum.

This is an **illustrative check of the Prometheus → Grafana data path**, not a holistic application health metric or an SLI/SLO definition.

## 3. Practice Workflow Diagram

~~~mermaid
flowchart LR
    A["Open Grafana"] --> B["Create new dashboard"]
    B --> C["Add Time series panel"]
    C --> D["Select Prometheus<br/>and query sum(up)"]
    D --> E["Name panel, verify preview"]
    E --> F["Apply / return to dashboard"]
    F --> G["Save dashboard<br/>choose name and folder"]
    G --> H["Reopen from Dashboards<br/>or URL"]
    H --> I{"Title and panel<br/>still intact?"}
    I -- "Yes" --> J["Complete"]
    I -- "No" --> K["Check permissions, save, and data"]
    K --> G
~~~

Notice **two distinct milestones**: clicking **Apply** (or finishing panel edits) brings panel changes onto the dashboard canvas; clicking **Save dashboard** persists the dashboard configuration so it can be reopened later. Button names and placements vary across Grafana versions.

## 4. Step 1 — Create a New Dashboard

1. Open Grafana and verify you are in the right organization or workspace.
2. Open **Dashboards** in the navigation menu. Click **New → New dashboard** or the equivalent **Create dashboard / + New dashboard** button.
3. Observe the blank dashboard and the **Add visualization** (or **Add panel**) button. Do not close the tab before saving: an unsaved dashboard exists only in your editing session.
4. Click **Add visualization**. When prompted for a data source, choose **Prometheus**.

**Observation:** The panel editor displays a data source picker, query area, and preview pane. At this point you are editing the **first panel** of the dashboard, and have not yet persisted a retrievable dashboard copy.

**If your UI differs:** follow the equivalent functional path: **create blank dashboard → add visualization → choose data source**. Do not create a new folder if a practice folder was already assigned.

## 5. Step 2 — Create Your First Metric Panel

### 5.1. Write and Run the Query

Inside the panel editor:

1. Confirm the selected data source is **Prometheus**.
2. Switch the query editor to **Code** mode (if it opens in Builder mode).
3. Enter the exact query:

~~~promql
sum(up)
~~~

4. Click **Run queries**, **Refresh**, or the equivalent run button to view the preview.
5. Set the time picker to **Last 1 hour**. A 15-minute window also works when recent samples exist.
6. Confirm the preview renders a line over time. If no data appears, review the troubleshooting section at the end before changing unrelated options.

### 5.2. Configure the Visualization

In the panel editor:

| Property | Suggested Value | Explanation |
|---|---|---|
| **Visualization** | **Time series** | Clearly reveals changes over a time window |
| **Title** | **Successful Scrape Targets** | Accurately describes the displayed metric |
| **Unit** | **none / short** or equivalent count unit | Value is a target count, not a percentage |
| **Query** | **sum(up)** | Single aggregated series |
| **Time range** | **Last 1 hour** | Provides enough recent points for a trend |
| **Legend** | Minimal; can be hidden for a single series | Reduces clutter with one line |
| **Thresholds** | None needed yet | Expected target count depends on the lab setup |

Avoid applying default red/green color thresholds here without knowing **how many targets are expected**. A value of 3 is normal when 3 targets exist, yet indicates a missing target if 4 are expected.

### 5.3. Apply the Panel to the Dashboard

1. Click **Apply** or the equivalent confirmation action in the panel editor.
2. Return to the dashboard canvas and confirm **one panel** titled **Successful Scrape Targets** is visible.
3. Inspect the chart, time range, and data source/query if you reopen edit mode.

**Interim check:** Seeing the panel render without clicking **Save dashboard** only confirms **in-session draft state**. Refreshing the browser right now can discard unsaved work.

## 6. Step 3 — Save the Dashboard

1. On the dashboard screen, click **Save dashboard**, the save icon, or **Save** (typically in the top-right toolbar depending on version).
2. When prompted for **Dashboard title**, enter **Lab - Prometheus Targets**.
3. For **Folder**, select the practice folder where your account has save permissions. Create a new folder only if instructed and permitted.
4. If a **Description** field is available, optionally enter: **Minimal practice dashboard using PromQL sum(up) to verify Prometheus connectivity.**
5. If a final **Save changes** or **Save dashboard** confirmation dialog appears, confirm the save. Some versions require two clicks: opening the save modal and confirming inside it.
6. Wait for completion and verify a success toast, generated dashboard URL, or presence in the dashboard list. Do not treat closing the modal alone as proof it saved.

> **Correct mental model:** Clicking **Apply** on a panel updates the in-memory draft; clicking **Save** on the dashboard persists the dashboard configuration. Whenever you later modify panels, titles, variables, or dashboard settings, save the dashboard again to persist changes.

### 6.1. Record the URL

Once saved, copy the dashboard URL from the browser address bar into your session notes. URLs normally identify a dashboard by UID and slug; the exact path is generated by Grafana and varies per instance, so do not construct it manually.

**Illustrative structure** (not a real URL):

~~~text
https://grafana.example.com/d/<dashboard-uid>/lab-prometheus-targets
~~~

`<dashboard-uid>` is a placeholder; obtain the real URL from your saved dashboard. Anyone you share the URL with still needs access to Grafana, the folder, and the underlying data source.

### 6.2. What Does a Valid Saved Copy Include?

A minimal saved dashboard requires:

- A title searchable in the dashboard list.
- A valid folder.
- At least one panel with a title and query configuration.
- A reference to the configured data source.
- A URL opening the saved dashboard.

Data does not need to exist at **every moment**. Data is re-queried on open; what is saved is the **dashboard and panel definition**, not a static snapshot image of the chart.

## 7. Step 4 — Reopen and Verify the Saved Dashboard

This step separates merely viewing a panel in a browser session from **completing the dashboard persistence lifecycle**.

### 7.1. Reopen from the Dashboards List

1. After saving, navigate away in Grafana, e.g., to **Home** or **Dashboards**.
2. In **Dashboards**, open your practice folder or use **Search** to find **Lab - Prometheus Targets**.
3. Click the matching dashboard.
4. Verify **one panel** named **Successful Scrape Targets** exists and still holds the **sum(up)** query.

If multiple learners saved dashboards with the same name, verify the folder and your dashboard's URL/UID.

### 7.2. Reopen via the Saved URL

1. Open a new browser tab and paste the copied dashboard URL.
2. Log in if Grafana prompts for authentication.
3. Observe the dashboard loading from the server; title, panel, and configuration must remain intact.
4. Perform a **browser page reload** once and confirm everything persists.

**Note:** Grafana's **Refresh** button primarily re-runs data queries; a browser page reload verifies reloading the persisted dashboard configuration from the server. Those are two separate actions.

### 7.3. Verify Inside the Panel Editor

If you have edit permissions:

1. Open the panel menu and select **Edit**.
2. Confirm the data source is still Prometheus.
3. Confirm the query **sum(up)**, visualization **Time series**, and title remain intact.
4. Exit edit mode without making changes.

If the title survived but the query changed, or the panel disappeared upon reopening, troubleshoot the save step.

### 7.4. Distinguishing Saved Config from Screen State

| Element | What to Know on Reopen |
|---|---|
| **Title, panels, queries, units, layout** | Persisted in the dashboard configuration |
| **Default time range / refresh** | Persisted per dashboard only if explicitly configured and saved |
| **Latest values on the chart** | Re-queried live; may change over time |
| **Temporary time range changes made in the UI** | Not automatically saved as defaults |
| **Filters or state in URL query strings** | May affect initial view state without altering saved configuration |
| **Edits made without clicking Save** | Lost on page reload or session exit |

To verify the saved default time range, open the dashboard from the list rather than a URL carrying time parameters; inspect dashboard settings and save behavior to confirm.

## 8. Step 5 — Make a Small Edit and Re-Save

This step reinforces the save action **after modifying an existing dashboard**.

1. From the reopened dashboard, enter **Edit** mode on the panel.
2. Change the title from **Successful Scrape Targets** to **Successful Scrape Targets - Lab**.
3. Click **Apply** to return to the dashboard. Confirm the updated title renders on screen.
4. Click **Save dashboard** again and confirm.
5. Refresh the browser tab or reopen the dashboard from the list. The updated title must persist.

**Observation:** If you skip Step 4, you may still see the new title until leaving the page, with no guarantee others—or you on your next visit—will see that change.

If Grafana exposes dashboard version history, you can observe a new saved revision. Version history UI varies by setup and is not mandatory for this lesson.

## 9. Expected Outcomes and Completion Evidence

### 9.1. Pass Criteria

| Item | Expected Result | How to Self-Verify |
|---|---|---|
| Grafana access | Logged in and able to open Dashboards | Open Home/Dashboards |
| Data source | Valid Prometheus or compatible source selectable | Source name appears in panel editor |
| Query | **sum(up)** accepted and executed | Preview has no syntax error; data appears if targets exist |
| Visualization | One clearly named Time series panel | Inspect dashboard |
| Save | Named dashboard saved in a folder | Appears in list/search |
| Reopen | Title, panel, and query preserved | Reopened from Dashboards and after page reload |
| Edit & re-save | Updated title survives reopening | Repeat Step 8 |

If the lab lacks **up** data, resolve the data source/Prometheus issue to meet the "panel displays real data" goal; saving a **No data** dashboard only confirms the **configuration persistence lifecycle**.

### 9.2. Evidence to Record for the Session

- **Dashboard name:** Lab - Prometheus Targets.
- **Folder/organization:** per your assigned environment.
- **Actual URL:** copied from Grafana after saving.
- **Data source:** exact Prometheus name chosen.
- **Query:** **sum(up)**.
- **Verification result:** data visible or No data (if No data, document the diagnosed cause).
- **Reopen check:** tested after page reload; confirm panel and title persisted.

Never include passwords, API keys, session cookies, or sensitive credentials in practice reports.

## 10. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| **New dashboard** / **Save** buttons missing | Read-only account or restricted folder | Check org/folder permissions; request dashboard creation permissions in a practice folder |
| Prometheus missing from data source list | Unconfigured, wrong organization, or lacking query permissions | Verify provisioned/assigned lab sources and active organization |
| Query returns an error | Wrong metric name, wrong query language, source does not support PromQL | Select right data source, switch to Code mode, test **up** before **sum(up)** |
| Panel shows **No data** | No `up` metric, no scrape targets, out-of-range time window, backend down | Test **up** in Explore, set Last 1 hour, check data source/target status with lab admin |
| Panel shows 0 | Targets may be failing scrapes; not necessarily a Grafana bug | Inspect per-target **up** values, target status, and timestamps |
| Chart renders before reload, vanishes after reload | Forgot Save dashboard or did not confirm Save modal | Reopen/recreate, Save explicitly, and verify in Dashboards list |
| Cannot locate saved dashboard | Wrong folder/organization, search filter active, or save failed | Check exact URL, folder, Search, and save notification |
| Dashboard opens but query reports missing data source | Data source deleted, UID changed, or viewer lacks access | Inspect panel's linked data source and query permissions |
| Reopened dashboard shows different time range | Temporary time change or URL time parameters | Check time picker, saved default settings, and URL parameters |
| Dashboard cannot be edited | Folder permissions, provisioned read-only dashboard, or lab policy | Switch to an editable practice dashboard; do not modify provisioning files outside scope |
| Chart values differ from when saved | **sum(up)** is live time-series data re-queried on open | Check timestamps and target states; this is normal behavior |

**Quick check when seeing No data:**

~~~promql
up
~~~

If **up** itself returns no series, **sum(up)** cannot be expected to show numbers. If **up** returns series while **sum(up)** errors, inspect query mode and expression syntax. If the source returns `0`, inspect individual **up** series rather than treating `0` as missing data.

## 11. Controlled Extension Exercises

Attempt these only after the minimal dashboard has been saved and reopened cleanly.

### Exercise A — Change the Time Range

Switch from **Last 1 hour** to **Last 6 hours**, observe the chart, and explain: did the display change because **data was queried over a larger window** or because the **sum(up)** query itself changed? Reopen the dashboard from the list to see whether the saved default differs from your temporary selection.

### Exercise B — Inspect Individual Targets

In your **personal practice copy or after saving the baseline**, test:

~~~promql
up
~~~

Compare series count and meaning against **sum(up)**:

- **up** exposes each individual target (with **job**, **instance** labels if present).
- **sum(up)** collapses into a single total—useful at a glance, but hides per-target details.

Keep the change only if you intend to save it; otherwise exit without saving to preserve the minimal configuration.

### Exercise C — Plan Next Enhancements

Propose **one** panel or variable for each need: tracking service status from Prometheus, viewing recent errors from Loki, or inspecting slow traces from Tempo. Do not build those extra panels in this lesson. Separating metrics/logs/traces here prepares you for Explore, variables, transformations, and signal correlation lessons.

## 12. Self-Check Questions

**Question 1.** You see the Time series chart rendering properly, but haven't clicked Save dashboard yet. Can you conclude the lab is complete?

**Question 2.** You clicked Apply after changing a panel title, then reloaded the page and the old title returned. Which step was missed?

**Question 3.** The query **sum(up)** shows **No data**. Does this prove every target is down?

**Question 4.** You saved the dashboard into Folder A, then looked in Folder B and didn't see it. What should you do before creating another dashboard?

**Question 5.** Why can reopening a properly saved dashboard show a different target count than when it was saved?

### Suggested Answers

1. **No.** You must save the dashboard, navigate away, reopen it, and confirm the configuration persists.
2. You needed to click **Save dashboard** and confirm the save after clicking Apply.
3. **No.** No data is distinct from `0`; verify whether `up` series exist, check the time range, and verify the data source.
4. Check folders, organization, Search, and the saved URL to avoid creating duplicates.
5. Dashboards store **query definitions**, while results reflect live time-series data; target scrape status and time ranges change over time.

## 13. End-of-Session Checklist

- [ ] Logged into Grafana and selected the right organization.
- [ ] Selected a valid Prometheus data source.
- [ ] Created a new dashboard and added exactly one Time series panel.
- [ ] Ran **sum(up)**; understand the difference between **0** and **No data**.
- [ ] Set a clear panel title and dashboard title.
- [ ] Clicked **Apply** (where present) and **Save dashboard**, confirming the save.
- [ ] Located the dashboard in its folder/Dashboards list.
- [ ] Reopened it via URL or list and reloaded the browser page successfully.
- [ ] Verified query and panel title persisted; performed a small edit and re-saved.
- [ ] Recorded the URL and verification results without recording credentials.

## 14. Key Takeaways

The core Grafana dashboard workflow is **Create dashboard → Add panel → Select data source → Write query → Check preview → Apply → Save dashboard → Leave page → Reopen → Verify**. A dashboard is truly saved only when **its configuration survives reopening**, even as underlying query metrics fluctuate over time.

Once comfortable with this cycle, you can expand into multi-panel dashboards, variables, transformations, Loki logs, Tempo traces, data links, folder permissions, and provisioning. Every advanced feature builds on the same discipline: **create a valid configuration, save the intended version, and reliably reopen it during incident analysis**.
