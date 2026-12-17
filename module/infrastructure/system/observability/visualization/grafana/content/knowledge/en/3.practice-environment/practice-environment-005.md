# Creating a Test Data Source and Running Your First Query

## 1. Objectives and Expected Outcomes

In the **Practice Environment** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, the first step in building dashboards and investigating incidents is connecting Grafana to a queryable **data source**. This guide sets up a standalone exercise using **Prometheus** to generate real metrics data and **Grafana** to test your first query. A **TestData** option is also introduced for cases where no backend is available yet.

After completing this lesson, learners can:

1. Distinguish where data is **stored and queried** from the **data source configured in Grafana**.
2. Stand up a local test environment where Prometheus self-scrapes its own metrics and Grafana reads them.
3. Create a **Prometheus** data source, enter a URL valid from Grafana's network perspective, and verify **Save & test**.
4. Run the PromQL query `up{job="prometheus"}` in **Explore**, interpret the output, and diagnose `No data` or connection failures.
5. Save a simple panel from the query, and understand how to extend the setup to Loki (logs), Tempo (traces), variables, transformations, and provisioning.

**Minimum expected output:** the `Prometheus Lab` data source connects successfully; **Explore** returns `up{job="prometheus"}` with value `1` after Prometheus scrapes successfully; a dashboard holds one panel checking target status.

> This guide uses Docker Compose so learners can reproduce the setup locally. This is a local lab, not a production configuration; the `latest` image tag simplifies quick startup, whereas real deployments require pinning tested versions, managing passwords, and reviewing security.

## 2. Understanding the Data Flow Before Configuring

**Prometheus** collects and stores metrics. It periodically **scrapes** a target's `/metrics` HTTP endpoint and serves PromQL queries. **Grafana** does not replace Prometheus as metrics storage here: Grafana sends queries to Prometheus and visualizes the results. A **data source** is the connection definition saved by Grafana, including type, name, URL, and authentication/network settings if needed.

```mermaid
flowchart LR
    T[Prometheus /metrics<br/>of Prometheus itself] -->|Scrape 15s| P[(Prometheus<br/>metrics backend)]
    G[Grafana<br/>Explore / Dashboard] -->|PromQL via data source| P
    P -->|Time series results| G
```

In later lessons, a similar model applies to **Loki** for logs and **Tempo** for traces. The three signals are collected and queried with their respective engines and query languages; having all three data sources does not automatically enable log → trace or metric → trace links without trace context and correlation settings.

| Component | Role in Lab | Address Used for Verification |
|---|---|---|
| Grafana | Explore and dashboard UI; dispatches queries to backend | `http://localhost:3000` on the Docker host |
| Prometheus | Scrapes its own metrics and answers PromQL | `http://localhost:9090` on the Docker host |
| `Prometheus Lab` data source | Declares how Grafana reaches Prometheus | `http://prometheus:9090` **from the Grafana container** |

**Distinguishing three addresses:** `localhost:9090` in a browser on your personal machine reaches the port published by Docker to the host. `http://prometheus:9090` uses the Compose network service name resolved by the Grafana container. Setting the data source URL to `http://localhost:9090` when Grafana runs in a separate container points back into **the Grafana container itself** and typically raises `connection refused`.

## 3. Preparing the Environment

### 3.1. Prerequisites

- Working **Docker Engine/Docker Desktop** with `docker compose` (Compose V2) and permission/connectivity to pull images from registries.
- Ports `3000` and `9090` free on the host; if occupied, change the **host-side port** in `ports` while keeping the internal service port unchanged.
- A web browser and terminal; terminal examples below use **Windows PowerShell**, and can be adapted to Linux/macOS using standard shell environment syntax.
- Use test data only; never enter sensitive data, secrets, production tokens, or personal information into the lab.

If you already have Grafana and Prometheus running, skip the Docker Compose setup and use the Prometheus URL **actually reachable by the Grafana server** when creating the data source.

### 3.2. Creating the Two Configuration Files in Your Lab Directory

Create a directory such as `grafana-first-query` with the following structure:

```text
grafana-first-query/
├── compose.yaml
└── prometheus.yml
```

**`prometheus.yml`:**

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - prometheus:9090
```

`job_name: prometheus` adds the `job="prometheus"` label so queries can filter this exact target. `targets: [prometheus:9090]` uses internal Compose DNS; Prometheus scrapes its own `/metrics` endpoint every 15 seconds.

**`compose.yaml`:**

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports:
      - "127.0.0.1:9090:9090"

  grafana:
    image: grafana/grafana:latest
    depends_on:
      - prometheus
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:?Set_GRAFANA_ADMIN_PASSWORD_before_starting}
    volumes:
      - grafana_data:/var/lib/grafana

volumes:
  grafana_data:
```

Both services share Compose's default network, allowing Grafana to reach `prometheus:9090`. Binding to `127.0.0.1` publishes both ports solely on the local machine, limiting access from other network hosts. The `grafana_data` volume preserves Grafana configuration across container recreation. TLS and authentication are omitted on Prometheus because this is strictly a local lab network; other environments require dedicated protection.

### 3.3. Starting Docker Compose and Checking the Backend

From PowerShell in the directory holding both files, set a **lab-specific** admin password and start the stack:

```powershell
$env:GRAFANA_ADMIN_PASSWORD = 'replace-with-long-private-lab-password'
docker compose up -d
docker compose ps
```

The quoted string is strictly a **placeholder**—do not use it verbatim as a real password. `docker compose ps` should show `grafana` and `prometheus` as `Up`/`running`. Note that `depends_on` controls startup order, **not** readiness to answer queries immediately.

Open `http://localhost:9090/targets` on the Docker host. On the **Targets** page, locate the target under job `prometheus`; after one scrape interval, its **State** should read `UP`. If it is not UP, inspect the error message on Targets and check logs:

```powershell
docker compose logs --tail=100 prometheus
docker compose logs --tail=100 grafana
```

Next, open `http://localhost:3000` and log in as `admin` with the password you set. Grafana may prompt for a password update or show onboarding depending on version. With an **existing volume**, changing `GF_SECURITY_ADMIN_PASSWORD` in Compose usually does not reset the password for an already-initialized account; use the proper password reset mechanism if forgotten rather than casually deleting volumes holding dashboards.

**Checkpoint 1:** both containers are running; Prometheus self-scrape target shows State `UP`; the browser opens Grafana and logs in cleanly.

## 4. Creating Your First Prometheus Data Source in Grafana

### 4.1. UI Steps

1. In Grafana, navigate to **Connections → Data sources**; some versions show **Connections → Add new connection** or let you search **Data sources** in the navigation bar.
2. Click **Add new data source** and choose **Prometheus**.
3. Set **Name** to `Prometheus Lab` to distinguish it from production sources; optionally mark it as default if it is the sole Prometheus source in the lab.
4. Under connection settings, set **Prometheus server URL** to `http://prometheus:9090`.
5. Keep default authentication/TLS settings for this unauthenticated internal lab. For real backends, configure TLS, credentials, headers, private connectivity, and access rules per organizational policy.
6. Click **Save & test** or the equivalent verification button in your Grafana version.

A success banner may read **"Successfully queried the Prometheus API"**, **"Data source is working"**, or a version-specific variation. This confirms Grafana reached the tested API; it **does not prove** metrics with your expected job, timestamps, and labels exist yet. Proceed to Explore to verify an actual query.

### 4.2. Why Is This URL Correct?

Normally Grafana executes Prometheus queries server-side, so the URL must be reachable by the **Grafana server**:

| Where Is Grafana Running? | Prometheus URL to Consider | Explanation |
|---|---|---|
| Both Grafana and Prometheus in Compose (this lab) | `http://prometheus:9090` | Service DNS name on the shared Compose network |
| Grafana running directly on the same host as Prometheus | `http://localhost:9090` | `localhost` resolves to the host running Grafana |
| Grafana in container, Prometheus on Docker host | Host gateway URL supported by Docker, e.g., `http://host.docker.internal:9090` in compatible setups | OS/host-config dependent; not available by default on every Docker Engine |
| Grafana Cloud, Prometheus on private network | Authenticated remote endpoint with an approved secure connectivity method | Compose's `prometheus:9090` and laptop `localhost` are unreachable from Cloud |

Never expose internal addresses or test ports to the Internet just to make **Save & test** pass. Use proper connectivity patterns such as a secure reverse proxy, private networking, or approved telemetry shipping.

**Checkpoint 2:** the data source appears as `Prometheus Lab`; Save & test succeeds; the URL reflects Grafana's execution perspective.

## 5. Running Your First Query in Explore

### 5.1. Target Health Query

1. Open **Explore** in Grafana.
2. In the data source dropdown, select **Prometheus Lab**.
3. Switch the query editor to **Code** mode if it defaults to Builder.
4. Enter the following PromQL:

   ```promql
   up{job="prometheus"}
   ```

5. Set the time range to **Last 15 minutes** and click **Run query** (or equivalent). Switch between **Time series** and **Table** views to compare.

Example table output at a timestamp:

| Labels | Value |
|---|---:|
| `{job="prometheus", instance="prometheus:9090"}` | `1` |

This is an **illustrative output**, not data fetched from your machine; `instance` may differ if target addresses change. `up` reflects Prometheus scrape status: `1` when the latest scrape succeeded, `0` when a configured target failed to scrape. **No `up` series** can indicate wrong labels/job, wrong data source, missing targets, wrong time window, or unscraped data. `up=1` proves Prometheus scraped the target, **not** that a business app or all its endpoints are healthy.

**Why is `up` a good first query?** Prometheus generates it automatically for every scraped target, requiring no sample app or custom metric names. With self-scraping enabled, data appears after one scrape cycle, validating the full path: target → Prometheus → Grafana.

### 5.2. Two Additional Verification Queries

**Active targets per job:**

```promql
count by (job) (up)
```

With one configured target in this lab, the expected count for `prometheus` is `1`. This counts **reported series/targets**, not successful scrapes; `count` includes series whose value is `0`.

**Duration of a single scrape:**

```promql
scrape_duration_seconds{job="prometheus"}
```

Values are typically small positive numbers in seconds, varying by environment. To inspect trends, view as **Time series** over a window containing multiple samples (e.g., Last 15 minutes).

| Query | What to Observe | When to Use |
|---|---|---|
| `up{job="prometheus"}` | Series present; latest value is `1` | Verify targets are scraping |
| `count by (job) (up)` | Series count per job | Verify discovery and target count |
| `scrape_duration_seconds{job="prometheus"}` | Scrape duration in seconds | Check metrics endpoint responsiveness |

### 5.3. How Do Instant Queries and Range Queries Differ?

Grafana can evaluate a single value at **one timestamp** (instant) or collect samples across a **time window** (range). With the same expression `up{job="prometheus"}`:

- **Instant:** returns the latest sample near the evaluation timestamp; useful for current-state checks.
- **Range:** evaluates the expression across multiple steps in the window; useful for plotting `up` dropping from `1` to `0` and recovering.

A **Stat** panel can reduce a time series to its last value or run an instant query depending on requirements. Choosing a window narrower than the scrape interval and sample spacing may leave charts without points; use Last 15 minutes for initial checks.

**Checkpoint 3:** Explore targets the right data source; `up{job="prometheus"}` returns `1`; learners can explain `1`, `0`, and `No data`.

## 6. Saving a Query as a Dashboard Panel

Once a query returns data in Explore, you can click **Add to dashboard** if supported by your Grafana version. Alternatively:

1. Go to **Dashboards → New → New dashboard** (menu names vary by version).
2. Click **Add visualization** and select `Prometheus Lab`.
3. Enter `up{job="prometheus"}` in the query editor and run it.
4. Select **Stat** to show immediate target status, or **Time series** to show scrape history; title it `Prometheus Lab - Self Scrape`.
5. For Stat, choose **Last (not null)** or latest reduction; set unit to **none** since `up` is 0/1, not a percentage. Optionally configure thresholds so `1` indicates healthy and `0` indicates attention needed.
6. Click **Apply** to return to the dashboard and **Save dashboard** as `Grafana First Query Lab`.

Expected outcome: the dashboard shows `1` while Prometheus self-scrapes cleanly. If the panel is empty while Explore shows data, check the panel's data source, dashboard time range, query type, reduction method, and variable filters.

### Small Extension Exercise: Add a `job` Variable

In **Dashboard settings → Variables**, create a variable named `job` using `Prometheus Lab`, query type **Label values**, label `job`, and metric `up` if supported by the UI. Then update the panel query to:

```promql
up{job="$job"}
```

With only one job in this lab, choices are limited; as new apps are added, the variable lets users switch jobs on the same dashboard. **Variables are not an access-control mechanism**: never rely on variable values to hide sensitive data. If multi-value or `All` is enabled, update the matcher to regex syntax (e.g., `job=~"$job"`) and test against real labels.

## 7. Quick Option Without Prometheus: TestData

Some Grafana builds include a built-in **TestData** data source (also called **TestData DB**). It generates simulated data inside Grafana—useful for practicing panels, tables, time series, and transformations **without** a real Prometheus/Loki/Tempo backend.

1. Under **Connections → Data sources**, click **Add new data source** and search for `TestData` or `TestData DB` if enabled in your environment.
2. Name it `TestData Lab` and save.
3. Open **Explore**, select `TestData Lab`, pick a scenario such as **Random Walk**, and click **Run query**.
4. Inspect the generated points, switch between Table and Time series, and create a panel as in Section 6.

**Limitations:** TestData produces synthetic data and does not validate PromQL, real Prometheus connectivity, ingestion pipelines, LogQL, or TraceQL. If the plugin is unavailable or disabled in your environment, use the Prometheus exercise above; do not install unverified third-party plugins to complete the lab.

| Which Option? | Advantages | What Remains Unverified |
|---|---|---|
| **TestData** | Fast, no metrics backend required, great for UI practice | Networking, authentication, scraping, and real PromQL queries |
| **Prometheus self-scrape** | Verifies real metrics flow and basic PromQL end-to-end | Logs/traces pipelines and real application data sources |

## 8. Extending to Loki, Tempo, and Signal Correlation

Once you understand the Prometheus workflow, adding data sources for other backends follows the same pattern: **choose type**, **name it**, **set endpoint from Grafana's perspective**, **configure auth**, **Save & test**, then run an appropriate query in **Explore**.

| Data Source Type | Example Name | Sample Verification Query | Required Condition |
|---|---|---|---|
| Prometheus | `Prometheus Lab` | PromQL, e.g., `up{job="prometheus"}` | Prometheus is successfully scraping targets |
| Loki | `Loki Lab` | LogQL, e.g., `{service_name="checkout"} |= "error"` | Loki ingested logs with label `service_name="checkout"` (illustrative value) |
| Tempo | `Tempo Lab` | Trace lookup by ID or supported TraceQL | Tempo ingested traces and Grafana can reach Tempo |

**Do not run sample Loki/Tempo queries and report an error on `No data`:** this lab deploys only Prometheus—**Loki and Tempo are not installed**, and no logs/traces are being sent. Once those backends are running, configure their data sources and verify data exists before expecting metrics, logs, and traces correlation.

When apps emit trace context in logs and traces, you can configure **derived fields/correlations** from logs to traces, **exemplars** from metrics to traces, and supported trace-to-logs/trace-to-metrics links. A Grafana panel can combine multiple queries or apply transformations, but transformations **never manufacture source data** if the backend returns nothing.

### Note on Access Permissions

A user able to open a dashboard may not have permission to query every data source. In enterprise environments, **folder/dashboard** permissions, **data source** permissions, and **backend** authorization are separate layers. Testing a data source as an admin does not guarantee an operations Viewer has identical access. In shared labs, use test data sources and avoid sharing admin passwords or tokens.

## 9. Provisioning Template for Repeatable Config

Adding data sources via the UI is great for learning. When replicating environments or storing configs in Git, **self-managed Grafana** can load provisioning YAML at startup. Below is an example reproducing the manually created source:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
```

Place or mount this file inside Grafana server's data source provisioning directory (typically `/etc/grafana/provisioning/datasources/`) per your version's provisioning rules. In this lab, you do **not** need to create a provisioning file to complete your first query; the snippet simply shows how to automate the UI step. If a UI-created data source already exists with the same name, manage UIDs and configs consistently to prevent duplicates or conflicts.

With **Grafana Cloud** (managed service), you do not mount local files onto provider servers; data sources, dashboards, and alerting are typically managed via UI, API, or supported Terraform workflows with appropriate permissions and tokens. Regardless of OSS, Enterprise, or Cloud, always supply endpoints reachable by the Grafana service and keep secrets out of Git.

## 10. Troubleshooting Common Errors

### 10.1. Symptom-Based Diagnostic Table

| Symptom | Common Cause | How to Check/Fix |
|---|---|---|
| `Save & test` reports `connection refused` | `localhost` used in wrong container context, wrong port, or Prometheus stopped | Use `http://prometheus:9090` inside shared Compose; check `docker compose ps` and logs |
| `Save & test` fails with `no such host` | Grafana and Prometheus on different networks; typo in DNS service name | Confirm shared Compose project/network and service name `prometheus` |
| `Save & test` reports `401`/`403` | Another backend requires auth, missing/expired token, insufficient scope | Check auth config, token scopes, and secret handling; this lab's Prometheus uses no auth |
| Prometheus Targets page shows `DOWN` | Target `prometheus:9090` cannot be scraped | Read error details on `/targets`, inspect Prometheus config, network, and logs |
| Grafana Explore shows `No data` | Wrong data source, job label, time range; no scrape completed yet | Select `Prometheus Lab`, use Last 15 minutes; try unfiltered `up`, then `up{job="prometheus"}` |
| Query reports syntax error | Invalid PromQL, or LogQL/TraceQL typed into Prometheus | Enter exact `up{job="prometheus"}` in Code mode and read the error line |
| Explore shows data, panel is blank | Panel uses another source, wrong time range, transformation/filter drops rows | Inspect panel data source, query, variables, time range, transformations, and visualization |
| Cannot log in to Grafana | Wrong password; existing Grafana volume still holds user from earlier run | Verify instance's actual password; changing env password does not overwrite existing DB user |
| Docker fails to bind port | Host port `3000` or `9090` already in use | Change the **left-hand** host port in `127.0.0.1:3001:3000` or `127.0.0.1:9091:9090`; update browser URL, keep internal container ports |

### 10.2. Troubleshoot Layer by Layer, Never Guess

When errors occur, step through in order:

1. **Containers:** `docker compose ps` confirms services are running; inspect logs on failure.
2. **Backend:** `http://localhost:9090/targets` shows `UP`; test `up` directly in the Prometheus query UI if needed.
3. **Grafana connection:** verify data source type, URL, and `Save & test` success.
4. **Query:** in Explore, pick the right data source, wide time range, and simple PromQL.
5. **Visualization:** check panel settings, variables, transformations, and thresholds only after Explore returns data.

Layering checks cleanly separates **data collection**, **connectivity**, **querying**, and **visualization** issues. For example, `Save & test` succeeding while `up{job="checkout"}` returns nothing may simply mean the lab Prometheus config has no `checkout` job defined.

## 11. Safe Lab Cleanup

When finished with the test containers, run from the Compose directory:

```powershell
docker compose down
```

This stops and removes the project's containers and network; the **named volume** `grafana_data` is preserved so your dashboard and Grafana account survive restarts. Only when you **explicitly want to wipe lab data**, run `docker compose down --volumes`; this deletes named volumes and removes Grafana configuration stored inside them. Confirm you are in the lab project and no longer need the data before wiping volumes.

## 12. Exercises and Completion Criteria

### Exercise A — Self-Verify the Metrics Path

With both containers running, execute three queries in Explore:

```promql
up{job="prometheus"}
```

```promql
count by (job) (up)
```

```promql
scrape_duration_seconds{job="prometheus"}
```

Record the data source name, time range, `job`/`instance` labels, and observed values. Answer: if `up` equals `0`, does the failure lie in **Prometheus's ability to scrape the target** or **Grafana's panel rendering**? Explain why.

### Exercise B — Create a Panel and Explain Behavior Changes

Create dashboard `Grafana First Query Lab` with a Stat panel for `up{job="prometheus"}`. Switch the visualization from Stat to Time series to observe points over time. When Prometheus fails to scrape a target, `up` drops to `0`; however, if **Prometheus itself stops**, Grafana may report a **connection error** rather than displaying `0`. Explain the difference; do not intentionally break services to pass the exercise.

### Exercise C — Pick the Right Data Source Type

For each task below, state which data source type is required and the minimum prerequisite before querying:

1. Compute HTTP 5xx error rates from scraped metrics.
2. Search logs containing `ERROR` from the `checkout` service.
3. Open a trace by `trace_id` to inspect span latencies.

**Guiding answers:** (1) Prometheus/metrics-compatible source supporting PromQL with the target metric present; (2) Loki/logs-compatible source with ingested logs and matching labels; (3) Tempo/traces-compatible source with collected traces and a queryable ID.

### Completion Checklist

- [ ] Prometheus self-scrape is `UP` (or, without Docker, TestData returns simulated series—note which path was taken).
- [ ] On the Prometheus path: `Prometheus Lab` Save & test succeeds and Explore returns `up{job="prometheus"} = 1`.
- [ ] Learner distinguishes backend addresses from the **host** vs. from the **Grafana container**.
- [ ] Panel is saved in a dashboard, and learner can explain `up = 0`, `up = 1`, `No data`, and connection errors.
- [ ] Learner explains why the Prometheus exercise does **not** prove logs/traces readiness, and states steps needed to connect Loki/Tempo later.

## 13. References for Further Learning

- [Grafana — Configure data sources](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Dashboard panels](https://grafana.com/docs/grafana/latest/panels-visualizations/).
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).

**Key takeaway:** `Save & test` verifies connectivity, while **Explore executing a query that returns real data** verifies the observability path for your use case. In this lab, `up{job="prometheus"}` is the shortest check proving Prometheus scrapes its target and Grafana reads metrics from Prometheus.
