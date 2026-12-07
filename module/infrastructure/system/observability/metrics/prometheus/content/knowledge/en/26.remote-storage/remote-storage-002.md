# Configuring remote_write Destinations, external_labels, and Authentication in Prometheus

## 1. The Problem: Data Left Prometheus, But Can It Be Queried?

A system has Prometheus in two Kubernetes clusters, `prod-east` and `prod-west`. Each Prometheus retains data locally for only 15 days, while the operations team wants to keep metrics for 90 days and query them centrally from a remote storage backend. They add a `remote_write` configuration, then notice local Grafana still has only 15 days of data. At the same time, some series from the two clusters get mixed together, and outbound remote logs report HTTP 401.

Three seemingly similar issues actually belong to **three distinct layers**:

1. **Destination:** `remote_write.url` must point accurately to the endpoint **accepting the Prometheus Remote Write protocol**, not the Grafana UI URL, query endpoint, or backend homepage.
2. **Identity:** `global.external_labels` should attach stable labels such as `cluster`, `environment`, `replica` when distinguishing sources and avoiding collisions between Prometheus servers.
3. **Authentication:** Prometheus must be provisioned with valid credentials, a secure TLS connection, and matching receiver tenant/authorization policies.

A fourth key point: **remote write is an outbound data-shipping action; it does not automatically add remote-read querying to local Prometheus**. Grafana must use an appropriate datasource/query layer to view history in remote storage.

This lesson belongs to the **Remote Storage** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module; its direct focus per `menuLevel2` is **“Configuring remote_write destinations, external_labels, and authentication”**. Its content connects across the entire pipeline of metric collection, service discovery, relabeling, TSDB, PromQL, recording/alerting rules, Grafana, performance, and cardinality.

### Learning Objectives

After this lesson, you will be able to:

- Describe the path **scrape → local TSDB/WAL → remote-write queue → receiving endpoint**.
- Write valid `remote_write` configurations and distinguish ingest endpoints, query endpoints, and Grafana.
- Set `external_labels` to identify cluster, region, environment, and replica without creating dynamic cardinality.
- Understand the rule that **external labels do not overwrite existing labels** and the order in which `write_relabel_configs` applies.
- Configure `basic_auth`, Bearer token, TLS/mTLS, OAuth2, or provider signing according to policy.
- Protect credentials with secret mounts, files, network policy, and TLS, avoiding tokens in YAML/Git/logs.
- Explain differences between Remote Write 1.0 and 2.0 regarding protocol/messages, metadata, native histograms, and compatibility.
- Read self-metrics for pending samples, lag, retries/failures, shards, and resource usage to diagnose issues.
- Design an **isolated** sender/receiver lab proving series actually arrive at remote and can be read.
- Handle HTTP 401/403, 404, 400, 429, 5xx, TLS/DNS, out-of-order, duplicate series, and data loss during prolonged outages.
- Distinguish local retention, remote retention, HA, backup, remote read, and multi-tenant ingestion.

## 2. Remote Write Architecture: Who Sends, Who Receives, Who Queries?

```mermaid
flowchart LR
    EXP["Application / Node Exporter"] -->|"scrape"| PROM["Prometheus sender"]
    PROM -->|"local ingest"| TSDB["Local TSDB + WAL"]
    TSDB --> RW["Remote write manager<br/>shards + queues + retries"]
    RW -->|"HTTP POST, Protobuf + Snappy"| GATE["Ingress / auth / tenant gateway"]
    GATE --> BACK["Remote-write receiver<br/>remote metrics backend"]
    BACK --> STORE["Long-term storage"]
    GRAF["Grafana / query client"] -->|"Dedicated PromQL/query API"| QUERY["Remote query layer"]
    QUERY --> STORE
```

In a typical design:

- **Sender:** Prometheus collects/writes to local TSDB, then reads new samples via the WAL to push to the remote destination.
- **Receiver:** a backend or gateway supporting the Prometheus Remote Write protocol; it authenticates, validates, processes, and stores samples.
- **Query layer:** the API used to query stored data. One backend may provide both ingest and query endpoints, but they **do not necessarily share the same URL**.

### 2.1. Do Not Confuse Endpoints

| Component | Illustrative URL | Used For |
| --- | --- | --- |
| Remote write ingest | `https://metrics.example.net/api/v1/write` | `remote_write.url` when the backend publishes this endpoint |
| Remote PromQL query API | `https://query.example.net/api/v1/query` | Grafana Prometheus-compatible datasource/query client |
| Remote query range | `https://query.example.net/api/v1/query_range` | Historical graphs |
| Grafana UI | `https://grafana.example.net` | Dashboard viewers |
| Local Prometheus API | `http://prometheus:9090/api/v1/query` | Querying local TSDB, unless remote read is configured |
| Alertmanager API | `https://alertmanager.example.net/api/v2/alerts` | Alert lifecycle, **not** used as remote-write ingest |

All `example.net` hostnames are **illustrative placeholders**, not production endpoints. Actual URLs depend on the vendor and product version. Some backends use paths other than `/api/v1/write`: **do not guess endpoints from examples**.

### 2.2. Remote Write Does Not Automatically Delete Local Data

When `remote_write` is enabled:

- Prometheus continues retaining local data according to `--storage.tsdb.retention.time` or `--storage.tsdb.retention.size`.
- The remote backend applies **its own retention**.
- Local data does not automatically become a cache for the remote backend.
- A query sent to normal local Prometheus still queries local TSDB; a query layer/remote read must be configured to include another source.
- Local recording rules still run on local data; remote write can also send recording rule results once they are in the WAL and not filtered out.

### 2.3. Remote Write Is Not Direct Push from Applications

Applications typically still expose `/metrics` for Prometheus to scrape. Prometheus turns samples into WAL entries and sends them remotely.

`remote_write` does **not** require applications to replace exporters with an HTTP client that POSTs remote write directly. If applications must push metrics under a different architecture, that is a collector/OTLP/Pushgateway decision, not Prometheus `remote_write` configuration.

## 3. Design Decisions Before Writing YAML

Before enabling remote write, determine:

1. **Data to send:** all scraped series or only a subset? Are sensitive labels/metrics allowed to leave?
2. **Receiving backend:** does it support Remote Write, message 1.0 or 2.0, classic/native histograms, exemplars, and metadata?
3. **Endpoint:** URL scheme/host/path, and is there a reverse proxy/tenant gateway?
4. **Authentication:** Bearer, Basic, OAuth2, mTLS, SigV4, or provider-specific identity.
5. **Source labels:** which `cluster`, `environment`, `replica` must be unique/stable?
6. **Retention/cost:** remote retention, bytes/day, active series, histogram buckets, and cardinality.
7. **Backpressure:** outbound throughput, shards, queue capacity, outage tolerance, WAL window.
8. **Independent monitoring:** who alerts when data fails to reach remote even though local Prometheus is up?
9. **Verifiability:** which remote query endpoint and canary series confirm ingest?
10. **Rollback plan:** does removing remote write leave duplicates or gaps? Must query/data sources change?

### 3.1. Example Deployment Requirements

| Condition | Assumed Value | Consequence |
| --- | --- | --- |
| Source Prometheus | prod-east / replica-a | Attach clear source labels |
| Scrape interval | 15s | Non-trivial sample rate; measure throughput |
| Local retention | 15d | Local queries have only corresponding history |
| Remote retention | 90d | Backend has separate policy |
| Endpoint | HTTPS remote ingest | Requires TLS and authentication |
| Series count | 200,000 active | Forecast queue, traffic, and cardinality |
| Data loss requirement | Bounded per operational contract | Monitor lag, retries, and remote durability |
| Disaster recovery | Independent restore/query | Remote write is not a TSDB backup by default |

Numbers are illustrative. There is no universal `queue_config` for every workload.

## 4. Minimal remote_write Configuration

In `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

remote_write:
  - name: metrics-longterm-primary
    url: "https://metrics.example.net/api/v1/write"
```

Meaning:

- `remote_write` is a **list** that can contain multiple destinations.
- `name` is a configuration identifier helping distinguish entries in self-metrics/logs; it should be unique across remote write configs.
- `url` is the **receiving target** for the Remote Write protocol, not the Grafana URL.
- Without auth configured, this sample only works if the receiver permits it appropriately. **Production should have TLS and proper authentication.**

### 4.1. “HTTP 200 from URL” Does Not Prove a Valid Receiving Endpoint

Remote Write is a POST protocol using Protobuf + Snappy and appropriate headers. Running:

```bash
curl -I https://metrics.example.net/api/v1/write
```

may return `405 Method Not Allowed` even though the endpoint properly serves POST. Conversely, a `GET /` returning 200 only proves a web server is alive, not that it is a remote-write receiver.

Proper verification should rely on:

- Prometheus remote-write sender self-metrics.
- Receiver ingest logs/metrics.
- A canary time series actually queryable **from the remote backend**.
- No transport/auth/protocol errors during sending.

### 4.2. One Destination or Many?

```yaml
remote_write:
  - name: primary-metrics
    url: "https://primary.example.net/api/v1/write"
  - name: secondary-metrics
    url: "https://secondary.example.net/api/v1/write"
```

Each destination usually has its own remote-write queue, state, and resources. Duplicating destinations can:

- Increase outbound traffic/CPU/RAM.
- Incur storage costs across two backends.
- Complicate troubleshooting (destination A succeeds, B fails).
- Require matching data/compliance policies for **both** places.

This is *fan-out to two systems*, not automatic HA of one backend. If both URLs feed into the same storage tenant/cluster, verify the provider's duplicate ingest/dedup behavior.

## 5. external_labels: Source Identification on the Outbound Path

`global.external_labels` adds labels when Prometheus communicates with external systems such as remote storage, federation, and Alertmanager.

Example:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    environment: production
    replica: prometheus-a
```

A local series:

```text
http_requests_total{job="checkout",instance="10.0.1.20:8080",status="200"}
```

during remote write can become:

```text
http_requests_total{
  job="checkout",
  instance="10.0.1.20:8080",
  status="200",
  cluster="prod-east",
  environment="production",
  replica="prometheus-a"
}
```

However, **do not assume these labels are always added if the same key already exists**.

### 5.1. Label Conflict Rule

Suppose a scraped series already has:

```text
up{job="node",instance="10.0.1.21:9100",cluster="edge-lab"}
```

and global config has:

```yaml
global:
  external_labels:
    cluster: prod-east
```

When sending externally, Prometheus **only adds an external label if the series does not already have a label with that name**. This series keeps `cluster="edge-lab"` and is not overwritten to `prod-east`. This is an important rule in official Prometheus configuration.

Therefore, if `cluster` on metrics was mislabeled by source instrumentation or target relabeling, **adding `external_labels` will not auto-correct it**. Fix the source/label properly at the right pipeline stage.

### 5.2. external_labels Are Not Automatically Stored in Local TSDB

A local instant query:

```promql
up{cluster="prod-east"}
```

may return **empty** if `cluster` exists only in `global.external_labels` and not in local series.

To inspect effective external labels, cross-check:

- `/api/v1/status/config` on Prometheus (with appropriate read access).
- Payloads/series labels on the remote query backend.
- Labels on alerts sent to Alertmanager.
- Source label mappings and remote write relabeling.

Do not alter local recording rules merely because a remote dashboard has extra labels without examining local vs remote differences.

### 5.3. Which Labels Should Be Chosen?

| Label | Example Value | Goal |
| --- | --- | --- |
| `cluster` | `prod-east` | Distinguish Kubernetes/compute clusters |
| `environment` | `production` | Distinguish prod/staging |
| `region` | `ap-southeast-1` | Support topology/DR |
| `replica` | `prometheus-a` | Distinguish HA Prometheus replicas |
| `prometheus` | `observability/metrics` | Identify Prometheus deployment by convention |
| `tenant` | `team-payments` | Metadata only, **does not replace auth tenancy** |

Only attach stable, meaningful labels. Do not use `request_id`, `user_id`, build timestamps, continually changing Pod UIDs, or snapshot UUIDs as external labels. Those values cause **series identity churn and remote cardinality**.

### 5.4. external_labels and Alertmanager

External labels can be added to alerts sent to Alertmanager, aiding source identification. However, HA alerting typically requires consistent labels so Alertmanager can deduplicate properly. If `replica` distinguishes remote write sources, **`alert_relabel_configs`** can drop the replica label before sending alerts per HA policy, avoiding duplicate notifications.

Do not delete `replica` from remote write just to dedup alerts: these are **two separate data paths**.

## 6. Label Strategy with Multiple Clusters and HA Replicas

### 6.1. Two Clusters, Same job/instance

Suppose both clusters share `job="node"`, `instance="node-exporter:9100"` because internal DNS names are reused. Without a cluster label, the remote backend may treat them as the same series identity or hit sample collisions/out-of-order errors.

Correct:

```text
up{job="node",instance="node-exporter:9100",cluster="prod-east"}
up{job="node",instance="node-exporter:9100",cluster="prod-west"}
```

### 6.2. Two Prometheus Replicas Scraping the Same Targets

```yaml
# Prometheus A
global:
  external_labels:
    cluster: prod-east
    replica: "a"
```

```yaml
# Prometheus B
global:
  external_labels:
    cluster: prod-east
    replica: "b"
```

Two Prometheus servers may collect the same targets at slightly different timestamps. **Without a replica label**, the backend can encounter data with the same labelset from two senders and require suitable dedup/out-of-order handling.

**With a replica label**, the backend stores two distinct series; the query layer must be configured to know `replica` is an HA label to deduplicate when needed. Check the backend's policy: it may require an HA tracker, leader election, exemplar duplication rules, or a query dedup layer.

**Do not assume** adding `replica` automatically deduplicates remote data; it only creates distinct identities.

### 6.3. When Does the Cluster Label Live on Targets vs External Labels?

There are two models:

1. **Cluster label on each scrape target**: local PromQL can filter by cluster, remote keeps it.
2. **Cluster label only in `external_labels`**: convenient for one Prometheus dedicated to one cluster; remote queries have the label, local TSDB does not automatically have it.

An organization should adopt a consistent rule. If Prometheus scrapes targets across **multiple clusters**, a static `external_labels.cluster` cannot accurately describe all targets; per-target/series labels at the source are required.

### 6.4. Changing External Labels Mid-Flight

Switching from `cluster=prod-east` to `cluster=production-e1` makes the remote backend see a **new labelset**, i.e., a new series. Dashboards, alert dedup, retention/cardinality, and query selectors can all be impacted.

Prepare a migration plan, update Grafana queries, separate old/new history, and evaluate duplicate counting during any parallel phase.

## 7. write_relabel_configs: Filtering/Transforming Samples per Remote Destination

`write_relabel_configs` applies to samples **before sending to the remote endpoint**, **after adding external labels**. It is not the same as `relabel_configs` before scraping or `metric_relabel_configs` after scraping prior to ingest.

```mermaid
flowchart LR
    SD["Discovered targets"] --> TR["relabel_configs"]
    TR --> SCR["Scrape exporter"]
    SCR --> MR["metric_relabel_configs"]
    MR --> TS["Local TSDB / WAL"]
    TS --> EL["global.external_labels<br/>if label absent"]
    EL --> WR["remote_write.write_relabel_configs"]
    WR --> SEND["Remote-write queue / POST"]
```

### 7.1. Filtering Only Required Metrics

For example, sending only `up`, `http_requests_total`, and classic HTTP histogram components:

```yaml
remote_write:
  - name: service-sli-subset
    url: "https://metrics.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "up|http_requests_total|http_request_duration_seconds_(bucket|sum|count)"
        action: keep
```

**Consequence:** other metrics still exist in the local TSDB but are not sent to this remote destination. Alerts, recording rules, and dashboards on the remote backend will not see filtered data; do not mistake this for scrape failure.

Be careful: if the actual service uses `http_server_requests_seconds_count` or native histograms, the filter above drops data you wanted to keep. Verify actual exposition and test with a canary.

### 7.2. Sending Only Production by External Label

```yaml
global:
  external_labels:
    environment: production

remote_write:
  - name: prod-only
    url: "https://metrics.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [environment]
        regex: "production"
        action: keep
```

Because `write_relabel_configs` runs after external labels, the rule can reference the added `environment`. **However**, if a local series already has `environment=staging`, the external label will not overwrite it, and the sample is dropped by `keep`. This is usually desirable if the dataset mixes environments.

### 7.3. Anti-Pattern: Dropping `cluster` Indiscriminately with `labeldrop`

```yaml
write_relabel_configs:
  - regex: "cluster|replica"
    action: labeldrop
```

If two senders have the same `job,instance,...`, dropping `cluster` or `replica` can cause remote series to collide, duplicate, or go out-of-order. Do not “reduce cardinality” by stripping labels that distinguish sources.

### 7.4. Filtering Sensitive Labels

An organization can apply `labeldrop` to strip prohibited labels before leaving. However, check:

- Does that label make two otherwise distinct series **become identical**?
- Do samples already embed sensitive values in **metric names/other labels**?
- Does the receiver require that label for tenancy routing?
- Does stripping the label only on remote satisfy data policy?

Best practice is **never instrumenting PII into metrics at the source**. `write_relabel_configs` is not a complete sensitive-data sanitization mechanism.

### 7.5. Each Destination Can Have Its Own Filter

```yaml
remote_write:
  - name: long-term-all
    url: "https://archive.example.net/api/v1/write"

  - name: business-sli
    url: "https://sli.example.net/api/v1/write"
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "http_requests_total|http_request_duration_seconds_.*"
        action: keep
```

Backend A receives broadly; backend B receives only the SLI subset. Cost, retention, dashboards, and alerting differ between the two. Document the data contract for each remote destination.

## 8. Basic Authentication: Username and Password File

When a receiver/gateway requires Basic Auth:

```yaml
remote_write:
  - name: longterm-basic
    url: "https://metrics.example.net/api/v1/write"
    basic_auth:
      username: "prometheus-prod-east"
      password_file: "/etc/prometheus/secrets/remote-write-password"
```

This is an illustrative configuration; the password file **must exist on the Prometheus process's filesystem** with appropriate read permissions.

### 8.1. Do Not Store Passwords Directly in Git

Avoid:

```yaml
basic_auth:
  username: "prometheus"
  password: "super-secret-value"
```

Even though Prometheus can parse inline config, plaintext in repositories, CI logs, manifests, or tickets poses a leak risk. Use a secret manager, Kubernetes Secret volume, or file mount with strict permissions.

### 8.2. Mutual Exclusion Rules

In `basic_auth`:

- `username` and `username_file` are mutually exclusive.
- `password` and `password_file` are mutually exclusive.

Do not configure both forms simultaneously for the same field.

### 8.3. Basic Auth Must Pair with Secure Transport

A Basic Auth password is encoded according to HTTP Basic representation, **not encrypted**. Over plaintext HTTP, credentials can be exposed on the network.

Use valid HTTPS/TLS; avoid `insecure_skip_verify: true` to “fix” certificate errors in production.

## 9. Bearer Token: authorization.credentials_file

Many backends accept tokens via `Authorization: Bearer <token>`.

```yaml
remote_write:
  - name: longterm-bearer
    url: "https://metrics.example.net/api/v1/write"
    authorization:
      type: Bearer
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
```

`type` defaults to Bearer, though writing it explicitly aids readability. The file should contain only the raw token—**do not** prepend `Bearer ` inside the file if the system and syntax expect the bare credential string.

### 9.1. Common Errors

- Token file not mounted into the Prometheus container.
- File mounted with wrong permissions; process cannot read it.
- Token expired/rotated but sender has not reloaded/reapplied the new credential per version/transport behavior.
- Token belongs to another tenant, or has query permission without write permission.
- Gateway expects a different header from backend, or proxy strips Authorization.
- Clock skew causes short-lived tokens to expire prematurely.

### 9.2. Token Security Rules

- Provision a dedicated token with **ingest/write** permission only for the right tenant.
- Do not use an admin token capable of deleting/reading all tenants.
- Never embed tokens in URLs (`?token=...`), logs, screenshots, or dashboard annotations.
- Restrict file read permissions on container/host.
- Manage lifecycle/rotation, token expiration, and alerts before expiry.
- When testing, never pass raw tokens in commands saved to shell history; use authorized secret mechanisms.

### 9.3. Do Not Mix Multiple Auth Methods on One Remote

Within a single `remote_write` entry, `basic_auth`, `authorization`, `oauth2`, and provider auth blocks like `sigv4`/`azuread` are generally **mutually exclusive**. Pick **one** method matching the gateway/backend rather than stacking them to “increase security”.

## 10. TLS and mTLS: Verifying the Right Destination Server

A remote receiver using valid public TLS may not need extra `tls_config`, because the client uses the system trust store.

When using an internal CA:

```yaml
remote_write:
  - name: private-longterm
    url: "https://metrics.internal.example.net/api/v1/write"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
    tls_config:
      ca_file: "/etc/prometheus/pki/internal-ca.pem"
      server_name: "metrics.internal.example.net"
```

### 10.1. mTLS Example

```yaml
remote_write:
  - name: mtls-longterm
    url: "https://metrics.internal.example.net/api/v1/write"
    tls_config:
      ca_file: "/etc/prometheus/pki/internal-ca.pem"
      cert_file: "/etc/prometheus/pki/client.crt"
      key_file: "/etc/prometheus/pki/client.key"
```

This is **client certificate authentication**; the gateway must be configured to trust the client certificate, verify identity, and authorize the tenant. Having a valid certificate alone does not guarantee write permission if separate policy blocks it.

### 10.2. Server Name and TLS SAN

If the URL is `https://10.0.0.20:443` while the certificate only lists DNS SAN `metrics.internal.example.net`, TLS verification can fail. Use the DNS name in the certificate or configure `server_name` properly per TLS design; **do not** disable certificate verification as a long-term workaround.

### 10.3. When to Use insecure_skip_verify?

`tls_config.insecure_skip_verify: true` disables critical TLS verification, leaving connections vulnerable to man-in-the-middle attacks. Do not use it in production as a default “get it running for now” fix; issue proper certificates/SANs/CAs, especially since remote write carries system telemetry and credentials.

## 11. OAuth2 Client Credentials for remote_write

If the gateway supports OAuth2 client credentials, Prometheus can automatically fetch access tokens from the token endpoint.

Example:

```yaml
remote_write:
  - name: oauth2-longterm
    url: "https://metrics.example.net/api/v1/write"
    oauth2:
      client_id: "prometheus-prod-east"
      client_secret_file: "/etc/prometheus/secrets/oauth-client-secret"
      token_url: "https://auth.example.net/oauth2/token"
      scopes:
        - "metrics.write"
```

**Assumption:** the identity provider permits client credentials with `client_id`, `client_secret_file`, `token_url`, and the corresponding scope. `metrics.write` is only an organization/provider example, not a Prometheus-mandated scope.

### 11.1. Things to Check

- Token endpoint is reachable and its TLS certificate is valid.
- `client_id` and secret are properly mounted.
- Scope/audience or resource claim matches provider requirements.
- Clock/time sync is valid; token caching/renewal works.
- Firewall/proxy allows Prometheus to call **both the token endpoint and the metrics receiver**.
- Refresh failures may manifest as HTTP 401/403 or token-fetch errors; inspect logs while keeping secrets protected.

### 11.2. Do Not Stack OAuth2 and Bearer Config

`oauth2` is an automatic Bearer credential management mechanism. Do not simultaneously set `authorization.credentials_file` in the same entry hoping the receiver will pick between two Authorization headers.

## 12. Cloud-Provider Authentication Mechanisms

### 12.1. AWS SigV4 (Conceptual Example)

Some remote metrics services require AWS Signature Version 4 instead of static Bearer tokens:

```yaml
remote_write:
  - name: managed-metrics-aws
    url: "https://example-managed-workspace.example.net/api/v1/remote_write"
    sigv4:
      region: "ap-southeast-1"
```

**The URL is a placeholder**, not a real AWS endpoint; path/host must come from the provider's workspace documentation. When `sigv4` omits explicit keys, the SDK credential chain can obtain identity from IAM roles/web identity/service accounts depending on the environment.

- Grant **least-privilege remote-write ingest** permissions to the workload identity.
- Avoid storing AWS access keys/secret keys in Prometheus YAML.
- Verify region, service signing name, and IAM role trust policy.
- Wrong region/signature/time typically produces HTTP 403 with specific messages.
- Do not also enable `basic_auth`/`authorization` alongside `sigv4` if the running version's schema forbids combining them.

### 12.2. Azure Identity

Prometheus supports `azuread` in remote-write config in corresponding versions, with options like Managed Identity, Workload Identity, or OAuth/certificate depending on provider and version. Conceptual example:

```yaml
remote_write:
  - name: managed-metrics-azure
    url: "https://example-azure-ingest.example.net/api/v1/write"
    azuread:
      managed_identity: {}
```

This is a **conceptual pattern**, not an assertion that every Azure backend uses that endpoint or `managed_identity: {}`. Check provider docs for URL, scope, tenant, resource, Prometheus version, and whether Managed Identity is permitted on the real workload.

### 12.3. Cloud Integrations Do Not Mean “Any Remote Storage”

Some providers use tenant headers, BasicAuth, or custom tokens and do **not** support all provider-specific blocks. Always start from the backend's ingestion contract. For any new option, run `promtool check config` on the **target binary/version** to detect unsupported fields.

## 13. Multi-Tenancy: Authentication and Labels Are Two Different Things

A multi-tenant remote backend typically distinguishes:

- **Authentication:** who is the sender?
- **Authorization:** which tenant/workspace is the sender allowed to write to?
- **Routing header/path:** which tenant does the gateway route the request to?
- **Time series labels:** `team,cluster,environment` inside data used for querying/grouping.

**Attaching `external_labels.tenant=payments` does not grant permission to write to the `payments` tenant.** Providers may determine tenant from token, mTLS identity, IAM principal, or request header.

### 13.1. Tenant Header per Provider Contract

A backend may require a header similar to:

```yaml
remote_write:
  - name: multi-tenant-example
    url: "https://metrics-gateway.example.net/api/v1/write"
    headers:
      X-Scope-OrgID: "team-payments"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
```

This is an **example for a specific gateway protocol**; the `X-Scope-OrgID` header is not a universal security standard across all Prometheus remote-write receivers. If a backend does not use this header, adding it provides no authentication.

If a gateway blindly trusts a header supplied by any client without binding it to verified identity, **cross-tenant ingestion** can occur. The server must enforce authorization independently.

### 13.2. HTTP Headers Are Not for Arbitrarily Hiding Tokens

`remote_write.headers` can add custom headers, though Prometheus-managed headers (e.g., protocol/auth) may be disallowed from overriding. When sending secrets, use official auth config or secret-aware mechanisms; do not hard-code tokens into `headers` in committed files.

## 14. Remote Write 1.0 and 2.0: Verify Message Compatibility First

Remote Write uses HTTP POST with Snappy-compressed Protocol Buffers; it is not a JSON API. In recent Prometheus versions, `remote_write.protobuf_message` can choose:

- `prometheus.WriteRequest`: Remote Write 1.0 compatible format, the default in the referenced config.
- `io.prometheus.write.v2.Request`: Remote Write 2.0 message with improvements in efficiency, metadata, start/created timestamps, native histograms, and exemplars.

### 14.1. Keep Default When Receiver Only Accepts 1.0

```yaml
remote_write:
  - name: legacy-receiver
    url: "https://metrics.example.net/api/v1/write"
    protobuf_message: prometheus.WriteRequest
```

### 14.2. Select v2 Only When Backend Proves Support

```yaml
remote_write:
  - name: v2-compatible-receiver
    url: "https://metrics.example.net/api/v1/write"
    protobuf_message: io.prometheus.write.v2.Request
```

**Do not enable v2 merely because the client supports it.** A 1.x receiver may not understand v2 payloads; in buggy implementations it might even return success while failing to ingest expected samples. Check protocol negotiation/response headers per the Remote Write 2.0 spec and run an end-to-end canary query.

### 14.3. Native Histograms, Exemplars, and Metadata

With message 1.0, options like `send_exemplars` and `send_native_histograms` control extra data sent, and the receiver must actually support them.

With message v2, features like metadata and native histograms have different default behaviors; `send_native_histograms` is no longer the control toggle it was in v1. Do not treat changing message type as a “zero behavioral impact” update.

### 14.4. Do Not Test the Protocol with Plain GET

`curl -I` or `curl -X POST` with an empty/JSON body does not represent the Remote Write protocol. Receiving 400/415 rejections is normal. End-to-end testing should let Prometheus send real samples, then inspect metrics/logs and query the receiver.

## 15. Validating Configuration Before Reload and Safe Rollout

A YAML-valid `prometheus.yml` file is not guaranteed valid against the running Prometheus schema.

```bash
promtool check config ./prometheus.yml
```

This command catches many config errors, but it does **not** verify:

- Whether the remote endpoint is reachable and the receiver accepts the protocol.
- Whether the actual token has the right write/tenant permissions.
- Whether the mTLS certificate is trusted by the server.
- Whether the receiver durably persists samples.
- Whether `external_labels` collide with labels in data.
- Whether the remote destination meets its committed load/retention capacity.

### 15.1. Do Not Store Secrets in Test Commands

Avoid:

```bash
curl -H "Authorization: Bearer my-real-token" ...
```

because command history, process arguments, or logs can expose the token. If probing in an authorized environment, use secure credential mechanisms and policy-compliant tools.

### 15.2. Inspect Effective Config After Reload

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

The Prometheus API can display effective config with sensitive fields redacted. Even so, **do not share the raw config response** in public tickets; paths, endpoint names, and tenants can still be sensitive.

### 15.3. Be Careful About When Remote Write Is Enabled

When a new destination is configured, the WAL and sender queue can start sending data within the available window, but **do not expect automatic backfilling of all 15 days of local blocks**: standard remote write operates over the WAL and does not re-scan every historical TSDB block to populate a new store.

If historical backfill is required, use a migration/import workflow supported by the backend and test separately to avoid duplicates/out-of-order issues.

### 15.4. Roll Out to One Source First

With multiple Prometheus replicas/clusters:

1. Check config and schema/protobuf version.
2. Review labels, credentials, and tenant permissions.
3. Enable on one sender/test tenant first.
4. Monitor pending/lag, 4xx/5xx, memory/CPU.
5. Query the canary on remote.
6. Expand to remaining sources only after stability is confirmed.
7. Maintain a rollback plan and alerts for data gaps during config changes.

## 16. Queues, WAL, and Slow Receiver Scenarios

The Prometheus remote-write sender reads samples from the WAL, distributes them to queues/shards, and sends batches to the receiver. Each destination maintains its own queue state.

```mermaid
flowchart LR
    W["Local WAL"] --> SH["Sharding manager"]
    SH --> A["Shard 1 queue"]
    SH --> B["Shard 2 queue"]
    SH --> C["Shard N queue"]
    A --> R["Remote receiver"]
    B --> R
    C --> R
    R -->|429 / 5xx / timeout| RET["Backoff / retry policy"]
```

### 16.1. `queue_config` Parameters

| Field | Meaning | Impact to Weigh |
| --- | --- | --- |
| `min_shards` | Minimum shard count | Initial parallelism |
| `max_shards` | Upper limit on shard count | Memory/connections/remote load |
| `capacity` | Queued samples per shard | Short-term buffer before backpressure |
| `max_samples_per_send` | Max batch size per request | Throughput and request size |
| `batch_send_deadline` | Max wait before sending a partial batch | Latency and batching efficiency |
| `min_backoff` / `max_backoff` | Exponential retry intervals on error | Avoid retry storms |
| `retry_on_http_429` | Whether to retry on HTTP 429 rate limits | Version/config dependent, may be experimental |
| `sample_age_limit` | Drops samples older than threshold when set | Can **intentionally cause data loss** |

### 16.2. Example Limiting Shards to Avoid Overloading the Receiver

```yaml
remote_write:
  - name: remote-prod-primary
    url: "https://metrics.example.net/api/v1/write"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-write-token"
    queue_config:
      min_shards: 1
      max_shards: 8
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
```

This is a **conservative capping example**, not universal optimal tuning. Adding shards can improve throughput if the receiver/network has headroom, but it also increases RAM, connections, and can overwhelm the receiver further.

### 16.3. Why Not Increase Capacity Indefinitely?

Queue memory usage scales roughly proportionally to:

```text
number_of_shards × (capacity + max_samples_per_send)
```

In addition to queues, there is the series cache and per-runtime overhead. With 50 shards and very large capacity, Prometheus can hit memory pressure/OOM before the remote recovers.

The tuning docs suggest `capacity` around 3–10× `max_samples_per_send` when tuning is needed, while still measuring throughput, memory, and receiver limits.

### 16.4. Long Outages and WAL Limits

When remote is slow, queues can fill; the WAL reader blocks and pending samples rise. Prometheus **does not guarantee infinite buffering**. The remote-write tuning docs explain that WAL compaction can drop unsent samples when a remote outage lasts longer than roughly 2 hours in the documented model.

Do not turn “2 hours” into an absolute SLA for every version/deployment. Actual duration is affected by WAL retention/compaction, ingest rate, sender config, and restarts. If strict RPO is required, use DR/receiver HA/supplementary procedures rather than merely raising `capacity`.

### 16.5. 429 Differs from 5xx

- **429**: receiver rate-limit/overload; depending on client `retry_on_http_429` config and protocol, may retry or drop batch.
- **5xx**: usually transient server errors; sender retries with backoff.
- **400**: usually invalid samples/protocol/tenant labels; infinite retries will not help.
- **401/403**: credentials/permissions; fix auth rather than adding shards.

Do not lump every non-2xx HTTP status under “network timeout”.

## 17. Monitoring Remote Write Health on Prometheus Itself

**A loaded config does not prove data reached the backend.** The sender needs self-scraping of `prometheus_remote_storage_*` metrics and logs to evaluate queues/lag/retries/drops.

The names below appear in Prometheus/remote-write implementations referenced by docs or source code. **Before using them, inspect `/metrics` on your running binary**: some metrics have differing legacy/new names or change by protocol version.

| Reference Metric | Meaning | How to Read |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Samples waiting to send | Sustained increase suggests backlog |
| `prometheus_remote_storage_samples_total` | Samples sent | `rate` gives throughput |
| `prometheus_remote_storage_samples_failed_total` | Samples failed unrecoverably | Alarming when rising |
| `prometheus_remote_storage_samples_retried_total` | Samples hitting recoverable errors and retried | Rising retry rate suggests slow receiver/network |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Timestamp of latest sample successfully sent from queue | Compare against input timestamp to measure lag |
| `prometheus_remote_storage_shards` | Active shards | Shows concurrency level |
| `prometheus_remote_storage_shards_desired` | Shards manager wants | Near/above limit can indicate overload |
| `prometheus_remote_storage_shards_max` | Shard limit | Do not increase blindly |
| `prometheus_remote_storage_bytes_total` | Compressed bytes sent | Network throughput, cost |
| `prometheus_remote_storage_sent_batch_duration_seconds` | Batch send duration histogram/summary per version | Receiver latency |

**Version naming:** some releases/integrations use `prometheus_remote_storage_failed_samples_total` or `prometheus_remote_storage_retried_samples_total` instead of `...samples_failed_total`, `...samples_retried_total`. Rely on actual names in `/metrics`/HELP before writing recording/alerting rules; never build alerts on non-existent names and conclude everything is healthy.

### 17.1. Querying Pending Samples

```promql
prometheus_remote_storage_samples_pending
```

If there are multiple remote destinations, preserve the identifying URL/name label from the real metric:

```promql
sum by(remote_name) (
  prometheus_remote_storage_samples_pending
)
```

**Note:** not every Prometheus version uses `remote_name`; some distinguish via `url`, `remote_name`, or another field. Before running `sum by`, inspect the raw metric and check labels. A `sum by(remote_name)` query can wrongly merge all queues if that label is absent.

### 17.2. Outbound Sample Throughput

```promql
sum(
  rate(prometheus_remote_storage_samples_total[5m])
)
```

Compare against the source's sample ingest rate to see if remote keeps up, keeping in mind `write_relabel_configs` may intentionally drop part of the data: sending 30,000 samples/s while ingesting 50,000 samples/s is not a failure if a filter drops 40%.

### 17.3. Failed Samples/s

```promql
sum(
  rate(prometheus_remote_storage_samples_failed_total[5m])
)
```

If this metric does not exist in your version, find its equivalent in `/metrics`; do not use `or vector(0)` to hide an absent metric without verifying the source.

### 17.4. Retry Rate

```promql
sum(
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
```

Rising retries show backend/network recoverable errors; **this does not mean** every retry lost data. Check pending, lag, error types, and ultimately whether remote queries have complete data.

### 17.5. Timestamp Lag

An approximate indicator of lag relative to wall clock:

```promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Units are seconds; however, this also rises when **no new samples are generated**. For systems with continuously ingested metrics, a large gap is more meaningful. To verify whether the queue actually lags behind source, compare against the WAL/remote-ingest “highest timestamp” metric if your Prometheus version provides it:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

The two metrics may have different labels; in a multi-queue system, align/aggregate by the exact remote queue and Prometheus instance. **Do not assume subtraction matches if labelsets differ.** Inspect raw series first, then use `on(...)`/`ignoring(...)` or clearly scoped recording rules.

### 17.6. What Should a Remote-Write Dashboard Include?

- Pending samples per remote destination.
- Samples sent/s, retries/s, failed/s, and dropped samples/s.
- Time lag with verified semantics.
- Actual vs desired vs max shards.
- Send batch latency p50/p95.
- Sender CPU/memory, WAL I/O/segments, network egress.
- Receiver error rate, ingest accepted/rejected, tenant rate limits.
- End-to-end canary delay from source to remote query endpoint.

Do not use a single “HTTP requests 200 OK” panel to declare the pipeline healthy.

## 18. Limits of “Sent Successfully”

A sender may have recorded HTTP 2xx, yet:

- The backend accepted the request at the gateway while durable persistence is asynchronous (per provider contract).
- Downsampling/retention policies alter data later.
- The query layer has not finished indexing or ingest-to-query latency differs from write ACK.
- Queries use wrong tenant/cluster labels or datasources.
- A misimplemented Remote Write 2.0 receiver returns 2xx without ingesting the payload as expected.

An **end-to-end canary** is needed:

1. Sender scrapes a stable metric at a new timestamp.
2. Remote-write sends successfully.
3. Remote query client queries that exact metric/labels at that timestamp.
4. Compare expected sample/labelset and latency.
5. Track the age of the newest canary present in remote.

**Only a read-authenticated backend and an appropriate query system can verify remote data**, not the local Prometheus sender.

## 19. Completely Isolated Sender → Receiver Lab with Two Prometheus Instances

This lab demonstrates one Prometheus remote-writing to a second Prometheus with the **Remote Write Receiver API** enabled. It is not a recommended ingestion architecture for high volume.

Prometheus docs note the built-in receiver **is not efficient for turning Prometheus into a high-scale push-based ingest system**; use it to learn the protocol, inspect labels, and verify shipping at **low traffic**.

### 19.1. Prerequisites and Safety

- A test environment with `prometheus` and `promtool`.
- Two localhost ports: `19090` (sender) and `19091` (receiver).
- Fresh, separate data directories. Never point to a production TSDB.
- No external Alertmanager/other remote configurations.
- Both servers bind only to loopback and hold no sensitive data.
- Do not run the lab on a host where those two ports or data paths are already in use.

### 19.2. Create Fresh Lab Directories

```bash
LAB="/tmp/prometheus-remote-write-lab"

test ! -e "$LAB" || {
  echo "Lab path exists; choose a fresh directory" >&2
  exit 1
}

mkdir -p "$LAB/sender-data" "$LAB/receiver-data"
```

Do not run commands deleting an entire data directory to reset the lab without first verifying the path yourself.

### 19.3. Configure Receiver Without Scraping

Create `$LAB/receiver.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs: []
```

Run receiver:

```bash
promtool check config "$LAB/receiver.yml"

prometheus \
  --config.file="$LAB/receiver.yml" \
  --storage.tsdb.path="$LAB/receiver-data" \
  --web.listen-address=127.0.0.1:19091 \
  --web.enable-remote-write-receiver
```

**Important:** this is a lab receiver accepting via `POST /api/v1/write` when the flag is enabled. It is not `--web.enable-admin-api`, and it is not enabled by default in normal installations.

### 19.4. Configure Sender Self-Scrape and Remote Write

Create `$LAB/sender.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-east
    environment: lab
    replica: sender-a

scrape_configs:
  - job_name: sender-self
    static_configs:
      - targets: ["127.0.0.1:19090"]

remote_write:
  - name: loopback-test
    url: "http://127.0.0.1:19091/api/v1/write"
    protobuf_message: prometheus.WriteRequest
    queue_config:
      max_shards: 2
      capacity: 2000
      max_samples_per_send: 500
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "up|prometheus_build_info"
        action: keep
```

In the lab:

- `http://127.0.0.1` is strictly for **loopback testing**, not a secure production config.
- Sender forwards only `up` and `prometheus_build_info` via write relabel; local TSDB can hold many more metrics.
- `global.external_labels` are added on the outbound remote path when no label of the same name exists.
- `protobuf_message: prometheus.WriteRequest` picks the broadly compatible format for easy lab receiver testing.
- Shards/capacity are lowered to keep the lab lightweight; this is not production tuning.

### 19.5. Start Sender

In another terminal:

```bash
promtool check config "$LAB/sender.yml"

prometheus \
  --config.file="$LAB/sender.yml" \
  --storage.tsdb.path="$LAB/sender-data" \
  --web.listen-address=127.0.0.1:19090
```

If ports 19090/19091 are busy, choose two other ports **and update both the self-scrape target and the remote-write URL**. A localhost address inside a container does not reach another container if network namespaces are isolated; this lab assumes both run on the same host/network namespace.

### 19.6. Verify Sender Self-Scrape Target

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}'
```

Expect sample `1` after a successful scrape. If sender locally lacks `up`, remote cannot receive that series from sender either.

### 19.7. Verify Remote Receiver Has the Series

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",cluster="lab-east",replica="sender-a"}'
```

Expect receiver to have sample `1` and labels:

```text
job="sender-self"
instance="127.0.0.1:19090"
cluster="lab-east"
environment="lab"
replica="sender-a"
```

Condition: receiver has received batches; you may need to wait a few scrapes/sends. An empty response immediately after startup does not prove a misconfiguration.

### 19.8. Compare Local vs Remote Labels

On sender:

```promql
up{job="sender-self",cluster="lab-east"}
```

may return no series if `cluster` exists only in `external_labels`.

On receiver:

```promql
up{job="sender-self",cluster="lab-east"}
```

returns a series because the external label was added during sending. This is the clearest experiment demonstrating **external labels exist only on external communication paths when local lacks that label**.

### 19.9. Verify Filtering Does Not Alter Local TSDB

On sender:

```promql
prometheus_tsdb_head_series
```

can appear. On receiver, this metric is **not** sent because `write_relabel_configs.keep` allows only `up` and `prometheus_build_info`. Do not use the receiver's missing metric to conclude sender lacks it locally.

### 19.10. Stop the Lab Safely

- Stop receiver/sender from their own test terminals.
- Do not delete `$LAB` while either server is running on those data directories.
- Do not copy the lab's non-TLS/unauthenticated config to production.
- If cleaning up directories, do so only after confirming it is the lab directory and the processes have stopped.

## 20. Extended Lab: Distinguishing URL, Auth, and TLS Errors

You do not need to send real credentials or break a production receiver. You can create **controlled test cases** on a lab reverse proxy.

### 20.1. Wrong URL Path

Change `/api/v1/write` to a non-existent path on the lab receiver.

Expect:

- Sender logs HTTP 404/failure.
- `samples_pending`/failure metrics reflect the issue per the version's handling.
- Local `up` continues to be collected.
- Remote `up` stops updating at new timestamps.

Restore the correct URL and verify data resumes sending before the WAL loses the ability to replay unsent samples.

### 20.2. Wrong Token

If the lab has a Basic/Bearer auth gateway, deliberately supply an invalid test token.

Expect HTTP 401/403. Do not debug by printing real tokens to stdout/logs; check file existence, permissions, expiry, tenant, and redacted receiver logs.

### 20.3. Untrusted TLS Certificate

On a lab proxy using a CA not in the trust store, the client may report an x509 certificate error.

Fix with a valid `tls_config.ca_file` or issue a certificate with the right SAN—**never** apply `insecure_skip_verify: true` to production.

### 20.4. 429 Rate Limit

A test backend can return 429 when hitting a quota limit. Observe `retry_on_http_429`, backoff, pending samples, and receiver behavior. Do not generate unbounded load merely to trigger 429 against a real provider.

## 21. Authentication on Kubernetes with Secret Volumes

When Prometheus runs in Kubernetes, a common pattern is mounting a Secret into the container and pointing `authorization.credentials_file` to the mounted path.

Conceptual example:

```yaml
# Illustrative Pod spec snippet, not a complete manifest.
volumes:
  - name: remote-write-credentials
    secret:
      secretName: prom-remote-write-token

containers:
  - name: prometheus
    volumeMounts:
      - name: remote-write-credentials
        mountPath: /etc/prometheus/secrets
        readOnly: true
```

In `prometheus.yml`:

```yaml
remote_write:
  - name: longterm
    url: "https://metrics.example.net/api/v1/write"
    authorization:
      credentials_file: "/etc/prometheus/secrets/token"
```

The Kubernetes Secret must contain the `token` key so `/etc/prometheus/secrets/token` exists. The illustrative manifest shows only mount structure without full metadata/selectors/volumes; if using Prometheus Operator, apply via the Operator-supported resource/spec rather than manually editing controller-managed Pods.

### 21.1. Rotation Procedure

1. Create a new credential with least-privilege ingest permissions.
2. Update the secret store/Kubernetes Secret per standard procedure.
3. Confirm the Prometheus mount contains the new credential.
4. Verify whether the version/client auto-reloads the token file or requires reload/restart per documentation.
5. Watch sender errors and the remote canary.
6. Revoke the old token **after** outbound shipping with the new token is confirmed.
7. Record audit trail and rotation time.

Do not assume every auth method reloads credentials the same way. Check version/secret-volume semantics and test on a canary.

### 21.2. Do Not Rely on Kubernetes Secrets Alone for Security

Base64-encoded Secrets in Kubernetes are not encryption by default. You also need:

- RBAC restricting Secret read access.
- etcd KMS/encryption at rest per policy.
- Network policy and workload identity.
- Restricted container access and filesystem permissions.
- Never placing secrets in ConfigMaps or Docker images.
- Access/rotation auditing.

## 22. Remote Queries: Why Does remote_write Succeed Yet Grafana Lacks History?

A common architecture:

```text
Prometheus (local 15d) --remote_write--> Backend (90d)
         |                                  |
         +-- local query API                +-- remote query API
```

If the Grafana datasource still points to `http://prometheus:9090`, it normally queries only the 15-day local TSDB. The backend holding 90 days of data **does not automatically make the local query API see 90 days**.

Architectural options:

- Grafana uses the remote backend's Prometheus-compatible query endpoint.
- A query frontend aggregating across multiple remote/local storages (system-dependent).
- Configuring `remote_read` when required and supported by the backend's protocol (verify stability, performance, and external label semantics).

**Do not configure `remote_read` blindly just to “read back what was just sent”** without understanding latency, duplicates, remote query consistency, and API limits.

### 22.1. Test Against the Right Backend/Tenant

A query on the local sender:

```promql
up{job="checkout"}
```

does not prove the remote backend has data. Run the equivalent query through the **remote query API**, possibly adding `cluster`, `tenant`, or `replica` depending on how the backend stores labels.

### 22.2. Remote Write Does Not Backfill History Automatically

Suppose you enable `remote_write` today while local Prometheus has 15 days of data. The receiver does not automatically acquire those 15 days of history merely because `remote_write` was added to YAML. The sender operates from the available WAL window and **does not scan all historical blocks** to backfill. Use an official backend import/backfill process if full historical transfer is truly required.

### 22.3. Remote Storage and Disaster Recovery

A backend can store history independently of local TSDB, but ask:

- Is data ACKed when durable or merely when accepted at the gateway?
- Does the backend have replication/retention/backups?
- During prolonged backend downtime, does the sender retain enough WAL data to replay?
- Can queries/rebuilds succeed if local TSDB is lost?
- Are tenant permissions and encryption keys backed up and recovery-drilled?

Remote write is an **additional data shipping path**, not an automatic RPO/RTO certificate.

## 23. Estimating Throughput and Cost

Suppose there are 200,000 active series, each producing one sample every 15 seconds, with no filtered samples.

Approximate rate:

```text
200,000 series / 15 seconds ≈ 13,333 samples/second
13,333 × 86,400 ≈ 1.152 billion samples/day
```

This number excludes metadata, exemplars, histogram size, series churn, compression, and retries. The receiver/backend also incurs active-series index and retention overhead.

### 23.1. Approximate Formulas

```text
samples_per_second ≈ Σ(number_of_series_in_job / effective_scrape_interval)

network_bytes_per_day ≈ samples_per_day × average_wire_bytes_per_sample
                     + metadata/exemplar/histogram overhead
                     + retry traffic
```

Do not apply one fixed `bytes/sample` constant across every backend: Snappy ratio, label churn, batch size, native histograms, encryption, and protocol v2 all change actual costs.

### 23.2. Cardinality Impacts Both Sender RAM and Backend

With `user_id` or raw URLs as labels, active series grow dynamically. The remote-write sender must cache series ID/labels, the receiver must index more series, and backend query/storage costs climb. Controlling cardinality at instrumentation/source relabeling generally matters more than merely tuning `queue_config`.

### 23.3. Controlled Queue Sizing

With 10 shards, `capacity=10,000`, and `max_samples_per_send=2,000`:

```text
10 × (10,000 + 2,000) = 120,000 sample slots (approx.)
```

This is only the **number of sample positions in buffers**, not directly convertible into an exact MB figure due to series cache, internal structures, and Go heap. Measure real memory rather than relying only on theoretical formulas.

### 23.4. A Slow Endpoint Can Raise Source Memory

If a remote is slow for a prolonged period, pending queues grow, shards can scale up, the series cache keeps holding entries, and the WAL reader lags. Size Prometheus/container memory limits properly for remote write to prevent OOM from taking down local observability as well.

## 24. Data Loss Model and End-to-End Integrity

A remote-write pipeline has multiple points where data can be lost:

| Stage | Scenario | Measure |
| --- | --- | --- |
| Scrape | Target Down, timeout, metric relabel drop | Target health, `up`, scrape metrics |
| Local WAL | Crash/disk full/corruption | Disk capacity, TSDB health, backups |
| Write relabel | Misconfigured metric/label filter | Config unit tests + canary query |
| Sender queues | Backpressure and lag | Pending/lag/shards metrics |
| Sender retry | Non-recoverable 4xx, 429/5xx, timeouts | HTTP-class troubleshooting, backoff |
| Remote gateway | Auth/tenant/rate limits | Token/TLS/tenant mapping, logs |
| Receiver ingest | Out-of-order, invalid labels, quota | Server reject metrics/logs |
| Remote storage | Durability/retention/capacity | Backend SLO, replication/backup |
| Query layer | Wrong datasource/tenant/labels/ingest lag | Canary query via remote API |

A “sender up” indicator does not replace checking that the receiver stored the right series. Nor does a successful canary query prove **all** metrics were sent when `write_relabel_configs` actively filters.

### 24.1. Do Not Treat remote_write as Non-Duplicating Exactly-Once

In distributed networks, a sender cannot know a request succeeded if the response is lost. On retry, the receiver may see duplicate samples. The backend/protocol must handle idempotency/duplicates properly; never design counting logic based on raw HTTP batch counts received.

### 24.2. Out-of-Order and Duplicate Samples

When two Prometheus senders send the same labelset for the same metric, timestamps and values can differ. Receivers may reject out-of-order/duplicates or apply HA dedup depending on the system.

Common causes:

- Missing `external_labels.cluster/replica`, or colliding values.
- A migration sending data simultaneously through two pipelines into the same tenant.
- Relabeling accidentally dropping source-identifying labels.
- Another recording rule/agent writing the same metric name + labels.
- Receiver not supporting the out-of-order window expected by the data contract.

Diagnose using the **actual remote labelset**, effective external labels, and sender topology. Do not raise queue capacity to fix out-of-order errors.

## 25. Runbook for Handling 401/403

Symptom:

```text
remote write failed: server returned HTTP status 401 Unauthorized
```

Checklist:

1. Confirm remote `url` has the right host/path and auth method.
2. Check whether bearer/basic/oauth2/sigv4 were accidentally mixed in one entry.
3. Verify secret file exists and is readable by the Prometheus process (without printing contents to logs).
4. Check token expiry, audience/scope, tenant/workspace, and ingest permissions.
5. Check whether a reverse proxy forwards Authorization/TLS client certificates to the backend properly.
6. Inspect redacted gateway/server logs to distinguish authn vs authz failure.
7. Test credentials **in an authorized environment** and confirm the remote canary after fixing.
8. Monitor `samples_pending`, lag, rejected samples, and potential data loss.

### 25.1. 401 Differs from 403

- **401** usually indicates missing/invalid credentials requiring valid authentication.
- **403** usually means identity was recognized but lacks permission, or policy blocks by tenant/region/ingress.
- Some gateways return alternate codes to minimize information leakage; server logs and real policy are authoritative.

**Never disable authentication or switch URLs to HTTP** to make errors disappear in production.

## 26. Runbook for Handling TLS/DNS/Proxy

Possible symptoms:

```text
x509: certificate signed by unknown authority
no such host
i/o timeout
tls: failed to verify certificate
proxyconnect tcp: ...
```

### 26.1. DNS/Network

- Can the Prometheus container/Pod resolve the endpoint hostname?
- Do NetworkPolicy/firewall/NAT allow outbound traffic to the right host/port?
- Are HTTPS proxy/`no_proxy` settings applied as configured?
- Does PrivateLink/VPC endpoint require a specific DNS/scheme?
- Is the route between cluster and provider stable?
- Are there connection rate limits or idle timeouts at the proxy?

### 26.2. TLS

- Is the certificate unexpired, with SAN matching hostname?
- Is the CA chain complete?
- Is `tls_config.ca_file` path accurate and readable?
- For mTLS, are client cert/key valid and trusted by the server?
- Does server time/clock skew invalidate tokens/certs?
- Does proxy termination alter Host/SNI expected by the backend?

### 26.3. Timeout and Request Size

`remote_timeout` sets the request send timeout; it cannot fix DNS/network outages by being raised indefinitely. If the receiver processes slowly, inspect batch size, queue duration, network throughput, and server limits before merely extending timeouts.

## 27. Runbook for Handling 400, 404, 415, 429, 5xx

| HTTP | Likely Meaning | Remediation |
| --- | --- | --- |
| **400** | Invalid payload, out-of-order sample, bad tenant/labels | Receiver errors, external labels, protocol, rejected metrics |
| **401** | Missing/invalid auth credentials | Secret, expiry, token endpoint |
| **403** | Unauthorized/tenant mismatch | IAM/scope/tenant/authorization policy |
| **404** | Wrong remote write URL path | Verify official backend endpoint |
| **405** | Wrong HTTP method used in manual probe | Remote write uses POST, not GET |
| **413** | Payload too large for proxy/receiver | Batch size, gateway request limit |
| **415** | Receiver does not support Content-Type/protobuf message | Check Remote Write v1/v2 compatibility |
| **429** | Rate limit or overload | Quota, retry policy, backoff, reduce throughput |
| **500/502/503/504** | Transient server/gateway error | Receiver health, retries, network, buffer lag |
| Timeout | Slow network/receiver/handshake | DNS, TLS, proxy, send latency |

### 27.1. Do Not Apply One Fix to Every HTTP Code

Increasing `max_shards` during HTTP 429 can worsen the problem. Increasing `capacity` during HTTP 401 does not make a token valid. Changing `protobuf_message` during HTTP 404 rarely helps when the URL is wrong.

Start from the **error class**, inspect redacted server/client logs, and only then tune throughput.

### 27.2. 2xx Does Not Always Guarantee Proper v2 Receiver Semantics

Remote Write 2.0 uses `io.prometheus.write.v2.Request`, content type, and `X-Prometheus-Remote-Write-*-Written` response headers to confirm actual written volume. A misimplemented legacy receiver may return 2xx without properly processing v2. Never rely solely on HTTP 200; query the remote canary and check header/protocol compliance.

## 28. In HA: Dedup, High Availability, and Remote Labels

Suppose Prometheus A and B both scrape service `checkout`:

```yaml
# Sender A
global:
  external_labels:
    cluster: prod-east
    replica: "a"
```

```yaml
# Sender B
global:
  external_labels:
    cluster: prod-east
    replica: "b"
```

On the remote backend:

```promql
sum by(cluster, replica) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

This query can show two series (A and B) for the same traffic. Summing across replicas:

```promql
sum(
  rate(http_requests_total{service="checkout",cluster="prod-east"}[5m])
)
```

can **double-count** if the backend does not deduplicate. Use the query layer's HA dedup on the replica label or pick one source per architecture—do not hack around it with `sum(...)/2`: if one replica misses series, dividing by 2 gives the wrong result.

### 28.1. Dedup Config Depends on the Backend

Thanos, Cortex, Mimir, and other backends have different HA/replica label mechanisms. No single Prometheus `external_labels` YAML makes all backends behave identically.

Verify:

- Does the backend have an HA tracker/dedup?
- What replica label name does the backend expect?
- Is a matching source cluster label needed on both replicas?
- Is deduplication applied at ingest time or query time?
- Do the series share identical samples/labels after relabeling?
- If one replica is out of sync, how does the query layer handle gaps?

### 28.2. Do Not Strip the Replica Label via Write Relabel Without Understanding Dedup

If the backend requires the replica label to identify the source, `labeldrop(replica)` before sending removes that distinction. This can directly cause out-of-order conflicts or duplicate data.

## 29. Security and Compliance Policies

Remote write is a **data egress** path. Every sample can reveal service names, topology, cluster IDs, and operational metadata; application labels can accidentally contain PII.

Minimum requirements:

1. HTTPS/TLS verifying certificates and hostnames.
2. Credentials in a secret store or protected file mounts.
3. Least privilege: write-only scoped to the right tenant/workspace.
4. Network policies and egress firewalls targeting exact endpoints.
5. Never store secrets in Git, ConfigMaps, shared files, dashboards, or shell history.
6. Server-side tenant authorization, never trusting custom headers alone.
7. Review which labels/metrics are permitted to leave the cluster.
8. Retention and data residency aligned with legal/compliance policy.
9. Rate limits, resource quotas, and abuse alerts.
10. Audit credential rotation, auth failures, and changes to external labels.
11. Do not leave `insecure_skip_verify: true` as default configuration.
12. Never open an unauthenticated remote-write receiver publicly just to test the protocol.

### 29.1. Secrets in Status Config

Prometheus may redact certain secret fields in the effective config API, yet still expose endpoints/tenants/secret file paths. Never post the full response to public channels or log it indefinitely.

### 29.2. Geographically Restricted Storage

If your organization requires data not to leave a specific region, remote write must be reviewed for endpoint region, object store, backup region, failover path, and provider. `external_labels.region` does **not** force data to stay in that region—it is only metadata.

## 30. Staged Rollout and Rollback

### 30.1. Preparation Phase

- Finalize endpoint & tenant with backend owner.
- Verify auth/TLS/provider protocol version.
- Design stable `cluster`/`replica`/`environment`.
- Review high-cardinality labels and compliance.
- Forecast ingest samples/s, egress bandwidth, and receiver quotas.
- Set up self-monitoring and end-to-end canary query.
- Write rollback plan prior to deployment.

### 30.2. Canary Phase

- Enable remote write on one lab/staging Prometheus.
- Use a predictable metric set, starting with a subset if appropriate.
- Read sender `/metrics` to verify queue names.
- Compare sender/receiver labels and timestamps.
- Test auth rotation with test credentials.
- Measure latency from source sample to remote query.

### 30.3. Limited Production Phase

- Enable on one cluster or one replica per plan.
- Monitor 4xx/5xx, failed/retried samples, pending/lag.
- Compare receiver ingest throughput and series count.
- Verify remote dashboards use the right labels.
- Do not switch all Grafana datasources until remote history/retention is sufficient.
- Expand only when canary data and SLOs pass.

### 30.4. Rollback Does Not Recover Already-Lost Samples

When encountering failures:

1. Determine whether remote write must be disabled to relieve load or fix config.
2. Keep the previous known-good config for rollback.
3. Do not attempt to push samples already skipped by WAL compaction by raising queues; use a separate backfill procedure if supported by the backend.
4. Assess whether a gap exists in remote history.
5. If external labels changed, account for old/new series identities upon reverting.
6. Update incident postmortem regarding RPO/lag/tenant credentials.

## 31. Reasoning and Observation Exercises

### Scenario A — Two Clusters Overwriting Series

Prometheus instances from `prod-east` and `prod-west` both send:

```text
up{job="api",instance="node1:9100"} 1
```

without a cluster label. The receiver reports out-of-order/duplicate samples.

**Question:** where should this be fixed?

*Answer:* Standardize source labels or set a unique `global.external_labels.cluster` for each single-cluster Prometheus. Verify receiver series identity, then assess HA replica labels/dedup. Do not fix by raising shards.

### Scenario B — Expired Token

At 14:00 remote write begins returning 401, while local sender still reports `up=1` for exporters.

**Question:** what happens to local and remote data?

*Answer:* Local TSDB can keep ingesting fine; remote is interrupted by auth failure. Fix token/permissions, monitor backlog/lag, and assess data loss risk if the outage exceeds the WAL window. Do not assume the entire local TSDB will backfill.

### Scenario C — Switching protobuf_message

The backend only supports Remote Write 1.0, yet sender switches to `io.prometheus.write.v2.Request`.

**Question:** what are the symptoms?

*Answer:* Possible 400/415 errors or incorrect receiver behavior; verify protocol/headers/receiver capability and remote canary. Roll back to `prometheus.WriteRequest` if the provider does not yet support v2.

### Scenario D — Filtering Out Metrics

A `write_relabel_configs` rule only `keep`s metrics named `up`, and ops asks why histograms vanished on remote.

**Question:** why?

*Answer:* Because the filter intentionally did not forward histograms; local may still have them. Fix the allowlist and test exact metric names.

### Scenario E — Persistent 429

Backend enforces a 10,000 samples/s rate limit, and sender wants to raise `max_shards` from 8 to 50.

**Question:** is that right?

*Answer:* Increasing concurrency can worsen rate limiting. Check quota, batching, `retry_on_http_429`, backoff, data contract/filters, and potential quota increase. Monitor pending/lag.

### Scenario F — Grafana Only Shows 15 Days of History

Remote backend has 90 days of data, but the Grafana dashboard uses the local Prometheus datasource.

**Question:** how to fix?

*Answer:* Point/design the query datasource toward the appropriate remote backend/query layer; remote write does not make local queries display 90 days.

## 32. Quick Troubleshooting Decision Table

| Symptom | First Check | Primary Cause |
| --- | --- | --- |
| `promtool check config` FAILS | Key/YAML + version | Bad schema/indent, unsupported field |
| Local targets up, remote lacks series | Queue/error metrics & remote query | URL/auth/filter/receiver |
| Sender gets 401 | Credentials file/token expiration | Auth |
| Sender gets 403 | IAM/tenant/scope | Authorization |
| Sender gets 404 | Backend remote write path | URL |
| Sender gets 415 | Protocol/content type | Remote Write 1.0/2.0 incompatibility |
| Sender gets 429 | Quota/receiver capacity | Rate limit |
| Pending rising, retries rising | Network/receiver errors | Outage/overload |
| Pending rising, shards near max, receiver OK | Throughput, CPU, batch size | Sender saturation |
| Failed samples rising | 4xx/invalid series/labels | Irrecoverable rejection |
| Receiver has data but lacks histograms | write relabel + protobuf flags | Filter/protocol support |
| Duplicate remote series from two replicas | External labels + HA dedup | Replica identity |
| `cluster` unchanged by external label | Label already present in source | External labels do not overwrite |
| Local query misses `cluster` | External label only on external path | Not automatically in local TSDB |
| Remote query empty despite sent metric rising | Wrong tenant/datasource/time range | Query/ingest gap |
| Sender OOMs after enabling RW | Queue/shards/series churn | RAM/cardinality |
| Data lost after long outage | WAL data aged out | No infinite buffer |
| Admin sees 2xx and assumes complete data | Backend query unverified | Need end-to-end canary |
| Token rotated but still 401 | File mount/reload not applied | Credential lifecycle |
| TLS CA error | CA chain/hostname | Do not disable verify |
| Metadata missing on receiver | Message version/metadata config | Protocol and backend capability |

## 33. remote_write Configuration Acceptance Checklist

- [ ] `remote_write.url` obtained from backend docs, matching ingest endpoint/path/tenant.
- [ ] Every destination has an identifying `name` for reading metrics/logs.
- [ ] `external_labels` such as `cluster,environment,replica` are stable, non-colliding, and consistent with source labels.
- [ ] Checked rule that **external labels are added only when the key is missing**.
- [ ] No dynamic/high-cardinality values used as external labels.
- [ ] `write_relabel_configs` placed properly after external labels, with keep/drop tests.
- [ ] No arbitrary `labeldrop` of cluster/replica-distinguishing labels.
- [ ] Checked v1/v2 protobuf and receiver support for metadata/native histograms/exemplars.
- [ ] Selected one appropriate auth method (Basic/Bearer/OAuth2/mTLS/SigV4/provider).
- [ ] Credentials mounted from secret store, never hardcoded in Git/logs.
- [ ] TLS CA/SAN/client certificates properly verified; verification not bypassed.
- [ ] Workload identity/tenant permissions have **least-privilege write** only.
- [ ] `promtool check config` PASSES on the deployed Prometheus binary.
- [ ] Sender successfully reloaded/applied the new configuration.
- [ ] Sender `/metrics` exposes remote storage metrics for the right destination.
- [ ] Pending/retries/failed/dropped/lag/shards have monitoring thresholds.
- [ ] Receiver actually received a canary series with accurate labels and timestamp.
- [ ] Remote query API tested separately, not just local Prometheus `/api/v1/query`.
- [ ] Grafana dashboards point to the right remote datasource when remote history is needed.
- [ ] Tested 401/403/404/415/429/5xx in lab or staging.
- [ ] Assessed outages > WAL window and data-loss policy.
- [ ] Capacity forecast, egress costs, and backend retention/replication policies documented.
- [ ] Rollback plan exists if auth/labels/protocol migration fails.
- [ ] Lab receiver or unauthenticated management APIs are never exposed on public networks.

## 34. Review Questions

**Q1.** Is `remote_write.url` the Grafana URL?

*Answer:* No. It must point to the endpoint accepting the Prometheus Remote Write protocol published by the backend.

**Q2.** Does `global.external_labels` automatically write into local TSDB?

*Answer:* Not automatically. They are added when communicating with external systems, including remote write, if the series does not already carry that key.

**Q3.** If a series already has `cluster=staging`, will external label `cluster=prod` overwrite it?

*Answer:* No. The existing label on the series is preserved.

**Q4.** Does `write_relabel_configs` run before or after external labels?

*Answer:* After external labels, immediately before outbound remote sending in the pipeline.

**Q5.** If `write_relabel_configs` drops a sample, is it deleted from local TSDB?

*Answer:* No; the filter applies only to the corresponding remote destination and does not alter locally ingested raw data.

**Q6.** Why shouldn't `user_id` be used as an external label?

*Answer:* Dynamic/high-cardinality labels cause series identity churn, raising sender RAM and backend cost.

**Q7.** Where should a Bearer token be configured?

*Answer:* `authorization.credentials_file` pointing to a secret-mounted file, paired with HTTPS and least-privilege write permissions.

**Q8.** Is Basic Auth safe over plaintext HTTP?

*Answer:* No. Basic only encodes credentials; TLS is required.

**Q9.** Can `basic_auth` and `oauth2` be used in the same `remote_write` entry?

*Answer:* No, per configuration mutual exclusion rules.

**Q10.** Is `protobuf_message=io.prometheus.write.v2.Request` always better?

*Answer:* Only when the receiver supports v2 and compatibility/headers/canary queries have been verified.

**Q11.** What does steadily rising `samples_pending` suggest?

*Answer:* Sender/receiver is falling behind or erroring; check lag, retries, shards, network, and backend capacity.

**Q12.** Does increasing `max_shards` always resolve 429?

*Answer:* No; it often worsens overload/quota throttling.

**Q13.** Does remote write buffer infinitely when the receiver is down?

*Answer:* No. The sender relies on a finite WAL; long outages can lose unsent samples.

**Q14.** Do two HA Prometheus replicas sending the same metrics automatically deduplicate?

*Answer:* Not by default. Proper replica labels and backend HA/dedup mechanisms are required.

**Q15.** Enabling remote write today automatically resends all 15 days of old blocks?

*Answer:* No. Standard remote write should not be treated as a historical TSDB backfill tool.

**Q16.** Is HTTP 2xx from the receiver enough to prove remote dashboards are complete?

*Answer:* No. You must query a canary via the remote backend to confirm ingest/labels/timestamps.

**Q17.** Why might a remote query return empty even when the sender sends samples successfully?

*Answer:* Wrong tenant/datasource/time range/labels, receiver query lag, or filter/protocol/ingest issues.

**Q18.** Does a tenant label replace permissions?

*Answer:* No. Tenant authorization must be enforced server-side based on identity/policy.

**Q19.** Which components should be backed up together to restore monitoring?

*Answer:* Alongside remote storage, back up TSDB/configs/rules/secrets/Alertmanager/Grafana per your defined DR scope.

**Q20.** What is the final acceptance criterion for a remote write migration?

*Answer:* Valid configuration, secure authentication, non-colliding labels, healthy sender lag/drop metrics, and **series queryable on remote with accurate timestamps/tenant**.

## 35. Summary

- `remote_write` is an **outbound path** shipping data from Prometheus WAL/queues to a backend supporting the Prometheus Remote Write protocol; the ingest URL differs from query endpoints and Grafana URLs.
- `global.external_labels` attaches source identity on external communication paths, **does not overwrite existing labels**, and does not automatically populate local TSDB with those labels.
- `write_relabel_configs` runs **after external labels**, enabling per-destination filtering without losing local raw samples; test carefully to avoid filtering out needed metrics.
- `basic_auth`, `authorization.credentials_file`, `oauth2`, `tls_config`/mTLS, and provider signing must match the backend without stacking mutually exclusive mechanisms.
- Secrets belong in secret stores/file mounts with TLS and least privilege; never place plaintext tokens in Git, logs, or URLs.
- Remote Write 1.0/2.0 use different Protobuf messages; switch `protobuf_message` only after the receiver actually supports it and a canary is queryable remotely.
- Queues/shards/retries only absorb short fluctuations; **there is no infinite WAL buffer**. Monitor pending, lag, failed/retried, shards, and throughput.
- HA replicas need labels and dedup policies **understood by the backend**; setting a replica label does not remove duplicates by itself.
- Remote retention and remote queries differ from local retention. To view long history in Grafana, use an appropriate query layer/datasource.
- Test end-to-end using a **canary series** and receiver queries, not just HTTP 200 or config status.
- Every rollout needs a protocol/auth/labels/cardinality checklist, rollback plan, egress security, and prolonged-outage scenario.

### Official Documentation

- [Prometheus — Configuration: remote_write, external_labels, HTTP auth, TLS](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): schema, `write_relabel_configs`, provider auth, queues, and protobuf.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, sharding, pending, queue memory, retries, and outages.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): payload, HTTP POST, Protobuf, and Snappy.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): `io.prometheus.write.v2.Request`, metadata, native histograms, headers, and response semantics.
- [Prometheus — HTTP API: Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver): `--web.enable-remote-write-receiver`, `/api/v1/write`, and receiver limits.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): external labels rules and stability notices.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): securing endpoints and credentials.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB retention/WAL, distinguishing local and remote.
- [Prometheus — Command line: prometheus](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): receiver flag and storage/runtime parameters.
- [Prometheus — Command line: promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config`.
