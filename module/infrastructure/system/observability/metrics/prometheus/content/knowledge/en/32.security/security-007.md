# Controlling Configuration Changes, Admin APIs, and Lifecycle APIs

## Learning Objectives and Safety Principles

In Prometheus, a small change to `scrape_configs`, `relabel_configs`, `rule_files`, or a remote-write URL can cause loss of monitoring, broken alerts, data exposure, or massive TSDB cost spikes. Beyond editing files, Prometheus provides HTTP endpoints for querying, status inspection, **reload/shutdown**, and—when explicitly enabled—**TSDB administration**. These permission sets should never be handed out to everyone merely because they need to view Grafana.

This lesson belongs to the **Security** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, where learners operate Prometheus across scraping/discovery, relabeling, PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. The focus is protecting the Prometheus *control plane* while maintaining an auditable and recoverable configuration change process.

After this lesson, learners will be able to:

1. Distinguish permissions to **read metrics/PromQL**, **edit configs/rules**, **reload/quit**, **snapshot/delete series**, and **control Pods/volumes**.
2. Describe Prometheus's trust model: anyone permitted to modify configuration or service discovery can strongly influence stored data and the scraper's network connections.
3. Explain `--web.enable-lifecycle` and `--web.enable-admin-api`, and why both are disabled by default.
4. List the exact HTTP endpoints and HTTP methods of the **Management API** and **TSDB Admin APIs**, without confusing them with status/query endpoints.
5. Understand that TLS/Basic Auth in Prometheus does not replace **per-role and per-path authorization**; granular authorization typically requires a proxy/gateway or equivalent protective infrastructure.
6. Design GitOps/review/CI, file write permissions, flag/Deployment/Helm modification controls, and least privilege.
7. Execute a **validate → approve → deploy → reload → verify → rollback** workflow with evidence while preserving alerting capability.
8. Control permissions in Kubernetes using RBAC, ServiceAccounts, NetworkPolicy, Operator CR selectors, and admission policies.
9. Identify risks from `bearerTokenFile`, `honor_labels`, relabeling, service discovery, and remote endpoints that can lead to secret leaks or metric identity spoofing.
10. Distinguish protecting query endpoints from overload versus protecting data-mutating endpoints.
11. Measure signals for failed reloads, config drift, TSDB admin exposure, and post-change scrape/rule errors.
12. Apply runbooks, read-only checks, safe labs, exercises with answers, and production checklists.

**Safety boundary:** Verification commands below are **read-only** by default. This lesson explains the effect of endpoints that can delete data or stop the process, **never instructing you to send destructive requests to a real Prometheus**. Enable write features only with approval, authentication/authorization, and an appropriate recovery plan.

## 1. Attack Surface of a Prometheus Server

### 1.1. More Than Port 9090 Matters

A Prometheus instance typically interacts with:

- **Main config file:** `--config.file` containing `scrape_configs`, `rule_files`, `alerting`, `remote_write`, `remote_read`, and runtime options.
- **Rule files:** recording/alerting rules that can alter dashboards, SLIs, notifications, and query CPU.
- **Command-line flags:** Server/Agent mode, storage path, enabling lifecycle/admin/receivers, query limits.
- **Service discovery:** Kubernetes API, file SD, Consul/EC2/cloud discovery... supplying target lists and metadata labels.
- **Targets/exporters:** HTTP(S) endpoints Prometheus initiates connections to, sometimes carrying credentials.
- **HTTP listener:** UI, PromQL/status APIs, management, and optionally admin/ingest APIs.
- **TSDB filesystem:** time-series data, WAL, snapshots, rule outputs, volume permissions.
- **Remote systems:** Alertmanager, remote-write storage, remote-read endpoints, Grafana.
- **Deployment controllers:** systemd, container runtimes, Helm/GitOps, Kubernetes Operator, and ServiceAccounts.

Protect each link separately, because an allowed change to **file SD** or a **ServiceMonitor** can still alter live targets even if the actor cannot edit `prometheus.yml` directly.

### 1.2. Trust Boundaries Diagram

~~~mermaid
flowchart LR
  U["Viewer / Grafana"] --> Q["Query gateway<br/>AuthN + AuthZ + limits"]
  Q --> P["Prometheus HTTP listener<br/>query / status"]
  PR["Approved config pipeline<br/>review + CI + GitOps"] --> F["Config, Rules, Flags"]
  F --> P
  I["Ops controller / reloader<br/>private access"] --> M["Lifecycle reload<br/>if explicitly enabled"]
  M --> P
  A["Restricted DB operator<br/>break-glass + approval"] --> D["TSDB Admin API<br/>normally OFF"]
  D --> P
  P --> E["Exporters / Discovery"]
  P --> T[("TSDB / WAL")]
  P --> R["Alertmanager / remote storage"]
~~~

A user permitted to **query** has no default reason to **reload**, **quit**, or **delete series**. A service needing to scrape `/metrics` has no default reason to call all of `/api/v1/query_range`. And a GitOps bot updating config does not necessarily need to read all secrets or delete PVCs.

### 1.3. Prometheus Security Model

The official documentation states a notable assumption: untrusted actors may view HTTP endpoints, logs, and time-series data, whereas anyone modifying command-line arguments/configs/rules/runtime is assumed to be **trusted**. Hence Prometheus **does not ship a complete built-in RBAC system** like "viewer A reads only job X, operator B can only call reload."

In multi-tenant or high-security environments, you must **place authentication, authorization, network restrictions, query limits, and data isolation in front of Prometheus**, or use a backend supporting explicit tenancy. Never treat an endpoint's HTTP 200 as a valid permissions check.

### 1.4. Least-Privilege Matrix

| Role | Typical Need | Should Not Be Granted Automatically |
|---|---|---|
| Dashboard viewer | Read-only PromQL for needed data via Grafana/gateway | Config writes, reload, admin delete, secret reads |
| SRE analyst | Inspect status/targets/rules and troubleshoot | TSDB deletion, SSH/root, unreviewed flag edits |
| Observability developer | Propose scrape/rule changes via PR | Direct push to production, writing mounted configs |
| GitOps/controller identity | Apply approved config manifests | Deleting PVCs, reading unrelated secrets, opening public APIs |
| Reload automation | Trigger reload on one instance per policy | Calling quit, `delete_series`, or bypassing GitOps |
| Database maintainer | Snapshot/restore per change ticket | Permanent Admin API exposure to all developers |
| Security/auditor | Read audit trails, review permissions and config diffs | Plaintext credential access or mutation rights |
| Break-glass operator | Time-bounded elevated rights, logged | Permanent unlogged admin access |

These rows are **separation-of-duties patterns**, not built-in Prometheus RBAC roles. Reverse proxies and Kubernetes RBAC enforce the actual permission contract depending on infrastructure.

## 2. Map of HTTP Endpoints and Risk Levels

### 2.1. Grouping by Actual Effect

| Group | Typical Endpoints | Methods | Characteristics | Condition |
|---|---|---|---|---|
| Health | `/-/healthy` | GET, HEAD | Health endpoint only; does not confirm healthy scrapes | Normally available |
| Readiness | `/-/ready` | GET, HEAD | 200 when ready to serve queries | Normally available |
| Query | `/api/v1/query`, `/api/v1/query_range` | GET/POST | Reads time series; carries load/data-leak risks | Normally available |
| Discovery/status | `/api/v1/targets`, `/api/v1/status/config`, `/api/v1/status/flags` | GET | Reads config/flags/targets; contains sensitive metadata | Normally available |
| Rules/alerts | `/api/v1/rules`, `/api/v1/alerts` | GET | Reads rule/alert state, does not modify rule files | Normally available |
| Lifecycle | `/-/reload` | POST, PUT | Reloads config and rule files | `--web.enable-lifecycle` |
| Lifecycle | `/-/quit` | POST, PUT | Gracefully shuts down server | `--web.enable-lifecycle` |
| TSDB Admin | `/api/v1/admin/tsdb/snapshot` | POST, PUT | Creates snapshot on TSDB disk | `--web.enable-admin-api` |
| TSDB Admin | `/api/v1/admin/tsdb/delete_series` | POST, PUT | Marks selected samples for deletion | `--web.enable-admin-api` |
| TSDB Admin | `/api/v1/admin/tsdb/clean_tombstones` | POST, PUT | Cleans tombstones/deleted data | `--web.enable-admin-api` |
| Ingestion | `/api/v1/write` | POST | Receives Remote Write in PRW format | `--web.enable-remote-write-receiver` |
| Ingestion | `/api/v1/otlp/v1/metrics` | POST | Receives OTLP metrics | `--web.enable-otlp-receiver` |

**Read/query does not mean harmless:** users with broad query access can view labels holding topology/customer names or run CPU/RAM-heavy PromQL. **Ingest does not mean admin:** ingest APIs receive samples, hold **data-writing** power, and need separate network/tenant/throughput policies.

### 2.2. Health and Readiness Are Not Proof of Authorization

`GET /-/healthy` always returns 200 per the Management API contract; this **does not prove** Prometheus loaded new rules, targets are UP, or Grafana has accurate data.

`GET /-/ready` returns 200 when Prometheus is ready to answer queries, yet **does not prove** remote write is succeeding or rule evaluations pass. Both endpoints are commonly needed by infrastructure health probes; avoid exposing the entire API to the Internet just for a load balancer readiness check.

### 2.3. Query Requests Can Use POST While Still Being Reads

`/api/v1/query` and `query_range` accept HTTP POST to avoid long URLs, yet they remain **queries**, not data-modifying actions. Never write a naive WAF rule like "block all POSTs" thinking admin APIs are fully protected; enforce **exact route allowlists and HTTP methods** with caller authorization.

### 2.4. Distinguishing Independent Flags

~~~text
--web.enable-lifecycle
  Enables HTTP reload and HTTP quit.

--web.enable-admin-api
  Enables TSDB administrative APIs.

--web.enable-remote-write-receiver
  Receives Prometheus Remote Write samples.

--web.enable-otlp-receiver
  Receives OTLP metrics.

--web.config.file=web.yml
  Loads web server TLS/auth config.
~~~

Enabling one flag **does not automatically enable** the others. Receivers open additional data-submission surfaces rather than acting as authorization mechanisms.

Per current command-line documentation, lifecycle/admin/remote-write-receiver/OTLP-receiver all **default to false**. Verify running flags/versions via `prometheus --version` and `/api/v1/status/flags`, because charts/Operators may generate command lines different from what administrators think is configured.

## 3. Lifecycle APIs: `reload` and `quit`

### 3.1. How Does Reload Work?

Prometheus Server supports:

~~~text
POST /-/reload
PUT  /-/reload
~~~

when started with `--web.enable-lifecycle`. Reload makes Prometheus reread **the main config file and rule files**, validate them, and apply valid changes without restarting the process.

An alternative on Unix-signal-supporting OSes is sending **`SIGHUP`** to the process. This avoids opening HTTP lifecycle endpoints, though the signal sender must hold permissions to control that process/container.

If the config file is invalid, Prometheus **does not apply** the broken config; however, this **does not guarantee a syntactically valid yet semantically wrong change is blocked**. For instance, valid YAML in `relabel_configs` that drops every target will still be applied.

### 3.2. Quit Has Far Greater Impact Than a Convenient Restart

~~~text
POST /-/quit
PUT  /-/quit
~~~

when lifecycle is enabled triggers Prometheus **graceful shutdown**. It is not a "pause queries" button and must never be accessible to dashboard viewers or public endpoints. If orchestration has a restart policy, the process may restart, yet it can interrupt queries, WAL recovery/replay, and alerts.

**Never test `/-/quit` in production just to see if the endpoint is open.** Verify flags/route policies/authorization using non-state-changing checks.

### 3.3. Reload and Restart Are Not Equivalent

| Change Type | Is Reload Usually Enough? | Notes |
|---|---|---|
| Add/edit `scrape_configs` | Yes | Verify targets and samples afterward |
| Add/edit `rule_files` or rule contents | Yes | Verify rules/evaluations/alerts |
| Edit `remote_write`, `alerting` in main config | Usually yes | Verify queues/connections/label changes |
| Change CLI flag `--web.enable-admin-api` | No | Requires updating process args/deploy and restarting via controller |
| Change `--web.listen-address` | No | Requires updating listener/startup flags |
| Change storage path, server/agent mode | No | Requires restart and separate migration plan |
| Edit `web.yml` in `--web.config.file` | Server web config is read per HTTP request per docs | TLS/Basic Auth changes differ from main config reloads |
| Update Secret/ConfigMap in Kubernetes | Depends on volume/update/reloader | Updating a file on disk does not mean Prometheus reloaded |

Specifically, **web TLS/Basic Auth files and main Prometheus config files have distinct reload lifecycles**. Do not treat one "reloaded" event as proof that all configuration sources updated cleanly.

### 3.4. Why Never Expose HTTP Lifecycle to Public Ingress?

If the route can be called illicitly, a single `/-/quit` request shuts down the process and can cause an outage. `/-/reload` is also risky: an attacker needs no file write access to trigger pending config changes or spam continuous reloads to disrupt automation.

A safer design:

- Keep listeners on loopback/internal networks where appropriate, or route through an authenticated proxy enforcing per-path authorization.
- **Never publish** `/-/reload` and `/-/quit` on the Grafana/viewer Ingress.
- Use process signals/narrowly scoped internal reloaders or a dedicated private admin gateway.
- Log who requested reload, the applied config commit/hash, request/response, and reload outcome.
- Protect **direct access paths to Pod:9090** so the proxy cannot be bypassed.

### 3.5. HTTP 2xx Does Not Guarantee SLIs Are Met

A successful reload response does not verify target lists, PromQL queries, or alerts are right. After reloading, inspect **loaded config**, reload success metrics, target health, and rule evaluations. A syntactically valid config change that drops a critical `job` is a real operational outage even though the HTTP call succeeded.

## 4. TSDB Admin API: Data and Storage Load Risks

### 4.1. Admin API Is Off by Default

`--web.enable-admin-api` opens TSDB administrative endpoints. Per Prometheus docs, it is **disabled by default**. Their nature **differs from** query/status APIs: they can generate large files or delete ingested data.

Never enable admin just to query metric names, inspect `/api/v1/status/tsdb`, or read rules—those observability tasks do not require `--web.enable-admin-api`.

### 4.2. Snapshot

~~~text
POST /api/v1/admin/tsdb/snapshot
PUT  /api/v1/admin/tsdb/snapshot

Optional: skip_head=<true|false>
~~~

Snapshot creates a directory under `<data-dir>/snapshots/…`. When `skip_head` is enabled, uncompacted data in the head block may **not be included in the snapshot**. Snapshot only creates a local point-in-time copy; it **does not ship data to an independent backup location**, and snapshots can contain sensitive time series/labels.

Risks if anyone can invoke it:

- Disk space bloat and IO pressure.
- Accumulating snapshots without retention/cleanup.
- Saving sensitive data in directories with wrong file permissions.
- Mistaking "snapshot API succeeded" for "a backup restorable in another failure domain."

Proper process: ticket, disk size estimate, quota/headroom, backup storage governance, access permissions, lifecycle, and restore testing, rather than treating snapshot as harmless.

### 4.3. Delete Series

~~~text
POST /api/v1/admin/tsdb/delete_series
PUT  /api/v1/admin/tsdb/delete_series

Required: match[]=<series_selector>
Optional: start=<timestamp>, end=<timestamp>
~~~

This endpoint marks selected samples for deletion across a time range; it can cause **loss of historical data used for investigations/SLOs/billing**, not mere "cache clearing."

API docs note that omitting `start`/`end` can scope deletion to **all time** for matching series. That is why it requires **extra approvals, explicit narrow ranges, series count checks, and backups**, never an open delete button for everyday users.

**This lesson provides no curl command to execute `delete_series`.** It should be run only by TSDB owners following an approved destructive runbook after verifying selectors/ranges in a test environment.

### 4.4. Clean Tombstones

~~~text
POST /api/v1/admin/tsdb/clean_tombstones
PUT  /api/v1/admin/tsdb/clean_tombstones
~~~

After deleting series, Prometheus may retain data on disk and tombstones until compaction. Clean tombstones requests removal of marked data and cleanup of tombstones, which can consume IO and affect processing/retention.

Do not run it merely because disk usage rose without understanding tombstones and compaction; this process **does not replace backup/restore** and cannot rescue mistakenly deleted data.

### 4.5. The Admin API Is Not a User-Management API

The Prometheus TSDB Admin API **contains no functions** to "add viewer," "assign read-only role," "edit scrape job," or "change Grafana permissions." It is a **database** operations API, distinct from Kubernetes RBAC, GitOps, or gateway authorization.

### 4.6. Blast Radius Matrix

| Action | Scope of Change | Primary Risk |
|---|---|---|
| Query/status | No direct TSDB write | Data leak, query CPU/RAM DoS |
| Reload | Updates reloadable scrape/rules/runtime config | Lost targets, rules, remote pipelines |
| Quit | Stops process | Availability/alerts gap |
| Snapshot | Creates local data copy | Disk exhaustion, data exposure |
| Delete series | Marks samples deleted by selector/time | Loss of data/SLIs/audit trail |
| Clean tombstones | Purges deleted data | IO load, reduced ability to recover data |
| Modify main config file | Alters behavior upon reload/restart | Entire scrape/network/credentials config |
| Modify startup flags/Pod spec | Alters API exposure/mode/storage | Unintended admin/lifecycle/receiver exposure |
| Modify TSDB/PVC files | Directly alters local data | Corruption, data loss, difficult recovery |

**Conclusion:** Permission to modify flags, call admin HTTP APIs, and directly write PVs **are all high-privilege permissions** that must be separated from ordinary query access.

## 5. Configuration Edit Permission Is Permission to Alter the Monitoring System

### 5.1. File Write Permission Differs from Reload Permission

Someone permitted only to call `/-/reload` without file write permission does not directly control config contents. However, if someone else can write `prometheus.yml`/`rule_files` outside GitOps, the next reload or restart applies unreviewed configuration.

Similarly, permission to edit `--web.enable-admin-api` in startup args/systemd units/Helm values can **open** data-deleting APIs even if the admin API is currently off.

Protect all mutable surfaces:

1. Config/rules repos, Docker images, Helm values/Operator CRs.
2. CI/CD/GitOps pipelines and approval rules.
3. Main `--config.file`, rule files, web config, secret files.
4. File SD, cloud tags, or Kubernetes labels/ServiceMonitors driving discovery.
5. Command-line flags, process units/services, and container/Pod arguments.
6. TSDB/WAL volumes, snapshots, secret mounts, and backup destinations.
7. Proxy, Ingress, Service, and NetworkPolicy routes/policies.
8. Receiver/remote-storage/Alertmanager endpoints and credentials.

### 5.2. Scrape Configs Can Alter Network Reach and Data Scope

A `scrape_config` causes Prometheus to send HTTP(S) GET requests to new targets. With overly broad auth/proxy credentials, or if an author can pick arbitrary targets, credentials risk being sent to untrusted endpoints. A mispointed `remote_write` can ship metrics outside allowed boundaries.

A YAML-valid `relabel_configs` can strip series-distinguishing labels; a valid `rule_files` edit can silence alerts via wrong selectors or trigger expensive queries. Therefore **`promtool` syntax PASS does not equal security policy PASS**.

### 5.3. Host and Container File Permissions

Reference layout:

~~~text
/etc/prometheus/prometheus.yml     readable by Prometheus, writable only by config deployer
/etc/prometheus/rules/             readable by Prometheus, contents managed by CI/CD
/etc/prometheus/web.yml            readable only by process and auth admin
/etc/prometheus/credentials/        least-privilege secrets
/var/lib/prometheus/               TSDB writable by Prometheus, separate from config
~~~

Where possible, mount config/rules **read-only** into containers, keeping TSDB PVCs separately writable. Never mount the host filesystem or cluster-wide root secrets into Prometheus just for one scrape target. In Kubernetes, write permissions also depend on controllers/PVCs/Secret updates; `chmod` inside a container does not stop someone permitted to edit the Pod spec or mount another `hostPath`.

### 5.4. File SD and Kubernetes Label Writers Also Control Targets

Example:

~~~yaml
scrape_configs:
  - job_name: edge-nodes
    file_sd_configs:
      - files:
          - /etc/prometheus/discovery/edge-nodes.json
~~~

Whoever edits `edge-nodes.json` can add/remove targets without touching `prometheus.yml`. Likewise, Kubernetes/cloud Service Discovery can read labels/tags managed by another team. Relabel rules promoting metadata into target labels must be treated as **part of the security boundary**.

Do not grant broad file-SD or resource-selector edit rights to untrusted actors when Prometheus carries credentials while scraping or exporting data.

### 5.5. Rule Files Need Semantic Review

Example:

~~~yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout-api"} == 0
        for: 2m
~~~

Changing the `job` selector to a nonexistent name stays syntactically valid yet prevents the alert from firing. Changing `for` or recording rule expressions can introduce false positives/negatives and skew SLIs.

Changes to `rule_files` need approval from alert/SLO owners, not merely anyone with file-edit rights.

## 6. GitOps/CI and Change-Approval Controls

### 6.1. Recommended Flow

~~~mermaid
flowchart LR
  D["PR + change ticket"] --> V["Validate syntax + rule tests"]
  V --> S["Review semantics + security"]
  S --> T["Staging/canary"]
  T --> A["Approved merge"]
  A --> C["CD/GitOps deploy"]
  C --> R["Controlled reload/rollout"]
  R --> O["Runtime checks + audit"]
~~~

Review gates include:

- Are new jobs/targets/namespaces on the allowlist?
- Are `scrape_interval`, `sample_limit`, `target_limit`, and `label_limit` reasonable?
- Does it strip `cluster`/`instance`/tenant labels or enable `honor_labels` outside policy?
- Does it alter credentials, TLS verification, proxy URLs, or remote write/read destinations?
- Do `rule_files` affect alerts, SLIs, or query cardinality?
- Does it enable `--web.enable-admin-api`/`--web.enable-lifecycle`/ingest receivers outside approved decisions?
- Are config/rule reviewers independent from authors in high-risk environments?

### 6.2. Official Validation

~~~bash
promtool check config prometheus.yml
promtool check rules /etc/prometheus/rules/availability.yml
~~~

`promtool check config` validates YAML and referenced files depending on mode; `promtool check rules` validates rule syntax. `promtool test rules` unit-tests expression outputs against synthetic samples. Use a `promtool` version matching the deployed Server.

CI hosts may lack runtime secret/rule mount paths; construct an appropriate verification environment rather than silently ignoring all file references just to "PASS."

### 6.3. Auditable Reviews

A PR/change ticket should record:

| Item | Evidence to Retain |
|---|---|
| Owners | Author, reviewer, approver |
| Objective | Specific SLO/incident/target/rule |
| Diff | Config/rule/flag/image/version and labels |
| Blast radius | Jobs, namespaces, tenants, remote endpoints |
| Capacity | Estimated samples/s, series churn, query cost |
| Secret impact | New Secret refs, read/write permissions, TLS |
| Validation | `promtool`, rule tests, staging canary |
| Rollback | Last-known-good artifact and how to reload it |
| Runtime | Commit ID, loaded config, reload status, UTC time |

CI identities only need repo read and test permissions, never `cluster-admin`. CD/GitOps identities should be scoped narrowly to target namespaces/resource types; never use static human root tokens. Branch protection/`CODEOWNERS` and bypass restrictions prevent overriding policies with the same permissions meant to enforce reviews.

### 6.4. Never Edit Directly Inside a Pod and Reload

Editing container files via `kubectl exec` typically:

- Leaves no Git/audit trail.
- Gets overwritten on Pod restart/GitOps reconciliation.
- Updates only one replica, causing config drift across HA pairs.
- Bypasses CI/rule tests and secret scanning.

If break-glass intervention is required, enforce approval/logging, scope, and expiration; after the incident, reconcile the verified fix back into source-of-truth and resync all replicas.

### 6.5. HA Rollouts Avoid Simultaneous Disruption

Updating flags or storage paths normally requires restarts rather than reloads. With two Prometheus replicas, use rollout strategies preserving N-1 capacity; never let both replicas reload a broken file or restart together during an incident.

A syntactically valid reload that drops targets affects both replicas simultaneously if pushed together by the pipeline. Canarying and baseline raw metrics/rules mitigate correlated failures.

## 7. Safe Reload/Rollout and Rollback Process

### 7.1. Five States to Distinguish

~~~text
A. Commit/PR approved
B. Artifact rendered + Secret references valid
C. Actual file present on Pod/VM
D. Prometheus loaded new file after reload/restart
E. Targets/rules/query/remote pipelines pass acceptance criteria
~~~

A does not imply C; C does not imply D; D does not imply E. A chart displaying historical data does not prove the new file is producing fresh metrics accurately.

### 7.2. Standard Sequence

1. **Capture baseline:** job/target counts, alert states, `remote_write` queues, PromQL canaries, `prometheus_config_last_reload_successful`.
2. **Review diff:** jobs, labels, intervals, relabeling, rule expressions, credentials, URLs, flags.
3. **Validate:** `promtool check config`, `promtool check rules`, rule unit tests.
4. **Canary/staging:** test on one replica or small-blast-radius slice with proper authorization.
5. **Deliver file to runtime:** use ConfigMap/Secret revisions or atomic write/rename so half-written files are never read.
6. **Reload via approved channel:** `SIGHUP` from internal controller or private HTTP reloader when lifecycle is enabled and route-protected.
7. **Readback:** compare `/api/v1/status/config` with desired config and `/status/flags` with command-line flags.
8. **Behavior checks:** `/targets`, raw `up`, business metrics, rule groups, alerts, `remote_write` health.
9. **Rollback:** on failure, revert to last-known-good artifact, reload/roll out via approved channel, and re-verify.
10. **Audit:** record commit hash, approver, UTC timestamp, instance IDs, outcome, and follow-ups.

### 7.3. Failed Reload Does Not Erase the Bad File

Prometheus docs confirm a malformed new config **is not applied**. However, the bad file may remain on the filesystem and **cause the next restart to fail to boot**. Never rely on the running instance still serving queries to assume the pipeline is safe.

When reload fails:

- Do not kill the still-scraping/querying instance without a plan.
- Inspect logs/reload metrics and file/Secret/rule read permissions.
- Compare the on-disk file with `/api/v1/status/config` on the running instance.
- Restore the reviewed version, then revalidate/reload.
- Confirm active targets/rules have not drifted.
- If one of two HA replicas loaded a different config, plan bringing both to the same version.

### 7.4. Syntactically Valid Config Can Still Drop Metrics

A `metric_relabel_configs` like this is a **do-not-apply example**:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: '.*'
    action: drop
~~~

It drops all scraped application metrics while `up`—a Prometheus-generated self-metric—still exists. Therefore after reload, do not check only `up==1`; query **expected business metrics** and post-metric-relabel sample counts.

### 7.5. Reload Self-Metrics

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

`successful == 1` only reflects that config reloading succeeded technically; it **does not prove the intended commit was loaded** or that rules are semantically right. Compare the timestamp against the deploy window; an old timestamp with `successful=1` means the instance never reloaded as planned.

On Prometheus versions with different metric names or added labels, verify against live `/metrics` rather than assuming examples are live production telemetry.

### 7.6. Rollback Does Not Backfill Missing Data

If a job was dropped for 10 minutes before rollback, Prometheus does not synthesize unscraped samples. If an alerting rule was broken and reverted, missed notifications do not fire retroactively on the old timeline. Include this in post-change reviews and RPO/RTO analysis, not just checking current UP status.

## 8. TLS and Basic Auth: Configuring Prometheus HTTP Protection

### 8.1. Native Protection Layer, Not Granular RBAC

Prometheus supports TLS and HTTP Basic Authentication via `--web.config.file`. Per HTTPS/Authentication docs, web config is read on **every HTTP request** to pick up file/certificate updates without reloading main Prometheus config.

Sample `web.yml`:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key

basic_auth_users:
  ops: "<bcrypt_hash_from_secret_manager>"
~~~

`<bcrypt_hash_from_secret_manager>` is a placeholder—**not a valid bcrypt hash**—and the file cannot run until real certs/keys/hashes are provisioned in the lab. Never commit plaintext passwords. Only the process and needed controllers may read private keys and auth hashes.

Startup flags:

~~~bash
./prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml \
  --web.listen-address=127.0.0.1:9090
~~~

With `web.yml` TLS above, clients must use `https://127.0.0.1:9090` with valid hostname/certificate trust. `127.0.0.1` restricts the listener to the same network namespace; in Kubernetes, other Pods cannot reach that loopback directly. Use an appropriate topology/proxy and **never set `insecureSkipVerify`** just to test production.

### 8.2. Prometheus Basic Auth Does Not Split Roles by Endpoint

Per the official schema, users in `basic_auth_users` gain access to the **web server**. It does not separate a `viewer` restricted to `/api/v1/query` from an `operator` allowed `/-/quit`. If lifecycle/admin flags are enabled and a user holds server credentials, Basic Auth **provides no per-path separation**.

Therefore:

- Use native TLS/Basic Auth as an HTTP identity/network defense layer, never claiming it suffices as RBAC for all roles.
- To separate read-only vs. lifecycle/admin roles, deploy a **per-path/per-method authenticating and authorizing gateway/proxy** in front of the endpoint.
- Block direct access to the Prometheus backend outside the gateway, otherwise users can bypass policy.
- Never share one Basic Auth password between the Grafana datasource and emergency DB operators.

### 8.3. TLS Is Only Meaningful When the Server Is Verified

Basic Auth over plaintext HTTP exposes credentials on untrusted networks. TLS requires valid certificates, accurate hostnames, trusted CAs, and protected private keys.

Items to review:

- TLS termination at the gateway and encrypting **gateway → backend** across untrusted hops.
- Certificate rotation/expiry monitoring.
- Client credentials and machine-to-machine identities.
- HTTP→HTTPS redirects and domain HSTS per policy; never enable HSTS across all subdomains without review.
- NetworkPolicies/firewalls and listener bind addresses.
- Never place passwords in CLI arguments, shell history, dashboards, URLs, or logs.

Using mTLS/SSO/OIDC for authorization typically requires an appropriate **reverse proxy/identity provider**; never assume every Prometheus version natively supports OIDC role mapping.

### 8.4. Safe Authentication Verification

Use `HEAD` or `GET` on **read-only routes** in a lab environment:

~~~bash
# Expect 401/403 if lacking identity required by gateway/native auth
curl -I 'https://prometheus.example.invalid/-/ready'

# Only when authorized with valid host/cert; enter password interactively
curl -u readonly 'https://prometheus.example.invalid/api/v1/status/buildinfo'
~~~

`prometheus.example.invalid` is a hypothetical name, not a real endpoint. Never pass passwords inline via `curl -u user:password` on shared hosts where history/process listings leak them. HTTP 401 for unauthenticated requests is one signal, yet you must test policies **per role** and check for bypass paths.

### 8.5. Do Not Confuse CORS, TLS, and Authentication

`--web.cors.origin` is a CORS policy for certain browser interactions—not a network ACL, token authentication, or RBAC. Blocking an origin does not stop `curl` from another host or direct requests from backend services.

TLS authenticates/encrypts the channel as configured, yet does not stop an authenticated caller from invoking `/-/quit`. **Action-level authorization** still needs its own policy.

## 9. Gateway/Proxy: Route and Method Authorization

### 9.1. Three Planes to Keep Distinct

~~~mermaid
flowchart TB
  V["Grafana / viewer"] --> Q["Read-only Query Gateway"]
  O["Controller / reloader"] --> L["Private Lifecycle Access"]
  A["Break-glass DBA"] --> D["Private TSDB Admin Access"]
  Q --> P["Prometheus Server"]
  L --> P
  D --> P
  P --> T[("TSDB")]
~~~

A sound setup **never publishes the same origin/backend paths to every role**. The read-only gateway permits only needed endpoints; lifecycle stays on a private network; the admin API stays OFF except via a protected path during approved maintenance windows.

### 9.2. Conceptual Policy Matrix Example

| Identity | Read Query API | Read Status/Targets | Reload | Quit | TSDB Admin |
|---|---|---|---|---|---|
| Grafana datasource | Allowed by tenant/data scope | Only if needed | Deny | Deny | Deny |
| Direct viewer | Allowed with limits | Restricted | Deny | Deny | Deny |
| SRE diagnostics | Yes, with limits | Yes | Separate procedure | Deny | Deny |
| Reload automation | Not needed | Health check if needed | Allowed with logging | Deny | Deny |
| Break-glass DB operator | Yes if needed | Yes | Only if authorized | Separate procedure | Maintenance-only with logging |

This is a **policy design table**, not a config enforced natively by Prometheus. Path/method blocking must be implemented and tested in a suitable gateway (Ingress/Envoy/NGINX/auth proxy/service mesh), not merely written in docs.

### 9.3. Allowlists Beat Simple Blacklists

A reverse proxy blacklisting only `/api/v1/admin/tsdb/delete_series` can miss `/clean_tombstones`, `/snapshot`, `/-/quit`, or new endpoints added on upgrades. For viewers, **allowlist required routes**, restrict HTTP methods, and deny all other routes by default.

Watch out for:

- URL normalization and encoded paths being interpreted consistently between proxy and backend.
- If Prometheus runs behind `--web.external-url`/`--web.route-prefix`, verify actual paths; never assume path rewrites match blindly.
- Never rely on a WAF matching the keyword "admin" in query strings.
- Protect direct Pod IP/NodePort/port-forward/Service/Ingress alongside the main proxy path.
- Enforce policies across all supported HTTP methods/verbs; lifecycle/admin accept **POST and PUT** per current docs.
- Do not expose `/debug/pprof` and introspection routes broadly just because Grafana queries work; verify actual paths per version.

### 9.4. Rate Limits and Query Budgets

A read-only query user can still run wide-range/high-series PromQL that saturates CPU/RAM or scans sensitive data. Enforce:

- Per-identity query rate/concurrency/time-range limits at the gateway where supported.
- Backend `--query.timeout`, `--query.max-concurrency`, and `--query.max-samples` per actual flags.
- Evaluation budgets/limits and performance tests for alerting/recording rules.
- Grafana datasource permissions and tenant data isolation.
- HTTP connection limits/request-body limits and minimal metadata logging.
- Query canaries and monitoring for HTTP 429/5xx/latency.
- Never allow uncontrolled logging of secrets or raw PII-bearing query results.

**The Query API is not the destructive TSDB Admin API**, yet overly broad query access remains both a **data security and availability** issue.

### 9.5. Preventing Bypasses Matters More Than Hiding Endpoints

If the proxy denies `/-/quit` while the Pod/Service remains directly reachable from user namespaces, the policy has no real force. Use NetworkPolicy, firewalls, private listeners, service mesh authorization, or RBAC restrictions on `kubectl port-forward`/`pods/exec` to eliminate bypasses.

Never treat an "undocumented URL" as security. Routes can be scanned/guessed or read from public docs, so rely on identity + authorization + network isolation.

## 10. Kubernetes: RBAC and NetworkPolicy Protecting the Control Plane

### 10.1. Kubernetes RBAC Differs from Prometheus HTTP Authorization

**Kubernetes RBAC** controls who can create/modify `ConfigMap`, `Secret`, `Prometheus` CR, `ServiceMonitor`/`PodMonitor`, `PrometheusRule`, `StatefulSet`, and `Ingress`. **Prometheus HTTP authorization** controls who can query, reload, quit, or call Admin APIs on the running server.

Neither replaces the other:

- Lacking `patch ConfigMap` does not prove someone cannot call HTTP `/-/reload` if that endpoint is exposed.
- Lacking a Basic Auth password does not prevent someone from changing Pod args if they hold `patch` on the corresponding Kubernetes resource.
- `pods/exec` and `pods/portforward` permissions can grant access to the process HTTP/files from inside the cluster, bypassing Ingress policies if poorly controlled.
- Someone modifying `ServiceMonitor` can change scrape targets without ever writing `prometheus.yml`.

### 10.2. Sensitive Permissions Matrix

| Kubernetes Resource/Action | Potential Blast Radius |
|---|---|
| `get/list` Prometheus CR/ConfigMaps | Reads targets, flags, paths, topology |
| `patch/update` ConfigMaps/Secrets | Alters loaded config/rules/credentials |
| `patch/update` Prometheus CR/HelmRelease | Alters selectors, flags, volumes, web API exposure |
| `create/update` ServiceMonitor/PodMonitor | Adds targets, outbound auth, relabelings |
| `create/update` PrometheusRule | Alters alert/recording outputs |
| `patch/update` StatefulSet/Pod | Alters image, args, ServiceAccount, or mounts |
| `create` `pods/exec`/`portforward` | Can bypass certain network/gateway boundaries |
| `get/list` Secrets | Reads credentials if overly broad |
| `delete` PVC or Pods | Data loss/availability impact |
| `patch` NetworkPolicies/Ingress/Services | Opens ports/bypasses policies or breaks scrapes |

Actual exploitability depends on admission controllers, PodSecurity, namespace scope, controllers, and network enforcement; this table is a **permission assessment guide**, not proof that one isolated permission always suffices.

### 10.3. Safely Querying Permissions with `kubectl auth can-i`

With a hypothetical identity:

~~~bash
kubectl auth can-i patch prometheuses.monitoring.coreos.com \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i update configmaps \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i create pods/exec \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i get secrets \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer
~~~

These are **read-only checks** sent to the API authorization endpoint. The caller needs `--as` impersonate permission; receiving `Forbidden` for lacking impersonation must not be misread as the target service account being denied. Substitute real ServiceAccount names for your environment.

### 10.4. Prometheus's ServiceAccount Should Be Minimal

Prometheus Server normally needs `get/list/watch` for Kubernetes SD: Services, Pods, Endpoints/EndpointSlices, Namespaces, and Nodes depending on jobs and scope. It does not normally need to create ClusterRoleBindings, update Deployments, or read all cluster Secrets.

Review `automountServiceAccountToken` and credential injection per requirements: disabling token mounting when Kubernetes SD relies on it stops target discovery. Never apply rigid rules without verifying the active identity mechanism.

### 10.5. Protecting Network Paths and Direct Access

~~~mermaid
flowchart TB
  G["Grafana/viewer"] --> GW["AuthN+AuthZ Query Gateway"]
  GW --> S["Prometheus Service"]
  R["Private config reloader"] --> S
  S --> P["Prometheus Pod :9090"]
  P --> T["Approved exporters"]
  P --> A["Alertmanager/remote store"]
  X["Untrusted namespace"] -. "deny direct access" .-> P
~~~

Design checklist:

- Never expose `:9090` via a public `NodePort`/`LoadBalancer` in sensitive environments.
- Query gateway opens only required paths/methods.
- NetworkPolicy restricts ingress into Prometheus Pods to gateway/reloader/health probes.
- Egress reaches only necessary exporters/discovery/Alertmanager/remote systems.
- Restrict RBAC for `pods/portforward`/`pods/exec`.
- Verify the CNI actually **enforces** NetworkPolicy; the object existing is insufficient proof.
- Ensure gateway and reloader are themselves HA and monitored as needed.

### 10.6. Do Not Break Health Probes When Locking Down HTTP

If TLS/Basic Auth changes block kubelet from calling `/-/healthy` or `/-/ready`, Pods enter restart loops or get pulled from Services. Design an internal health route/listener or matching auth, **never opening the entire public API** to fix readiness. Check liveness/readiness on both HA replicas after rollout.

## 11. Prometheus Operator: Protecting CRDs and Monitor Selectors

### 11.1. Operator Controls Admin Exposure

In the `Prometheus` CR, `enableAdminAPI` exists:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  enableAdminAPI: false
~~~

This is an illustrative snippet only. In production, verify the actual CRD schema, Operator/Prometheus version, rendered Helm chart, and Pod args to confirm the **admin API is truly off**.

Anyone permitted to alter `enableAdminAPI` or Pod flags holds **privileged deployment control**. Never equate it with dashboard creation permissions.

### 11.2. Guarding Filesystem Credentials Referenced by Monitors

The Prometheus Operator API warns that `bearerTokenFile` in ServiceMonitor/PodMonitor/Probe can let anyone permitted to edit Monitors reference arbitrary files on Prometheus's filesystem and transmit tokens to untrusted targets.

A hardening option (depending on CRD version):

~~~yaml
spec:
  arbitraryFSAccessThroughSMs:
    deny: true
~~~

When supported, `deny: true` restricts arbitrary file references inside Monitors. Use scoped Secret references instead of uncontrolled file paths; never let tenants mount/read monitoring-plane secrets merely because they own a scrape endpoint.

### 11.3. Preventing Target Identity Spoofing

An untrusted exporter can emit `job` and `instance` labels to impersonate another source if colliding labels are honored. `honor_labels: true` changes conflict precedence.

Operator offers `overrideHonorLabels` (depending on schema/version) to force `honor_labels: false` on Monitor-derived targets:

~~~yaml
spec:
  overrideHonorLabels: true
~~~

Review label relabeling, service discovery, and `external_labels` together; a single flag does not replace data isolation, RBAC, and exporter ownership.

### 11.4. Limiting Cross-Namespace Scope

Operator provides `ignoreNamespaceSelectors` to restrict Monitors to discovering targets only in the Monitor's own namespace, per the API reference:

~~~yaml
spec:
  ignoreNamespaceSelectors: true
~~~

Changing this field can cause centralized Monitors in `monitoring` **to lose targets in other namespaces** if they relied on `namespaceSelector.matchNames`/`any`. Enable only after inventorying cross-namespace targets and testing in staging.

### 11.5. Label Selectors Are Not ACLs

If a Prometheus CR selects all Monitors via `serviceMonitorSelector: {}` and `serviceMonitorNamespaceSelector: {}`, any team permitted to create Monitors in matching namespaces can add unintended targets unless restricted by policy.

Protect with:

- Kubernetes RBAC and admission policies for Monitor/Prometheus CRs.
- Namespace scoping and governed ownership labels.
- Restricting `namespaceSelector.any` and secret references.
- Enabling `arbitraryFSAccessThroughSMs.deny` where supported.
- Testing generated scrape configs, target inventories, and sample/cardinality limits.
- Monitoring Prometheus Operator reconcile failures and CRD changes.

### 11.6. Operator Reloader May Require the Lifecycle Endpoint

Some Operator/config-reloader deployments use internal HTTP reloads. You cannot assume every Operator-managed Prometheus must disable `--web.enable-lifecycle`; inspect Pod args, reloader wiring, and actual network boundaries.

If lifecycle is enabled for controller operation:

1. Only the private reloader/gateway can reach the endpoint.
2. Viewer/Grafana Ingress never routes to `/-/reload`/`/-/quit`.
3. ConfigMap/Secret/PrometheusRule edits all go through approval.
4. Reload outcomes and config drift are monitored.
5. Untrusted namespaces cannot reach `Pod:9090` directly.

## 12. Secrets, Outbound Authentication, and Config Leaks

### 12.1. Multiple Paths Using Secrets

Prometheus may require credentials to:

- Scrape HTTPS endpoints via bearer tokens, Basic Auth, or mTLS.
- Access the Kubernetes API/cloud discovery.
- Send samples via `remote_write` or read remote storage.
- Send alerts to Alertmanager via authenticated HTTP.
- Serve UI/API with TLS keys or web Basic Auth.

Never share one admin credential across all paths. If one target is compromised, its token should access only that **specific target**, not cluster Secrets or the TSDB Admin API.

### 12.2. Reference Secret Files, Never Commit Passwords

Example Prometheus scrape config:

~~~yaml
scrape_configs:
  - job_name: secure-exporter
    static_configs:
      - targets: ["secure-exporter.internal:9443"]
    scheme: https
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/exporter-token
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.pem
~~~

This is an **illustrative manifest**. `secure-exporter.internal` and file paths are non-real placeholders. Provision secrets via secret manager/CSI/Kubernetes Secret with minimal scope. Never set `insecure_skip_verify: true` to handle TLS errors in production; fix CA, SAN/certificate, and hostname trust.

### 12.3. Secret Rotation Is an Operational Change

When rotating tokens/certs:

1. Issue the new credential with reviewed scope and ensure the target/receiver accepts it.
2. Update Secret references/mounts and check file permissions.
3. Distinguish config reload, runtime secret-file updates, web TLS config reloads, and process restarts per implementation.
4. Watch HTTP 401/403, TLS errors, `remote_write` retries, and scrape failures.
5. Revoke the old credential after the new path runs stably.
6. Record secret name/version and UTC time, **never writing raw secrets to logs/tickets**.

Do not assume "Kubernetes Secret changed" means Prometheus is already using the new token. Mounts/`subPath`/controller patterns have distinct update semantics that must be verified against your deployment.

### 12.4. Avoid Leaking Secrets via Config/Status/Logs

`/api/v1/status/config` returns loaded YAML and `/api/v1/status/flags` returns startup flags. Certain secret fields are redacted by Prometheus across versions; **never assume the entire output is safe for public exposure**. Topology, target URLs, remote endpoints, paths, and labels can remain sensitive.

Checklist:

- Avoid printing `curl -v` with Authorization headers or tokens into shared logs.
- Never put usernames/passwords into URLs/query strings.
- Never pass raw bearer tokens in command-line flags or shell history.
- Protect credentials files against unintended process read access.
- Never paste full config dumps into public ticketing systems.
- Define who can read `/debug/pprof`/debug endpoints when enabled and restrict internal diagnostic data.

### 12.5. Metrics Can Also Carry Sensitive Data

An `email`, `user_id`, or raw `url_path` label leaks data to query users while rapidly inflating cardinality. Locking down lifecycle endpoints will not fix this.

Enforce policies on **instrumentation, accepted labels, `remote_write` tenants, retention, and query scopes**. When purging ingested data, review remote copies/backups and privacy procedures; **never click admin `delete_series` to hide an audit trail**.

### 12.6. One Change Can Alter Both Data Transfer Directions

Updating `scrape_configs`/`remote_write` in one config change can simultaneously:
- Expand **egress from Prometheus to targets** carrying credentials.
- Change **destinations receiving metrics from Prometheus** via remote storage.

Security reviews must therefore inspect **outbound connections, credential scopes, and data classification**, not just inbound port 9090.

## 13. Query, Ingestion, and Service Discovery: Surfaces Beyond the Admin API

### 13.1. Query API Carries Data Leak and Resource Exhaustion Risks

A caller with read access to `/api/v1/query_range` can still:

- Read labels/time series of other workloads/tenants if isolation is absent.
- Query overly long time ranges or high series cardinality.
- Launch concurrent range queries exhausting CPU/RAM/TSDB.
- Extract topology, service names, and alert expressions from status/rules endpoints.
- Slow down Grafana and recording rules through resource contention.

Controls include request body/time-range caps, gateway rate/concurrency/query budgets, and Prometheus flags like `--query.timeout`, `--query.max-concurrency`, and `--query.max-samples` per version. Multi-tenant backends need AuthZ per namespace/tenant/labels or a mediating query service rather than a single shared Basic Auth login.

### 13.2. Ingestion APIs Are Data-Write Permissions

`--web.enable-remote-write-receiver` and `--web.enable-otlp-receiver` open sample-receiving endpoints. Though not TSDB Admin APIs, callers can **write metrics into storage**; restrict:

- Sender identities and tenant mapping.
- TLS/auth and network allowlists.
- Sample/label/cardinality limits and ingestion quotas where supported by the backend.
- Rate limiting, payload sizes, and rejection logs.
- Metric names/labels to prevent application/cluster spoofing.
- Retention/remote storage policies.

Prometheus Server receivers are generally not recommended as general-purpose high-volume ingest gateways; never enable them merely because the flag exists. For large central ingestion, pick a backend with appropriate HA and tenant controls.

### 13.3. Service Discovery and Relabeling Are Not Fully Trusted Environments

Someone unable to edit main config may still create/edit Kubernetes Service/Pod labels inside a namespace. If `scrape_configs` or Monitor selectors match broadly and ingest those labels, Prometheus can:

- Scrape unapproved targets outside the allowlist.
- Connect to internal services on unexpected URLs/ports.
- Ingest sensitive metadata as labels.
- Create thousands of series from rapidly churning `pod_uid`/`request_id` values.
- Alter `job`/`instance` identities if `honor_labels` or relabeling permits it.

Defenses include narrow namespace/target selectors, network egress filtering, Operator admission controls, `overrideHonorLabels` where appropriate, relabel reviews, and cardinality caps. **Kubernetes label selectors select objects; they are not an authorization system.**

### 13.4. Deletion Does Not Equal "Protected from Queries"

Deleting series from local TSDB does not guarantee the data vanished from:

- Remote write backends.
- Thanos object storage blocks.
- Backups/snapshots.
- Grafana query caches or exported dashboards.
- Logs/traces or downstream data warehouses.

This is a **data lifecycle/governance** concern; TSDB Admin APIs cannot act as a one-click global erasure tool. Enforce legal, retention, and backup redaction/erasure policies for valid requests.

### 13.5. Separate Permissions by Action, Not HTTP Method Alone

A query endpoint can use POST while still being a read; an Admin endpoint can accept PUT as well as POST. Authorize by `path + method + identity + network + version`, rather than a naive "GET=read, POST=write" rule.

For example, a Grafana query gateway might allow only `/api/v1/query`, `/api/v1/query_range`, and specific metadata endpoints as needed, denying everything else by default. After Prometheus upgrades, test new routes/changed semantics before opening more paths.

### 13.6. Grafana Datasource Permissions Do Not Protect the Prometheus Origin

Grafana users may be restricted to viewing dashboards; yet if Prometheus `:9090` stays public or directly reachable, they can bypass Grafana and call PromQL endpoints directly.

Likewise, an in-cluster machine might skip Ingress; NetworkPolicy/firewalls and direct listener authentication remain essential. Verify security across **all distinct paths**, not only through the primary UI.

## 14. Auditing and Monitoring Sensitive Changes

### 14.1. Three Distinct Evidence Layers

An effective audit trail correlates:

1. **Desired changes:** Git PRs, reviewers, approvals, CI results, GitOps syncs/Helm releases, and Kubernetes audit events.
2. **Applied runtime:** Pod args, loaded config, reload status/timestamps, Operator reconciliation, rule group state.
3. **Observed behavior:** targets, business metrics, recording/alerting rules, query availability, remote storage queues, and TSDB health.

A merged commit **does not prove** the Pod loaded the file. Reload success **does not prove** targets and rules are right. Grafana displaying old data **does not prove** fresh scrapes are working.

### 14.2. Self-Monitoring Reloads and Queries

Illustrative PromQL:

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
up{job="prometheus"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_http_requests_total[5m])
~~~

`prometheus_http_requests_total` may include `handler`/`code` labels depending on version, yet it **is not a user-attributed audit log**. Never use self-metrics as proof of which human sent `/-/reload`.

### 14.3. Gateway Audits with Principal and Action

For sensitive paths, gateway audit logs should capture:

~~~text
UTC timestamp, request ID, authenticated principal,
source identity/address, normalized path, method,
allow/deny decision, response status, policy version,
correlated change ticket (if any)
~~~

Never log Authorization headers, cookies, raw bearer tokens, Secret contents, full PromQL result bodies, or passwords. Enforce proper retention/access controls, UTC clock synchronization, and separate policy-edit rights from audit-log deletion rights.

### 14.4. Signals Worth Alerting On

- Admin API or lifecycle enabled outside a maintenance plan.
- Viewer/non-reloader attempting to access `/-/reload`, `/-/quit`, or `/api/v1/admin/*`.
- One HA instance running a different config/rule version than its peer.
- Failed reloads, or missing reload events after an approved deploy.
- Abnormal drop in jobs/active targets right after a change.
- Scrape health staying 1 while business metrics vanish abruptly.
- Remote write URL/labels/queue behavior shifting outside a change ticket.
- Sudden jump in TSDB head series/sample rates from new selectors/relabels.
- Query p99/5xx spikes from a user running heavy range queries.
- Unreviewed changes to ClusterRoles/Secrets/Ingress/NetworkPolicy.

### 14.5. Minimal Control Dashboard

| Signal | Source | Detects |
|---|---|---|
| Last reload success + timestamp | Prometheus self-metrics | Failed/stale config |
| Desired/applied version | GitOps controller + runtime inventory | Drift |
| Admin/lifecycle flags | Pod args/status flags | Exposed surface |
| Route deny/allow | Gateway audit | Unauthorized action attempts |
| Target count/health | Targets API, `up` | Jobs lost after changes |
| Rule evaluation/firing | Rules API/self-metrics | SLI/alert regressions |
| Query latency/concurrency | Gateway + Prometheus | Abuse/overload |
| Remote-write failures | Remote storage metrics | Exfil/misconfig/connectivity |
| TSDB series/volume | TSDB metrics/disk | Cardinality/IO/disk pressure |
| RBAC/Secret changes | Kubernetes audit | Credential/permission drift |

If the entire monitoring plane dies, a dashboard hosted on it disappears too. Maintain external synthetic monitors/out-of-band alert paths for high-SLO environments.

### 14.6. Do Not Treat Every Admin Request as an Attack

A `POST /-/reload` from the reloader during an approved change window is normal operations. A security incident is identified by **principal, path, method, time, source, context, and affected changes**, not merely seeing the word "reload" in logs. Audit logs must provide enough detail to tell legitimate operations apart from unauthorized access.

## 15. Read-Only Lab: Verifying Permissions and API Boundaries

### 15.1. Lab Rules

Practice on a lab Prometheus or system authorized for **read-only diagnostics**. Never enable lifecycle/admin flags or send `/-/quit`, `delete_series`, `clean_tombstones`, or `snapshot` to production for testing.

`127.0.0.1` addresses apply only when Prometheus shares the terminal's network namespace. In Kubernetes, use authorized gateway/Service DNS without opening unapproved port-forwards.

### 15.2. Step A — Gather Running Version and Flags

~~~bash
prometheus --version
prometheus --help
~~~

Via an authorized read-only API:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Record:

~~~text
Prometheus version:
web.listen-address:
web.enable-lifecycle:
web.enable-admin-api:
web.enable-remote-write-receiver:
web.enable-otlp-receiver:
web.config.file:
config.file:
storage.tsdb.path:
~~~

If details are unavailable due to version/proxy restrictions, record `UNKNOWN` and ask owners for Pod args/systemd units rather than probing destructive endpoints to infer status.

### 15.3. Step B — Health/Readiness/Config/Targets

~~~bash
curl -I 'http://127.0.0.1:9090/-/healthy'
curl -I 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Extract only needed details; never paste loaded configs with topology/credential metadata into public tickets. `/-/healthy` returning 200 does not guarantee `up`/rule health; compare loaded config against approved artifacts.

### 15.4. Step C — Check RBAC via Impersonation When Permitted

~~~bash
kubectl auth can-i patch prometheuses.monitoring.coreos.com \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i create pods/portforward \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer

kubectl auth can-i get secrets \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer
~~~

Expect a viewer to lack rights to patch Prometheus CRs, arbitrarily port-forward, or read Secrets. If impersonation itself is denied, that does not prove the viewer's actual permissions—verify through cluster admin/RBAC reviews.

### 15.5. Step D — Verify Route Policies Without Triggering Admin Actions

1. Read gateway/Ingress policies for Viewer/Operator identities.
2. Confirm lifecycle/admin flags match approved states.
3. Compare firewalls/NetworkPolicies and direct backend access.
4. Send GET to a read-only endpoint to verify auth flow.
5. Check the gateway audit log for that GET's principal/timestamp/path.
6. In a **dedicated staging** harness, verify protected routes are denied before reaching the backend without executing destructive payloads.

Never rely on HTTP HEAD against an endpoint that does not support HEAD to conclude admin is disabled. Checking flags + path policies + audits + deployment args provides safer evidence.

### 15.6. Step E — Validate a Config in CI/Lab

~~~bash
promtool check config prometheus.yml
promtool check rules example.rules.yml
~~~

Run only against test files with a matching tool version. `promtool` checks syntax/rules, not network/TLS/authorization or production cardinality safety.

### 15.7. Step F — Check Reload and Business Canaries

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
up{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

`checkout-api` is illustrative; substitute live labels. If a series disappears completely, queries return empty rather than 0; verify absence and inventory separately.

### 15.8. Record the Verification Report

~~~text
Time UTC / environment:
Prometheus version / deployment:
Query gateway / direct backend policy:
Lifecycle enabled? Admin enabled?:
Config/rules/flags writer identities:
Viewer / reloader / DB operator identities:
Kubernetes RBAC findings:
Web auth/TLS policy:
Applied config vs desired version:
Promtool check results:
Reload metrics / targets / rules:
Gateway deny evidence:
Residual exposure and owner:
PASS / FAIL / UNKNOWN:
~~~

A lab passes when permissions and deployments match policy, loaded config is traceable, canary queries/rules work, and zero uncontrolled bypass paths exist.

## 16. Runbook When Unauthorized Config/API Changes Are Suspected

### 16.1. Top-Priority Objectives

When observing unexpected lifecycle/admin calls, config drift, or missing data, never immediately delete TSDBs or restart all replicas. Goals:

1. Block further actions **without destroying the surviving monitoring plane**.
2. Preserve evidence: timestamps, identities, audit logs, config versions, Pod arguments.
3. Scope impact: queries, scrape targets, rules, local TSDB, remote copies, and secrets.
4. Restore files/permissions/gateway policies from source-of-truth.
5. Verify data integrity and alert continuity.
6. Document root cause, policy gaps, and remediation actions.

### 16.2. Triage by Symptom

| Observation | First Investigation |
|---|---|
| Reload failed after deploy | Syntax, file permissions, secret mounts, rule files |
| Disk config differs from loaded config | Reloader/`SIGHUP`, controller sync, runtime hash |
| Targets vanished after reload | Service discovery, relabeling, target identity |
| Alerts stopped firing despite `up=1` | Rules/PromQL/job labels, evaluation state |
| Lifecycle/admin suddenly enabled | Pod args, Prometheus CR, Helm release, config change |
| HTTP requests to `/-/quit` | Proxy audit, identity, direct Pod exposure |
| Unexpected empty TSDB time range | Retention, deletion, compaction, snapshots, remote data |
| Snapshots directory growing | Admin calls, disk quotas, backup schedules |
| Query latency/HTTP 5xx spike | Gateway logs, heavy users, query concurrency |
| External token used out of scope | Secret access logs, target URL changes, remote write |
| Both HA replicas drifted together | Shared GitOps/chart/Secret/Operator rollout |

**Never blame a specific person** from metric counts alone; require principal/audit evidence. Never assume missing series always means `delete_series`, since scrape outages/retention/relabeling also yield no-data.

### 16.3. Step 1 — Preserve Evidence Before Making Changes

Record immediately:

~~~text
Incident ID / severity:
UTC first signal:
Prometheus version(s), Pod/VM identities:
Gateway identity/path/method/status/request ID:
Config commit and approved ticket:
Loaded config hash / deployment artifact:
Enabled flags:
Affected jobs/rules/series/time range:
Remote-write/backup/snapshot status:
Auth token/Secret version references (no plaintext):
~~~

Save immutable/audited copies of **redacted** logs and configs per SOC procedures. Never let whoever can modify configs hold permission to delete related audit logs.

### 16.4. Step 2 — Narrow the Access Surface

- Revoke/rotate suspected compromised credentials via secret-management workflows.
- Block public/bypass lifecycle/admin paths using approved gateway/firewall policies.
- Pause untrusted config writers/automations if abuse evidence exists.
- Keep at least one Prometheus replica scraping/querying if HA exists; avoid simultaneous restarts.
- Keep legitimate Kubernetes probes, Alertmanager, exporters, and reloaders working.
- Never enable a public admin API to snapshot investigative data.
- If break-glass is needed, grant time-bounded rights and log every action.

### 16.5. Step 3 — Verify Config and Data Impact

If **reload/config tampering** is suspected:

- Compare `/api/v1/status/config` with the desired artifact.
- Inspect `prometheus_config_last_reload_successful`, timestamps, and logs.
- Check active targets, dropped targets, scrape errors, and samples after metric relabeling.
- Check Prometheus rules, Alertmanager path, `remote_write` queues, and dashboard SLIs.

If **TSDB Admin** usage is suspected:

- Use gateway audit logs to identify method/path/request ID and scope (where logs lawfully capture metadata).
- Inspect TSDB time ranges/series counts, snapshots/backups/remote stores under proper authority.
- Review deletion tombstones/compaction/retention behavior with TSDB admins.
- Assess RPO/restore capability before making further changes.
- **Never replay `delete_series`/`clean_tombstones` in production** to reproduce.

If **data exposure** is suspected:

- Identify which labels/time series were accessible, user/tenant scope, and remote copies.
- Review query/access logs per privacy policy.
- Rotate affected secrets, close access paths, and coordinate with security incident response.

### 16.6. Step 4 — Recover and Verify

1. Restore last-known-good config/rules/flags from an approved release.
2. Validate config and rule files in CI/canary.
3. Apply via a narrowly scoped controller and reload/restart per approved runbook.
4. Read back loaded config, flags, and rule status.
5. Run query canaries and verify target inventory, business metrics, and alert delivery.
6. Verify gateway AuthZ denies across identities, including direct backend paths.
7. Reconcile RPO/data gaps and remote stores; document data that cannot auto-backfill.
8. Revoke break-glass rights, close the maintenance window, and update audit rules.

### 16.7. Post-Incident Report

~~~text
Start / detection / containment / recovery UTC:
Root cause: wrong config / unauthorized change / API exposure / data deletion:
Change/identity evidence:
Affected Prometheus replicas / namespaces:
Business impact: targets/rules/query/SLO:
Data loss / remote copies / RPO:
Exposure scope:
Restored config version/secret rotation:
Route/RBAC controls now enforced:
Validation and synthetic test results:
Follow-up owners and deadlines:
~~~

Never declare "safe now" merely because the Pod is Ready: confirm tightened permissions, blocked direct bypasses, accurate metric semantics, and working alerts.

## 17. Operational Scenarios and Troubleshooting Matrix

### 17.1. Scenario A — Grafana Queries Work, Yet `/-/quit` Is Also Reachable

**Observation:** Viewers hold Prometheus Basic Auth, admins enabled lifecycle, and a public gateway shares one HTTP origin.

**Cause:** Native Basic Auth authenticates users to the web server **without per-route RBAC**. Viewers can reach lifecycle paths without proxy authorization.

**Remediation:** Disable lifecycle if unneeded or use a private-route reloader, separate viewer and admin gateways, and deny direct Pod:9090 access outside allowed sources. Test with a policy test harness; never send quit to production.

### 17.2. Scenario B — Reload Succeeds, Yet Checkout Dashboard Shows No-Data

**Possible causes:** Valid config whose relabel/metric relabel drops metrics, alters job labels, or breaks query selectors. `promtool` and reload success do not validate SLI correctness.

**Investigation:** loaded config diff, Targets API, raw `up`, `scrape_samples_post_metric_relabeling`, metric names/labels, recording rules, and Grafana datasource. Roll back promptly to an approved artifact if telemetry is lost.

### 17.3. Scenario C — A Team Without ConfigMap Access Still Adds Targets

**Cause:** The team edited file SD, Kubernetes Service/Pod labels, or a `ServiceMonitor` picked up by Prometheus's broad selectors. This is **discovery control** outside main config.

**Remediation:** Audit discovery source writers, Operator CR selectors, admission policies, Monitor RBAC, and egress network allowlists. Never let teams pick arbitrary exporter endpoints when broad credentials are attached.

### 17.4. Scenario D — Snapshot Created Successfully, Yet Disk Nears Full

**Cause:** Snapshot API writes local copies consuming disk without auto-uploading. Unbounded snapshot calls without quotas/maintenance cause disk pressure.

**Remediation:** Stop creating snapshots. Check free space, directory ownership, backup lifecycles/retention, and query/TSDB health. Clean up via approved filesystem/backup governance procedures rather than arbitrarily deleting active data.

### 17.5. Scenario E — Viewer Blocked at Ingress Yet Still Reaches the Pod

**Cause:** Gateway enforces policy, yet Service/PodIP/NodePort or port-forward rights allow bypasses. **Securing only one URL** does not secure the API.

**Remediation:** Tighten network policies/listeners/Service exposure and `pods/portforward`/`pods/exec` RBAC, auditing non-gateway routes. Verify CNI enforcement and confirm health probes stay unbroken.

### 17.6. Scenario F — Secret Rotation Causes `up=0`

**Possible causes:** New token not yet accepted by target, file mounted wrongly, CA certificate mismatch, or config reading old secret. This is a **credential lifecycle failure**, not proof the exporter died.

**Remediation:** Compare Secret versions/permissions/cert chains, loaded config, TLS/401/403 logs, and execute rollback/dual-token overlap per policy. Never enable `insecure_skip_verify` as a temporary patch.

### 17.7. Scenario G — Operator Security Hardening Drops Cross-Namespace Targets

**Cause:** Setting `ignoreNamespaceSelectors: true` prevents centralized Monitors from discovering targets in other namespaces as before.

**Remediation:** Inventory Monitors/target namespaces, redesign ownership, or update approved policies. Roll out security controls with canaries/tests; never accept silent telemetry loss.

### 17.8. Scenario H — Admin API Is Off, Yet a User Deletes the PVC

**Cause:** That user holds Kubernetes `delete persistentvolumeclaims` permission or filesystem/volume write access. `--web.enable-admin-api=false` disables only the **HTTP TSDB Admin API**, not infrastructure operations.

**Remediation:** RBAC/PodSecurity/storage permissions, backup testing, separation of duties, and auditing. Never mistake an API toggle for complete database access control.

### 17.9. Scenario I — Read-Only Query API Causes Prometheus OOM

**Cause:** Wide/high-cardinality PromQL range queries, concurrency exceeding capacity, or unthrottled traffic. Read-only does not mean zero availability risk.

**Remediation:** Query budgets, concurrency/timeouts/max-samples per version, per-user gateway limits, optimized dashboards, and recording rules. Reserve capacity for alerts/rules so query bursts do not starve them.

### 17.10. Quick Diagnosis Matrix

| Symptom | Suspected Layer | Check |
|---|---|---|
| `GET /-/healthy` 200 yet no scrapes | Health vs. targets | `/targets`, raw `up` |
| HTTP reload disabled | `--web.enable-lifecycle=false` or gateway deny | Runtime flags, route policy |
| Reload returns error | Invalid config/rules/permissions | Logs, promtool, loaded config |
| HTTP quit observed | Lifecycle enabled and unauthorized access | Proxy audit, identity, Pod exposure |
| Admin snapshot 403/404 | Admin disabled or proxy policy | Flags, policy; never call destructive ops |
| Disk grows after snapshot | Local data-dir snapshots | Disk/backup lifecycle |
| Data missing in time range | Retention/deletion/scrape gap | TSDB/backup/remote views |
| Query 200 yet empty data after reload | Job/label/rule regression | Config diff, target inventory |
| Reload metric 1, commit unapplied | Controller/file/version drift | Runtime config vs. desired |
| Basic Auth user hits many paths | No native role separation | Per-route proxy AuthZ |
| CORS blocks browser yet curl succeeds | CORS is not auth | Network/proxy policies |
| Viewer bypasses via Pod IP | Open direct backend route | NetworkPolicy, Service, RBAC |
| Prometheus SA reads broad Secrets | Overprivileged RBAC | SA, mounts, role bindings |
| Monitor references odd token file | Arbitrary filesystem access | Monitor policy, Operator fields |
| Alerts vanish after hardening | Cross-namespace selectors/target scopes | Operator config/Monitors |
| Remote write sends to another domain | Unauthorized config change | Config diff, egress, audit |
| Query p99 jumps suddenly | Resource exhaustion | Concurrency/timeout/user queries |
| Grafana gets 401 after rotation | Web/Gateway auth mismatch | Certs, token versions, policies |
| Admin API OFF yet PVC deleted | K8s/storage privileges | RBAC/audit/backups |
| Health probe fails after TLS rollout | Kubelet lacks auth/port | Internal probe route |
| One HA replica has different config | Staggered/drifted deployment | Version/config hash per replica |
| Rule file syntactically valid yet wrong alert | Semantic drift | Unit tests and raw PromQL |

### 17.11. Triage in the First 60 Seconds

1. Is this a **query outage**, **config drift**, **unauthorized API**, **TSDB deletion**, or **Secret exposure**?
2. What are the live admin/lifecycle HTTP flags on the instance?
3. Which identities do gateway policies and direct paths currently allow?
4. Did a GitOps/Operator/cert rotation change occur at the matching UTC time?
5. Is there a healthy Prometheus replica still scraping/querying/alerting to protect?
6. Which metrics/targets/rules are affected compared to baseline?
7. Do audit/backup/RPO evidence exist before changing anything else?
8. Who is the incident owner/security approver for recovery permissions?

Record `UNKNOWN` when evidence is missing rather than guessing from one HTTP status code.

## 18. Scenario Exercises with Answers

### Exercise A — Why Separate Viewer and Operator?

Grafana users only need `rate(http_requests_total[5m])`. Should they be granted `/-/reload`, `/-/quit`, or TSDB admin rights?

**Answer:** No. Query read permission must be separated from lifecycle/admin mutation. Enforce per-path/per-method rules at a proxy/gateway and block direct backend access.

### Exercise B — How Do the Two Flags Differ?

Do `--web.enable-lifecycle` and `--web.enable-admin-api` both open series-deletion APIs?

**Answer:** No. Lifecycle opens reload/quit; Admin API opens TSDB operations such as snapshot/`delete_series`/`clean_tombstones`. Both default to false per current CLI docs.

### Exercise C — Which HTTP Methods Trigger Reload?

Per current Management API docs, is `/-/reload` accepted via GET or POST/PUT?

**Answer:** **POST or PUT** when `--web.enable-lifecycle` is enabled; without HTTP lifecycle enabled, authorized operators can still reload via `SIGHUP` to the process.

### Exercise D — Is `GET /-/healthy` 200 Enough?

A Prometheus returns 200 on `/-/healthy`, yet checkout targets are absent. Can you mark "monitoring OK"?

**Answer:** No. The health endpoint does not verify target health; check readiness, targets, `up`, sample freshness, and rules.

### Exercise E — Is Quit a Read-Only Endpoint?

If a dashboard viewer calls `POST /-/quit` while lifecycle is on and unblocked by the proxy, what happens?

**Answer:** Prometheus performs a graceful shutdown per API semantics. This is a high-privilege operational control requiring protection, not a status viewer.

### Exercise F — Is a Snapshot a Complete Backup?

A script calls TSDB snapshot and leaves `snapshots/` on the same Prometheus volume. If the volume is lost, is there an offsite backup?

**Answer:** No. Snapshots are local copies; they must be shipped to independent storage per backup policy and **restore-tested**. `skip_head` can also omit head-block data from snapshots.

### Exercise G — What Time Range Does `delete_series` Default To?

Does `delete_series` with a valid matcher and no `start`/`end` default to a few minutes?

**Answer:** No; per docs it can apply to **all time** for matching series. Only authorized DB operators may run it under a reviewed runbook. Never practice this endpoint in production.

### Exercise H — Does Clean Tombstones Restore Data?

Does `clean_tombstones` undo a `delete_series` call?

**Answer:** No. It cleans data/tombstones already marked for deletion, typically to reclaim disk per policy; it is neither restore nor undo.

### Exercise I — Does Basic Auth Include Built-In Roles?

`web.yml` has two users: `viewer` and `ops`. Does native Basic Auth block `viewer` from admin endpoints while allowing `ops`?

**Answer:** No. Native Basic Auth authenticates users to the web server without per-route RBAC. You need a separate proxy/AuthZ/gateway or keep admin/lifecycle off.

### Exercise J — Does TLS Replace RBAC?

Prometheus UI uses HTTPS with a valid cert. Can every TLS client be allowed to call every endpoint?

**Answer:** No. TLS protects the channel; authentication/authorization decide principals and allowed actions. Network isolation/allowlists and route policies remain necessary.

### Exercise K — Is CORS an Authentication Mechanism?

Setting `--web.cors.origin` to a single domain stops all `curl` requests from unfamiliar hosts, right?

**Answer:** No. CORS mainly governs browser cross-origin behavior; it does not replace token auth, firewalls, TLS, or gateway authorization.

### Exercise L — Syntactically Valid Config That Drops Metrics

`promtool check config` passes, reload passes, `up==1`; yet `http_requests_total` disappears due to a metric relabel drop. Does the rollout pass?

**Answer:** No. Verify business metrics, sample counts, rules/alerts, and labels; syntax/reload/`up` do not prove semantic correctness.

### Exercise M — File Edited Without Reloading

CI synced the new config into the volume, yet `/api/v1/status/config` still reflects the old version. Can deploy be declared successful?

**Answer:** No. The file on disk and the **loaded runtime config** are two different states; inspect reloader/`SIGHUP`, permissions, and versions rather than restarting blindly before capturing baselines.

### Exercise N — Failed Reload of a Broken File

The last reload failed, while Prometheus keeps serving queries using the old config. Can the broken file on disk be ignored?

**Answer:** No. A subsequent restart will fail to start. Roll back to an approved file/version, validate/reload, and read back loaded config.

### Exercise O — Are ServiceMonitor Permissions Security-Relevant?

Developers cannot edit `prometheus.yml`, yet can create ServiceMonitors selecting targets in other namespaces while Prometheus's selector is broad. Does this need control?

**Answer:** Yes. Monitors can alter scrape targets, paths, credentials, and labels; enforce RBAC/admission/namespace scoping and egress allowlists.

### Exercise P — How Dangerous Is `bearerTokenFile`?

A tenant-created Monitor can reference arbitrary files on Prometheus's filesystem as scrape tokens. What is the risk?

**Answer:** It can transmit unauthorized credentials to a target controlled by the tenant. Operator `arbitraryFSAccessThroughSMs.deny` where supported, Secret references, and RBAC/admission mitigate this risk.

### Exercise Q — What Can `honor_labels` Cause?

An untrusted exporter emits `job=payment-prod`. Honoring conflicting labels can cause what?

**Answer:** Metric identity/provenance can be spoofed or mis-merged if `honor_labels`/relabeling lack protection. Preserve trusted target identities and consider `overrideHonorLabels` per Operator version.

### Exercise R — Enabling Admin API via Operator

A team has `patch prometheuses.monitoring.coreos.com` and flips `enableAdminAPI=false` to true. Is that harmless metadata editing?

**Answer:** No. It can expose mutating TSDB APIs, so editing the Prometheus CR must be reviewed as privileged deployment control alongside args/routes/gateway checks.

### Exercise S — Bypass via `port-forward`

A viewer is blocked from `/-/quit` at the gateway yet holds `pods/portforward` to the Prometheus Pod. Is the security policy guaranteed effective?

**Answer:** Not guaranteed. That user can tunnel directly to the backend. Protect direct paths with NetworkPolicy/listener auth and `port-forward`/`exec` RBAC, and test per identity.

### Exercise T — Who Can Audit Reloads?

Does `prometheus_config_last_reload_successful=1` record who triggered the reload?

**Answer:** No. It reports reload status with no human identity. You need gateway/audit logs and GitOps/deployment records with UTC timestamps.

### Exercise U — Is the Remote Write Receiver an Admin API?

`--web.enable-remote-write-receiver` opens a sample-ingestion endpoint; does it also allow calling `/api/v1/admin/tsdb/delete_series`?

**Answer:** No. Flags are independent; however, ingestion is still a **data-writing** privilege requiring AuthN/AuthZ/rate/tenant limits.

### Exercise V — Hardening Breaks Kubelet Probes

After enabling Basic Auth on all endpoints, readiness probes return 401 and Pods restart. What is the right fix?

**Answer:** Design an internal health route/identity for kubelet or configure probes appropriately, never disabling authentication on public APIs to mask the symptom. Canary-test before rollout.

### Exercise W — Backups Still Hold Sensitive Labels

TSDB Admin deleted local series containing `customer_email`, yet backups/object stores still hold them. Can you claim data is deleted system-wide?

**Answer:** No. Follow data lifecycle/retention/erasure policies across local storage, remote write backends, snapshots/backups, and downstream copies.

### Exercise X — Least-Privilege Path Design

A system serves Grafana, a reloader, SREs, and DB operators. Does one shared password on port 9090 satisfy least privilege?

**Answer:** No. Separate a read-only query gateway, private lifecycle reloader, default-OFF TSDB admin, and audited/approved break-glass, while blocking direct backend access and tightening Kubernetes RBAC.

## 19. Production Checklist: Controlling Config Changes, Admin, and Lifecycle APIs

### 19.1. Permission Boundaries and API Surfaces

- [ ] Inventory exists of Prometheus Server/Agent instances, listeners, ports, and origins.
- [ ] Separated Viewers, SRE analysts, config deployers, reloaders, and DB operators.
- [ ] A **principal × path × method × environment** matrix is enforced by policy.
- [ ] Query users lack reload, quit, or TSDB Admin rights by default.
- [ ] `--web.enable-admin-api` remains false during normal operations.
- [ ] `--web.enable-lifecycle` remains false unless a reloader requires it; if enabled, restricted to private access.
- [ ] `--web.enable-remote-write-receiver`/`--web.enable-otlp-receiver` enabled only when needed with sender controls.
- [ ] Runtime args/`/api/v1/status/flags` compared against desired state post-deploy.
- [ ] Verified `/-/reload`, `/-/quit`, and `/api/v1/admin/tsdb/*` are not exposed to viewers.
- [ ] Granular authorization is enforced by gateway/identity/network layers, not merely documented in runbooks.
- [ ] Direct PodIP/Service/NodePort/port-forward paths cannot bypass gateway protections.
- [ ] Changes to `--web.external-url`/`--web.route-prefix` tested against path-policy normalization.

### 19.2. Authentication, TLS, and Secrets

- [ ] TLS certificates/CA/hostnames and expiration monitoring are valid.
- [ ] Basic Auth credentials never travel over plaintext HTTP on untrusted networks.
- [ ] Native `web.yml` is filesystem-protected; hashed passwords are not mistaken for per-role permissions.
- [ ] If per-role OIDC/SSO/mTLS is needed, an appropriate supporting proxy/gateway is deployed.
- [ ] Secrets stored via secret managers/Kubernetes Secrets with proper encryption/ACLs.
- [ ] Zero plaintext tokens/passwords committed or placed into URLs, CLI history, and logs.
- [ ] Separate credential scopes used for exporters, discovery, remote storage, and query APIs.
- [ ] Secret file references cannot point to arbitrary paths chosen by untrusted tenants.
- [ ] Secrets rotation/expired-cert runbooks tested against scrape/remote-write health.
- [ ] `insecure_skip_verify: true` never used as a production workaround.
- [ ] Config/status API output treated as internal metadata and redacted before sharing.
- [ ] CORS policies never used as a substitute for authentication or authorization.

### 19.3. Config/Rule Edit Rights and Deploy Pipelines

- [ ] Config/rules/Helm values repos have branch protection and `CODEOWNERS`/approvals.
- [ ] CI runs `promtool check config`, `promtool check rules`, and rule unit tests as needed.
- [ ] Semantic reviews inspect jobs, labels, relabeling, Alertmanager, and remote-write endpoints.
- [ ] Security reviews inspect changes to admin/lifecycle flags, targets, and credential paths.
- [ ] CI identities hold no unnecessary production admin credentials.
- [ ] GitOps/CD identities can modify only necessary resources/namespaces.
- [ ] Prometheus process can read config/rules without write permissions to them.
- [ ] TSDB/PVC write permissions separated from config/rules secrets.
- [ ] File SD, Kubernetes labels, and Monitor metadata/namespace scopes have clear ownership.
- [ ] Direct Pod edits/`kubectl exec` never become routine config-change workflows.
- [ ] Break-glass edits carry approvals, audits, and expiry; source-of-truth reconciled afterward.
- [ ] Canary/HA staggered rollout plans prevent correlated config outages.

### 19.4. Lifecycle and Reload/Rollback

- [ ] Pre-deploy baselines captured for target inventory, query canaries, and alert/rule health.
- [ ] Config rendered and validated with matching Prometheus/`promtool` versions.
- [ ] Files mounted/written atomically so half-written files are never read.
- [ ] Reload uses `SIGHUP` or an approved private lifecycle route.
- [ ] With Operator config-reloader, access to `/-/reload` is tightly restricted.
- [ ] Post-reload `prometheus_config_last_reload_successful` verified.
- [ ] Reload timestamp and loaded `/api/v1/status/config` compared with deployment artifact.
- [ ] **Business metrics** verified post-reload, not merely `up` or HTTP 200.
- [ ] Rule evaluation and Alertmanager delivery verified.
- [ ] Remote write queues/receiver ingestion verified.
- [ ] Last-known-good config and rollback procedure rehearsed in lab.
- [ ] Explicitly documented that data missed during scrape gaps is not auto-backfilled on rollback.

### 19.5. Kubernetes Operator and RBAC

- [ ] Anyone able to edit `Prometheus.spec.enableAdminAPI`/Pod args is treated as privileged.
- [ ] Prometheus Server ServiceAccount holds only required Kubernetes SD permissions.
- [ ] Operator ServiceAccount and Prometheus ServiceAccount permissions are kept distinct.
- [ ] Viewers lack `pods/exec`, `pods/portforward`, `patch Prometheus CR`, or extraneous `get secrets`.
- [ ] Admission/RBAC govern `ServiceMonitor`/`PodMonitor`/`PrometheusRule` and selectors.
- [ ] `arbitraryFSAccessThroughSMs.deny` evaluated/enabled per version and tenant model.
- [ ] `overrideHonorLabels`/target relabel policy verified against untrusted exporters.
- [ ] `ignoreNamespaceSelectors` and namespace restrictions tested without dropping targets.
- [ ] NetworkPolicy/Ingress/firewalls confirmed enforced by CNI/infrastructure.
- [ ] Health probes continue working after web auth/TLS hardening.
- [ ] Final rendered Helm/Operator manifests compared against runtime args/loaded config.
- [ ] HA replicas sustain capacity/queries/alerting while one replica reloads or rolls out.

### 19.6. TSDB Admin, Data Governance, and Auditing

- [ ] TSDB Admin API stays OFF routinely; break-glass has owner, approval, expiry, and audit.
- [ ] Snapshots treated as local copies needing disk budgets/offsite backups/restore tests.
- [ ] `delete_series` recognized as risking all-time deletion when `start`/`end` are omitted.
- [ ] `clean_tombstones` not mistaken for undo or harmless maintenance.
- [ ] No production automation invokes destructive endpoints on unreviewed schedules.
- [ ] RPO/backups/retention for local and remote data have clear owners.
- [ ] Data-erasure/privacy processes include remote backends, object storage, backups, and caches.
- [ ] Gateway audit logs capture principal/path/method/decision/time without credentials.
- [ ] Alerts exist for unauthorized API attempts and config/flag drift.
- [ ] Query/concurrency/sample limits curb resource exhaustion from read-only clients.
- [ ] External monitoring exists since self-metrics vanish when Prometheus is down.
- [ ] Post-incidents review data gaps, wrong alerts, credential leaks, and control improvements.

**Final takeaway:** Permissions to **read PromQL**, **edit configs/rules**, **reload/quit**, **delete/snapshot TSDB**, and **change flags/Pods/volumes** are all distinct privileges. Prometheus provides flags keeping lifecycle/admin APIs off by default, yet protecting production requires **source-of-truth GitOps, TLS/AuthN, per-route gateway AuthZ, Kubernetes RBAC/NetworkPolicy, secret governance, auditing, and verified rollbacks**. Never take HTTP 200 or a successful reload as proof that data integrity and alerting SLOs are intact.

## Official Reference Documentation

1. [Prometheus — Security Model: HTTP trust, config authority, admin/lifecycle flags](https://prometheus.io/docs/operating/security/)
2. [Prometheus — Management API: healthy, ready, reload, quit](https://prometheus.io/docs/prometheus/latest/management_api/)
3. [Prometheus — HTTP API: TSDB Admin APIs, status/config, status/flags, query](https://prometheus.io/docs/prometheus/latest/querying/api/)
4. [Prometheus — Command-line flags: enable-lifecycle, enable-admin-api, receivers](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
5. [Prometheus — HTTPS and authentication: web.config.file, TLS, basic_auth_users](https://prometheus.io/docs/prometheus/latest/configuration/https/)
6. [Prometheus — Securing UI/API endpoints with Basic Auth](https://prometheus.io/docs/guides/basic-auth/)
7. [Prometheus — Configuration: file reload, scrape, relabeling, authentication](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
8. [Prometheus — Defining recording rules and promtool check rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
10. [Prometheus — Promtool command line: check config, check rules, test rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Storage: TSDB, WAL, snapshots, retention](https://prometheus.io/docs/prometheus/latest/storage/)
12. [Prometheus — Remote Write tuning, queue/backpressure/retention](https://prometheus.io/docs/practices/remote_write/)
13. [Prometheus — Data model: metric identity and labels](https://prometheus.io/docs/concepts/data_model/)
14. [Prometheus Operator — API reference: enableAdminAPI, arbitraryFSAccessThroughSMs, overrideHonorLabels](https://prometheus-operator.dev/docs/api-reference/api/)
15. [Prometheus Operator — RBAC](https://prometheus-operator.dev/docs/platform/rbac/)
16. [Prometheus Operator — Troubleshooting: reconcile and targets](https://prometheus-operator.dev/docs/platform/troubleshooting/)
17. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
19. [Kubernetes — Secrets: usage and limitations](https://kubernetes.io/docs/concepts/configuration/secret/)
20. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
21. [Prometheus — Querying basics: selectors and lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)

**Version and scope note:** Content is based on Prometheus, Prometheus Operator, and Kubernetes documentation reviewed on 2026-12-06. `--web.enable-lifecycle`/`--web.enable-admin-api`, HTTP routes, and Operator fields may change across versions or distributions; always verify `--help`, HTTP API docs, CRD OpenAPI schemas, and *actual runtime flags/loaded config* in your environment. In particular, Operator reloaders may require an internal lifecycle route; never harden by turning off endpoints without understanding the active reload mechanism. Manifests and commands in this lesson are instructional examples, and no destructive TSDB Admin/Lifecycle actions were executed while authoring it.
