# Choosing a Prometheus Version and Checking Compatibility of Companion Tools

## Lesson Objectives

Prometheus is the core of a time-series metrics monitoring system: it **scrapes** application and exporter endpoints, uses **service discovery/relabeling** to manage targets, stores data in **TSDB**, executes **PromQL**, evaluates **recording/alerting rules**, and supplies data to **Grafana**. Therefore, choosing a Prometheus version is not just picking a Docker image; it is also a decision about protocols, data formats, configuration, client/exporter versions, APIs, and the upgradeability of the entire system.

After this lesson, you will be able to:

- Distinguish between stable releases, LTS patch branches, and prerelease versions.
- Select a version based on stability, support, security, and feature requirements.
- Build a compatibility matrix across Prometheus, `promtool`, exporters, client libraries, Alertmanager, Grafana, Operator, Helm, and remote storage.
- Validate a configuration using the exact tool matching the version to be deployed, then verify that scraping, queries, alerts, and dashboards actually work.
- Identify breaking and important changes when upgrading Prometheus from 2.x to 3.x.
- Plan testing, cutover, and rollback procedures for upgrades.

> **Scope:** This lesson belongs to the **Installation** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The commands illustrate the version selection and compatibility verification workflow; a production system also requires separate design for storage, HA, access control, and network configuration.

## 1. Understanding Release Types Correctly

Prometheus publishes releases from its official repository, providing OS/architecture-specific binaries and Docker images. Versions follow the `major.minor.patch` format; it is important to distinguish between **release quality** and **support policy**.

| Type | Meaning | When Appropriate | Notes |
|---|---|---|---|
| **Stable release** | Official release of a minor branch | Need new features, improvements, and fixes from the stable branch | Regular minor releases have a short bug-fix cycle; you must follow subsequent releases |
| **LTS (Long-Term Support)** | Branch selected to receive prioritized patches for a longer period | Production environments with strict change control wanting fewer minor upgrades | Does not mean every bug is fixed; primarily selects high-severity issues |
| **Patch release** | Bug-fix release within the same minor branch, e.g., `3.13.5 → 3.13.6` | Receiving security fixes or critical bug fixes | Still read release notes and test |
| **Release candidate / prerelease** | Pre-stable build, e.g., `-rc.0` | Labs, staging, pre-release integration testing | Avoid using directly in critical production without specific justification and risk assessment |

Under current policy, Prometheus typically starts a new minor cycle roughly every **6 weeks**. LTS branches receive selected patches for roughly **one year**, especially for critical issues; regular minor branches generally do not continue receiving patches once the next minor cycle begins. Check the list of actively supported LTS branches before every upgrade cycle.

### 1.1. Version Snapshot as of 2026-12-06

The following information was cross-checked against the official download page and release policy on **December 6, 2026**. This is point-in-time data, **not a fixed version table for all years**.

| Branch | Listed Version | Release Date Shown on Download Page | Status |
|---|---|---|---|
| Latest stable | **Prometheus 3.16.0** | 2026-11-04 | Latest stable |
| Supported LTS | **Prometheus 3.13.6** | 2026-12-02 | LTS; the `3.13` branch is supported until **2027-07-31** |
| Prerelease | **Prometheus 3.17.0-rc.0** | 2026-11-30 | Pre-release, not a stable release |

**How to interpret this:** `3.17.0-rc.0` has a higher minor number than `3.16.0` but is still a **release candidate**. `3.13.6` was released after `3.16.0` but is a **patch release of an older LTS branch**. Never choose by sorting version numbers or release dates while ignoring stable/LTS/prerelease labels.

**Decision examples:**

- A 24/7 payment system requiring controlled changes and not depending on features exclusive to `3.16`: may prefer **3.13.6 LTS** after verifying companion components.
- A system needing a feature officially released in `3.16` with a staging environment and on-call operations team: consider **3.16.0 stable** after reading the release notes.
- Wanting to test a change in `3.17.0-rc.0`: run it in **lab/staging**, produce a compatibility report, and only move to production when an appropriate stable release is available and approved.

Before performing an actual installation on a different date, check:

- [Prometheus Download](https://prometheus.io/download/)
- [Release cycle and LTS](https://prometheus.io/docs/introduction/release-cycle/)
- [Prometheus releases](https://github.com/prometheus/prometheus/releases)

## 2. Choosing a Version Based on Requirements, Not Just "Latest"

A version decision should start from a **testable set of requirements**.

### 2.1. Five Questions Before Choosing

1. **Which environment?** Lab, learning, staging, or production? Production requires SLA/SLO, maintenance windows, a rollback plan, and a support plan.
2. **Which features are needed?** PromQL, service discovery, remote write, native histograms, Agent mode, experimental features, or new configuration flags?
3. **What makes up the integrated stack?** Which versions of Grafana, Alertmanager, exporters, client libraries, Prometheus Operator, Helm charts, Thanos/Mimir, OTel Collector, and Kubernetes platform?
4. **Where are you upgrading from?** Currently on v2.x or v3.x? Where is TSDB stored, is there long-term data, and must legacy rules or dashboards be preserved?
5. **Until when is support needed?** Is the LTS branch still within its support window? Have security patches been released after the currently running version?

### 2.2. Selection Workflow

~~~mermaid
flowchart TD
    A["Gather requirements and stack inventory"] --> B{"Need a feature newer than LTS?"}
    B -->|"No"| C["Check currently supported LTS branch"]
    B -->|"Yes"| D["Check stable release meeting feature needs"]
    C --> E["Check latest patch in the LTS branch"]
    D --> F["Check release notes and feature flags"]
    E --> G["Build compatibility matrix"]
    F --> G
    G --> H{"Are exporters, API, rules, Grafana, and storage all compatible?"}
    H -->|"Not yet"| I["Upgrade companion tools or adjust version choice"]
    I --> G
    H -->|"Yes"| J["Test in staging, canary, and rollback plan"]
    J --> K["Lock version + artifact digest"]
~~~

There is no requirement that **Prometheus, Grafana, and Alertmanager must share the same version number**. They are independent projects. What matters is that the combination of versions is compatible across protocols, configuration, APIs, and the features actually used.

### 2.3. Recording the Version Decision

A decision record should at minimum include:

| Field | Illustrative Example |
|---|---|
| Environment | `prod` |
| Planned server | `Prometheus 3.13.6 LTS` |
| Rationale | Needs stable changes and remaining support window |
| Platform | `linux/amd64`, specific Docker/Kubernetes |
| Deployment | Binary or image; tag and digest locked |
| Dependencies | Grafana, Alertmanager, exporters, clients, Operator/Helm, remote storage |
| Required features | `scrape`, relabeling, PromQL, and a defined rule set |
| Evidence | Release notes links, compatibility matrix, and test-run results |
| Rollback | Fallback version + data snapshot and recovery procedure |
| Approvers | Operations owner and security owner |

This is a **documentation template**, not confirmation that the tools in a specific environment have already been tested.

## 3. Compatibility Layers to Verify

### 3.1. System Map

~~~mermaid
flowchart LR
    APP["Application + client library"] -->|"Metrics exposition"| PROM["Prometheus Server"]
    EX["Node / Blackbox / DB exporters"] -->|"Metrics exposition"| PROM
    SD["Kubernetes / Cloud SD"] -->|"Target metadata"| PROM
    PROM -->|"Prometheus HTTP API"| G["Grafana"]
    PROM -->|"Alerts API"| AM["Alertmanager"]
    PROM -->|"Remote write/read"| RS["Mimir / Thanos / metrics store"]
    P["promtool"] -->|"Validate config and rules"| PROM
    OP["Prometheus Operator / Helm"] -->|"Generate config, StatefulSet"| PROM
~~~

A system may not use all of these components. Include only the tools actually present in your compatibility matrix, but verify down to **specific versions and feature configurations**, rather than just writing "supports Prometheus".

### 3.2. Component-by-Component Verification Matrix

| Component | Compatibility Points to Check | Practical Verification Method |
|---|---|---|
| **Prometheus binary/image** | OS, CPU architecture, image tag/digest, TSDB storage config, CLI flags | `prometheus --version`, release notes, platform metadata, staging start |
| **promtool** | Config/rules parser and PromQL syntax set of the exact server version | Use `promtool` bundled with the **same release** to run `check config`, `check rules`, and `test rules` |
| **Client library** (Go, Java, Python, etc.) | Metric types, exposition format, Content-Type, metric naming, native histograms/exemplars if needed | Test `/metrics` endpoint and verify `up`/series in target Prometheus |
| **Exporters** | Metric exposition, Content-Type, auth/TLS, exporter flags, metric/label names changed on upgrade | Test-scrape each job; verify `up`, metric contract, and logs |
| **Alertmanager** | Alerting API, labels/annotations, routes and receivers, auth/TLS, webhook integrations | Send a safe test alert; verify Alertmanager receives, groups, and routes it properly |
| **Grafana** | Prometheus data source, HTTP API, PromQL, query range, exemplars/native histograms, provisioning | `Save & test`, query `up`, open dashboards, and test critical panels |
| **Prometheus Operator** | Operator version ↔ Kubernetes ↔ Prometheus ↔ Alertmanager ↔ CRD schema | Read official matrix, inspect CRDs, test creating/updating Prometheus CR and reconciliation |
| **Helm chart** | **Chart version** differs from **appVersion** and actual images, `values.yaml` values, CRD migration | `helm show chart`, `helm show values`, `helm template`, and inspect rendered images |
| **Remote storage / remote write** | v1/v2 protocol, native histograms, exemplars, metadata, auth, retention, HA/dedup | Send test samples, inspect queue lag/failures, and query on the backend |
| **Thanos sidecar/querier, OTel Collector** | API/protocol version, TSDB access if reading blocks, sample types, and data conversion | Consult each project's compatibility docs; verify end-to-end ingest/query |

**Note on Grafana:** The Prometheus data source is built-in; you must configure the correct backend type (Prometheus, Mimir, Thanos...) and URL. Grafana can use the standard Prometheus HTTP API without needing the "same major version". Some features such as native histograms and exemplars require support from **server + data source/backend + panel/query** together.

**Note on Alertmanager:** Alertmanager versions have their own independent release lifecycle. As of December 6, 2026, the official download page lists **Alertmanager 0.35.1** as latest. This is an illustrative example of two systems having different version numbers; it **does not mean** every combination of Prometheus 3.x and Alertmanager 0.35.1 has been proven compatible in your environment.

### 3.3. Prometheus Operator and Kubernetes Require Matrix Verification

The Operator manages resources such as `Prometheus`, `ServiceMonitor`, `PodMonitor`, and `PrometheusRule`. At least three axes must be examined:

1. **Kubernetes version ↔ Operator version:** Kubernetes APIs/CRDs and features used by the Operator.
2. **Operator version ↔ Prometheus/Alertmanager version:** config generation capability, CRD fields, and end-to-end tested versions.
3. **Operator/Chart ↔ actual image:** the version installed in the cluster may differ from expectations if overrides are misconfigured.

For example, based on the matrix published at the time of writing: **Prometheus Operator ≥ 0.84.0 requires Kubernetes ≥ 1.25.0** in standard configurations (with exceptions using feature gates on some older Kubernetes versions). This is an **Operator–Kubernetes** relationship, not a Kubernetes constraint imposed by a standalone Prometheus server.

The "supported" list and the **end-to-end tested** list can differ. For production, prefer combinations close to the versions used by the Operator's test suite; always check the latest table at [Prometheus Operator compatibility](https://prometheus-operator.dev/docs/getting-started/compatibility/).

### 3.4. Helm: Chart Version Differs from Server Version

When installing `prometheus-community/prometheus` or `prometheus-community/kube-prometheus-stack`, operators often encounter multiple versions:

- **Helm chart version:** packages templates, values, CRDs, or dependencies.
- **Chart appVersion:** describes the main application as chosen by the chart; it must not be assumed with certainty to be the version of **every** container.
- **Image tag/digest:** the actual values rendered for Prometheus, Operator, Alertmanager, sidecars, and exporters.
- **CRD API version:** the resource schema accepted by the Operator.

Read-only steps to inspect a chart:

~~~bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm search repo prometheus-community/kube-prometheus-stack --versions
helm show chart prometheus-community/kube-prometheus-stack --version CHART_VERSION
helm show values prometheus-community/kube-prometheus-stack --version CHART_VERSION
~~~

Replace `CHART_VERSION` with an actual **selected chart version**. After preparing the values file, render before applying:

~~~bash
helm template observability prometheus-community/kube-prometheus-stack \
  --version CHART_VERSION \
  --namespace monitoring \
  --values values.yaml
~~~

Inspect the `image:` fields in the rendered manifests, the CRD/PrometheusSpec schemas used, PVCs, and related configurations. Do **not** rely on `helm show chart` as the sole evidence of the running server version.

## 4. Verifying Official Releases and Installation Sources

### 4.1. Selecting the Right Artifact for the Platform

Before downloading:

- Verify `linux/amd64`, `linux/arm64`, `windows/amd64`, or the appropriate architecture.
- Choose official sources from `prometheus.io/download` or the `prometheus/prometheus` release repository.
- Record release notes, checksum/signature, and version in deployment documentation.
- When using images, lock a **specific tag**, and in production also lock a verified **image digest** instead of using `latest`.
- Verify the TSDB storage directory has sufficient disk space, write permissions, and appropriate retention; this is stateful data, not a completely stateless container.

Example verifying **Linux amd64 3.13.6 LTS**. The commands below are illustrative for a Linux machine with `curl`, `sha256sum`, and `tar`:

~~~bash
curl -fL -o prometheus-3.13.6.linux-amd64.tar.gz \
  https://github.com/prometheus/prometheus/releases/download/v3.13.6/prometheus-3.13.6.linux-amd64.tar.gz

# Reference SHA256 from the official download page (verify again when downloading).
sha256sum prometheus-3.13.6.linux-amd64.tar.gz
# 19b5624e7a7af7459131b8187264e2bc9a00babc5400b556c73134307985e7af

tar -xzf prometheus-3.13.6.linux-amd64.tar.gz
./prometheus-3.13.6.linux-amd64/prometheus --version
./prometheus-3.13.6.linux-amd64/promtool --version
~~~

**Important:** The SHA256 line after `#` is a reference value, not verified output automatically produced on the reader's machine. Only consider the downloaded file valid when the **actual checksum matches identically** with the published checksum from a trusted release source. If the checksum does not match, halt deployment.

### 4.2. Verifying the Exact Running Binary

~~~bash
prometheus --version
promtool --version
~~~

With Docker:

~~~bash
docker image inspect prom/prometheus:v3.13.6
docker run --rm prom/prometheus:v3.13.6 --version
~~~

With Kubernetes:

~~~bash
kubectl -n monitoring get pods
kubectl -n monitoring get statefulsets
kubectl -n monitoring describe pod PROMETHEUS_POD
~~~

For the Kubernetes commands, replace `PROMETHEUS_POD` with a confirmed Pod. `describe` shows the actual image tag/digest and status. If managed by the Operator, also inspect the CR/Helm release and generated manifests. Inside Prometheus, the `prometheus_build_info` metric also carries a `version` label to verify the version serving queries.

Do not rely solely on config filenames or images in pre-deployment manifests: the **running binary** is the source of truth for the current environment.

## 5. Example: Installing a Pinned Version for Compatibility Testing

This section presents a minimal lab environment. The example selects `3.13.6` because it is a supported LTS at the time of writing. When reusing later, **update the version** before running.

### 5.1. `prometheus.yml` File

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Target `localhost:9090` is correct when Prometheus self-scrapes its own container. If the target is another application in a Docker network, use the **corresponding service/container DNS**, not `localhost`.

### 5.2. `compose.yaml` File

~~~yaml
services:
  prometheus:
    image: prom/prometheus:v3.13.6
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d

volumes:
  prometheus-data:
~~~

Run inside the directory containing just these two files:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=50 prometheus
~~~

`127.0.0.1:9090:9090` publishes the port only to the **host machine's** loopback. For production, place Prometheus behind appropriate networking and access controls; avoid exposing the admin/query interface directly to the Internet.

**This is a lab**: it does not automatically include HA, snapshots/backups, Alertmanager, exporters, TLS, detailed persistent storage policies, or long-term storage configuration. Those parts must be designed according to actual deployment requirements.

### 5.3. Validating Configuration with Same-Release `promtool`

Run `promtool` inside the chosen Prometheus image to avoid errors caused by mismatched tool and server versions:

~~~bash
docker compose exec prometheus /bin/promtool --version

docker compose exec prometheus \
  /bin/promtool check config /etc/prometheus/prometheus.yml
~~~

For configurations outside containers, you can also use the `promtool` binary bundled with the server tarball. When adding rule files (e.g., `payment-rules.yml`):

~~~bash
promtool check config prometheus.yml
promtool check rules payment-rules.yml
~~~

A configuration that **passes syntax checks** can still fail when connecting to targets due to TLS, DNS, authentication, or an exporter returning an invalid format. Therefore, the next runtime verification step is required.

### 5.4. Health, Readiness, Targets, and PromQL

~~~bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready

curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query

curl -G -fsS \
  --data-urlencode 'query=prometheus_build_info' \
  http://127.0.0.1:9090/api/v1/query
~~~

Lab expectations:

| Check | Expectation |
|---|---|
| `/-/healthy` | HTTP 200 when the process is healthy; this endpoint does not prove all scrapes succeed |
| `/-/ready` | HTTP 200 when the server is ready to serve queries |
| `up{job="prometheus"}` | Value **1** after a successful self-scrape |
| `prometheus_build_info` | Has a version label matching the deployed binary |
| `/targets` page | Target `prometheus` is in **UP** state |

If `up=0`, inspect the endpoint, logs, DNS, TLS, and scrape error. If Prometheus has not yet completed its first scrape, the `up` series may not appear yet; do not conclude the configuration is wrong from a single query immediately after process startup.

## 6. Verifying Companion Versions Along the Data Path

### 6.1. Exporters and Client Libraries: Checking the Real Protocol

Example of a Node Exporter at `http://node-exporter:9100/metrics`:

~~~bash
curl -sS -D - -o /dev/null http://node-exporter:9100/metrics
~~~

This example command must be run **from a place that can resolve the `node-exporter` DNS name**. Verify:

- HTTP status and `Content-Type` of the endpoint.
- Whether the endpoint returns valid Prometheus/OpenMetrics metrics.
- Whether `up{job="node-exporter"}` equals 1.
- Whether metrics used in existing recording/alerting rules still appear with the same names/labels.
- After upgrading an exporter, whether any metrics changed name, changed unit, changed label sets, or were removed.

**Important change in Prometheus 3.x:** the server is stricter about the `Content-Type` header. An endpoint missing or returning an invalid header that Prometheus 2.x previously accepted may **fail to scrape** in 3.x. The preferred fix is updating the exporter/client library to return a standard header; `fallback_scrape_protocol` should only be configured deliberately after inspecting the actual data format.

Example job-level verification tool:

~~~bash
promtool check service-discovery prometheus.yml node-exporter
~~~

The command above checks discovery and relabeling results for the selected config file/job; it does not replace an actual scrape.

### 6.2. PromQL and Rules: Syntax Compatibility Is Not Enough

A rule may use valid syntax yet produce different results due to PromQL semantics. Example:

~~~yaml
groups:
  - name: api-slo
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - alert: APIServerErrorsHigh
        expr: |
          sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
          /
          clamp_min(sum by (job) (rate(http_requests_total[5m])), 1e-9)
          > 0.05
        for: 5m
        labels:
          severity: warning
~~~

Validate with:

~~~bash
promtool check rules api-slo.rules.yml
~~~

Then evaluate queries on real staging data and use `promtool test rules` with unit-test fixtures for edge cases such as **counter resets**, zero traffic, and rising 5xx errors. `check rules` confirms the file is valid according to the tool in use; it does **not** confirm SLO or alert behavior is accurate against real data.

During a major upgrade, review **functions, feature flags, query ranges, and subqueries** used by dashboards/rules. For example, in the migration to v3, the `holt_winters` function was renamed to `double_exponential_smoothing` and placed under experimental features. Rules/dashboards using the old function must be updated before rollout.

### 6.3. Grafana: Checking HTTP API and Data Source Configuration

Grafana includes a built-in Prometheus data source. Important checks:

1. Choose the right data source type: **Prometheus** if the backend is Prometheus server, or the corresponding type when using Mimir/Thanos.
2. Configure a URL reachable by the **Grafana server**. If Prometheus and Grafana are in two different containers, `localhost:9090` inside Grafana does **not** point to Prometheus.
3. Click **Save & test** to confirm HTTP API queryability.
4. Open Explore and run `up`, `rate(prometheus_http_requests_total[5m])` if present, then inspect real dashboards.
5. If **native histograms/exemplars** are needed, test the corresponding queries and supporting panels; avoid assuming they work merely because the data source connection succeeded.
6. Check whether dashboard variables, template labels, annotations, query steps, and retention cause displayed data to differ after the upgrade.

According to Grafana documentation, available features depend on the selected **Prometheus type**. Configuring the right backend type also affects metadata APIs, exemplars, and special features. See [Grafana Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).

### 6.4. Alertmanager: Checking the End-to-End Alert Flow

A minimal server configuration reference:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Ensure that:

- Endpoint `alertmanager:9093` is reachable from Prometheus.
- Rules load successfully and alerts carry the expected labels and annotations.
- Alertmanager receives alerts, groups them, and routes them to a **test** receiver.
- Firewall/TLS/auth are configured appropriately for the environment.
- When upgrading Alertmanager, check whether routing/template/receiver integrations have changed.

Prometheus's `/-/ready` returning 200 or rules showing up in Prometheus **does not prove** Alertmanager successfully sent notifications. Test at least one safe, non-disruptive alert.

### 6.5. Remote Write, TSDB, and Other Storage Systems

If using Thanos, Mimir, or remote storage:

- Read the **receiver's** compatibility policy and supported remote write protocol version.
- Verify support for **native histograms**, exemplars, metadata, sample compression, and label preservation.
- Measure queue lag, failed samples, retries, throughput, and data latency to the backend.
- Query the same metric on the source Prometheus and destination storage to verify no data loss or duplication.
- With HA/replicas, verify deduplication, external labels, and fault tolerance.

Do not assume a **backend supports every new Prometheus feature** just because it accepts remote write HTTP requests. Format/protocol versions and data types must be properly tested.

## 7. Key Changes to Check When Upgrading Prometheus 2.x to 3.x

Upgrading a major version is the time to read the migration guide, even when APIs have stability guarantees.

| Topic | What to Watch | Potential Impact |
|---|---|---|
| **Scrape Content-Type** | v3 requires a valid header or deliberately configured fallback | Legacy exporters that were UP in v2 become DOWN in v3 |
| **Flags** | Several old `--enable-feature` flags became default behavior or were replaced by dedicated CLI flags | Containers fail to start as expected or only emit warnings |
| **UTF-8 metric/label names** | v3 supports UTF-8 in metric and label names | Queries, relabeling, or downstream parsers with legacy ASCII assumptions |
| **PromQL** | Some functions and range/subquery behaviors changed | Dashboards/rules may error or yield different results |
| **TSDB and downgrade** | Check on-disk compatibility boundaries before rolling back | Unable to open existing data with every older Prometheus version |
| **Remote read** | Storage/query contracts have changes related to selectors | Some third-party storage adapters may misbehave |
| **Native histograms** | In v3.9+, the `native-histograms` feature flag no longer takes effect; scraping requires `scrape_native_histograms: true` | Histogram metrics do not appear with the expected sample type |

### 7.1. Why Is Content-Type Such a Practical Change?

Prometheus 2.x could fall back to parsing payloads as Prometheus text protocol when the header was missing/invalid. Prometheus 3.x treats those cases as scrape errors unless an appropriate fallback is configured.

Example **temporary configuration for a legacy exporter verified to actually return text 0.0.4**:

~~~yaml
scrape_configs:
  - job_name: legacy-exporter
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-exporter:9100"]
~~~

**Do not apply fallback globally to all targets.** Inspect payloads and headers first, and prioritize fixing clients/exporters at the source. A mismatched fallback format can cause parsing errors or mask real issues.

### 7.2. Flags and Features That Changed Across Versions

A few examples from the Prometheus 3.0 migration guide:

- Agent mode: use `--agent` instead of the old `agent` feature flag.
- Remote write receiver: use `--web.enable-remote-write-receiver` instead of the corresponding feature flag.
- Flags such as `promql-at-modifier` and `promql-negative-offset` became default behavior in v3.
- For native histograms on v3.8+, ingesting histogram samples requires setting `scrape_native_histograms: true`; starting in v3.9, the old `native-histograms` flag no longer enables ingestion.

The key point is not memorizing every flag name: **compare existing startup commands with `prometheus --help` of the target version** and the migration guide for that specific branch.

### 7.3. TSDB and Rollback Planning

The migration guide states that Prometheus v3 TSDB can only be read by **Prometheus v2.55 or newer**. Therefore, from v3 you cannot simply downgrade the binary to a v2 release older than `2.55` and assume all data remains readable.

A rollback procedure must:

1. Identify the supported **upgrade/rollback** version pair for on-disk data.
2. Have data backups/snapshots and verified restoration before upgrading.
3. Store configs/rules, image digests, and secrets using secure management practices.
4. Distinguish between **binary/config rollback** and **TSDB rollback**; the two operations may require different plans.
5. Never run two independent Prometheus processes writing to the **same TSDB directory**.
6. Test rollback in staging; never test directly on sole production data.

In environments requiring long retention, consider long-term storage strategies and data replicas rather than placing all recovery capability on a single container volume.

## 8. Pre-Rollout Compatibility Testing Procedure

### 8.1. Inventory and Baseline

Record existing details:

~~~text
Prometheus:       <current-version>, mode=server/agent, image digest
promtool:         <version>
Deployment:       binary / Docker Compose / Helm / Operator
Kubernetes:       <version-if-used>
Operator/chart:   <versions-if-used>
Alertmanager:     <version>
Grafana:          <version>, datasource type, configured version
Exporters:        <job -> exporter version>
Client libraries: <service -> library version>
Remote storage:   <backend, version, protocol>
TSDB:             <retention, storage size, snapshot policy>
Rules/dashboards: <number, required PromQL features>
~~~

The `<...>` placeholders are fields to fill in, not configuration syntax to run directly.

Baseline metrics to record: number of UP/DOWN targets, scrape duration, scrape errors, active series count, CPU/memory/disk, rule evaluation duration/failures, remote write lag, critical dashboards, and currently firing alerts.

### 8.2. Mandatory Tests in Staging

| Step | Check | PASS Criteria |
|---|---|---|
| 1 | Artifact and binary version | Correct release, architecture, checksum/digest |
| 2 | Config/rules | `promtool check config` and `promtool check rules` PASS using the target version |
| 3 | Server startup | `/-/healthy`, `/-/ready` return 200 as expected |
| 4 | Targets/discovery | Expected targets present, relabeled labels accurate, `up` stable |
| 5 | Query | Core PromQL queries return sensible data, no new warnings |
| 6 | Rules | Recording rules generate series; alerting rules run and are tested with edge-case data |
| 7 | Alertmanager | Test alert reaches test receiver; routes/groups/resolves properly |
| 8 | Grafana | Data source `Save & test`; dashboards have no query/variable errors |
| 9 | Storage/remote write | No abnormal sample loss; queue backlog does not grow unbounded; data verified on backend |
| 10 | Rollback | Redeploy fallback version and restore data according to the tested plan |

The table above represents **acceptance criteria**; it must not be considered PASS before test results exist for the specific version and environment.

### 8.3. Canary and Phased Rollout

A cautious rollout approach:

1. Create an independent staging Prometheus with representative data/targets; prefer snapshots or simulated data without creating unexpected scrape load.
2. Use the target version and equivalent production configuration; run enough scrape/rule cycles to expose issues.
3. Compare target counts, `up`, cardinality, key metrics, p95, and alerts side-by-side between old and new versions.
4. If using HA, perform a rolling upgrade one replica at a time within the HA design; ensure external labels, routing, and deduplication are correct.
5. Monitor runtime, storage, and remote write after rollout; keep a tested rollback procedure to the approved version ready.
6. Record the actual running version and upgrade date in the inventory.

Do not let two systems scrape the same targets at overly tight intervals without evaluating the cost and impact on exporters. When running side-by-side for comparison, keep testing within controlled bounds.

## 9. Common Failure Scenarios

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `promtool` reports unknown YAML field yet server starts, or vice versa | `promtool` version differs from server version | Run tools from the **same release/image** and recheck |
| All legacy exporter targets go DOWN after v2 → v3 | Missing/invalid `Content-Type` or different protocol negotiation | Inspect scrape error and response headers; upgrade exporter or configure proper fallback |
| Grafana reports connection failed | URL unreachable, `localhost` in wrong network namespace, auth/TLS error | Check DNS/network from Grafana, test with `Save & test` |
| Rule loaded but does not alert | PromQL returns empty vector, metric labels changed, `for` duration not yet met | Query the expression directly; check rules and Alertmanager status |
| Native histograms not visible | Client does not export native histograms, scrape protocol unsupported, ingestion not enabled | Confirm sample type, `scrape_native_histograms`, client, and backend |
| Helm upgraded but server version unchanged | Chart version, `appVersion`, and image override confused | Inspect rendered manifests, Pod spec, `prometheus_build_info` |
| Operator reports CRD or reconciliation errors | Kubernetes/Operator/CRD incompatibility | Cross-check compatibility matrix; inspect CRDs and Operator logs |
| Remote write backlog growing | Incompatible receiver/protocol, network quota, auth, queue config | Check send errors, retries, lag, and query results on receiver |
| Downgrade fails to read TSDB | Incompatible on-disk format version | Use tested rollback path and appropriate snapshot |
| TSDB disk usage grows after upgrade | Series/churn, retention or new histograms, changed scrape interval | Compare against baseline, cardinality, and buckets/samples; tune at instrumentation |

## 10. Applied Exercises

### Exercise 1 — Choosing a Release Branch

A team needs to monitor a production payment API with minimal changes and monthly maintenance on-call. The team does not yet need features introduced exclusively in Prometheus 3.16.0.

**Question:** As of December 6, 2026, which branch would you prioritize? What conditions must be recorded before finalizing the decision?

**Solution guide:** Consider `3.13.6 LTS` because it remains supported until 2027-07-31. However, you must still verify the latest patch of the branch, release notes, Grafana/Alertmanager/exporters/backend compatibility, backup plan, and staging tests. LTS does not replace compatibility testing.

### Exercise 2 — Exporter DOWN on v3 Upgrade

An exporter has `up=1` on Prometheus 2.55. After running Prometheus 3.x, `up=0` even though curling `/metrics` still returns HTTP 200. The response lacks a `Content-Type` header.

**Question:** State the cause and preferred fix.

**Solution guide:** Prometheus v3 handles the `Content-Type` header more strictly. Prefer upgrading/fixing the exporter to return the proper header. If it cannot be fixed immediately, verify the actual payload and consider `fallback_scrape_protocol` for that specific job, then re-verify `up` and data.

### Exercise 3 — New Helm Chart but Old Prometheus

An administrator upgrades the `kube-prometheus-stack` chart version, but `prometheus_build_info` still reports the old Prometheus version.

**Question:** Which places need to be checked?

**Solution guide:** Check the chart version, values overrides, image tag/digest in rendered manifests, actual StatefulSet/Pod specs, Operator reconciliation, and rollout status. Do not treat the Helm chart version number as the Prometheus server version number.

### Exercise 4 — Testing Before Scaling Out

A team wants to enable native histograms and send them to remote storage. Remote write returns HTTP success, but Grafana does not display quantiles.

**Question:** Which checkpoints along the data pipeline must be verified?

**Solution guide:** From client library → exposition format → scrape protocol and `scrape_native_histograms` → sample type in Prometheus TSDB → remote write protocol/backend histogram support → PromQL and Grafana data source. Connection success proves only one step in the chain.

## 11. Pre-Decision Checklist

- [ ] Confirmed latest release, active LTS, and patches as of the **actual deployment date**.
- [ ] Selected version meets required features, support policy, and security requirements.
- [ ] OS/architecture, binary checksum, or image digest verified.
- [ ] `prometheus` and `promtool` versions match; configs/rules validated.
- [ ] All critical exporters/client libraries return valid exposition and `Content-Type`.
- [ ] Grafana data source reaches the right Prometheus; key dashboards/PromQL tested.
- [ ] Alertmanager receives, routes, and resolves test alerts properly.
- [ ] If using Helm/Operator: chart, Operator, Kubernetes, CRDs, and actual images cross-checked.
- [ ] Remote storage/remote write and new sample types tested end-to-end.
- [ ] Migration notes read between **current version and target version**.
- [ ] Backups/snapshots, rollback path, and TSDB compatibility verified.
- [ ] Staging/canary results, baseline, and acceptance evidence recorded from a real environment.
- [ ] Versions and digests recorded in inventory for reproducibility.

**Operational principle:** Choose a Prometheus version based on **support, features, and full-stack compatibility evidence**. Whether stable or LTS, a version is ready for deployment only when the **scrape → TSDB → PromQL/rules → Alertmanager/Grafana/remote storage** paths have been tested and a recovery plan is in place.

## References

1. [Prometheus — Download and release artifacts](https://prometheus.io/download/)
2. [Prometheus — Release cycle and LTS policy](https://prometheus.io/docs/introduction/release-cycle/)
3. [Prometheus — Release notes](https://github.com/prometheus/prometheus/releases)
4. [Prometheus — Migration guide 2.x → 3.x](https://prometheus.io/docs/prometheus/latest/migration/)
5. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
6. [Prometheus — promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
7. [Prometheus — Management API: health and readiness](https://prometheus.io/docs/prometheus/latest/management_api/)
8. [Prometheus Operator — Compatibility matrix](https://prometheus-operator.dev/docs/getting-started/compatibility/)
9. [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
10. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
