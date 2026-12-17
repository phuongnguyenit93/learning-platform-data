# Organizing Configuration, Access Ports, and Persistent Data Storage

> **Chapter:** Practice Environment  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Prepare a repeatable Grafana environment for querying and visualizing **metrics**, **logs**, and **traces** from **Prometheus**, **Loki**, **Tempo**, or compatible sources. This guide focuses on managing **configuration**, **access ports**, **internal networking**, and **persistent storage**; subsequent steps covering panels, variables, transformations, Explore, and signal correlation build upon this foundation.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **declarative configuration**, **runtime-created Grafana state**, **telemetry data**, and **persistent data** for each component.
2. Sketch the connection flows among the browser, Grafana, Prometheus, Loki, Tempo, and telemetry-emitting applications.
3. Explain the difference between **container internal ports**, **host-published ports**, and **Docker Compose network service names**.
4. Organize configuration directories, data source provisioning, and Docker volumes so the environment can restart without unintended data loss.
5. Apply a Docker Compose template for a local lab environment, check endpoints, and distinguish **running services** from **actually having data**.
6. Diagnose common errors involving wrong data source URLs, port conflicts, write permissions, missing data, incorrect access scope, and unloaded configurations.

**Principle:** Configuration must be **reproducible**, connectivity must be **verifiable**, and writable storage areas must have a **lifecycle independent of containers**. A Grafana dashboard is reliable only when these three foundations are clearly managed.

## 2. Three Layers of an Observability Environment

A Grafana lab typically consists of three interconnected operational layers:

| Layer | Contents | Examples | If Done Wrong |
|---|---|---|---|
| **Configuration** | Service declarations, data sources, paths, accounts, retention policies, and provisioned dashboards | compose.yaml, prometheus.yml, grafana/provisioning/datasources/*.yml | Inconsistent startup across machines; broken data source URLs; panels vanish when replacing the environment |
| **Connectivity & Ports** | Service DNS, container networks, HTTP ports, and telemetry ingestion ports | Grafana :3000, Prometheus :9090, Loki :3100, Tempo :3200, OTLP :4317/:4318 | Browser reaches Grafana but Grafana cannot reach data sources; apps fail to send traces |
| **Persistent Data** | Grafana database, Prometheus TSDB, Loki storage, Tempo traces/WAL | /var/lib/grafana, /prometheus, /loki, /var/tempo | Container restart/recreation loses dashboards, metrics, logs, or traces; full disk breaks ingestion |

You should also separate **two types of state**:

- **Declarative state:** configuration files and dashboard JSON stored in the project directory, ready for version control and redeployment.
- **Runtime-generated state:** users, organizations, UI-created dashboards, alerting state, and telemetry records. This resides in service databases or storage backends and must be persisted, backed up, or restored separately.

Provisioning recreates **declared** resources, but **does not replace** backing up runtime data. Conversely, keeping volumes preserves data, but does not guarantee you can rebuild the exact configuration after moving to another machine.

## 3. Reference Architecture: Who Connects to Whom?

~~~mermaid
flowchart LR
    User["Browser on host machine"] -->|"HTTP localhost:3000"| Grafana["Grafana :3000"]
    Grafana -->|"Query API"| Prom["Prometheus :9090"]
    Grafana -->|"Query API"| Loki["Loki :3100"]
    Grafana -->|"Query API"| Tempo["Tempo HTTP :3200"]
    Prom -->|"Scrape /metrics"| App["Application / exporter"]
    Logs["Log collection agent"] -->|"Push logs"| Loki
    OTel["SDK / OpenTelemetry Collector"] -->|"OTLP gRPC :4317 / HTTP :4318"| Tempo
    Grafana --- GD[("Grafana Volume")]
    Prom --- PD[("TSDB Volume")]
    Loki --- LD[("Logs Volume")]
    Tempo --- TD[("Traces Volume")]
~~~

This is a **flow diagram**, not a complete telemetry collection stack. In the template below, Grafana, Prometheus, Loki, and Tempo run via Docker Compose. **Applications, exporters, log agents, and the OpenTelemetry Collector are not automatically installed**; you must deploy or connect them separately to generate application data.

### 3.1. Roles to Distinguish

- **Grafana** is where users build dashboards, query data sources, use Explore, panels, variables, transformations, and pivot to logs/traces. Grafana is not by default the storage engine for all metrics, logs, or traces.
- **Prometheus** typically **scrapes** HTTP endpoints exposing metrics and stores them as time series. It also serves PromQL queries from Grafana.
- **Loki** receives and stores logs pushed by agents/applications; Grafana queries them via LogQL.
- **Tempo** receives spans/traces, commonly via **OTLP**, enabling Grafana to inspect request paths.
- **Docker Compose** manages container startup, networking, environment variables, mounts, and volumes. Compose does not define metric semantics or generate logs and traces on its own.

### 3.2. Do Not Confuse Connection Directions

| Action | Initiating Host/Program | Appropriate Address in the Lab |
|---|---|---|
| Open Grafana UI | Browser running on host | http://localhost:3000 |
| Grafana queries Prometheus | **Grafana container** | http://prometheus:9090 |
| Grafana queries Loki | **Grafana container** | http://loki:3100 |
| Grafana queries Tempo | **Grafana container** | http://tempo:3200 |
| Prometheus scrapes itself | **Prometheus container** | http://prometheus:9090/metrics |
| App on same Compose network sends OTLP | **App/Collector container** | tempo:4317 (gRPC) or http://tempo:4318 (HTTP) |
| App on host sends OTLP | **Process running on host** | localhost:4317 or http://localhost:4318, if ports are published |

**Common mistake:** configuring a data source inside the Grafana container as **http://localhost:9090**. In normal container networking, **localhost** refers to the Grafana container itself, not the Prometheus container. Always use the Compose service name or a hostname/DNS reachable from where Grafana runs.

## 4. Port Map and Port Publishing Rules

Common ports in this environment:

| Service | Common Internal Port | Protocol / Purpose | Need to Publish to Host? |
|---|---:|---|---|
| Grafana | 3000 | HTTP UI and API | **Yes** if accessed from a host browser |
| Prometheus | 9090 | HTTP API, UI, readiness | Optional for inspection; not needed for internal Grafana queries |
| Loki | 3100 | HTTP query and push API | Depends on agent/inspection needs; same-network agents do not need it |
| Tempo | 3200 | HTTP query API for Grafana | Not needed for Grafana on the same network |
| Tempo OTLP gRPC | 4317 | Receives traces from SDK/Collector | Only needed if senders outside the Compose network connect via host |
| Tempo OTLP HTTP | 4318 | Receives traces over HTTP | Same as 4317 |

These ports are **defaults/common conventions**, not guarantees that every Tempo/Loki configuration enables them. OTLP ports receive data only when the **receiver is configured**.

Docker Compose port publishing syntax:

~~~yaml
ports:
  - "127.0.0.1:3030:3000"
~~~

- **127.0.0.1:** restricts access to processes on the host via IPv4 loopback in a local lab context.
- **3030:** external host port; the browser opens **http://localhost:3030**.
- **3000:** actual port Grafana listens on **inside the container**.

Changing 3000 to 3030 **on the host side** does not require changing Grafana's port **inside the container**; internal services can still use **grafana:3000**. Conversely, changing Grafana to listen on a different port internally requires updating both the mapping and any related clients.

**Note:** Containers on the same Compose network can reach internal ports via service names even without **ports** declared. **expose** can serve as documentation metadata, but is generally not required for containers on the same network to communicate. To reduce exposure when host diagnostics are no longer needed, publish only Grafana and required ingestion ports.

## 5. Directory Structure for a Rebuildable Lab

Keep configuration files in a single project directory and separate them from writable data storage locations:

~~~text
grafana-lab/
├── compose.yaml
├── .env                       # Local values; do not commit secrets
├── grafana/
│   ├── provisioning/
│   │   ├── datasources/
│   │   │   └── datasources.yaml
│   │   └── dashboards/
│   │       └── provider.yaml
│   └── dashboards/
│       └── README-placeholder  # Replace with dashboard JSON when available
├── prometheus/
│   └── prometheus.yaml
├── loki/
│   └── loki.yaml
└── tempo/
    └── tempo.yaml
~~~

**README-placeholder** in the diagram merely denotes a directory that may start empty; you do not need to create that file for Compose to start. In practice, create the **grafana/dashboards/** directory and place JSON files there when deploying provisioned dashboards.

Version-control **compose.yaml**, YAML configuration files, dashboard JSONs, and documentation. Keep real secrets (passwords, tokens, private certificates) separate; a learner machine's `.env` file can leak if committed to a repository or shared as-is.

### 5.1. Why Use Bind Mounts for Configs and Named Volumes for Data?

| Mount Type | Strengths | Example | Purpose |
|---|---|---|---|
| **Read-only project bind mount** | Easy to diff, edit configs, and version-control | ./prometheus/prometheus.yaml → /etc/prometheus/prometheus.yml:ro | Load configuration |
| **Docker-managed named volume** | Independent of individual container lifecycles; works smoothly on Docker Desktop | prometheus-data → /prometheus | Store generated data |
| **Writable data bind mount** | Explicit file location control for backup/inspection | ./data/prometheus → /prometheus | Use only when you know how to manage permissions, ownership, and backups |

**Do not mix** immutable configuration with continuously written service data. Likewise, do not mount the same writable storage area across multiple services merely because they all belong to observability.

## 6. Docker Compose Example for a Practice Machine

The following template demonstrates **service layout and wiring**. To run it, you must first select **specific, supported, compatibility-tested** image tags. Do not use the **latest** tag as the basis for a reproducible lab. The illustrative `.env` fields below must be replaced with real values before starting.

**compose.yaml:**

~~~yaml
name: grafana-observability-lab

services:
  grafana:
    image: grafana/grafana:${GRAFANA_TAG:?set_GRAFANA_TAG}
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: "${GRAFANA_ADMIN_PASSWORD:?set_GRAFANA_ADMIN_PASSWORD}"
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_SERVER_ROOT_URL: "http://localhost:3000/"
      GF_METRICS_ENABLED: "true"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/etc/grafana/dashboards:ro
    depends_on:
      - prometheus
      - loki
      - tempo
    networks:
      - observability

  prometheus:
    image: prom/prometheus:${PROMETHEUS_TAG:?set_PROMETHEUS_TAG}
    restart: unless-stopped
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=7d"
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yaml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    networks:
      - observability

  loki:
    image: grafana/loki:${LOKI_TAG:?set_LOKI_TAG}
    restart: unless-stopped
    command:
      - "-config.file=/etc/loki/loki.yaml"
    ports:
      - "127.0.0.1:3100:3100"
    volumes:
      - ./loki/loki.yaml:/etc/loki/loki.yaml:ro
      - loki-data:/loki
    networks:
      - observability

  tempo:
    image: grafana/tempo:${TEMPO_TAG:?set_TEMPO_TAG}
    restart: unless-stopped
    command:
      - "-config.file=/etc/tempo/tempo.yaml"
    ports:
      - "127.0.0.1:3200:3200"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    volumes:
      - ./tempo/tempo.yaml:/etc/tempo/tempo.yaml:ro
      - tempo-data:/var/tempo
    networks:
      - observability

networks:
  observability:
    driver: bridge

volumes:
  grafana-data:
  prometheus-data:
  loki-data:
  tempo-data:
~~~

**.env — fill in before running:**

~~~dotenv
GRAFANA_TAG=REPLACE_WITH_VERIFIED_TAG
PROMETHEUS_TAG=REPLACE_WITH_VERIFIED_TAG
LOKI_TAG=REPLACE_WITH_VERIFIED_TAG
TEMPO_TAG=REPLACE_WITH_VERIFIED_TAG
GRAFANA_ADMIN_PASSWORD=REPLACE_WITH_STRONG_PRIVATE_PASSWORD
~~~

The **REPLACE_WITH_...** strings are placeholders to prevent assuming a single illustrative version applies at all times. When substituting them, choose versions compatible with the Loki/Tempo configuration schemas below; a major version bump may require updating storage schemas, config fields, or migration procedures. Verify the configuration against the chosen images before long-term use.

For learning purposes, the example publishes Prometheus, Loki, and Tempo on **127.0.0.1** so endpoints can be inspected from the host. For real deployments or shared networks, reconsider which ports actually need to be published. **depends_on** here mainly sets container startup order; it **does not guarantee** data source APIs are ready or have ingested data.

### 6.1. Prometheus: Minimal Collection Configuration

**prometheus/prometheus.yaml:**

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: "grafana"
    metrics_path: /metrics
    static_configs:
      - targets: ["grafana:3000"]
~~~

Prometheus **scrapes its own** endpoint and attempts to scrape Grafana. Grafana in Compose is configured with its metrics endpoint enabled. Querying **up{job="prometheus"}** in Grafana Explore is the first verification check. If it returns **1**, it only proves **Prometheus successfully scraped that target**; it says nothing about the state of checkout, order, or real application systems.

When adding an application service, connect its **/metrics** endpoint to the right network or configure appropriate service discovery/targets. Never assume an exporter running on the host is reachable from a container via **localhost**.

### 6.2. Loki: Filesystem Log Storage for a Single-Node Lab

**loki/loki.yaml — illustrative model for Loki versions supporting TSDB schema v13:**

~~~yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  instance_addr: 127.0.0.1
  path_prefix: /loki
  storage:
    filesystem:
      chunks_directory: /loki/chunks
      rules_directory: /loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h

compactor:
  working_directory: /loki/compactor
~~~

- **auth_enabled: false**, **replication_factor: 1**, and **inmemory ring** fit only a **local, single-node, access-restricted lab**. Do not copy as-is for multi-tenant or publicly reachable systems.
- Storage lives under **/loki**, mapped to the **loki-data** named volume in Compose.
- **schema_config** must match the selected Loki version. Never arbitrarily alter the schema of a store holding historical data without reading the relevant migration guide.
- This file **does not deploy a log-collection agent**. Loki can report ready while Explore shows zero application logs.
- The example does not enable a Loki retention policy. **Having a volume does not imply automatic retention limits**; when time limits are needed, configure compactor/retention per your version and verify deletion behavior.

### 6.3. Tempo: Separating Query API and OTLP Receivers

**tempo/tempo.yaml — local storage template for a single Tempo process:**

~~~yaml
server:
  http_listen_port: 3200

distributor:
  receivers:
    otlp:
      protocols:
        grpc:
          endpoint: 0.0.0.0:4317
        http:
          endpoint: 0.0.0.0:4318

storage:
  trace:
    backend: local
    local:
      path: /var/tempo/blocks
    wal:
      path: /var/tempo/wal

compactor:
  compaction:
    block_retention: 48h
~~~

**Tempo :3200** is the HTTP port Grafana uses for queries; **:4317** and **:4318** are the enabled OTLP receiver ports. Grafana does not send new traces to Tempo merely because the data source points to **tempo:3200**. To collect traces, an instrumented application or SDK/Collector must send spans to the receivers.

The **/var/tempo** directory must be writable by the Tempo container user. In this example, Tempo retains blocks up to **block_retention: 48h** when the compactor runs; this should not be misread as a guarantee that all traces remain for a full 48 hours, since sampling, ingestion errors, resource constraints, and processing latency still apply. **Local filesystem** suits single-node labs; multi-instance deployments and critical environments generally require different storage, security, and backup designs.

### 6.4. Grafana: Declaring Data Sources via Provisioning

**grafana/provisioning/datasources/datasources.yaml:**

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prom-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false

  - name: Loki
    uid: loki-main
    type: loki
    access: proxy
    url: http://loki:3100
    editable: false

  - name: Tempo
    uid: tempo-main
    type: tempo
    access: proxy
    url: http://tempo:3200
    editable: false
~~~

The path above means the **Grafana container** reads files in **/etc/grafana/provisioning/datasources** on startup. URLs use Compose network service names rather than browser addresses. Depending on version and deployment, provisioning may support reload mechanisms; in a lab, **restarting Grafana after config edits** is clear and easy to verify.

**uid** is the stable identifier used by panels, dashboards, and links to reference a data source. Changing a uid can break saved dashboard JSONs referencing the old data source. Therefore, do not change uids without a migration plan.

**editable: false** clarifies that the data source is file-managed. Provisioning files can reapply changes at startup. Provisioned configurations are part of the environment; do not silently edit them in the UI and assume files on disk were updated.

### 6.5. Grafana: Provisioning Dashboards from JSON Files

**grafana/provisioning/dashboards/provider.yaml:**

~~~yaml
apiVersion: 1

providers:
  - name: lab-dashboards
    orgId: 1
    folder: Practice Lab
    type: file
    disableDeletion: false
    allowUiUpdates: false
    options:
      path: /etc/grafana/dashboards
      foldersFromFilesStructure: false
~~~

Later, placing exported Grafana dashboard JSON files into **grafana/dashboards/** instructs the system to load them according to this provider. With **allowUiUpdates: false**, file-managed dashboards are updated in the **JSON source**, rather than treating UI edits as canonical. When you want both rapid UI experimentation and Git tracking, work on a non-provisioned dashboard or follow an export/update JSON, review, and re-apply workflow.

These two paths serve distinct roles:

- **/etc/grafana/provisioning/**: defines **how to load** data sources, dashboards, and supported resources.
- **/etc/grafana/dashboards/**: holds the **dashboard JSON contents** read by the provider above.

Do not confuse these two directories with **/var/lib/grafana**, which is Grafana's runtime data directory under default storage settings.

## 7. Managing Persistent Data

Docker images and containers may be replaced during upgrades, Compose edits, or redeployments. Data that must persist has to live outside the container's ephemeral filesystem, typically via named volumes or an appropriate storage backend.

| Component | Container Data Path in Example | Data Type | Named Volume | Lifecycle Notes |
|---|---|---|---|---|
| Grafana | /var/lib/grafana | Default internal DB, UI-created dashboards, orgs, users, metadata, optional installed plugins | grafana-data | Preserved on container replacement; must be backed up separately even when data sources/dashboards are provisioned |
| Prometheus | /prometheus | Metrics TSDB blocks and WAL | prometheus-data | Example sets 7-day retention; actual size and retention depend on runtime config |
| Loki | /loki | Chunks, indexes, and filesystem storage state | loki-data | Example sets no retention; disk usage must be actively managed |
| Tempo | /var/tempo | Trace blocks and WAL | tempo-data | Example sets 48-hour block_retention; trace sampling/ingestion still governs retained data |

### 7.1. Which Operations Affect Data?

| Operation | Containers | Active Named Volumes | Typical Outcome |
|---|---|---|---|
| **docker compose restart** | Restarted | Preserved | Persistent data stays intact if the app writes to the mounted volume |
| **docker compose up -d** after changing image/config | May recreate | Preserved | New config takes effect; existing data volumes reattach to the container |
| **docker compose down** | Removes containers and Compose network | Usually preserved | Running **up -d** again with the same project name reuses old volumes |
| **docker compose down --volumes** | Removes containers | **Deletes Compose-managed named volumes** | Risks losing all lab data; run only when intentionally wiping data |
| Changing Compose project **name** | May create a separate stack | Old volumes do not auto-attach to the new project | Easy to mistake for lost data even though old volumes still exist |
| Changing **mount path** inside container | May recreate | Volume remains, but app may write elsewhere | Application may start with an empty new data store |

Do not run **down --volumes**, **docker volume prune**, or manual deletions when you only intend to restart the lab. When resetting data for an exercise, verify the exact volume, recovery plan, and blast radius first.

### 7.2. Persistence Is Not Backup

Named volumes protect data across **routine container recreation**, but do not replace backups. Volumes can still be lost due to disk failure, Docker Desktop resets, accidental volume deletion, or faulty recovery steps.

A sensible policy for important labs or shared team environments:

1. Identify data to retain: **Grafana DB**, metrics, logs, traces, dashboard JSON, configs, and connection/account metadata.
2. Configure retention based on observability goals and disk capacity; account for WAL, indexes, blocks, and growth overhead.
3. Back up consistently for each backend (for example, quiescing the service or taking application-aware snapshots before copying active write paths).
4. Test **restoring into a separate environment** and verify queries return data, dashboards open, and data sources connect cleanly.
5. Restrict and audit access to backups because logs/traces may contain sensitive data.

Setting a 7-day retention on Prometheus does **not** automatically cap Loki logs or Tempo traces. Each backend has independent storage, compaction, and retention mechanics.

### 7.3. Directory and Volume Write Permissions

When logs report **permission denied**, do not rush to run every container as root. Instead, check:

- Is the container mount path exact and **not mounted `:ro`** for a writable data directory?
- Which **UID/GID** does the image run as, and does the image pre-create storage paths with matching permissions?
- Do fresh volumes, Windows/Linux bind mounts, SELinux, or host filesystems impose differing permission rules?
- Was a missing config file accidentally mounted as a directory, or vice versa?

Fix ownership/permissions on the **specific volume or path** per the image's official requirements, then restart. On Docker Desktop, bind mounts from Windows traverse an additional file-sharing layer; avoid using data paths without explicit Docker Desktop sharing access.

## 8. Layer-by-Layer Startup and Verification Workflow

Assume Docker Engine/Compose or Docker Desktop is installed, host resources are sufficient, the directory structure exists, and image tag/password placeholders are filled in. From the directory containing **compose.yaml**, run:

~~~powershell
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=80 grafana prometheus loki tempo
~~~

**docker compose config** validates Compose syntax and environment variable interpolation, but does not fully validate Prometheus, Loki, or Tempo internal schemas. Note that it may print interpolated passwords; never share raw output containing secrets.

If a service keeps restarting, inspect that service's logs to separate invalid YAML, insufficient write permissions, port conflicts, disk exhaustion, or version incompatibilities. **A running container** only proves the process started; it does not prove APIs are ready or data is valid.

### 8.1. Checking APIs from the Host

Example for PowerShell on Windows (use **curl.exe** to bypass older PowerShell's `curl` alias):

~~~powershell
curl.exe -fsS http://127.0.0.1:3000/api/health
curl.exe -fsS http://127.0.0.1:9090/-/ready
curl.exe -fsS http://127.0.0.1:3100/ready
curl.exe -fsS http://127.0.0.1:3200/ready
~~~

These URLs are reachable only when their ports are published to the host as in the Compose example. Some services need initialization time before becoming ready; check logs if errors occur. **Grafana API health** and readiness endpoints check service availability at a basic level—they **do not guarantee** metrics/logs/traces have been ingested.

### 8.2. Checking Data Sources in Grafana

1. Open **http://localhost:3000**, and log in as admin with the password set when the Grafana database was first initialized.
2. Go to **Connections / Data sources** (menu location varies by version) and verify **Prometheus**, **Loki**, and **Tempo** appear with expected UIDs and URLs.
3. Test each data source using **Save & test** or the equivalent UI action. If a data source cannot be edited due to **editable: false**, verify via provisioning logs and Explore.
4. Open **Explore**, choose Prometheus, and query:

~~~promql
up{job="prometheus"}
~~~

If a series with value **1** is returned, both the Grafana → Prometheus path and Prometheus self-scraping work. Next try **up{job="grafana"}** if Grafana metrics are enabled. If the result is **0**, the target may fail to scrape; if **No data**, check the job name, time range, or missing samples.

5. Open Loki and Tempo in Explore to verify reachability. **Empty log/trace results are normal** if no application/agent is sending telemetry yet. To complete end-to-end verification, attach an emitter sending logs and traces and locate the **emitted records**.

### 8.3. Testing Persistence Without Deleting Volumes

To test persistence, create a **new UI dashboard** (not a provisioned one), add a PromQL panel for **up{job="prometheus"}**, and save it with an identifiable name. Then run:

~~~powershell
docker compose restart grafana prometheus loki tempo
docker compose ps
~~~

Log back in and confirm the UI dashboard remains. To test container recreation, run **docker compose down** followed by **docker compose up -d** from the **same directory and project name** without adding volume-deletion flags. Compare Prometheus data before and after within retention and active scraping constraints.

**Do not use this test to claim you have a backup strategy.** It only validates volume mounts and container lifecycles on the current host.

## 9. Security Configuration in the Lab and When Scaling Up

The local template limits published ports to **127.0.0.1**, disables open user sign-ups in Grafana, and sets the admin password via environment variable. However, this is **not a production model**.

### 9.1. Least-Privilege Access Rules

- Publish only ports required by users or agents. Grafana is typically the only user-facing UI; storage/ingestion APIs belong on controlled internal networks.
- Require **HTTPS** when accessed from other machines or across the Internet, fronted by a reverse proxy/gateway and proper authentication.
- Enforce authentication and authorization on every backend data source; Loki's **auth_enabled: false** and unauthenticated Tempo OTLP receivers in the lab are unsafe on open networks.
- Assign **Viewer / Editor / Admin** roles in Grafana according to responsibility, restricting edits to dashboards, data sources, folders, and provisioning.
- Classify sensitive data in logs/traces; avoid emitting passwords, tokens, sensitive payloads, or personal identifiers into telemetry.
- Never commit **.env**, tokens, private certificates, or Grafana DB copies. In real deployments, use a secrets manager, secret files, or an organization-approved secret mechanism.

### 9.2. Note on Admin Passwords

**GF_SECURITY_ADMIN_PASSWORD** typically takes effect when **initializing the admin account/database for the first time**. Once **grafana-data** already contains a database, updating the environment variable **should not be relied upon to rotate an existing account's password**. Use Grafana's supported password change/reset flow for your version or external authentication system.

### 9.3. When the Lab Becomes a Shared Environment

Separate at least three zones:

- **User access:** via DNS/HTTPS and authenticated login; restrict who can view logs/traces.
- **Backend connectivity:** Grafana queries Prometheus/Loki/Tempo over policy-controlled internal networks without publishing storage ports externally.
- **Ingestion paths:** exporters/collectors send telemetry to authorized endpoints, enforcing identity, bandwidth, retention, and tenant controls per architecture.

Production deployments generally require scalable/HA storage and topology, multi-node components, secrets management, resource limits, self-monitoring of the observability stack, and tested backup/restore workflows. Never turn a single-node lab into a multi-tenant system simply by opening ports to the Internet.

## 10. Common Errors and Isolation Steps

| Symptom | Causes to Check | Evidence-Based Next Step |
|---|---|---|
| Grafana opens, but **Save & test Prometheus** fails | `localhost` used in wrong context; wrong service name/network; backend not ready | From Grafana container perspective, use **http://prometheus:9090**; inspect containers/network and logs |
| Browser cannot reach **localhost:3000** | Host port occupied, wrong mapping, Grafana crashed, or not ready | **docker compose ps**, Grafana logs, check port mapping; switch host port if needed |
| Prometheus returns **up=0** | Target scrape failed, DNS mismatch, service lacks /metrics, wrong path | Inspect Targets in Prometheus, reachability from Prometheus network, and scrape config |
| Prometheus query returns **No data** | No samples yet, wrong time range, nonexistent job/label, ingestion hasn't occurred | Verify target status, timestamps, and existing series before adding filters |
| Loki is ready, but Explore shows no logs | No log agent/pipeline sending logs, wrong label, wrong time range | Configure a test agent/app to push a log, verify labels and timestamps |
| Tempo is ready, but Explore shows no traces | App not instrumented, wrong OTLP endpoint, sampling drops traces, network mismatch | Confirm :4317/:4318 receivers, SDK/collector, sampling, and test trace |
| Grafana UI dashboard disappears after **recreate** | Grafana DB not mounted at /var/lib/grafana; changed project/volume | Check volume mappings, project name, and Grafana DB state |
| Prometheus/Loki/Tempo data missing after restart | Actual storage path differs from mount path, retention expired, unflushed writes, or new volume | Align config paths, Compose mounts, logs, and per-backend retention |
| Container restart-loops with **permission denied** | UID/GID cannot write to named volume/bind mount | Check volume permissions, image user, and path; fix the exact target |
| Live data source differs from config file | Wrong provisioning path, file not mounted, pending reload/restart, wrong org | Check **:ro** mounts, provisioning logs, UID/name/org, and perform controlled restart |
| UI edits to provisioned dashboard do not persist | JSON file is declarative source; UI updates restricted or not written to disk | Edit the source JSON file and redeploy via configuration management |
| Password changed in .env, but login still uses old password | Grafana database already existed from prior initialization | Change/reset using valid admin controls; do not wipe volumes to test passwords |
| Grafana queries work, but logs/traces do not correlate | Missing **trace_id**, inconsistent labels, unconfigured data link/derived field | Check telemetry correlation and cross-data-source link configuration |
| Disk grows continuously | Loki lacks retention; high query/ingestion load; backups and WAL consume space | Measure per-volume usage; add retention/deletion policies and capacity planning |

**Useful troubleshooting order:** **container → API readiness → data source URL/network → sample presence → query/label/time range → panel → persistence**. Until real data is confirmed, tweaking charts or transformations in Grafana rarely solves the root issue.

## 11. Practice Scenarios with Acceptance Criteria

### Exercise A — Connection Mapping

Assume Grafana, Prometheus, Loki, and Tempo run in Compose and the browser opens from a Windows host. Fill in:

1. Browser URL to access Grafana.
2. Prometheus data source URL configured inside Grafana.
3. Tempo query API URL configured inside Grafana.
4. OTLP HTTP endpoint used by an app **on the host**.
5. OTLP HTTP endpoint used by an app **on the same Compose network**.

**Verification answers:** respectively **http://localhost:3000**, **http://prometheus:9090**, **http://tempo:3200**, **http://localhost:4318**, and **http://tempo:4318** when keeping the template's mappings and receivers. If the app runs on a different network, addresses/routes may vary.

### Exercise B — Changing External Port While Keeping Internal Port

A process on the host already occupies port 3000. Reconfigure Grafana to **http://localhost:3030** while keeping Grafana listening on port 3000 inside the container.

**Hint:** update the mapping to **127.0.0.1:3030:3000** and update **GF_SERVER_ROOT_URL** to **http://localhost:3030/**; Prometheus's scrape target **grafana:3000** still uses the internal port. Perform a controlled restart and verify browser access.

### Exercise C — Verifying Persistence Across Recreation

1. Create a standalone UI dashboard using **up{job="prometheus"}**, outside the provisioning provider.
2. Record the dashboard name, time range, and an observed series value.
3. Restart Grafana and the other services; verify the dashboard remains.
4. If permitted in your lab, run **docker compose down** followed by **up -d** in the same project and re-check. **Do not include volume-deletion flags.**
5. Compare Grafana state and Prometheus series before/after restart; explain what is guaranteed by volumes and what still requires backups.

**Pass:** the UI dashboard remains in Grafana, provisioned data sources reload properly, Prometheus stays queryable, and the learner distinguishes volumes from backups. If the dashboard is missing or Prometheus lacks prior samples, diagnose the root cause instead of assuming "Docker lost data."

### Exercise D — Verifying Logs and Traces

Loki and Tempo report ready, but Explore is empty. List the evidence chain required to prove **end-to-end** operation:

- For Loki: an **agent/application sends logs** to the right endpoint, a test log line exists with a known timestamp and labels, and Explore retrieves it in the matching time range.
- For Tempo: an **SDK/Collector exports OTLP spans**, the receiver is active, a test trace carries the right service attributes, Explore locates the trace, and sampling does not drop everything.
- For signal correlation: logs carry a **trace_id** matching the recorded span/trace, Grafana has data links/derived fields or correlation configured, and the viewer has data source permissions.

**Pass:** traces the full path from emitter to ingest API, storage, data source query, and Explore; does not equate "healthy" with "application data exists."

### Exercise E — Security Review Before Sharing the Lab

A colleague proposes publishing all ports on **0.0.0.0**, keeping **auth_enabled: false**, using the sample admin password, and committing `.env` to the repository. Identify at least four risks and propose concrete fixes.

**Hint:** minimize published ports; enforce HTTPS/reverse proxy for remote users; configure authentication and authorization on backends; replace secrets with properly managed unique values; control tenants/sensitive logs; keep configuration in version control while keeping real secrets out of Git.

## 12. Deployment Checklist

- [ ] Flow diagram exists and clearly separates **host**, **container**, and **service DNS**.
- [ ] Required published ports are listed and access-scoped.
- [ ] YAML configs and provisioning reside in the project directory, mounted **:ro**.
- [ ] Writable data paths match each image's real config and are backed by volumes.
- [ ] Selected image tags and configuration schemas form a compatible, reproducible set.
- [ ] Passwords, tokens, and real secrets are excluded from public files/repositories.
- [ ] Grafana, Prometheus, Loki, and Tempo start up and respond cleanly on API/readiness endpoints.
- [ ] Data sources point to **URLs reachable from the Grafana container**.
- [ ] Sample Prometheus query returns results; **No data** is distinguished from **up=0**.
- [ ] A plan exists to emit test logs/traces and verify end-to-end ingestion when needed.
- [ ] Restart/recreation tests preserve dashboards and data as expected.
- [ ] Per-backend retention, storage growth, and backup/restore procedures are understood.
- [ ] Viewers have appropriate permissions; provisioning, dashboard JSON, and runtime DB have clear ownership.

## 13. Key Takeaways

A Grafana practice environment is easy to operate when you can clearly answer **three questions**:

1. **What configuration defines services, data sources, and dashboards?** — It lives in version-controlled files, applied through provisioning or per-service configuration.
2. **Where do connections originate and terminate, and over which ports?** — Distinguish host browser addresses from internal service addresses; recognize HTTP query APIs vs. OTLP ingestion.
3. **Where does persistent data live, and how is it protected and restored?** — Backed by named volumes/storage backends, retention rules, write permissions, backup mechanisms, and tested recovery.

With this foundation, learners can move confidently into Explore, building panels, variables and transformations, correlating metrics–logs–traces, and practicing permissions and provisioning without environment mistakes skewing incident analysis.
