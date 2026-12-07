# Reloading Configuration and Verifying Per Host or Replica

The SRE team updates the <code>scrape_interval</code> of job <code>payments-api</code> from 30 seconds to 15 seconds and adds an alerting rule. After CI reports valid configuration, an engineer sends a <code>POST /-/reload</code> request through the load balancer address. HTTP returns success, and the aggregate dashboard still displays <code>up=1</code>. However, the Prometheus cluster has two replicas: replica A loaded the new configuration, whereas replica B still scrapes every 30 seconds and has not loaded the new rules. Sometime later, queries through the HA/dedup layer show "nearly normal" data while alerts diverge.

This incident shows the need to distinguish **configuration stored in Git**, **configuration currently on the filesystem**, **configuration Prometheus has loaded into memory**, and **actual runtime scraping/evaluation behavior**. A reload is **an event on a single process**; there is no built-in guarantee that all hosts or replicas update simultaneously. Acceptance must prove **the right revision and right effect on each instance**, not merely an HTTP 200.

This lesson belongs to the **Change Management** chapter of the <code>OBSERVABILITY_METRICS_PROMETHEUS</code> module, connecting knowledge of scraping, service discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, cardinality, and HA operations. It guides designing a controlled workflow: preflight → testing → reload/canary → per-replica readback → rollback if needed.

> **Safety Scope:** <code>GET</code> commands, <code>promtool check</code>, and inventory queries are for inspection in authorized environments. <code>SIGHUP</code>, <code>POST /-/reload</code>, modifying ConfigMaps/Secrets, editing PrometheusRules, or restarting Pods are **state-changing operations**; execute them only with a ticket/approval, clear target identifiers, and a rollback plan. Examples use hypothetical names, IPs, and revisions; no actions were taken against production Prometheus while authoring this lesson.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain differences among **desired files**, **mounted files**, **active configuration**, and **current runtime behavior**.
2. Describe Prometheus reload mechanisms via <code>SIGHUP</code> and <code>POST/PUT /-/reload</code>, plus prerequisites for enabling HTTP lifecycle.
3. Distinguish changes reloadable from <code>prometheus.yml</code>/<code>rule_files</code> from command-line flag or pod spec changes requiring restart/rollout.
4. Validate configs using <code>promtool check config</code>, <code>promtool check rules</code>, unit tests, and caveats around <code>--syntax-only</code>.
5. Inventory **every Prometheus server, replica, shard, and failure domain** before rollout.
6. Reload **one instance at a time** in a controlled manner and pinpoint the exact target PID/endpoint.
7. Read <code>prometheus_config_last_reload_successful</code>, <code>prometheus_config_last_reload_success_timestamp_seconds</code>, and <code>/api/v1/status/runtimeinfo</code>.
8. Use <code>/api/v1/status/config</code> to verify the **loaded** config rather than only files on disk.
9. Verify real effects via Targets API, Rules API, Alertmanagers API, PromQL, and logs.
10. Understand Prometheus Operator: CRD/selector → generated config/Secret → config-reloader sidecar → Prometheus process.
11. Analyze ConfigMap/Secret update failures, <code>subPath</code> mounts, reload rejections, stuck reloader sidecars, and cross-replica revision skew.
12. Use independent alerting/monitoring to catch failed reloads, stale reloads, and cross-replica drift.
13. Execute state-preserving rollbacks, post-rollback verification, and change audit evidence capture.

## 2. End-to-End Change Path Diagram

~~~mermaid
flowchart TD
  G["Git / GitOps revision<br/>desired state"] --> CI["Review + CI validation<br/>promtool + tests + policy"]
  CI --> DIST["Distribute YAML/rules/Secret<br/>to each host/Pod"]
  DIST --> AFILE["New file on replica A filesystem"]
  DIST --> BFILE["New file on replica B filesystem"]
  AFILE --> ARELOAD["Reload A<br/>SIGHUP or lifecycle endpoint"]
  BFILE --> BRELOAD["Reload B<br/>SIGHUP or lifecycle endpoint"]
  ARELOAD --> AACTIVE["Active config A"]
  BRELOAD --> BACTIVE["Active config B"]
  AACTIVE --> AOBS["Targets + rules + alerts A"]
  BACTIVE --> BOBS["Targets + rules + alerts B"]
  AOBS --> GATE["Verify: all replicas<br/>right revision, right behavior"]
  BOBS --> GATE
  GATE --> DONE{"PASS?"}
  DONE -->|Yes| CLOSE["Complete + evidence"]
  DONE -->|No| ROLLBACK["Controlled rollback decision"]
~~~

No arrow guarantees "if A reloaded, B succeeded too." Reloading **may** be automated by a sidecar/Operator, yet you must still observe each endpoint A/B whenever cluster uniformity is required.

## 3. Four State Levels That Must Not Be Equated

| Level | Source of Truth | Question to Answer |
|---|---|---|
| **Desired revision** | Approved Git commit/PR or config package | Which configuration do we intend to run? |
| **Distributed files** | ConfigMap/Secret/volume/file on each host | Can each process see the new revision file? |
| **Loaded configuration** | <code>/api/v1/status/config</code> API, runtimeinfo, reload metrics | Did each process load the intended version? |
| **Observed behavior** | Targets/rules/alertmanagers APIs, PromQL, logs, self-metrics | Does the new config produce the intended effects? |

A change is marked **COMPLETED** only with valid evidence across all four levels. For example, a file containing <code>scrape_interval: 15s</code> is insufficient if Prometheus still runs 30s in memory; conversely, a newly loaded active config is insufficient if relabeling drops the job and scrapes zero targets.

## 4. Reloading Configuration vs. Restarting the Process

Per Prometheus docs, reloading <code>prometheus.yml</code> and referenced rule files **without restarting** can be done via:

~~~text
SIGHUP  → signal sent to the exact Prometheus process.
POST/PUT /-/reload → Prometheus management API;
                     HTTP lifecycle must first be enabled via
                     --web.enable-lifecycle.
~~~

Proper reloading updates scrape/rule configurations without intentionally stopping the process. However:

- Reloading **does not generate historical series** before a job or recording rule existed.
- Reloading **does not restart** exporters or heal a broken target.
- Reloading does not replace restarts when changing **command-line flags**, binaries, OS environments, Pod resources, persistent volumes, or startup-only settings.
- Invalid configuration reloads are rejected; Prometheus keeps running the previous valid configuration.
- Restarting is not a harmless equivalent: it can create scrape gaps, rule evaluation delays, WAL replay pauses, and HA degradation if replicas restart simultaneously.

## 5. Which Changes Are Typically Reloadable?

| Component | Usually Applied via Reload? | Verification Notes |
|---|---|---|
| <code>global.scrape_interval</code>, <code>evaluation_interval</code> | Yes | Check actual job/rule group cadence |
| <code>scrape_configs</code> | Yes | Check target URLs, labels, health, scrape interval |
| <code>relabel_configs</code> | Yes | Check discovered/active/dropped targets and output labels |
| <code>metric_relabel_configs</code> | Yes | Check post-relabel samples and actual data |
| <code>rule_files</code> and recording/alerting rule files | Yes | Check Rules API and firing/pending states |
| <code>alerting.alertmanagers</code> | Yes | Check discovered/active Alertmanager endpoints |
| <code>remote_write</code>, <code>remote_read</code> | YAML config is reloadable | Check queues, receivers, credentials, compatibility/version |
| <code>--config.file</code> path | **No** | Startup flag; requires updating process invocation |
| <code>--storage.tsdb.path</code>, retention flags | **Not via YAML reload** | Command-line flags/runtime setup |
| <code>--web.enable-lifecycle</code> | **No** | Must be enabled when starting the process |
| Binary version, Pod env/resources, mount specs | **No** | Requires controlled rollout/restart |
| Prometheus web TLS/auth <code>--web.config.file</code> | Separate update mechanism | Do not assume outbound scrape reload equals web TLS reload |

Always check docs for the **exact running release**. This table does not replace version-specific schema/reload semantics.

## 6. Why Per-Replica Verification Is Mandatory

Suppose:

~~~text
prometheus-0:
  config revision: rev-2026-12-06-01
  reload status: success
  scrape interval payments-api: 15s

prometheus-1:
  config revision: rev-2026-12-05-07
  reload status: success (from an earlier reload)
  scrape interval payments-api: 30s
~~~

A query through an LB may happen to hit A and return the new config. A query through Thanos/Mimir HA dedup can return continuous-looking time series from both replicas and **hide that B is stale**. Similarly, <code>prometheus_config_last_reload_successful=1</code> on B only says **B's most recent reload succeeded, not that it loaded the new revision**.

Therefore, checking reload success **must be tied** to an expected revision/timestamp and the **exact instance**. An LB address does not guarantee hitting every replica; use dedicated per-process endpoints or inspection channels.

## 7. Pre-Change Checklist

Record a change plan:

~~~text
Change ID: CHG-2026-1206
Desired Git revision/commit: <revision-id>
Target clusters/namespaces: <scope>
Shards: <N>
Replicas per shard: <R>
Expected endpoints: <inventory>
Owner / approver: <team>
Pre-change active status per instance: <evidence>
Pre-change scrape/rule baseline: <evidence>
Change type: reloadable YAML / flags restart required / Operator CRDs
Canary first: <instance>
Rollback commit/config package: <last-known-good>
Rollback trigger: <health, missing targets, alerts, sample loss>
Monitoring window: <multiple scrape and rule evaluation cycles>
~~~

Never put tokens/private keys into tickets or public diffs. Rollback plans must identify an accountable owner and a **verified known-good** config source—never grab a file that merely "looks like the old one."

## 8. Preflight: Identifying Exact Versions and Live Processes

Read-only commands when authorized:

~~~bash
# Check each instance via its direct endpoint, never through an LB.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

<code>/status/flags</code> shows runtime flags like <code>config.file</code>, <code>web.enable-lifecycle</code> (if present), and storage settings. <code>/status/buildinfo</code> confirms the Prometheus version; the same YAML may validate differently across versions. <code>/status/runtimeinfo</code> surfaces summary status including <code>reloadConfigSuccess</code> and <code>lastConfigTime</code> in many releases, though response fields can change.

If <code>127.0.0.1</code> is your laptop or bastion rather than **the same network namespace as Prometheus**, localhost URL examples **do not represent** the target server. Establish a secure direct port-forward/tunnel and record the endpoint ↔ replica mapping explicitly.

## 9. Validating Config with `promtool` Before Distribution

~~~bash
# Run in a sandbox/CI holding the exact YAML and referenced files.
promtool --version
promtool check config prometheus.yml
promtool check rules alerts.rules.yml recordings.rules.yml

# Syntax-only check; DOES NOT fully validate referenced files:
promtool check config --syntax-only prometheus.yml
~~~

**Distinguish the two modes:**

- Normal <code>check config</code> validates rule files and certain referenced files depending on version. Ensure paths/files actually exist where `promtool` runs; if CI paths differ from Pod paths, mimic the layout in staging.
- <code>--syntax-only</code> skips checking referenced files and their contents; a PASS **does not guarantee** Secrets, file-SD, rule files, or cert paths exist at runtime.
- <code>check rules</code> catches syntax and lint errors, not whether PromQL returns expected labelsets/values on live data.
- For SLO/alert-critical rules, run <code>promtool test rules</code> with matching fixtures prior to rollout.
- If replicas run different versions, validate with the tool matching the target version, not just the newest `promtool` in CI.

Never use <code>promtool check config</code> as final proof that the new config **was loaded by the Prometheus process**; those are two separate steps.

## 10. Proving Distributed Artifacts Match the Intended Revision

Suppose CI locked revision <code>abc1234</code>. On each host/Pod:

~~~text
Git desired revision:         abc1234
Config distributor revision:  abc1234
Prometheus config file path:  /etc/prometheus/prometheus.yml
Rules paths:                  /etc/prometheus/rules/*.yml
Config visible to process:    abc1234
Loaded config/behavior:       [unconfirmed]
~~~

**Note on revision markers:** Prometheus exposes no built-in "loaded Git SHA" API field. You can store Git SHAs in deployment metadata, ConfigMap/Secret annotations, manifest hashes, or external checksum inventories, **but never attach a frequently changing SHA label to every metric** as it creates cardinality churn.

In authorized environments, you can compute a **hash of the distributed YAML/rules** without printing sensitive contents; hashes prove only **file bytes**, not that the process reloaded. Also note that YAML admits multiple equivalent forms (comments/order/formatting) and <code>/status/config</code> strips comments, so raw file checksums and API YAML checksums **need not match**.

## 11. Reloading via HTTP: Admin Endpoints Must Be Protected

Prometheus exposes management endpoints:

~~~text
POST /-/reload
PUT  /-/reload
~~~

They are enabled only if the process started with <code>--web.enable-lifecycle</code>. **Never expose the lifecycle endpoint publicly via Ingress/Internet** just so pipelines can call reload: the same lifecycle flag also enables shutdown endpoint <code>/-/quit</code>. Restrict access to a private management network, strong proxy auth, RBAC/network policies, and proper logging.

Illustrative example **for an authorized sandbox**, never run in production without approval:

~~~bash
# STATE-CHANGING — run only after preflight, owner approval, and backup/rollback prep.
# Endpoint must UNIQUELY identify a single Prometheus process.
curl --fail --silent --show-error \
  --request POST \
  'http://127.0.0.1:9090/-/reload'
~~~

**An HTTP success confirms the reload request at that single endpoint**, not that every replica reloaded or that targets/rules updated as desired. Inspect subsequent metrics, active config, and runtime behavior on **that exact instance**.

## 12. Reloading via `SIGHUP`: Never Guess the PID

On Linux with authorized process administration rights:

~~~bash
# READ-ONLY preflight: obtain exact PID from service manager/process list.
# ps is for inspection only; never assume PID 1 is always Prometheus.
ps -ef

# STATE-CHANGING: ONLY with an owner-verified PID.
# kill -s SIGHUP <VERIFIED_PROMETHEUS_PID>
~~~

Pitfalls to avoid:

- In containers, PID 1 **may** be a wrapper/init process rather than Prometheus.
- Sending <code>kill -HUP</code> to the wrong process can kill the wrapper or fail to reload the server.
- In Kubernetes, container PIDs live in isolated namespaces/cgroups; never infer them from <code>ps</code> on a laptop.
- If an Operator/config-reloader already manages reloads, sending manual signals creates duplicate attempts and muddies traceability.
- Send SIGHUP **only after the desired file is actually present on disk**; sending early reloads the valid old version.

Do not enable the HTTP lifecycle endpoint just because you have an authorized supervisor path for SIGHUP; pick one mechanism aligned with security policy with single-point accountability.

## 13. Preflight: Pre-Reload State Snapshots

For each replica, record pre-change baselines:

~~~promql
prometheus_config_last_reload_successful
prometheus_config_last_reload_success_timestamp_seconds
prometheus_build_info
process_start_time_seconds
~~~

Record **a per-process baseline**, never averaging across the fleet. Query each instance's <code>/metrics</code> directly or use PromQL labels uniquely identifying each replica.

Example table:

| Process | Prior Reload Success | Last Successful Reload (UTC) | Start Time | Revision File |
|---|---:|---|---|---|
| prometheus-a | 1 | 10:00:11 | 07:00 | abc1234 |
| prometheus-b | 1 | 09:59:40 | 07:02 | abc1234 |

If post-change reload fails on B, <code>last_reload_successful</code> flips to 0 while <code>last_reload_success_timestamp_seconds</code> stays 09:59:40 because it tracks the **most recent success**, not the failed attempt time.

## 14. Reading Reload Success Metrics Accurately

Prometheus self-exports:

~~~promql
# Gauge 1 = latest config load/reload succeeded; 0 = failed.
prometheus_config_last_reload_successful

# Unix timestamp of the most recent successful reload.
prometheus_config_last_reload_success_timestamp_seconds
~~~

Suppose pre-change:

~~~text
Replica A: success=1, timestamp=1733490000
Replica B: success=1, timestamp=1733490005
~~~

Post-reload:

~~~text
Replica A: success=1, timestamp=1733490600
Replica B: success=1, timestamp=1733490005
~~~

**Both success gauges read 1, yet B is not proven reloaded.** Compare timestamps against baselines and change time. Even if B's timestamp advances, reloading an **old file** still yields 1 without loading the new revision. Combine with active config and runtime behavior.

When a reload attempt fails, the process may keep running its previous configuration. Never conclude "the service is dead" from `success=0` alone; inspect readiness, active config, and TSDB health to gauge impact.

## 15. Querying Reload Status per Replica

When a monitoring Prometheus scrapes each process with distinguishing <code>instance</code> labels:

~~~promql
# Preserve process identity.
prometheus_config_last_reload_successful{job="prometheus-self"}

# Timestamp per process.
prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-self"
}

# Age (seconds) since each process's last successful reload.
time() - prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-self"
}
~~~

**Never alert solely on "reload older than 24h"**: a healthy Prometheus can go days without needing a reload. Drift alerting requires an **expected deployment revision/time** from GitOps/change controllers, not arbitrary age thresholds.

When querying through an HA dedup layer (such as Thanos Query), some replicas may be **hidden by dedup**. For full acceptance, prefer direct per-Prometheus <code>/metrics</code>/<code>status</code> or a monitor preserving replica identity labels.

## 16. Runtime Info: Active State Inside Each Process

Read-only GET endpoint:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Fields of interest when present in the response:

~~~json
{
  "status": "success",
  "data": {
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-06T04:30:00Z",
    "startTime": "2026-12-06T01:00:00Z",
    "hostname": "prometheus-a"
  }
}
~~~

This is an **abbreviated illustrative response**, not a guaranteed stable schema. API docs warn that runtimeinfo fields can change across versions. Use <code>startTime</code> to distinguish a reload (no restart) from an unexpected restart; use <code>hostname</code> as supporting evidence rather than a sole key where hostnames can be reused.

Reverse proxies/caches can obscure endpoint identity. Cross-check Pod UID/process identity, direct endpoints, and <code>/metrics</code> labels instead of assuming two requests through an LB hit two different instances.

## 17. <code>/api/v1/status/config</code> Returns the Loaded Configuration

~~~bash
# READ-ONLY: YAML configuration CURRENTLY IN USE BY PROMETHEUS.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Typical responses contain <code>data.yaml</code>. Its serialized YAML may differ from the source file:

- File comments are stripped.
- Key ordering, defaults, and formatting may differ from file layout.
- Rule file contents are loaded via references; the config API does not necessarily inline every rule.
- Depending on version, secret fields may be redacted; still treat output as **sensitive** because it reveals topology, endpoints, labels, and structure.

Example verification in YAML:

~~~yaml
scrape_configs:
  - job_name: payments-api
    scrape_interval: 15s
    metrics_path: /metrics
    scheme: https
~~~

If the API still shows <code>scrape_interval: 30s</code>, the process **is not using the change** even if the host file shows 15s. Causes include reload not sent, wrong config path, load failure, or the reload hitting another replica.

## 18. Why File Hashes and API Config Do Not Always Match

A YAML file:

~~~yaml
# PR-ABC1234, change payments-api scrape interval
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: payments-api
    scrape_interval: 15s
    static_configs:
      - targets: ["payments.example.internal:9100"]
~~~

When Prometheus parses and re-serializes YAML, comments vanish, defaults may appear, and formatting/order normalize. Therefore:

~~~text
sha256(raw file on disk) != sha256(API data.yaml)
~~~

**does not automatically prove an error**. Compare parsed contents on key fields, or build a version-tested deterministic canonicalizer; never treat hashing as a substitute for verifying behavior and loaded config.

For audits, keep **source revision**, **distributed artifact hash**, and **per-replica active-config field tables**. Never store plaintext secrets in public CI artifacts or incident tickets.

## 19. <code>/api/v1/status/flags</code>: Identifying Unapplied Flag Changes

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Suppose a change request updates:

~~~text
--storage.tsdb.retention.time=30d
--web.enable-lifecycle
--query.max-concurrency=40
~~~

These are **command-line flags**, not keys in <code>prometheus.yml</code>. SIGHUP/HTTP YAML reloads **do not** alter process flags. Flag changes must deploy via a service manager or Deployment/StatefulSet process restart per runbook (evaluating HA/PVC/WAL replay).

Never invent unknown YAML keys hoping <code>promtool check config</code> passes; config schemas do not replace CLI flags. With Operator, flags typically derive from the Prometheus CRD and pod spec; check generated args and Pod rollout strategy instead of reloading alone.

## 20. Closing the Loop with Effect Checks, Not Just YAML Checks

After confirming active config and reload success:

~~~text
Changes requested:
  scrape job interval: 30s -> 15s
  add a new relabel label: region="vn"
  add recording rule: service:http_requests:rate5m
  Alertmanager endpoint: /alertmanager changed

Effect checks:
  Targets API: scrapeInterval=15s, desired active targets.
  Query metrics: region label exists with expected samples.
  Rules API: recorded rule loaded; evaluation succeeds.
  Alertmanagers API: new receiver discovered/active.
  Logs/metrics: no scrape/rule/reload errors; no cardinality surprise.
~~~

Acceptance criteria must verify both **expected additions and expected removals**. For instance, if relabeling should drop a target, confirm that exact target is no longer active while valid targets stay intact—never just count total active targets without checking identities.

## 21. Targets API: Verifying Count, Identity, and Scrape Cadence

~~~bash
# READ-ONLY, executed on a direct endpoint of a specific replica.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped'
~~~

Version-dependent fields in responses:

~~~text
activeTargets[]
  discoveredLabels
  labels
  scrapePool
  scrapeUrl
  health
  lastError
  lastScrape
  scrapeInterval
  scrapeTimeout
~~~

**Verifying a 30s → 15s job change** requires more than seeing `scrapeInterval=15s` on one line. Check:

1. All **expected** targets in the job appear.
2. Target labels `job`, `instance`, `service`, `namespace`, and `region` match the contract.
3. `scrapeUrl`, HTTPS scheme, metrics path, and port are exact—never accidentally sending tokens to the wrong host.
4. `scrapeInterval` and `scrapeTimeout` reflect the new config.
5. `lastError` shows no auth/TLS, network, or parse errors.
6. After several scrape cycles, metrics appear with expected values and cardinality.

<code>state=dropped</code> helps find targets filtered by relabeling, yet dropped-target lists may be capped by flags/config to conserve memory; absence from the dropped list does not prove a target was never discovered.

## 22. Target Discovery and Relabeling Can Mask a Reload Issue

Suppose the new revision adds:

~~~yaml
scrape_configs:
  - job_name: payments-api
    static_configs:
      - targets: ["payments-a.example.internal:9100"]
    relabel_configs:
      - target_label: region
        replacement: vn
~~~

<code>region</code> **may** show up in active target labels after reload. To confirm actual ingested data:

~~~promql
up{job="payments-api",region="vn"}

scrape_samples_scraped{job="payments-api",region="vn"}
~~~

If Targets API shows `region="vn"` while application series lack `region`, inspect metric relabeling, exporter labels, <code>honor_labels</code>, duplicate label conflicts, and TSDB sample timestamps. If the active config lacks the new relabel rule altogether, return to the reload step.

**Note:** this example does not dictate production discovery methods; with Kubernetes ServiceMonitors, Operator generates scrape jobs and relabeling from CRDs—never hand-edit generated YAML.

## 23. Recording Rules: <code>/api/v1/rules</code> Is the Readback Source

~~~bash
# READ-ONLY on each replica.
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
~~~

Depending on release, responses describe rule groups, rule names/queries, health, evaluation duration/time, group interval, and related fields. Verify:

| Criterion | Expected Example |
|---|---|
| Group exists | <code>payments-slis</code> |
| Recording rule name | <code>service:http_requests:rate5m</code> |
| Expression | <code>sum by(service)(rate(http_requests_total[5m]))</code> |
| Evaluation interval | <code>30s</code> |
| Rule health | Zero evaluation errors |
| Output | <code>service:http_requests:rate5m{service="payments"}</code> has samples |

A rule visible in the API with no samples yet may be waiting for **enough input samples in the window**, returning empty, awaiting its first evaluation, or emitting different labels. Wait **at least several evaluation cycles and the rate window** before concluding.

For alerting rules, test both logic and effects: an alert with <code>for: 5m</code> will not fire immediately post-reload, and reloading/editing an alert expression can affect pending state depending on implementation. Never trigger real outages to "test alerts"; use rule tests or approved canary labels/routes.

## 24. Alertmanager Discovery and Notification Paths Need Separate Checks

Prometheus exposes discovered Alertmanager endpoints at:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alertmanagers'
~~~

Depending on schema, distinguish <code>activeAlertmanagers</code> from <code>droppedAlertmanagers</code>. An alerting config change may reload cleanly while service discovery fails to find the new Alertmanager due to selectors, DNS/network policies, or credentials.

Verification checklist:

- All expected destinations discovered with exact scheme/port/path.
- TLS/auth connections to Alertmanager valid.
- Firing alerts dispatched by Prometheus along the intended route without duplicates or drops.
- Silence/inhibition/dedup belong to **Alertmanager's own config**, not Prometheus YAML reload.

**Boundary Warning:** Reloading Prometheus does **not** reload the **Alertmanager process configuration**. When a PR updates both Prometheus and Alertmanager, manage and verify each service independently.

## 25. Remote Write Changes: "Reload Success" Does Not Mean "Delivery Success"

A change:

~~~yaml
remote_write:
  - url: https://metrics-receiver.example.internal/api/v1/write
    queue_config:
      capacity: 10000
~~~

in <code>prometheus.yml</code> can reload cleanly while the remote receiver still returns HTTP 429/5xx, TLS errors, or rejected auth. Verify:

1. Active config holds the new endpoint (without leaking credentials).
2. Logs and remote-write self-metrics using **exact metric names in your release**: pending samples, retries, failed/dropped/lag, and sent samples.
3. Remote backend successfully queries an authorized canary metric with expected labels.
4. No unbounded queue memory/disk pressure or WAL retention pressure builds up.
5. No duplicate remote writes during endpoint overlap if the backend lacks dedup.

Never check Prometheus `up=1` and declare remote write healthy: that is a **separate data path**. Likewise, reload success does not backfill data lost before the change.

## 26. File-Based Service Discovery Watches Files Independently

A scrape job:

~~~yaml
scrape_configs:
  - job_name: linux-nodes
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/nodes*.json
        refresh_interval: 1m
~~~

Prometheus file-SD watches/refreshes target files; when **discovery file contents** change, targets can update **without reloading all of `prometheus.yml`** per release behavior. However, modifying the job definition, file path pattern, or scrape/relabel options in <code>prometheus.yml</code> still requires a config reload.

Distinguish verification:

~~~text
Change type A: edit nodes.json → check file-SD refresh and targets.
Change type B: edit file_sd_configs files pattern → reload YAML, then targets.
~~~

Never cite file-SD auto-refresh as evidence that **other file types** (rules, Secret/TLS certs, web config) auto-update identically; every subsystem has its own lifecycle.

## 27. Prometheus Operator Model: CRD → Generated Config → Sidecar

~~~mermaid
flowchart TD
  PR["PR / GitOps"] --> CRD["Prometheus CRD<br/>ServiceMonitor, PodMonitor,<br/>Probe, PrometheusRule"]
  CRD --> OP["Prometheus Operator controller<br/>reconcile"]
  OP --> GEN["Generated config/rules Secret<br/>and mounted volumes"]
  GEN --> SIDE["config-reloader sidecar<br/>watches file changes"]
  SIDE --> PROM["Prometheus container<br/>reload configuration"]
  PROM --> API["status/config + reload metrics<br/>Targets/Rules/Alertmanagers APIs"]
  API --> VERIFY["Verify EACH Pod/replica/shard"]
~~~

Operator API references confirm the Operator manages StatefulSet(s), selects `ServiceMonitor`/`PodMonitor`/`Probe`/`PrometheusRule` via label/namespace selectors, and injects a sidecar inside Prometheus pods to trigger reloads when needed.

**Important:** Operators should modify **CRDs via GitOps**, never manually editing generated <code>prometheus.yml</code> inside a Pod. The controller can reconcile and overwrite manual edits; touching generated YAML bypasses source of truth and breaks auditing.

## 28. Prometheus Operator Does Not Eliminate Preflight Checks

Components can fall out of sync:

| Operator Layer | Failure Mode |
|---|---|
| Git/Argo CD/Flux | PR merged, yet sync has not run or failed |
| Prometheus CRD | Selector omits new `ServiceMonitor`/`PrometheusRule` |
| ServiceMonitor | Wrong namespace selector, endpoint port name, or labels |
| PrometheusRule | Rule CRD rejected or unmatched by selector |
| Generated Secret/config | Config unreconciled or generated content wrong |
| ConfigMap/Secret projection | Pod has not yet seen updated volume bytes |
| `config-reloader` sidecar | Watch failure, permission error, reload request rejected |
| Prometheus process | Parse/reload failure, retains previous config |
| Target/rule behavior | New config valid yet fails to produce expected data |

A common Operator alert **ConfigReloaderSidecarErrors** warns when the sidecar fails to apply config. Exact rule/metric names vary by kube-prometheus stack; verify deployed rules rather than assuming it always exists.

Never limit diagnostics to one layer; e.g., sidecar logs saying "reload successful" while a `PrometheusRule` is absent from generated config due to selector mismatch is an **undeployed change**, not an HTTP reload error.

## 29. Inspecting Kubernetes Objects Without Exposing Secrets

Read-only examples in an authorized namespace:

~~~bash
# Inventory CRDs/pods - DO NOT print plaintext secrets.
kubectl get prometheus -n monitoring
kubectl get servicemonitors -n monitoring
kubectl get podmonitors -n monitoring
kubectl get prometheusrules -n monitoring
kubectl get pods -n monitoring -o wide
~~~

To check CRD selectors, labels, and desired replicas, use <code>kubectl describe</code> or <code>kubectl get ... -o json</code> on **authorized resources**, taking care that output can expose topology, endpoints, or sensitive config. **Never dump Kubernetes Secret contents** into chats, logs, or tickets.

If the cluster lacks a CRD or RBAC denies read access, document the limitation and coordinate with the owner. Never escalate Kubernetes permissions merely to read reload status.

## 30. ConfigMap/Secret Projection and <code>subPath</code>

For Kubernetes volumes backed by ConfigMaps/Secrets:

- Updated file contents propagate **eventually**, not instantaneously upon API object update.
- Standard directory volume mounts receive updates on kubelet sync; the application still needs to **re-read the file** or reload.
- Mounting a single file via <code>subPath</code> **does not receive automatic updates** from projected ConfigMap/Secret changes per Kubernetes docs—a classic cause of one Pod seeing a stale version.
- A degraded Pod/reloader may fail to load a new Secret even after the Secret object updated.
- File permissions, UID/GID, TLS cert chains, and token rotation can cause runtime reload failures post-distribution.

Therefore:

~~~text
kubectl get configmap/secret shows a new resourceVersion
    DOES NOT IMPLY
every Pod has updated mounted bytes
    DOES NOT IMPLY
every Prometheus process reloaded successfully.
~~~

If one replica fails to update, inspect mount types, Pod ages/revisions, sidecar logs, and **loaded config**; never default to simultaneously redeploying the entire HA pair.

## 31. Separating ConfigMap/Secret Changes from Process Reloads

There are three timestamps:

~~~text
T1: ConfigMap/Secret resource updated (etcd/API).
T2: Pod volume/projection actually holds new bytes.
T3: Prometheus process reloads and uses new bytes.
~~~

Normally <code>T1 ≤ T2 ≤ T3</code>, yet latency, reconcile failures, or trigger bugs can stall or skip T2/T3. During incidents, log **each milestone per replica** where data exists.

For mTLS/token rotation, add T4: **target/remote receiver accepted the new identity**. A valid YAML reload with `reload_successful=1` does not prove an expired bearer token or untrusted client cert works.

## 32. Build an Inventory of All Replicas and Shards Before Starting

With Prometheus Operator, a single `Prometheus` resource can spin up multiple StatefulSets when sharding is enabled. For 2 shards × 2 replicas:

~~~text
cluster-a / monitoring
  shard-0
    prometheus-main-0          replica-0
    prometheus-main-1          replica-1
  shard-1
    prometheus-main-shard-1-0  replica-0
    prometheus-main-shard-1-1  replica-1
~~~

Pod names here are **illustrative**; naming conventions vary by Operator version/release. Never construct Pod names by string concatenation without reading live inventory.

An acceptance table should track:

| Cluster | Shard | Replica/Pod UID | Direct Endpoint | Desired Revision | Actual Revision | Verdict |
|---|---|---|---|---|---|---|
| cluster-a | 0 | pod-A/UID-A | endpoint-A | abc1234 | pending | Pending |
| cluster-a | 0 | pod-B/UID-B | endpoint-B | abc1234 | pending | Pending |
| cluster-a | 1 | pod-C/UID-C | endpoint-C | abc1234 | pending | Pending |
| cluster-a | 1 | pod-D/UID-D | endpoint-D | abc1234 | pending | Pending |

**Do not equate shards with replicas:** shards scrape distinct target sets, whereas HA replicas of the same shard typically scrape the same target set. Verify expected target sets **per shard**, never demanding identical targets across shards. Replicas **within the same shard**, however, must run the exact same revision and scrape/rule policy.

## 33. Inspecting Each Pod Directly via Controlled `port-forward`

This is an **instructional example**; do not run on production without authorization. Obtain Pod names from the inventory above first:

~~~bash
# TERMINAL 1 - direct to Pod A (local tunnel).
kubectl -n monitoring port-forward \
  pod/prometheus-example-0 19090:9090

# TERMINAL 2 - direct to Pod B (separate local tunnel).
kubectl -n monitoring port-forward \
  pod/prometheus-example-1 19091:9090
~~~

Once both tunnels are active, in a third terminal:

~~~bash
# READ-ONLY, each port maps to ONE specific Pod.
curl -fsS 'http://127.0.0.1:19090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/runtimeinfo'

curl -fsS 'http://127.0.0.1:19090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/config'

curl -fsS 'http://127.0.0.1:19090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:19091/api/v1/targets?state=active'
~~~

<code>kubectl port-forward</code> opens a local tunnel requiring Kubernetes RBAC, not a reload call. Protect localhost ports and tunnel sessions; never bind <code>--address 0.0.0.0</code> without security approval. If a Pod restarts, the tunnel may drop or connect to a new process; re-verify Pod UID/endpoint mapping instead of reusing stale results.

Never use <code>kubectl port-forward service/prometheus ...</code> to verify *every replica*: a Service picks one backend and does not guarantee even coverage across every Pod.

## 34. Why Checking Through a Load Balancer or Global Query Misses the Mark

Suppose:

~~~text
LB prometheus.example.internal → A or B
A loaded: abc1234
B loaded: old5678
~~~

Calling <code>GET /api/v1/status/config</code> three times through the LB can hit A all three times due to sticky routing. Concluding A and B match is **unsupported by evidence**.

Similarly, a global HA query layer can:

- Deduplicate two replicas using labels such as <code>replica</code>.
- Serve A's samples when B missed scrapes.
- Cache query results, showing stale states briefly.
- Mix data across non-equivalent shards/clusters.

For reload verification, **direct per-process** inspection is preferred. If policy forbids `port-forward`, use an authorized monitor/exporter scraping each instance's dedicated endpoint and prove identities are un-deduplicated.

## 35. Per-Replica Readback Table

Target revision <code>abc1234</code>:

| Evidence | Replica A | Replica B | Condition |
|---|---|---|---|
| Process/Pod identity | UID-A | UID-B | Two distinct processes |
| Desired revision | abc1234 | abc1234 | Same change |
| File revision/distributor | abc1234 | abc1234 | File reached exact target |
| Reload successful (0/1) | 1 | 1 | Latest load succeeded |
| Successful timestamp | after change | after change | New attempt succeeded |
| Loaded scrape interval | 15s | 15s | `status/config` matches request |
| New rule group | present | present | Rules API matches expected |
| Target health | healthy | healthy | After several scrape cycles |
| Last config errors | none | none | Logs/reloader metrics |
| Process `startTime` | unchanged | unchanged | If reload only, no restart |

If B fails to PASS, rollout status is **PARTIAL**, never COMPLETED. Continuing or rolling back depends on risk policy; **never** rush to reload everything simultaneously before diagnosing why B diverged.

## 36. PromQL Queries Preserving Replica Identity

Suppose an independent Monitor B directly scrapes every Prometheus replica with labels:

~~~text
job="prometheus-replicas"
instance="10.0.0.11:9090", replica="a", shard="0"
instance="10.0.0.12:9090", replica="b", shard="0"
~~~

PromQL:

~~~promql
# Never sum/avg away instance identity.
prometheus_config_last_reload_successful{
  job="prometheus-replicas"
}

# Latest successful reload per process.
prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-replicas"
}

# Count reporting instances (does not replace expected inventory).
count by(shard) (
  prometheus_config_last_reload_successful{
    job="prometheus-replicas"
  }
)
~~~

If <code>replica</code> and <code>shard</code> exist only as **external labels** on each source, they may not appear on local self-scrape metrics. Monitor B must attach stable identity/target labels itself. Avoid pulling counts from a deduplicated global query to compare against expected replica counts.

When N replicas are expected and the monitor sees N−1, **one instance likely dropped out of discovery**—never conclude "all reloads succeeded" just because the remaining gauges read 1.

## 37. Alerting on Reload Failures and Missing Replicas

Example rules running in **independent Monitor B**:

~~~yaml
groups:
  - name: prometheus-config-rollout-health
    interval: 30s
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-replicas"
          } == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Reload failed on {{ $labels.instance }}"

      - alert: PrometheusInstanceScrapeFailed
        expr: |
          up{job="prometheus-replicas"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Cannot scrape Prometheus {{ $labels.instance }}"
~~~

**These two alerts do not catch every failure mode**: if an instance drops out of discovery, both <code>up</code> and the reload gauge go stale. Pair with expected inventory/blackbox probes per replica or missing-series checks for known identities. Never turn absence into 0 to keep charts green.

<code>for: 2m</code> is illustrative; tune to evaluation interval and response policy. If a Prometheus instance is down, alerts evaluated **inside that instance** cannot be trusted; a monitor in an external failure domain must handle it.

## 38. Drift Detection Requires Expected Revisions Outside Prometheus

A GitOps/controller component can export an inventory Gauge:

~~~text
prometheus_deployment_revision_info{
  cluster="cluster-a",shard="0",replica="a",revision="abc1234"
} 1
~~~

This is a **hypothetical custom metric**, not a standard Prometheus metric. It records *desired revision* and is trustworthy only when the GitOps source is trustworthy.

Prometheus has no universal built-in <code>prometheus_config_git_sha</code> metric. To compare live revisions:

1. Controller records desired Git commit + artifact checksum.
2. Per-Pod reloader/distributor records mounted file checksum (without exposing contents).
3. Agent inspects loaded config fields, attaches identity, and compares against desired policy.
4. Dashboard/alert flags drift whenever any process diverges.

Treat <code>prometheus_config_last_reload_successful=1</code> as **validation of the reload attempt**, not a revision drift detector. Custom labels carrying Git SHAs belong only on a handful of purposeful info series, never on all application series where they cause churn.

## 39. Per-Replica Canary Rollout with Explicit Checkpoints

Example 2 shards × 2 replicas cluster, sequence approved by the change owner:

| Phase | Approved Action | Promotion Gate |
|---|---|---|
| P0 | Freeze revision and validate all artifacts | `promtool`/config/tests PASS, complete baseline |
| P1 | Distribute file/Secret to one canary Pod | Right revision in mount |
| P2 | Reload canary via authorized mechanism | Success metric 1, newer timestamp, active config API matches |
| P3 | Observe canary | Targets/rules/samples/alerts and error metrics healthy |
| P4 | Distribute/reload next replica in same shard | Same checks as P2/P3, no HA coverage drop |
| P5 | Progress through remaining shards sequentially | Each shard preserves expected target set |
| P6 | Fleet-wide direct readback | 100% expected processes PASS; zero drift |
| P7 | Post-change multi-cycle observation | No new errors, cardinality/performance stable |
| P8 | Close change | Evidence, rollback route, owner, timestamps |

Do not force this manual sequence if the Operator reconciles all Pods simultaneously; in auto-reconcile setups, the **canary** may be a staging Prometheus CRD, a parallel stack, or a blast-radius-bounded group. Pick real blast-radius controls matching your platform rather than pretending to control Pods individually when the controller does not support it.

## 40. Abort and Rollback Criteria

Stop or roll back per change policy when:

- Any replica reports <code>prometheus_config_last_reload_successful=0</code>.
- Active YAML fails to match the claimed rollout revision/scope.
- Scrape URLs, TLS config, labels, or dropped targets diverge beyond expected change.
- New recording/alerting rules fail to appear/evaluate or misroute alerts.
- Cardinality, scrape duration/failures, rule eval time, or remote-write lag spike abnormally.
- The cluster loses HA redundancy (multiple replicas/shards unreachable together).
- Evidence comes only from an LB/global query without verified replica identity.

When blast radius is contained and rollback is approved, **prefer reverting to the last-known-good source revision**, redistributing to the exact targets, and reloading/rolling out per standard mechanics. Never keep re-sending <code>POST /-/reload</code> against a still-broken file expecting it to revert itself.

## 41. The "Reload Returned HTTP 200" Trap and Insufficient Evidence

| Observed Result | What Can Still Be Wrong? |
|---|---|
| POST reload via LB returns 200 | Only one replica received the call |
| HTTP reload 200 on A | A's file still holds old config; old config reloaded cleanly |
| <code>last_reload_successful=1</code> on B | Prior success from before the change |
| Newer timestamp on B | Successfully reloaded the old file |
| New YAML file exists on B | Process has not read the new file yet |
| New active config on B | Rule file broken or expected targets dropped |
| <code>up=1</code> | Exporter scrape OK, yet metric dropped by metric relabel |
| Rules API lists new rule | Rule lacks samples / has eval errors |
| Grafana displays data | Queried another replica, deduplicated, or cached |

**Conclusion:** success of a single endpoint/metric is **local evidence**, never proof of cluster-wide consistency.

## 42. Runbook for Unapplied or Inconsistent Reloads

### Step 1 — Lock Change Scope

Record change ID, Git SHA, clusters/shards/replicas, config type, file/rule paths, UTC time, and rollback revision. **Do not** stack additional changes in the same window before isolating the root cause.

### Step 2 — Identify the Failure Domain

~~~text
Only Prometheus A broken? → file/reloader/process A.
Entire single shard broken?  → generated config/selectors of that shard.
Whole cluster broken?      → GitOps/Operator/shared Secret/validation.
Only alerts broken?        → Rules API/for/Alertmanager integration.
Only Grafana broken?       → datasource/dedup/cache/recorded labels.
~~~

### Step 3 — Prove Direct Identity

Capture Pod UID/process identity and each process's direct endpoint. If only an LB URL is available, mark status **INSUFFICIENT_EVIDENCE**—fleet verification is incomplete.

### Step 4 — Read Baseline and Current Status

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

These APIs can expose topology. Copy only investigative fields into tickets; never paste YAML containing endpoints/secrets into public channels.

### Step 5 — Check Files/Rules on Target

Run <code>promtool check config</code> and <code>check rules</code> in a sandbox or authorized environment using the **same Prometheus version** and path layout. Check <code>config.file</code>, permissions, symlinks/mounts, and referenced Secret/rule files. Green CI on a different path layout does not guarantee runtime sees the new file.

### Step 6 — Inspect Logs Across the Time Window

Inspect Prometheus logs (reload parse/rule/IO errors) and config-reloader sidecar/Operator reconciliation events. One replica's logs do not speak for another's.

### Step 7 — If Reload Failed, Do Not Retry Indefinitely

Classify errors: YAML/schema, missing file, permissions, TLS cert/key, invalid PromQL, or dependencies. Keep the active last-known-good config running, fix the Git source, and revalidate before retrying with approval. Retrying the exact same broken bytes solves nothing.

### Step 8 — If `success=1` Yet Active YAML Is Old

Verify requests hit the **exact instance**, which path <code>--config.file</code> reads, and whether mounted files updated. Compare source/artifact revisions with active YAML fields; a fresh success timestamp does not prove a new revision.

### Step 9 — If Active Config Is New Yet Behavior Is Wrong

Inspect Targets/Rules/Alertmanagers APIs; check selectors, dropped targets, group health, and remote delivery. These are correctness/downstream integration issues—sending more `SIGHUP` signals will not fix them.

### Step 10 — Decide Whether to Advance Canary or Roll Back

If blast radius exceeds thresholds, revert to the last-known-good revision via the same distributor/GitOps flow. Per-replica rollback requires reload/readback just like rollout; `git revert` alone does not prove runtime rolled back.

### Step 11 — Observe Multiple Cycles

Wait across sufficient **scrape intervals, rule evaluations, and rate windows** post-change. Check sample ingestion, alerts, dropped targets, and remote queues. An instantaneous `up=1` is insufficient.

### Step 12 — Close Change Audit

~~~text
Desired revision: abc1234
Affected replicas: A,B,C,D
Loaded config match: A PASS, B PASS, C PASS, D PASS
Reload metrics/timestamp: verified per process
Targets/rules/alerts/remote: verified
No remaining reload errors
Rollback revision: old5678
Actual impact UTC: ...
Result: COMPLETED / ROLLED_BACK / PARTIAL / BLOCKED
~~~

## 43. Failure 1: Invalid New YAML — Prometheus Retains Old Config

Example config:

~~~yaml
global:
  scrape_interval: definitely-not-a-duration
~~~

<code>promtool check config</code> catches the invalid duration per schema. On a sandbox reload attempt, Prometheus normally rejects the new config and keeps the previous valid active config running (per docs).

**Signals:**

- <code>prometheus_config_last_reload_successful=0</code> after the failed attempt.
- <code>prometheus_config_last_reload_success_timestamp_seconds</code> stays at the **prior success**.
- <code>/api/v1/status/config</code> still reflects pre-change active YAML.
- Logs report parser/schema/file-path errors while the process may remain ready and queryable.

**Response:** fix YAML at source, run `promtool`, distribute the valid artifact, and reload per approved gates. Retaining the old active config **does not mean** Git rolled back or the mounted file reverted.

## 44. Failure 2: Reload Succeeds, Wrong File/Path

Suppose:

~~~text
New file:     /etc/prometheus/config/prometheus.yml
Process flag: --config.file=/etc/prometheus/prometheus.yml
~~~

Reload can **succeed** while reading only the untouched old file. Check:

1. Read <code>config.file</code> from <code>/api/v1/status/flags</code>.
2. Confirm the file is mounted at the **exact path** inside the process's filesystem namespace.
3. Read <code>/api/v1/status/config</code> and compare active fields.
4. For symlinks/atomic renames, ensure reload happens **after** the update completes.

**Solution:** fix path/distribution at source instead of spamming reloads. If <code>--config.file</code> itself must change, execute a rollout/restart.

## 45. Failure 3: `config-reloader` Sidecar Stuck

Symptoms:

~~~text
GitOps: Applied
ServiceMonitor/PrometheusRule: Updated
Generated Secret: May be updated
Prometheus A: loaded new config
Prometheus B: still old config
~~~

**Layered investigation:**

- Operator reconciliation and CRD selectors.
- Projected volume/Secret revision in Pod B (never print secrets).
- `config-reloader` logs/metrics (if available).
- Reload success/timestamp and direct <code>/status/config</code> on B.
- Targets/Rules API on B.

Never edit generated files manually, as the Operator overwrites them. If retry/rollout is required per process, preserve HA coverage; never restart both replicas simultaneously just to make the sidecar "catch up."

## 46. Failure 4: Changing a Command-Line Flag While Only Reloading YAML

A team tries to raise retention from 15d → 30d by triggering a config reload. Prometheus keeps the old retention.

**Cause:** storage retention flags are process invocation arguments, not YAML-reloadable keys. Likewise, <code>--web.enable-lifecycle</code> cannot be enabled by adding a field to <code>prometheus.yml</code>.

**Response:** classify change types upfront, edit the manifest/service manager/Prometheus CRD per schema, verify capacity, backups/HA coverage, and perform an approved rolling restart/rollout. Post-restart, read <code>/status/flags</code> for the new value and compare <code>process_start_time_seconds</code> to confirm the expected restart.

## 47. Failure 5: Reload Succeeds, Target Count Drops

A new relabel rule:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: observability
    action: keep
~~~

If misapplied to an application job, <code>payments</code> or <code>checkout</code> targets get dropped. Reload **succeeds** syntactically while coverage breaks.

1. Compare expected target inventory against active/dropped targets per replica/shard.
2. Inspect `discoveredLabels`, `source_labels`, and regex.
3. Check <code>up</code> for remaining targets and **absence** of expected targets.
4. Check downstream recording/alerting rules for No Data/partial ratios.
5. Roll back the faulty relabel change and confirm coverage returns.

Never cite fleet-wide <code>sum(up)</code> as sole proof; 100 targets post-change could be **100 completely different identities** from before, plus HA dedup.

## 48. Why Not Restart All Instances Together Instead of Reloading?

Local Prometheus TSDB considerations:

- Restarts stop the process and may trigger lengthy WAL/Head replay.
- While down, scraping and rule evaluations halt.
- Restarting HA replicas simultaneously leaves zero continuity.
- Image/version rollbacks may hit storage schema/compatibility constraints.
- New Kubernetes Pods get new Pod UIDs and endpoint labels, altering identity mappings.

**Right approach:** reload for supported YAML/rule changes; rolling restart for flags/binaries/resources; maintain continuous HA coverage. With Operator, inspect StatefulSet strategy, PV behavior, and controllers instead of assuming independent Pod control.

## 49. Security Rules for Protecting HTTP Lifecycle

Because enabling <code>--web.enable-lifecycle</code> exposes process-control endpoints:

- Never expose the raw Prometheus HTTP API to the Internet.
- Restrict network ingress to localhost loopback or private management networks.
- Enforce TLS/auth on a reverse proxy or equivalent, separating reload privileges from read-only monitoring.
- Never pass tokens in URL query params or print them in logs/CI artifacts.
- Audit who reloaded which instance, which revision, when, and the outcome.
- If using SIGHUP instead of HTTP, enforce equivalent PID/container access controls.
- Ensure a missed replica is not hidden behind an LB, Service, or dedup layer.

**HTTP 200 from the management endpoint does not waive post-deploy verification.** If HTTP reload is blocked by security policy, never weaken production security for "convenience"; use controlled SIGHUP or an approved reloader instead.

## 50. Lab A — Building a Per-Replica Readback Table (Strictly Read-Only)

**Goal:** detect a replica that failed to apply a change without mutating configuration. Prepare two authorized endpoints (e.g., via separate tunnels):

~~~text
Replica A direct: http://127.0.0.1:19090
Replica B direct: http://127.0.0.1:19091
Change desired: scrape_interval payments-api 15s
~~~

### Step 1 — Record Identities

~~~bash
# READ-ONLY against each direct endpoint.
curl -fsS 'http://127.0.0.1:19090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/buildinfo'

curl -fsS 'http://127.0.0.1:19090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/runtimeinfo'
~~~

### Step 2 — Read Active Config and Targets

~~~bash
curl -fsS 'http://127.0.0.1:19090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/config'

curl -fsS 'http://127.0.0.1:19090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:19091/api/v1/targets?state=active'
~~~

### Step 3 — Fill the Table

| Evidence | A | B |
|---|---|---|
| Pod/process identity | ... | ... |
| Active job interval | ... | ... |
| Reload success | ... | ... |
| Last success timestamp UTC | ... | ... |
| Active targets match expected | ... | ... |
| Rule groups match expected | ... | ... |
| Conclusion | PASS/PARTIAL | PASS/PARTIAL |

**Lab A PASS:** you can answer "which replica runs the new config?" using loaded config and behavior rather than a single HTTP response, without letting A mask B.

## 51. Lab B — Does the Validator Catch Broken Files Before Reload?

**Goal:** distinguish syntax validation from dependency validation inside a **learner-owned sandbox directory**.

Valid simulated YAML:

~~~yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: lab-prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
~~~

Broken file:

~~~yaml
global:
  scrape_interval: invalid-duration
scrape_configs:
  - job_name: lab-prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
~~~

### Practice

~~~bash
# Run only on self-created sandbox files.
promtool --version
promtool check config prometheus-good.yml
promtool check config prometheus-bad.yml
~~~

Expected: good PASSES; bad FAILS due to invalid duration. Next, create a config referencing a nonexistent rules file and compare:

~~~bash
promtool check config prometheus-with-missing-rules.yml
promtool check config --syntax-only prometheus-with-missing-rules.yml
~~~

<code>--syntax-only</code> can PASS even when the referenced rule file is missing because it skips referenced-file checks; full <code>check config</code> catches the error. Never rely on syntax-only as the sole gate before production.

**Lab B PASS:** explain why validating the **exact layout of referenced files** and target version is essential for safe rollbacks.

## 52. Lab C — Canary Reload in a Prometheus Sandbox

**Mandatory prerequisite:** a learner-managed Prometheus sandbox with zero access to production, either with lifecycle enabled on loopback or authorized safe SIGHUP access. Without a sandbox, work **on paper** rather than spinning up unauthorized Prometheus instances in shared environments.

### Phase 1 — Baseline

~~~bash
# READ-ONLY.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/metrics'
~~~

Record interval 30s, reload timestamp, and `startTime`.

### Phase 2 — Prepare and Validate

Update sandbox config for job <code>lab-prometheus</code> from <code>30s</code> to <code>15s</code>. Run:

~~~bash
promtool check config prometheus-sandbox.yml
~~~

### Phase 3 — Approved Sandbox Reload

~~~bash
# STATE-CHANGING, SANDBOX ONLY AND AFTER VALIDATION PASSES.
curl -fsS --request POST 'http://127.0.0.1:9090/-/reload'
~~~

If lifecycle was not enabled at startup, the endpoint refuses reloads; never expose it on public networks. SIGHUP to the verified PID may be used per policy.

### Phase 4 — Three-Layer Verification

1. Reload metric `success = 1` and successful timestamp advanced over baseline.
2. <code>/api/v1/status/config</code> shows job interval `15s`.
3. Targets API for the lab job shows `scrapeInterval` `15s`, with no abnormal scrape errors after several cycles.
4. <code>startTime</code> stayed unchanged if only reload ran with no unintended restart.

**Lab C PASS:** evidence collected from both loaded config and behavior, never declaring success solely from the <code>POST</code> response.

## 53. Lab D — Detecting Operator Drift from Hypothetical Data

Given inventory:

~~~text
GitOps revision: abc1234
Prometheus CRD: applied
Config Secret generation: latest
Pod A volume content: abc1234
Pod B volume content: old5678
Pod A reload successful timestamp: after deployment
Pod B reload successful timestamp: before deployment
Pod A Targets: 15s
Pod B Targets: 30s
~~~

### Questions

1. Is the change complete?
2. Should you send a <code>POST</code> through the Service or inspect Pod B first?
3. What proves Pod B has not received the new bytes?
4. Which logs/events should you inspect?
5. If Pod B mounts the ConfigMap via <code>subPath</code>, will it update automatically?

### Answers

1. **PARTIAL**, incomplete.
2. Inspect Pod B directly, its volume projection, and reloader. Reloading via the Service might only hit A.
3. Mounted content is still `old5678`, so even reloading B would just reload the old file.
4. Operator reconciliation, Pod/kubelet volume projection, `config-reloader` sidecar, and Prometheus logs.
5. <code>subPath</code> does not receive automatic projected updates like normal mounts; change the distribution/rollout mechanism per policy.

**Lab D PASS:** accurately explain the boundary CRD → mounted files → reload → active config without altering production resources.

## 54. Lab E — Verifying a New Rule and Target per Instance

Suppose a change adds:

~~~yaml
scrape_configs:
  - job_name: inventory-api
    scrape_interval: 30s
    static_configs:
      - targets: ["inventory.example.internal:9100"]
~~~

and a hypothetical recording rule:

~~~yaml
groups:
  - name: inventory-slis
    interval: 1m
    rules:
      - record: service:inventory_up:sum
        expr: sum(up{job="inventory-api"})
~~~

### Verification Steps

~~~bash
# READ-ONLY, run against each replica's direct endpoint.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
~~~

~~~promql
up{job="inventory-api"}
service:inventory_up:sum
~~~

Verify active config contains the job and corresponding <code>rule_files</code>, Targets API lists the exact expected target, Rules API lists the rule with healthy evaluation, and samples appear **after enough time**. If prior data did not exist, do not expect the rule to generate historical data.

**Lab E PASS:** independent evidence on **every replica** for config, targets, and rules. Never let one replica stand in for the whole fleet.

## 55. Lab F — Non-Disruptive Rollback Decision Drill

**Tabletop exercise**, executing no real restarts/rollouts. Hypothetical state:

~~~text
New revision abc1234:
  A active config new, healthy
  B active config new, target scrape error
  C active config old, healthy
  D active config old, healthy
SLO error budget remaining: low
Rollback revision old5678: already validated
~~~

### Build the Plan

1. Mark the rollout **PARTIAL/UNHEALTHY** and halt further expansion.
2. Inspect B's <code>lastError</code> to separate TLS/auth issues from port/path/label drops.
3. Decide rollback based on approved impact limits; avoid rebooting all processes.
4. Distribute `old5678` to A/B using the authorized GitOps/distributor path.
5. Reload/roll out A/B through canary gates, verifying loaded old config and healthy targets.
6. Confirm C/D truly run `old5678`, rather than relying solely on `success=1`.
7. Close evidence explicitly noting the change did not complete and listing the root cause to fix before retrying.

**Lab F PASS:** distinguish rollback source, rollback distribution, runtime reload, and readback; never equate `git revert` with production rollback.

## 56. Case Study A — Reloading Through a Load Balancer Updates Only One Replica

An HA cluster has two Prometheus Servers A/B in the same shard. A CI script calls:

~~~bash
# Anti-pattern illustration, DO NOT RUN:
# curl -X POST https://prometheus-lb.example.internal/-/reload
~~~

The script gets HTTP 200 and closes the change ticket. In reality, A loaded the new rule while B stayed on the old version because the LB routed to A.

~~~text
A: reload_successful=1, last_success=11:02:10, new rule present
B: reload_successful=1, last_success=09:55:00, new rule absent
LB: 200 response at 11:02:11
~~~

**Cause:** confusing a **load-balanced service endpoint** with **every underlying process endpoint**. An LB does not fan out a single POST to every backend by default.

### Evidence and Remediation

1. Lock the A/B inventory and direct endpoint mapping.
2. Read <code>status/config</code>, reload metrics, and Rules API from each instance.
3. Compare B's file revision and loaded config; determine whether B never reloaded or never received the file.
4. Once approved, reload B via the proper managed path and verify data/rules.
5. Add a CI gate requiring **100% of expected replicas** to confirm the new revision/behavior, not just a single successful request.

**Lesson:** HA dedup makes data look cleaner while also **hiding configuration divergence**; maintain an independent control-plane inventory.

## 57. Case Study B — Secret Updated, Yet One Pod Keeps Running Old Config

A team manages Prometheus mounts manually:

~~~yaml
volumeMounts:
  - name: prometheus-config
    mountPath: /etc/prometheus/prometheus.yml
    subPath: prometheus.yml
~~~

After updating the ConfigMap, one Pod was restarted manually and picked up the new file; the other did not. Both replicas stay healthy, yet one lacks the new scrape job.

**Likely cause:** files mounted via <code>subPath</code> do not receive automatic ConfigMap/Secret projected volume updates, compounded by inconsistent rollout/reloading.

### Investigation

- Confirm Pod spec/mount mode and ages/revisions for **every** Pod.
- Compare ConfigMap `resourceVersion` against **mounted bytes** (never print secrets).
- Check Prometheus loaded YAML via <code>/status/config</code>.
- Check whether `config-reloader` exists and watches the right path.
- Fix distribution/mount strategy at source of truth and roll out sequentially per owner.

**Lesson:** changing a Kubernetes API object does not mean bytes updated in every Pod; even after bytes update, the process still needs a **reload**.

## 58. Case Study C — New Recording Rule Missing Despite `PrometheusRule` Applied

Prometheus Operator receives a new <code>PrometheusRule</code> resource in namespace <code>apps</code>, yet the Prometheus CRD selects rules only from namespace <code>monitoring</code> or requires specific labels.

~~~text
kubectl apply: success
PrometheusRule API object: exists
Prometheus Operator selection: not matched
Generated rules: missing
Prometheus /api/v1/rules: missing
~~~

The operator sends <code>POST /-/reload</code> multiple times, yet the rule remains absent.

**Cause:** the rule is absent from **generated configuration**, so reloading a file lacking that rule cannot create it. Inspect Prometheus CRD <code>ruleSelector</code>/<code>ruleNamespaceSelector</code>, namespace labels, object labels, and Operator reconciliation.

**Resolution:** fix selectors/labels in GitOps, verify Operator generates the updated rules file, let the sidecar reload, then verify Rules API **per replica**. Next check expression outputs across sufficient input samples and evaluation intervals. Never rely solely on <code>kubectl apply</code> status.

## 59. Case Study D — Remote Write Endpoint Change Valid, Yet Backlog Grows

A change moves the remote receiver from cluster X to cluster Y. Reload succeeds across all Prometheus replicas and active config shows the new URL. However, endpoint Y expects a different token audience or enforces rate limits:

~~~text
Reload success: 1 on all replicas
Remote write HTTP: 401 / 429
Queue pending: rising
Remote query: recent samples missing
Local scraping: up=1
~~~

**Cause:** config reload only confirms Prometheus accepted the syntax, not that the **downstream receiver accepts the data**. A receiver rejecting auth or throttling is a remote-write delivery failure.

**Investigation:** version-appropriate remote-write client metrics/logs, `lastError`/status, token scope/expiry, queue parameters, receiver health, and end-to-end canary series. If SLOs cannot be met, roll back remote endpoint/credentials per plan, avoiding duplicate samples or gaps during transition.

## 60. Case Study E — Scrape Interval Shortened, Cardinality/Disk Pressure Spikes

A team cuts `scrape_interval` from 60s to 15s for heavy jobs. Reload succeeds across all replicas:

~~~text
Targets healthy: true
Scrape interval: 15s
Sample ingest rate: ~4x prior (assuming stable series count)
WAL/TSDB writes: rising
CPU/query/remote write pressure: rising
~~~

The change is **syntactically valid and cleanly reloaded**, yet system capacity impact was missed in review. If scrape timeouts, missed rule iterations, or WAL/remote backlogs emerge, roll back or scale capacity.

**Lesson:** reload verification must inspect **post-change operational metrics**—especially sample rate, cardinality, retention, IO, and remote receiver bandwidth—not just healthy endpoints.

## 61. Case Study F — HTTP Reload Returns 403, Team Restarts Entire HA Pair Simultaneously

A pipeline gets HTTP 403 calling <code>/-/reload</code> through ingress. Instead of checking security policy and the intended reloader design, operations restarts both replicas at once.

Consequences:

- Zero Prometheus servers remain to scrape or serve queries during restart.
- WAL replay delays startup, temporarily dropping rule evaluations.
- Canaries/monitoring alerts go blind during downtime.
- The new config might **not even be distributed yet**, so restarting loads the old file again.

**Resolution:** classify HTTP 403/404/405 as an endpoint lifecycle/auth/routing issue first. Check if the process supports SIGHUP or an internal sidecar, verify file distribution, and confirm change approval. Perform a gated rolling restart only when the change genuinely requires restart and HA coverage is preserved.

**Lesson:** never weaken security or break HA continuity to work around a reload mechanism that should be orchestrated safely.

## 62. Self-Assessment Questions (40 Questions) with Answers

**1. What are the main mechanisms for reloading Prometheus?**

**Answer:** sending <code>SIGHUP</code> to the exact Prometheus process or calling HTTP <code>POST/PUT /-/reload</code> when <code>--web.enable-lifecycle</code> is enabled.

**2. Is the HTTP reload endpoint enabled by default?**

**Answer:** no. The lifecycle HTTP API is disabled by default and must be enabled at process startup.

**3. Does reloading through a load balancer update all replicas?**

**Answer:** not by default. Requests typically route to one backend; controlled fan-out or per-process reloaders are required.

**4. Why verify every replica individually after a reload?**

**Answer:** replicas can differ in file mounts, reloader attempts, active configs, and errors; HA dedup/LBs can hide stale replicas.

**5. What are the four verification levels after a change?**

**Answer:** desired Git revision → distributed file revision → loaded active config → observed targets/rules/alerts/data behavior.

**6. Does <code>promtool check config</code> prove Prometheus has reloaded?**

**Answer:** no. It checks configuration as a static artifact, not whether the runtime process loaded it.

**7. What does `promtool`'s <code>--syntax-only</code> skip?**

**Answer:** it skips validating referenced files and their contents, so it cannot prove rule files or Secret paths exist at runtime.

**8. What extra tests are needed when adding a new alerting rule?**

**Answer:** <code>promtool check rules</code>, <code>promtool test rules</code> for logic/labels, and post-deploy Rules API/evaluation health verification.

**9. If a new file is invalid, what does Prometheus usually do on reload?**

**Answer:** rejects the new config and continues running the previous valid config; verify loaded config and errors directly.

**10. Does <code>prometheus_config_last_reload_successful</code> equal to 1 prove the new revision loaded?**

**Answer:** no. It reflects only the most recent config load/reload attempt on that process, which could be from before the change or reloading an old file.

**11. What timestamp does <code>prometheus_config_last_reload_success_timestamp_seconds</code> store?**

**Answer:** the Unix timestamp of the **most recent successful** reload, not the timestamp of a failed attempt.

**12. Does a fresh reload timestamp prove the right source revision loaded?**

**Answer:** no. The process could have successfully reloaded an **old file**. Verify active fields and revision distribution.

**13. Which API returns the currently loaded YAML?**

**Answer:** <code>GET /api/v1/status/config</code>, returning serialized YAML in <code>data.yaml</code> depending on version.

**14. Why can the raw file checksum differ from the API YAML checksum?**

**Answer:** Prometheus parses and re-dumps YAML, stripping comments and normalizing formatting/defaults. Compare meaningful fields or version-compatible canonicalizations.

**15. Which API reads process startup flags?**

**Answer:** <code>GET /api/v1/status/flags</code>; used to verify <code>config.file</code> and restart-required flags.

**16. How is <code>GET /api/v1/status/runtimeinfo</code> useful?**

**Answer:** when fields are present, it shows `reloadConfigSuccess`, `lastConfigTime`, `startTime`, and runtime metadata; schema may vary across releases.

**17. Can a new config update <code>--storage.tsdb.path</code> via YAML reload?**

**Answer:** no. That is a process flag requiring updated invocation and managed deployment/restart.

**18. Can <code>--web.enable-lifecycle</code> be toggled via YAML reload?**

**Answer:** no. It must be set at process startup and carries security implications.

**19. Why should <code>/-/reload</code> never be exposed publicly?**

**Answer:** it is a management endpoint mutating runtime config; the same lifecycle flag enables shutdown endpoints, requiring network restrictions, auth, and auditing.

**20. Does a YAML reload backfill metrics for the period before a recording rule existed?**

**Answer:** no. Recording rules emit samples only from evaluations after loading, unless a separate authorized backfill workflow runs.

**21. What must be verified after reloading a <code>scrape_interval</code> change?**

**Answer:** active config, Targets API <code>scrapeInterval</code>, target health, and sample rate/scrape duration after several cycles.

**22. If the Targets API lists the new job yet application data is missing, what should you check?**

**Answer:** exporter metric names/labels, metric relabel/drop, scrape failures, sample windows, and <code>honor_labels</code> conflicts.

**23. Does <code>up=1</code> prove no application metrics were dropped?**

**Answer:** no; metric relabeling can drop application metrics while <code>up</code> stays present.

**24. Which API inspects loaded recording/alerting rules?**

**Answer:** <code>GET /api/v1/rules?type=record</code> or <code>?type=alert</code> per version.

**25. Why might the Rules API show a rule while output metrics are still absent?**

**Answer:** first evaluation has not run yet, expression returns empty, rate window lacks samples, rule evaluation errors, or output labels differ from selector.

**26. Which API checks Alertmanagers discovered by Prometheus?**

**Answer:** <code>GET /api/v1/alertmanagers</code>; distinguish active vs. dropped and test actual delivery.

**27. Does reloading Prometheus reload the Alertmanager process config?**

**Answer:** no. Alertmanager is a separate service with its own config lifecycle.

**28. If a remote write receiver returns 401 post-reload, does it mean YAML parsing failed?**

**Answer:** no. The config loaded validly, yet the remote receiver rejected authentication; inspect delivery/queues separately.

**29. When a file-SD target file changes, must you reload all YAML?**

**Answer:** no in file-SD setups with working file watching/refresh; however, changing the job or file pattern in `prometheus.yml` requires a reload.

**30. How does Prometheus Operator select `ServiceMonitor`s and `PrometheusRule`s?**

**Answer:** via label/namespace selectors in the Prometheus CRD per Operator release schema.

**31. What does the `config-reloader` sidecar do?**

**Answer:** watches generated config/rule files inside the Pod and triggers reloads when needed; the controller/Operator remains responsible for generating and distributing them.

**32. Does a successful <code>kubectl apply</code> prove a rule is loaded?**

**Answer:** no. The CRD may not match selectors, generated files may lag, or sidecar/reload may have failed.

**33. Does a ConfigMap mounted via <code>subPath</code> receive automatic updates?**

**Answer:** no under standard Kubernetes projected volume mechanics; hence mount/update strategies must be checked.

**34. Why distinguish a Secret's `resourceVersion` from mounted bytes?**

**Answer:** updating a Kubernetes API object does not guarantee every Pod received the new bytes or the process reloaded them.

**35. Does querying through a Kubernetes Service instead of a Pod directly verify all replicas?**

**Answer:** no. A Service can route to one backend; use direct Pod identities or replica-preserving monitoring.

**36. Do shards and HA replicas differ?**

**Answer:** yes. Shards partition targets; HA replicas in the same shard scrape the same targets. Coverage verification must be shard-aware.

**37. Why can `up` via Thanos Query hide a broken replica?**

**Answer:** the HA dedup layer may return data from the healthy replica, masking individual process failures.

**38. Does `git revert` mean runtime has rolled back?**

**Answer:** no. Bytes must still be redistributed, reloaded/rolled out, read back from active config, and verified per target.

**39. When a Prometheus reload fails, should both HA replicas be restarted simultaneously?**

**Answer:** not by default. Preserve continuity, diagnose root cause, and use canary/rolling procedures; simultaneous restarts trigger WAL replay and scrape gaps.

**40. What is the final acceptance criterion for a change?**

**Answer:** 100% of expected processes confirm right source/distributed revision, reload status, and active config, while targets/rules/alerting/remote delivery stay healthy across sufficient cycles with clear rollback/evidence/owner.

## 63. Prometheus Config Change Acceptance Checklist

| Stage | Check | PASS Criterion |
|---|---|---|
| **Preflight** | Change ID, Git SHA, and owner | Approved revision recorded |
| Preflight | Cluster/namespace scope | Blast radius clearly bounded |
| Preflight | Shard and replica inventory | Full Pod UID/process identities listed |
| Preflight | Direct endpoint per process | Not relying only on LoadBalancer |
| Preflight | Prometheus/`promtool` versions | Validator compatible with runtime |
| Preflight | Baseline reload/config/targets/rules | Pre-change evidence saved |
| **Validation** | `promtool check config`/`rules` | PASS with realistic file layout |
| Validation | `promtool test rules` | Expected outputs tested for SLO/alert edits |
| Validation | Referenced files/Secrets | Verified fully, not just `--syntax-only` |
| Validation | Lifecycle security | No public exposure of management APIs |
| Validation | Canary/rollback | Last-known-good revision identified |
| **Distribution** | File revision per host/Pod | Matches desired artifact |
| Distribution | Rule files, Secret refs | Mounted and readable |
| Distribution | ConfigMap/Secret projection | Not blocked by `subPath` |
| Distribution | Operator CRD selectors | Generated config actually contains change |
| **Reload** | SIGHUP to exact PID or direct HTTP | Never sent via LB |
| Reload | Reload success per process | Equals 1 after valid attempt |
| Reload | Successful timestamp per process | Post-change and newer than baseline |
| Reload | `/api/v1/status/config` | Active fields match revision |
| Reload | `/api/v1/status/flags` | Flags not confused with YAML |
| Reload | Process `startTime` | No unintended restarts |
| **Functional** | Targets API | Target identities/labels/intervals accurate |
| Functional | Scrape and samples | Error-free, accurate data |
| Functional | Rules API | Groups/queries/health valid |
| Functional | Recording/alerting | Outputs and routing verified after cycles |
| Functional | Alertmanagers API | Active endpoints match expectations |
| Functional | Remote write if affected | Delivery/queues/receiver healthy |
| Functional | Cardinality and TSDB pressure | Within projected budgets |
| **Fleet** | 100% expected instances read back | No down/stale Pods skipped |
| Fleet | Target sets per shard | Shards not confused with replicas |
| Fleet | Same-shard HA replicas uniform | Zero revision drift |
| Fleet | External monitoring | Errors not masked by HA dedup |
| **Rollback** | Trigger/owner and old revision | Verified and approved |
| Rollback | Distribution, reload, readback | Not just `git revert` |
| Rollback | Post-rollback behavior | Targets/rules/alerts restored |
| **Audit** | UTC timeline per process | Change fully reconstructible |
| Audit | Secret hygiene | Zero credentials leaked in logs/tickets |
| Audit | Final status | COMPLETED/PARTIAL/BLOCKED/ROLLED_BACK |

**Stop Condition:** if an expected process lacks evidence of its active revision, mark **PENDING/INSUFFICIENT_EVIDENCE**. Never infer completion from sibling replicas.

## 64. Official References and Version Notes

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML, CLI flags, SIGHUP, reload endpoint, and invalid config handling.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): health, readiness, `POST/PUT /-/reload`, and `/-/quit` with `--web.enable-lifecycle`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/status/config`, `/status/flags`, `/status/runtimeinfo`, `/targets`, `/rules`, `/alertmanagers`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`/`rules`, `--syntax-only`, unit testing.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): loading rules and reloads.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing labels, values, firing behavior in CI.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): lifecycle/HTTP management API risks.
- [Prometheus — Source: config reload metrics](https://github.com/prometheus/prometheus/blob/main/cmd/prometheus/main.go): exact names of the reload-success Gauge and timestamp Gauge.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus CRD, shards/replicas, `ServiceMonitor`/`PodMonitor`/`PrometheusRule` selectors, and `config-reloader`.
- [Prometheus Operator — ConfigReloaderSidecarErrors runbook](https://runbooks.prometheus-operator.dev/runbooks/prometheus-operator/configreloadersidecarerrors/): handling stale/failed config reloads.
- [Kubernetes — ConfigMap volume usage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/): volume projection and updates with `subPath`.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): permissions, mounted Secret updates, lifecycle.
- [Kubernetes — kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/): direct tunneling to Pods.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod identity and rollouts.

**Version Note:** check docs against your actual release; `runtimeinfo` fields, `promtool` flags, Operator CRDs, and sidecar behaviors may vary. Pod names, `example.internal` domains, Git SHAs `abc1234`/`old5678`, sample values, and timestamps here are fixtures. No real credentials exist and no production reload/restart commands were executed while authoring.

## 65. Conclusion

Reloading Prometheus is **an operation on a single process**, not a guarantee of HA cluster uniformity. SIGHUP or HTTP `/-/reload` (with lifecycle enabled) applies YAML config and rule file changes; command-line flag, binary, or Pod spec changes require an appropriate process rollout/restart. Invalid configs are rejected while the process keeps running its valid prior active config.

Verification must span four layers: **desired Git revision → distributed files on disk → active config in memory → observed behavior**. Before changing, run `promtool` and rule tests. Afterward, inspect each process via `prometheus_config_last_reload_successful`, `prometheus_config_last_reload_success_timestamp_seconds`, `/api/v1/status/runtimeinfo`, and `/api/v1/status/config`; finally verify Targets, Rules, Alertmanagers, labels, samples, and remote write delivery. `reload_successful=1` or HTTP 200 alone never proves the desired revision took effect.

With multiple replicas/shards, maintain a **per-process inventory and direct readback**; Services/LBs and global HA dedup cannot substitute. With Operator, trace **CRD selector → generated config/Secret → volume projection → `config-reloader` → active process**, avoiding manual edits to generated YAML. If even one Pod lags, rollout remains **PARTIAL**—halt expansion or roll back to the approved last-known-good revision.

A change is **COMPLETED** only when every expected instance runs the right revision, scrape/rule/alerting/remote behaviors hold across sufficient cycles with zero new errors, and an audit trail plus rollback plan are archived. That is the difference between "sending a reload command" and "successfully operating a change."
