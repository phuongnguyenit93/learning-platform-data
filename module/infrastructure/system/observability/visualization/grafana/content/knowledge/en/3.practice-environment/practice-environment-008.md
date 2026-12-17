# Verifying Dashboard State After Restarting Grafana

## 1. Purpose of Post-Restart Verification

A dashboard can work fine before restarting Grafana and still suffer any of several failures afterward: the saved dashboard disappears, panels report `No data`, variables break, data sources point elsewhere, or metrics-to-logs/traces links stop working. Therefore, merely loading Grafana's home page after a restart is **not enough** to conclude observability has recovered cleanly.

In the **Practice Environment** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module, learners need to preserve and verify dashboards used to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources. A dashboard remains useful only when operators can still use panels, Explore, variables, transformations, and data links during incident investigation—with proper permissions and provisioning intact.

After this lesson, you can:

1. Capture a dashboard baseline **before restarting** as a reference for comparison.
2. Distinguish **Grafana service running**, **saved dashboard persisting**, and **panels returning query data**.
3. Perform a properly scoped restart test inside a practice environment.
4. Verify dashboards via the UI, Explore, and—where permitted—the HTTP API.
5. Diagnose why a dashboard disappears or changes when the database, volumes, or provisioning change.
6. Write an evidence-based PASS/FAIL report rather than relying on the UI simply loading.

Examples below use Grafana running via Docker Compose; the same verification flow applies to native services, Kubernetes, or managed environments when using their corresponding restart commands.

## 2. State Layers to Verify

| Layer | Inspection Target | Key Question |
| --- | --- | --- |
| **Process & HTTP** | Grafana service, logs, health endpoint | Is Grafana ready to serve requests? |
| **Saved Configuration** | Database, dashboard UID, folder, panels, queries, variables | Did our saved dashboard reload intact? |
| **Data Sources** | Prometheus, Loki, Tempo, compatible sources | Can Grafana still query the telemetry backends? |
| **Investigation UI** | Time range, panel units, transformations, data links, Explore | Can on-call operators still analyze data in proper context? |
| **Permissions & Reproducibility** | Organization, folder permissions, provisioning, volumes | Can intended users view it, and does config survive restarts? |

The flowchart below outlines the verification order. If any layer fails, isolate and fix that layer before evaluating deeper ones.

```mermaid
flowchart TD
  A["Restart Grafana"] --> B{"Grafana health OK?"}
  B -->|No| C["Check service, logs, and database"]
  B -->|Yes| D{"Dashboard exists by UID?"}
  D -->|No| E["Check organization, permissions, storage, and provisioning"]
  D -->|Yes| F{"Data sources and panels have data?"}
  F -->|No| G["Check queries, variables, time range, and telemetry sources"]
  F -->|Yes| H["Check Explore, links, viewer access, and record results"]
```

**Example:** the `Checkout Overview` dashboard appears in the list, yet the p95 latency panel is blank. That could stem from Prometheus connectivity, renamed labels, expired retention for the window, or a mismatched data source UID. Never delete or recreate a dashboard before finding the root cause.

## 3. Where Are Dashboards Stored, and Why Can They Disappear?

Grafana does not store everything in local JSON files on your laptop by default. When dashboards are created in the UI, saved definitions reside in **Grafana's configuration database**. In typical local SQLite setups, the database lives inside Grafana's data directory—`/var/lib/grafana` by default in Docker containers. Other deployments use PostgreSQL or MySQL.

| Runtime Setup | Behavior to Note |
| --- | --- |
| Restarting the same container | The container's writable layer persists across restarts; UI-saved dashboards usually survive |
| Removing and recreating container without persistent storage | Data in the old writable layer is lost, wiping UI-saved dashboards |
| Using a Docker **named volume** on `/var/lib/grafana` | Volume contents persist independently of normal container replacements |
| Using external PostgreSQL/MySQL | Persistence depends on the external database and its storage policies |
| Provisioning dashboards from files | Grafana reads/syncs JSON files from disk; files and mounts must persist |

A named volume provides durability across container replacement, **not a backup**. Intentionally deleting the volume or database still destroys data. `docker compose down -v` deletes Compose-managed named volumes; never run that flag during a restart verification test.

Metrics, logs, and traces reside in their own **telemetry storage backends**. Restarting Grafana does not guarantee Prometheus, Loki, or Tempo stayed up, remain reachable, or still retain historical data. Thus, the verification must check two separate facts: **the dashboard definition persisted** and **the dashboard can still query data**.

## 4. Preparing the Practice Environment

### 4.1. Prerequisites

Learners need:

- Login access to Grafana and access to the target dashboard (plus edit/save permissions if testing saves).
- A saved dashboard, e.g., `Checkout Overview`, containing at least one Prometheus panel.
- The dashboard's UID, e.g., `checkout-overview`. In a URL like `/d/checkout-overview/checkout-overview`, the segment right after `/d/` is the UID; use your environment's real UID.
- A known time window containing telemetry to compare results before and after restart.
- Permission or an operator to restart Grafana and inspect service status and startup logs.
- If Loki/Tempo are configured, a sample log query and trace ID to test Explore correlation links.

Having all three of Prometheus, Loki, and Tempo is not mandatory for an initial test. Mark unconfigured components as **N/A** rather than marking untested features PASS.

### 4.2. Illustrative Docker Compose with Persistent Storage

Example Grafana service using a named volume:

```yaml
services:
  grafana:
    image: grafana/grafana:${GRAFANA_VERSION}
    ports:
      - "3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana
    restart: unless-stopped

volumes:
  grafana_data:
```

Set `GRAFANA_VERSION` to a tested release and supply `GRAFANA_ADMIN_PASSWORD` via environment variables or a secret manager; never embed real passwords in documentation. This snippet runs only Grafana—**it does not start Prometheus, Loki, or Tempo**. Those backends must exist at URLs reachable from Grafana.

If Prometheus runs in another container, configure the network address reachable by the **Grafana container**, such as the Compose service name on a shared network. `localhost` inside the Grafana container points to Grafana itself, not Prometheus.

When using an external database, preserving `/var/lib/grafana` does not replace persistent storage requirements for that external database.

## 5. Establishing a Baseline Before Restart

A **baseline** captures the expected state for comparison. Before restarting, save any pending edits via **Save**, reload the dashboard, and verify it genuinely persisted.

| Baseline Item | Illustrative Value | Purpose |
| --- | --- | --- |
| Dashboard title / UID | `Checkout Overview` / `checkout-overview` | Locate the exact dashboard post-restart |
| Organization, folder | Current org / `Operations` | Avoid checking the wrong scope or permissions |
| Panels | `Requests/s`, `Error rate`, `p95 latency` | Compare panel count, titles, and types |
| Data sources | Prometheus; Loki, Tempo if present | Confirm panels still point to expected sources |
| Saved default variables | `environment=prod`, `service=checkout` | Compare saved dashboard defaults |
| Test time range | **Absolute** window containing data | Avoid drift from relative windows advancing |
| Queries, units, transformations | PromQL, `requests/s`, `%`, `ms` | Ensure rendering semantics stay unchanged |
| Data links | Metrics → Explore logs; log → Tempo trace | Verify incident drilldown paths |
| Access permissions | Viewer can open dashboard | Validate end-user experience |

### 5.1. Why Use an Absolute Time Range?

If a dashboard uses `Last 15 minutes`, charts and summary stats naturally shift simply because time elapsed, unrelated to the restart. When comparing before/after query results, pick an **absolute** time window known to contain data well within retention bounds.

Keep all other query-affecting parameters identical: data source, filters, interval/resolution, and variable values. For `rate()` queries, the rate range selector also affects results.

### 5.2. Example Metric Panel to Verify

If the environment instruments `http_requests_total` with `job="checkout"`, an illustrative query is:

```promql
sum(rate(http_requests_total{job="checkout"}[5m]))
```

Configure a **Time series** panel with unit **requests/s**. Before restarting, note whether the panel shows data in the test window. Those metric and label names are **illustrative assumptions**; substitute actual metrics present in your environment's Prometheus/Explore.

If no samples exist before restarting, record **insufficient data** for the data check rather than misattributing an empty chart post-restart as a regression.

### 5.3. Distinguishing "Saved" from "Visible in Browser"

Variable choices in the URL or current browser state are **not necessarily saved as defaults in the dashboard JSON**. Unsaved panel edits also disappear on reload. Therefore:

1. Save the dashboard after any configuration edits.
2. Reload the page, reopen via UID, and confirm contents.
3. Record saved default variables separately from temporary test selections.
4. If permitted, export the dashboard JSON for comparison, handling sensitive metadata per team policy.

## 6. Restarting Grafana

With Docker Compose, run from the project directory:

```powershell
docker compose restart grafana
```

Inspect service status and startup logs:

```powershell
docker compose ps grafana
docker compose logs --tail=100 grafana
```

You do not need to restart Prometheus, Loki, or Tempo if the goal is testing **Grafana's own state recovery**. In Kubernetes, systemd, or managed environments, perform the equivalent restart and log the command used.

| Test Action | Objective | Limitation |
| --- | --- | --- |
| `docker compose restart grafana` | Tests Grafana restarting inside the same container | Does not prove database persistence across container replacement |
| Recreating container while **keeping volume/database** | Tests persistent storage wiring | Run only in controlled, recoverable labs |
| Deleting volume/database | Out of scope for this test | Causes data loss; never use to test restart survival |

### 6.1. Verifying Service Recovery

Open the configured UI URL (`http://localhost:3000` in the Compose example). You can also query the health endpoint in PowerShell:

```powershell
Invoke-RestMethod -Uri "http://localhost:3000/api/health"
```

Output varies by version, though it should succeed; the `database` field and startup logs help verify internal health. If Grafana fails to start, inspect ports, database config, volume read/write permissions, and provisioning errors before testing dashboards.

**A healthy `/api/health` response confirms only the service**, not that a given dashboard survived or panels still return data.

## 7. Checking the Dashboard After Grafana Restarts

### 7.1. Step 1: Does the Dashboard Exist and Match the Saved Baseline?

Log in to the right organization, open the dashboard **by UID**, and compare against your baseline:

- Do title, UID, and folder match?
- Are panel count, titles, and visualization types identical?
- Are queries and data source references intact?
- Are saved variables, transformations, units, and data links valid?
- Does a second page reload preserve the configuration?

If a search by title misses the dashboard, do not immediately recreate it. Check directly by UID, verify active organization, folder permissions, database state, and provisioning configs. A Viewer lacking permission to see a dashboard is **different** from the dashboard being lost from storage.

### 7.2. Step 2: Do Data Sources and Panels Work?

Re-apply the **exact same absolute time range** and variable values from your baseline. Check each signal type:

| Source | Verification Check | Result Interpretation |
| --- | --- | --- |
| Prometheus | Open metrics panels and run matching query in Explore | Matching metric, labels, and window must return samples if source has data |
| Loki | Open logs panel or Explore; filter by service and time range | Known log events appear if still within retention |
| Tempo | Open sample trace ID or trace search | Trace waterfall renders when trace exists and permissions allow |
| Variables | Select `environment`, `service`, `route` values with data | Panels update dynamically via variable interpolation |
| Transformations | Compare column names, calculations, and table rows | Output preserves pre-restart structure and semantics |
| Data links | Click from metrics panel to logs, or log line to trace | Target opens carrying matching service, environment, time range, or trace ID |

Never treat `No data` as `0`. `No data` can stem from mismatched filters, missing metrics, ingestion lag, retention expiry, connectivity issues, or missing permissions. If `Data source not found` appears, verify the data source UID and panel references. If **Explore** returns data while the panel stays blank, inspect panel time overrides, variables, transformations, and display options.

### 7.3. Step 3: Can Viewers Still Use the Dashboard?

If a read-only Viewer account exists, test with that account. An administrator seeing the dashboard does not prove operators can access it. Verify organization membership, folder/dashboard permissions, and data source query permissions.

Being prompted to log in again after a restart **does not mean** dashboard config was lost. Re-authenticate, then check by UID and live data.

## 8. Verifying Saved Dashboards via the HTTP API

The API can help verify that a dashboard still resides in the configuration database. The PowerShell example below uses a **Grafana service account token** with dashboard-read permissions stored in `GRAFANA_TOKEN`:

```powershell
$baseUrl = "http://localhost:3000"
$uid = "checkout-overview"
$headers = @{ Authorization = "Bearer $env:GRAFANA_TOKEN" }

# Check health; the database field usually reflects DB connectivity
$health = Invoke-RestMethod -Uri "$baseUrl/api/health"
if ($health.database -ne "ok") {
    throw "Grafana database is not healthy"
}

# Verify UID and panels inside the saved dashboard definition
$saved = Invoke-RestMethod -Uri "$baseUrl/api/dashboards/uid/$uid" -Headers $headers
if ($saved.dashboard.uid -ne $uid) {
    throw "Dashboard UID mismatch"
}

$saved.dashboard | Select-Object uid, title, version
$saved.dashboard.panels | Select-Object title, type
$saved.meta | Select-Object folderTitle
```

Substitute your real URL and UID, and adapt authentication to your deployment. HTTP **401** usually signals authentication errors, **403** permission denials, and **404** dashboard not found in query scope. Distinguish these before concluding data loss.

Never commit or paste tokens or passwords into reports or screenshots. The API confirms the server-stored JSON; **it does not replace** UI verification of panel rendering, Explore, and data links.

## 9. When Dashboards Are Managed via Provisioning

Environments often manage dashboards via JSON files and a **file provider** so Grafana loads dashboards on startup and syncs updates. Those config files and mounts must persist outside container lifecycles.

Example Grafana dashboard provider (placed in `/etc/grafana/provisioning/dashboards/`):

```yaml
apiVersion: 1

providers:
  - name: lab-dashboards
    orgId: 1
    folder: Observability Lab
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
```

The provider tells Grafana where to find **valid dashboard JSON files**; it does not auto-generate dashboards from filenames or folder names. In Compose, mount them onto the Grafana service:

```yaml
volumes:
  - grafana_data:/var/lib/grafana
  - ./provisioning:/etc/grafana/provisioning:ro
  - ./dashboards:/var/lib/grafana/dashboards:ro
```

Both `./provisioning` and `./dashboards` must exist locally with proper structure and read permissions, while `grafana_data` remains declared at Compose level. Keep **stable dashboard UIDs** inside JSON files so URLs and links survive redeployments.

### 9.1. Which Source of Truth Should You Compare Against?

| UI-Created Dashboard | File-Provisioned Dashboard |
| --- | --- |
| Saved state lives in Grafana's database | Managed JSON files are the intended configuration source |
| Must protect database or persistent volume | Must protect source files, mounts, and provider config |
| Edit in UI and click Save if permitted | Edit source JSON and let Grafana sync per provider rules |
| Losing DB risks losing unexported UI dashboards | Recoverable from intact source files if configuration is valid |

With `allowUiUpdates: false`, provisioned dashboards normally disallow saving edits from the UI. Where UI edits are allowed, remember they can be **overwritten when source files resync**. Never treat temporary UI changes as evidence that provisioning files were updated.

If a provisioned dashboard is missing after restart, check provisioning logs, mount paths, provider YAML syntax, JSON validity, `orgId`, and file read permissions. Compare UID, title, panel count, and data source UIDs between the source file and live Grafana.

## 10. Troubleshooting Post-Restart Issues

| Symptom | Causes to Check | Next Action |
| --- | --- | --- |
| Grafana fails to open | Service, database, port, startup logs | Restore service health first |
| Dashboard vanished | UID/org/permissions, volume/database, provisioning | Confirm scope; inspect storage and source files |
| Dashboard exists, recent edits lost | Forgot Save, provisioned file overwrote it, DB reverted | Compare saved revision, JSON source, and logs |
| Panel shows `Data source not found` | Data source UID changed, missing provisioning, wrong org | Inspect data source config and panel references |
| Panel shows `No data` | Time range, query, labels, ingestion, retention | Test same query in Explore and verify upstream data |
| Panel reports timeout or unauthorized | Network, DNS, credentials, RBAC, telemetry backend | Check data source connectivity and permissions |
| Log shows `trace_id` but Tempo link fails | Field mapping, TraceQL/link template, Tempo source, expired trace | Verify trace ID and open trace directly in Tempo |
| Variables differ from before | URL overrides, saved defaults, variable query | Separate temporary selection from saved JSON and fix filters |
| Admin can view, Viewer cannot | Organization, folder/dashboard permissions, data source ACLs | Verify role-based permissions end-to-end |
| Panel renders differently despite query returning data | Units, transformations, plugin/version drift, time range | Compare display options against baseline |

Distinguish three failure buckets during triage:

- **Grafana configuration missing:** dashboard not found by UID and absent from provisioning; inspect database, volumes, and backups.
- **Grafana configuration intact, telemetry unavailable:** dashboard and panels exist, yet Prometheus/Loki/Tempo return nothing; inspect storage backends and queries.
- **Query returns data, panel renders wrong:** Explore returns expected results for the same scope while the panel fails; focus on variables, transformations, units, and panel filters.

## 11. Verification Exercise with the Checkout Dashboard

**Scenario:** Your lab includes the `Checkout Overview` dashboard, a `Checkout requests/s` Prometheus panel, and variables `environment` and `service` (plus log/trace links if Loki/Tempo are integrated).

### Step 1: Save and Capture Baseline

Open the dashboard, Save any pending edits, reload to verify, and record UID, folder, panel count, and data source names. Pick an absolute time window containing data and log observed query outputs. Note any baseline log/trace items before restarting.

### Step 2: Confirm Storage Mechanism

Identify which database Grafana uses and whether persistent storage is configured. In the Compose example, confirm the `grafana_data:/var/lib/grafana` mount. For provisioned dashboards, confirm the provider and JSON files exist at the mounted paths.

### Step 3: Restart and Verify Health

Run `docker compose restart grafana` in the lab directory, then check `docker compose ps grafana` and startup logs. Confirm the UI and `/api/health` are healthy. Do not delete volumes or recreate telemetry backends.

### Step 4: Compare Saved Dashboard State

Log in, open the dashboard by UID, and compare title, folder, panels, queries, and variables against baseline. Optionally cross-check via the HTTP API using a read-only token, while still completing UI checks.

### Step 5: Compare Data and Links

Re-select the exact absolute time range, run the Prometheus query in Explore, and compare with the panel. Test `environment`/`service` variables. If Loki/Tempo are present, open a baseline log or trace and test data links—noting any retention limits or ingestion delays.

### Step 6: Record Results Table

| Item | Pre-Restart Baseline | Post-Restart Observation | Outcome |
| --- | --- | --- | --- |
| Grafana UI / health | OK | … | PASS / FAIL |
| Dashboard UID / folder | … | … | PASS / FAIL |
| Panel count and settings | … | … | PASS / FAIL |
| Prometheus data source | Query succeeded | … | PASS / FAIL |
| Metrics panel in same time range | Verified data present | … | PASS / FAIL |
| Loki and log queries | … | … | PASS / FAIL / N/A |
| Tempo and trace queries | … | … | PASS / FAIL / N/A |
| Variables / transformations | … | … | PASS / FAIL / N/A |
| Data links / Explore | … | … | PASS / FAIL / N/A |
| Viewer permissions | … | … | PASS / FAIL / N/A |
| Provisioning | … | … | PASS / FAIL / N/A |

Mark an item **PASS** only when verified against expected behavior. Mark **N/A** (or unverified) if data or permissions are absent. For any **FAIL**, attach error messages, reproduction steps, and the suspected layer (service, configuration, data source, UI, or permissions).

## 12. Test Limitations and Conclusion

A clean restart test **does not replace** testing backup/restore or recovering from host loss, volume loss, database corruption, or wide network outages. This exercise verifies **observability state recovery** under controlled conditions. Production environments still require change management, backups, least-privilege permissions, and maintenance procedures.

To verify a dashboard remains operational after restart, follow the chain: **Grafana healthy → dashboard exists by UID → data sources queryable → panels, variables, transformations, and links function → target viewers hold proper permissions**. A recorded baseline cleanly separates lost configuration from normal data variation, and attaching evidence enables others to repeat the check and diagnose any drift.
