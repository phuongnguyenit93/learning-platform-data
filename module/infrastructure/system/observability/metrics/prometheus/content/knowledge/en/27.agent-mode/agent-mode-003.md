# Selecting Startup Flags by Version and Verifying the Running Mode

An operations team upgraded Prometheus from the 2.x branch to 3.x. Their deployment manifest still passed `--enable-feature=agent`. The Pod reported Running and `/-/ready` returned success, yet the workload was no longer operating as a **Prometheus Agent**. Dashboards relying on remote write could miss metrics while health checks merely confirmed the process had started. Conversely, another team added `--agent` to a Prometheus 2.x binary: the process rejected the unrecognized flag and restarted continuously.

The issue is not about writing one command template for every version. **Agent mode used to be an experimental feature flag in Prometheus 2.x, and later became a stable mode with its own startup flag in 3.x.** Therefore, every deployment runbook must verify **actual binary version → flags supported by that binary → command executed by the process/container → runtime evidence proving Agent is running → actual data reaching the receiver**.

This lesson belongs to the **Agent Mode** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from scrape/discovery/relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, remote storage, and performance/cardinality. This topic focuses specifically on **selecting startup flags by version** and **verifying runtime mode**; remote-write tuning, WAL internals, and distributed backend design are covered as needed for accurate diagnosis.

**Critical rule:** `--agent` is not an alias for `remote_write` in YAML; **there is no `agent: true` key in Prometheus YAML** that replaces the startup flag. Selecting Agent is a **startup decision**. Editing `prometheus.yml` or calling configuration reload cannot switch between Server ↔ Agent mode.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **Prometheus Server mode** from **Agent mode**, especially regarding local querying, rule evaluation, and storage.
2. Pick the right flag on **Prometheus 2.32–2.55** versus **Prometheus 3.x**, without copying unverified old runbooks.
3. Use `prometheus --version`, `prometheus --help`, `promtool --version`, and documentation for the **exact minor version** to select flags.
4. Understand the difference between `--storage.agent.path` and `--storage.tsdb.path`, plus flags marked **Agent only / Server only**.
5. Write startup examples for **bare binary, systemd, Docker, and Kubernetes** with explicit paths, ports, volumes, and remote write.
6. Verify mode via **process command line**, **startup logs**, **HTTP status endpoints**, **the features endpoint when available**, and **query/rule behavior**.
7. Distinguish `/-/healthy` and `/-/ready` from a **healthy remote-write pipeline**; never treat readiness=200 as proof metrics reached the backend.
8. Use `promtool check config --agent` where supported and know it **does not directly test** auth/network/receiver.
9. Diagnose errors from removed flags, unsupported flags, YAML invalid in Agent mode, wrong data paths, or write permissions.
10. Build a safe acceptance/rollback table when migrating Server→Agent or upgrading Agent 2.x→3.x.

## 2. What Is Agent Mode and How Does It Differ from Server Mode?

Prometheus Agent **still uses pull** to collect metrics: service discovery finds targets, scrapes exporters, and relabeling processes labels and samples. Then the Agent holds data in a **forwarding-optimized WAL** and pushes via **remote write** to a central backend for storage/querying.

```mermaid
flowchart TD
    EX["Exporters /metrics"] --> SD["Service discovery / scrape / relabel"]
    SD --> MODE{"Binary mode"}
    MODE -->|"Server"| TSDB["Local TSDB blocks + query engine"]
    TSDB --> QR["Local PromQL, recording/alerting rules"]
    TSDB --> RW1["Remote write (optional)"]
    MODE -->|"Agent"| WAL["Agent WAL: buffer for remote write"]
    WAL --> RW2["Remote-write queue / shards / batches"]
    RW1 --> REC["Remote receiver / central"]
    RW2 --> REC
    REC --> DASH["Central PromQL / Grafana / Alerting"]
```

| Capability | Server mode | Agent mode |
|---|---|---|
| Scrape exporters | Yes | Yes |
| Service discovery and target relabeling | Yes | Yes |
| Metric relabeling | Yes | Yes |
| Remote write | Optional | **Primary purpose** |
| Local TSDB with historical blocks for querying | Yes | **No**; uses forwarding-optimized Agent WAL |
| Local PromQL evaluation API | Yes | **No** |
| Local recording rules | Yes | **No** |
| Local alerting rules / sending to Alertmanager | Yes | **No** |
| Web UI/status, targets, discovery | Yes | Yes, with query capabilities disabled |
| Data when receiver loses network | Local TSDB per retention | Bounded Agent WAL buffer; depends on retention/version |

**Agent is not an exporter, nor is it a Prometheus Server with "its query UI turned off."** Its data durability model is different. If you are running alerting/recording rules on Server and switch to Agent without moving rules elsewhere, **those functions are lost**.

### 2.1. When Should You Choose Agent?

Appropriate when the goal is to **scrape close to workloads and forward all or a subset of metrics to a central storage/query system** such as a Remote-Write-compatible backend. An Agent can reduce overhead compared to a full TSDB Server for the same scrape volume, but that does not mean it **uses zero RAM, CPU, or disk**.

Do not switch to Agent if applications directly depend on:

- Grafana datasources running PromQL queries against local Prometheus.
- Local recording/alerting rules.
- Local long-term TSDB blocks for offline incident forensics.
- Remote read/federation/query semantics served by the Server itself.

**Mode selection is an architectural decision**, not merely RAM tuning.

## 3. Version → Exact Startup Flag Table

| Prometheus binary | Agent mode status | Flag to use | What to remember |
|---|---|---|---|
| **Before 2.32.0** | No official Agent mode | N/A | Must upgrade version to use Agent |
| **2.32.0 to 2.55.x** | Agent mode behind a **feature flag** | `--enable-feature=agent` | How to enable Agent in the corresponding 2.x branch |
| **3.0.0 and current 3.x** | Agent mode **stabilized** | `--agent` | `agent` was removed from `--enable-feature` |

Prometheus 2.32.0 introduced Agent under a feature flag; in 3.0, the migration guide requires **using the standalone `--agent` flag**. Some 3.x releases may only warn/ignore the old feature name; **never rely on it to enable the mode**. Especially never conclude "process did not error ⇒ already in Agent."

### 3.1. Choosing Flags from Facts, Not Chart Names

```bash
# Run the exact binary actually being deployed.
/usr/local/bin/prometheus --version

# Inspect the flags list from that binary.
/usr/local/bin/prometheus --help
```

On 2.x, check `--help` / `--enable-feature` to see if `agent` is listed. On 3.x, check for the standalone `--agent` flag labeled "Run Prometheus in Agent mode."

**Never infer flags from a Helm release name** like `prometheus-agent`, a Kubernetes Deployment label, or a custom image tag. Workload names do not prove which mode the binary runs.

### 3.2. What If You Are Unsure Whether a 2.x Binary Supports Agent?

```text
Unknown version → DO NOT guess the flag.
    ↓
Check --version on the running binary/container.
    ↓
Check --help on that exact binary.
    ↓
Cross-check documentation for that exact version.
    ↓
Pick flag, validate config, run canary, verify runtime.
```

For custom/vendor builds, the version table is an initial guide; **actual binary capabilities** are confirmed by `--help`/`--version`, build info, and runtime verification.

## 4. Why Old Guides Easily Put Prometheus 3.x in the Wrong Mode

Example from a 2021 guide:

```bash
# VALID for some Prometheus 2.x, DO NOT use to enable Agent on 3.x.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --enable-feature=agent
```

Example for 3.x:

```bash
# VALID for Prometheus 3.x binaries supporting the --agent flag.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml
```

**The most dangerous bug:** after a major version upgrade, the old flag may stop taking effect while the process still starts in Server mode. If operators only check `/-/ready`, they may miss that Server mode is using `--storage.tsdb.path`, loading old rules, storing local blocks, and lacking the expected remote-write behavior.

### 4.1. `--enable-feature` Accepting Multiple Values Does Not Mean Agent Is Still a Feature

Prometheus 3.x still supports **some** feature flags:

```bash
prometheus --enable-feature=metadata-wal-records
```

However, `agent` **is no longer** in that list. Do not confuse "`--enable-feature` still exists" with "`--enable-feature=agent` still enables Agent."

### 4.2. Mode Cannot Be Changed via Config Reload

Reloading `prometheus.yml` via `SIGHUP` or `POST /-/reload` (when enabled) only updates **reloadable configuration sections**; it cannot add/remove process CLI flags. Switching Server ↔ Agent requires updating the **startup command** and performing a **controlled restart**, while also preparing the data path and backend/query architecture.

## 5. Distinguishing Shared, Agent-Only, and Server-Only Flags

Prometheus CLI documentation explicitly marks many flags as "Use with agent mode only" or "Use with server mode only."

| Flag | Scope | Effect |
|---|---|---|
| `--agent` | Agent, Prometheus 3.x | Selects Agent mode |
| `--enable-feature=agent` | Agent, Prometheus 2.32–2.55 | Enables Agent on 2.x |
| `--config.file` | Both | Specifies YAML config for scrape/remote_write |
| `--web.listen-address` | Both | Sets HTTP listen address/port |
| `--web.external-url` | Both | Public URL when behind a reverse proxy |
| `--storage.agent.path` | **Agent only** | Path for Agent WAL/data |
| `--storage.agent.wal-compression` | **Agent only** | Compress Agent WAL, per current binary |
| `--storage.agent.retention.min-time` | **Agent only** | Minimum time considered before WAL truncation |
| `--storage.agent.retention.max-time` | **Agent only** | Maximum sample age before forced deletion during truncation |
| `--storage.tsdb.path` | **Server only** | Local TSDB directory with persistent blocks |
| `--storage.tsdb.retention.time` | **Server only**, deprecated in some versions | Server block retention; not Agent WAL |
| `--query.timeout` | **Server only** | PromQL query execution limit |
| `--query.max-samples` | **Server only** | Sample limit inside query engine |

**Never use `--storage.tsdb.path` to "point to the Agent WAL."** When Agent runs, the proper data path is `--storage.agent.path`; the two paths serve two different storage mechanisms.

### 5.1. Default Flags Can Change Across Releases

Current command-line documentation lists, under the Agent group:

```text
--storage.agent.path=data-agent/
--storage.agent.wal-compression=true
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
```

These are **values shown in the CLI docs of recent releases**, not guaranteed defaults across all Prometheus 2.x builds, distros, or operators. Early Agent introduction posts described a shorter buffer duration that differs from current defaults. **When discrepancies arise, prioritize `--help`/`/api/v1/status/flags` of the actual running binary.**

### 5.2. Agent WAL Retention Is Not Local Block Retention

Even when an Agent version allows `retention.max-time=4h`, **that is not a guarantee** that every unsent sample will be preserved unconditionally for four hours. WAL truncation, disk pressure, remote-write backpressure, version, and queue components all play a role. Do not set Agent retention like a 15-day Server and assume you have a 15-day local TSDB for querying.

## 6. Minimal Valid YAML Configuration Example for Agent

```yaml
# /etc/prometheus/agent.yml — example for lab/staging use.
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: agent-lab
    replica: agent-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - node-exporter:9100

  - job_name: self
    static_configs:
      - targets:
          - 127.0.0.1:9095

remote_write:
  - name: central
    url: https://metrics-receiver.example.internal/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 10
      max_samples_per_send: 2000
      batch_send_deadline: 5s
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.pem
```

This template requires **replacing the receiver URL, exporter DNS, CA/token, and network policy** to actually run. If running an isolated lab without a real receiver, stand up a test receiver per official docs rather than pushing telemetry to an unauthorized address. Port 9095 is used across **all examples in this lesson** because we **explicitly specify** `--web.listen-address=0.0.0.0:9095`; do not rely on a default port.

**Do not include in Agent YAML:**

```yaml
# CONTRAINDICATED in Agent mode: do not mix into Agent config.
rule_files:
  - /etc/prometheus/rules.yml
alerting:
  alertmanagers: []
remote_read: []
```

Sections involving **rules, alerting, and remote_read** are forbidden/non-functional in Agent mode on corresponding versions; the snippet above is only an **anti-pattern**, not a file to copy/run.

### 6.1. Is at Least One `remote_write` Required?

**Architecturally: yes**, if you want the Agent to forward metrics and deliver value. Some 2.x versions required at least one remote-write target to load config successfully; modern 3.x versions may allow a config with no `remote_write`, yet **the Agent will ship data nowhere**. Even if startup succeeds, never sign off on acceptance without a configured receiver and an actual delivery test.

### 6.2. Config Only Describes Scrape/Remote; It Does Not Decide Mode

The exact same YAML with `scrape_configs` and `remote_write` **can be run in Server mode** if `--agent` is omitted on 3.x. A config file named `agent.yml` also does not prove Agent mode. The source of truth is **binary + startup args + runtime behavior**.

## 7. Starting a 3.x Binary in the Lab in a Verifiable Way

```bash
# Step 1: binary version and capabilities.
prometheus --version
prometheus --help

# Step 2: validate config with promtool of the same version.
promtool --version
promtool check config --agent /etc/prometheus/agent.yml

# Step 3: start Prometheus Agent.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=127.0.0.1:9095
```

**Prerequisites:** binary supports `--agent` and `promtool check config --agent`, WAL directory is writable, and the remote_write endpoint has network reachability/credentials. If an older `promtool` lacks `--agent`, inspect its `promtool check config --help` and use its syntax; do not treat an unknown flag error from promtool as proof the Agent binary lacks support.

### 7.1. Versions 2.32–2.55

```bash
# Valid in 2.x branch with the Agent feature flag.
prometheus \
  --enable-feature=agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=127.0.0.1:9095
```

**Do not run the 2.x command on 3.x**. For both, inspect `--help` to see which storage-agent/retention options that version accepts.

### 7.2. Do Not Reuse an Old Server TSDB Volume for Agent

```text
/var/lib/prometheus-server/   # Server TSDB data via --storage.tsdb.path
/var/lib/prometheus-agent/    # Agent WAL data via --storage.agent.path
```

Keep the two directories separate. Before switching from Server to Agent, complete backups/retention/rule/query migration per procedure. Never swap paths to point the Agent to the same Server data directory; never let two processes write to a shared volume.

## 8. Starting via systemd: Flags Must Be in the Real `ExecStart`

On Linux running Prometheus as a systemd service, what matters most is the **actual command executed** by systemd, not internal docs.

```ini
# /etc/systemd/system/prometheus-agent.service — lab template; adjust permissions/paths.
[Unit]
Description=Prometheus Agent (remote-write only)
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=prometheus
Group=prometheus
ExecStart=/usr/local/bin/prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=127.0.0.1:9095
Restart=on-failure
RestartSec=5s
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

**This template is for Prometheus 3.x.** Line continuations in `ExecStart` follow systemd syntax; verify with `systemd-analyze verify` on the real host and inspect `systemctl cat`. Pre-create the `prometheus` account, a writable WAL directory for that account, and readable config/secret files with proper permissions.

### 8.1. Operational Verification Sequence

```bash
# Inspect unit file and overrides/drop-ins.
sudo systemctl cat prometheus-agent.service
sudo systemd-analyze verify /etc/systemd/system/prometheus-agent.service

# Run only after reviewing/approving the new config.
sudo systemctl daemon-reload
sudo systemctl restart prometheus-agent.service

# Verify status, command line, and logs.
systemctl status prometheus-agent.service --no-pager
systemctl show prometheus-agent.service -p ExecStart -p MainPID
journalctl -u prometheus-agent.service -n 100 --no-pager
```

**Note:** running `systemctl restart` mutates service state. In production, follow change management and prefer rolling/canary rollouts. These commands are examples for learners to run in a lab, not steps executed in this lesson.

### 8.2. Sources of Command Divergence

| Source | Risk |
|---|---|
| `ExecStart` in main unit | Mistakenly keeping `--enable-feature=agent` after upgrading to 3.x |
| Override in `/etc/systemd/system/...service.d/*.conf` | Completely overrides old `ExecStart` |
| `EnvironmentFile` | Variables substituted differently from expectations |
| Wrapper shell script | Script selects a different binary/flags than the unit |
| Binary via symlink | `prometheus --version` in shell differs from the binary systemd runs |
| Multiple services | Both Server `prometheus.service` and Agent `prometheus-agent.service` running |

**Priority verification sources:** `systemctl cat` + `systemctl show ... ExecStart/MainPID` + the running PID's command line, followed by HTTP runtime/logs checks.

### 8.3. Inspecting Process Flags on Linux

```bash
pid=$(systemctl show --value -p MainPID prometheus-agent.service)
tr '\0' ' ' < "/proc/$pid/cmdline"
```

This reflects the **process `argv`** stored by the kernel (if readable), not YAML contents. Never print command lines to public logs if flags hold secrets; using `authorization.credentials_file` is far better than passing tokens directly in startup args.

## 9. Docker: Entrypoint/Command Ordering and Ports

A Prometheus 3.x image can run in Agent mode via `--agent`, but you must **check the actual image tag and help**. Example:

```bash
# Use a 3.x image vetted/digest-pinned in your organization.
# Specific tag is illustrative only, not a default recommendation for production.
docker run --rm \
  --name prometheus-agent-lab \
  --network monitoring-lab \
  -p 127.0.0.1:9095:9095 \
  -v /lab/agent.yml:/etc/prometheus/agent.yml:ro \
  -v /lab/prometheus-agent-data:/prometheus-agent \
  quay.io/prometheus/prometheus:v3.16.0 \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/prometheus-agent \
  --web.listen-address=0.0.0.0:9095
```

This is an **argument-passing example**, not guaranteed to work verbatim on any machine: Docker network `monitoring-lab`, bind-mount paths, receiver DNS, and volume write permissions must be prepared. Image tags must be verified against internal registries and pinned per policy; avoid `latest` in production.

### 9.1. Verifying the Running Image and Container

```bash
# Binary version directly inside the image.
docker run --rm \
  --entrypoint /bin/prometheus \
  quay.io/prometheus/prometheus:v3.16.0 \
  --version

# Image ID, actual configured args, and container state.
docker inspect prometheus-agent-lab \
  --format 'Image={{.Image}} Path={{.Path}} Args={{json .Args}}'

docker logs --tail 100 prometheus-agent-lab
```

**Inspect `docker inspect` and logs of the real container**, not just compose source YAML. A new image could run with an old command after a botched rollout; env vars/entrypoints can also alter behavior.

### 9.2. Default Port Warning

The Agent intro docs mention port **9095**, while some CLI docs display `--web.listen-address=0.0.0.0:9090` as default. To avoid confusion, **this lesson always sets `--web.listen-address=...:9095` explicitly**. In production, verify the port from process argv, logs, Service, and the actual listening socket.

**Never treat `9095` as an invariant indicator of mode.** Server mode can also listen on 9095 if configured; Agent can listen on 9090 or another port.

## 10. Kubernetes: `args` Must Match the Image, Not Just Helm Values

Example container section of a Kubernetes `Deployment`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus-agent-lab
  namespace: monitoring
spec:
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-agent-lab
  template:
    metadata:
      labels:
        app: prometheus-agent-lab
    spec:
      containers:
        - name: prometheus-agent
          image: quay.io/prometheus/prometheus:v3.16.0
          args:
            - --agent
            - --config.file=/etc/prometheus/agent.yml
            - --storage.agent.path=/prometheus-agent
            - --web.listen-address=0.0.0.0:9095
          ports:
            - name: http
              containerPort: 9095
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: http
            periodSeconds: 30
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /prometheus-agent
      volumes:
        - name: config
          configMap:
            name: prometheus-agent-lab
        - name: agent-wal
          emptyDir: {}
```

**This is a learning manifest**, insufficient for production: the ConfigMap must exist; if `agent.yml` references secrets, mount a Secret separately; `emptyDir` loses data when the Pod is deleted/recreated, so **it does not guarantee WAL backlog recovery when a Pod moves nodes**. Production requires proper persistence/PVCs, `securityContext`, resources, NetworkPolicies, and lifecycle tuning.

### 10.1. Fetching Deployed Command/Args

```bash
# Inspect live YAML in the API server.
kubectl -n monitoring get deployment prometheus-agent-lab -o yaml

# Check image, command/args, and running Pod state.
kubectl -n monitoring get pods -l app=prometheus-agent-lab -o wide
kubectl -n monitoring describe pod -l app=prometheus-agent-lab

# Read Agent startup logs (select a specific Pod if multiple exist).
kubectl -n monitoring logs deploy/prometheus-agent-lab \
  -c prometheus-agent --tail=100
```

Use your real release/namespace/service names rather than copying all lab values. When using Helm or Prometheus Operator, rendered manifests can differ from templates/values; verify the **live PodSpec and running binary**, not just `values.yaml`.

### 10.2. Helm Values and the "Double-Dash Prefix" Bug

Some Helm charts declare `extraFlags` as **flag names without the `--` prefix**, then prepend dashes in the template during rendering. If a user passes `--agent` into such a field, the PodSpec may become `----agent` (invalid). Other charts expect full args.

**There is no universal Helm syntax across all charts.** The right approach:

1. Check the schema of the **installed chart version**.
2. Render `helm template` in CI or staging.
3. Read the actual `args` in the manifest and Pod.
4. Verify the binary supports the flag via `--help`.
5. Confirm runtime mode via logs/APIs/features endpoint.

**Illustrative-only** example table:

| Chart value input | If chart prepends `--` | Result |
|---|---|---|
| `agent` | `--agent` | May work on Prometheus 3.x |
| `--agent` | `----agent` | Broken |
| `enable-feature=agent` | `--enable-feature=agent` | Only appropriate for Prometheus 2.x |

**Never edit production chart templates by guesswork.** Inspect rendered outputs before deploying.

## 11. Validating the Config File in the Exact Mode

Parsing valid YAML **does not mean** the YAML is valid for Agent mode. For example, a Server config with `rule_files` or `remote_read` may pass Server startup yet be rejected when loaded by Agent.

### 11.1. With `promtool` Supporting `--agent`

```bash
promtool --version
promtool check config --help

# Validate Agent config against Agent rules.
promtool check config --agent /etc/prometheus/agent.yml
```

**A PASS result from `promtool`** only verifies config syntax and referenced files within the tool's scope; it does not prove:

- Receiver DNS resolves from the container/Pod.
- Secret/token is valid for the tenant.
- Receiver TLS chain/CA is valid.
- Receiver supports the configured protobuf version.
- The Agent is actually being started with `--agent`.
- Samples have appeared at the backend.

### 11.2. If `promtool` Does Not Support `--agent`

Older versions may lack an equivalent flag or have different semantics. Do not try to work around it by removing `rule_files` just to pass and skipping version checks. Check `promtool check config --help` for the installed release, and test starting a canary in a lab environment to verify behavior.

**Important:** `promtool --version` and `prometheus --version` must match, because running a newer promtool to validate YAML for an older binary (or vice versa) can miss incompatibilities.

## 12. Runtime Proof 1 — Startup Logs Must Clearly State Agent

When Prometheus 3.x starts, logs in current releases resemble:

```text
Starting Prometheus Agent ... mode=agent ... version=...
```

**The line above shows the pattern, not an exact guaranteed log format**; Prometheus log formatting/wording can vary by release and `log.format` settings. On 2.x releases, logs may use different phrasing, so:

1. Confirm the process ID/container ID associated with the log.
2. Look for mode/Agent details during startup, not just "Server is ready to receive web requests."
3. Check logs for zero config/storage load/remote-write errors.
4. Cross-check against runtime APIs and data directory structure.

### 12.1. Logs Are One Piece of Evidence, Not Full Acceptance

Old logs from a container before a restart may say `mode=agent` while the new process is Server mode. Always **read the latest logs of the exact PID/Pod**, then verify a runtime endpoint on the live process.

## 13. Runtime Proof 2 — HTTP Build Info and Flags

With Agent listening on `127.0.0.1:9095` in the lab example:

```bash
# Build info: the running version, which differs from host shell binary if image differs.
curl -sS http://127.0.0.1:9095/api/v1/status/buildinfo

# Flags the Prometheus process was configured with.
curl -sS http://127.0.0.1:9095/api/v1/status/flags
```

Build info typically includes `version`, `revision`, `branch`, `buildDate`, and `goVersion`. Exact structure may vary, but the goal is **identifying the exact binary listening**.

**Abbreviated illustrative** `flags` response for Agent 3.x:

```json
{
  "status": "success",
  "data": {
    "agent": "true",
    "config.file": "/etc/prometheus/agent.yml",
    "storage.agent.path": "/var/lib/prometheus-agent",
    "web.listen-address": "127.0.0.1:9095"
  }
}
```

`/api/v1/status/flags` returns values as **strings** in the documented API, not necessarily JSON booleans. If a build omits the `agent` field or uses a different format, do not guess from its absence; proceed to the next runtime proof step plus logs/process command line.

### 13.1. Why `--version` on Your Laptop Is Not Enough

```text
Laptop host: prometheus --version → 3.x
Container: image pinned v2.55 → binary 2.x
Helm YAML: args --agent
Result: container may CrashLoop due to unknown flag.
```

**Always get the version from the binary inside the image/Pod** or `/api/v1/status/buildinfo` while running. Never mix info from a different environment.

### 13.2. Checking Loaded Config Differs from Checking Mode

```bash
curl -sS http://127.0.0.1:9095/api/v1/status/config
```

This endpoint confirms `scrape_configs` and `remote_write` **are loaded**; however, its payload may contain endpoint names/secret references and is not standalone proof of Agent mode. Protect status APIs with proper network policies/auth. **Do not expose config payloads in logs.**

## 14. Runtime Proof 3 — `/api/v1/features` in Prometheus 3.8+

Prometheus **3.8 and later** expose the HTTP API `GET /api/v1/features` listing enabled/disabled features, including mode when implemented under the current schema.

```bash
curl -sS http://127.0.0.1:9095/api/v1/features
```

Data structure model:

```json
{
  "status": "success",
  "data": {
    "prometheus": {
      "agent_mode": true
    }
  }
}
```

Seeing `data.prometheus.agent_mode == true` on the **endpoint of the inspected process** is direct runtime evidence that Agent mode is active. In Server mode per API docs, this property may be `false` or omitted under the "false may be omitted" rule.

**Do not apply this endpoint check to Prometheus 2.x or 3.0–3.7.** If an older version returns 404, it proves the endpoint is unsupported—**not that it is in Server mode**. For those versions, rely on `status/flags`, command line, logs, and behavior.

### 14.1. Classifying Responses Accurately

| Result of calling `/api/v1/features` | Interpretation |
|---|---|
| HTTP 200, `data.prometheus.agent_mode=true` | Agent mode is enabled (per supported version contract) |
| HTTP 200, `agent_mode=false` | Agent mode is not enabled |
| HTTP 200, `agent_mode` missing | Could be false/omitted or different schema; check version |
| HTTP 404 on older version | Endpoint unsupported; **do not infer mode** |
| HTTP 401/403 | Auth/proxy error; **do not infer mode** |
| Connection refused/timeout | Wrong address/container/port or process down; **do not infer mode** |

**A proper health checker must never report "Server mode" merely because it could not reach the features endpoint.** Unverified mode must be marked **UNKNOWN** until evidence is gathered.

## 15. Runtime Proof 4 — Query/Rules Behavior and Agent UI

A properly running Agent **does not support local PromQL querying, alerting rules, or recording rules**, even though it keeps web/status/targets APIs. This can serve as a **supporting check**, but not the sole criterion because a proxy can block query endpoints even in front of a Server.

### 15.1. Probing Query to Help Distinguish

```bash
curl -i -sS --get 'http://127.0.0.1:9095/api/v1/query' \
  --data-urlencode 'query=up'
```

In **Server mode**, the local query endpoint normally executes and returns `status="success"` when the query is valid and the service is ready. In **Agent mode**, querying is not provided; the exact response (HTTP status/body) **depends on version/route handling**, so never hardcode "Agent always returns 404" or "Agent always returns 422."

### 15.2. Agent UI and Targets

Access the Agent web UI on the configured port. The targets/service discovery/status pages remain useful for verifying scrape config, but **there is no Server-style query console**. Never assume a UI labeled "Prometheus" means Server mode.

### 15.3. Why "Local Query Failed" Does Not Prove Agent

Query failure can occur because:

- Server mode sits behind a proxy blocking `/api/v1/query`.
- Server mode just restarted and is not Ready yet.
- Misconfigured `--web.route-prefix`/reverse proxy.
- HTTP auth lacks query permissions.
- Invalid syntax or excessive samples in the expression.
- Connecting to the **wrong port or wrong Pod**.

Therefore, **primary runtime proof** comes from `--version`/flags/logs + `/api/v1/features` (when available). Disabled query behavior is only a **supporting signal**.

## 16. `/-/healthy` and `/-/ready` Verify Neither Mode Nor Pipeline

```bash
curl -i http://127.0.0.1:9095/-/healthy
curl -i http://127.0.0.1:9095/-/ready
```

General meaning:

- `/-/healthy`: the HTTP service process is healthy per endpoint conditions.
- `/-/ready`: the process is considered ready to serve its HTTP endpoints.
- Neither **proves the receiver is receiving remote writes**, checks individual target exporters, or replaces `data.prometheus.agent_mode`.

An Agent can still report Ready even when:

- The `remote_write` endpoint has DNS failures.
- The token expired and the receiver returns HTTP 401/403.
- The receiver returns HTTP 429 and queue backlog climbs.
- The WAL nears capacity limits during an extended outage.
- `write_relabel_configs` filters out all outbound data.

**Production readiness/liveness and data-pipeline SLOs are two separate monitoring layers.** Configuring a liveness probe to restart the Agent whenever the receiver loses network can increase churn/replay cost without fixing the remote backend.

## 17. Runtime Proof 5 — Agent Actually Scrapes and Remote Writes

Even after confirming `agent_mode=true`, verify the **data path**. An Agent can run in the right mode yet deliver zero samples due to config/receiver issues.

```mermaid
flowchart TD
    A["Agent process in right mode?"] --> B{"Targets exist and scrape?"}
    B -->|"No"| C["Check discovery, relabel, exporter auth"]
    B -->|"Yes"| D{"Remote_write configured?"}
    D -->|"No"| E["No destination; fix config"]
    D -->|"Yes"| F{"Queue sending batches successfully?"}
    F -->|"No"| G["WAL/queue/retry/auth/TLS/receiver"]
    F -->|"Yes"| H{"Remote backend query sees samples?"}
    H -->|"No"| I["Tenant, labels, ingestion delay, filtering"]
    H -->|"Yes"| J["Agent mode + pipeline verified"]
```

### 17.1. Checking Scraped Targets

```bash
curl -sS http://127.0.0.1:9095/api/v1/targets
```

Check target health, labels after relabeling, last scrape, and scrape errors if any. **A healthy target does not mean all of its metrics are sent remotely**: `metric_relabel_configs` and `write_relabel_configs` may drop specific series.

API versions/routes may differ in Agent; use both the Targets UI and scrape logs when needed instead of hardcoding a single JSON field.

### 17.2. Checking the Agent's Own Metrics

```bash
curl -sS http://127.0.0.1:9095/metrics
```

Look on the **actual process** for common remote-write metrics:

| Metric (version-dependent) | What to read |
|---|---|
| `prometheus_remote_storage_samples_pending` | Is there sample backlog in shard queues? |
| `prometheus_remote_storage_samples_total` | Has the sender reported sending samples successfully? |
| `prometheus_remote_storage_samples_retried_total` | Are there temporary errors and retries? |
| `prometheus_remote_storage_samples_failed_total` | Are there permanent failures? |
| `prometheus_remote_storage_samples_dropped_total` | Are samples filtered/dropped by some reason? |
| `prometheus_remote_storage_shards` | How many shards are active? |
| `prometheus_remote_storage_shards_desired` | Does the sender want more shards but is capped? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Progress of timestamps delivered to destination? |

**Names/labels can change across versions**, as Prometheus `/metrics` self-metrics lack the same stability guarantees as HTTP APIs. Use the exact names seen on the Agent; avoid copying old dashboards and assuming remote write is inactive because a metric was renamed.

### 17.3. Inspecting Per-Destination Metrics

If multiple `remote_write` URLs exist, check the matching `remote_name`/`url` labels:

```promql
# Run this query on the monitoring system collecting Agent self-metrics,
# NOT on the local Agent (Agent has no PromQL engine).
prometheus_remote_storage_samples_pending{remote_name="central"}
```

```promql
rate(
  prometheus_remote_storage_samples_total{
    remote_name="central"
  }[5m]
)
```

**Trap:** putting a PromQL query in an Agent doc and having learners test `/api/v1/query` directly on the Agent; that is the **wrong path**. Query from the remote backend receiving self-scrape data or from an independent monitoring Prometheus Server.

### 17.4. Verifying Actually at the Receiver

With the example config:

```yaml
global:
  external_labels:
    cluster: agent-lab
    replica: agent-a
```

On the **central backend**, query:

```promql
up{job="self",cluster="agent-lab",replica="agent-a"}
```

Samples must have the right labels/timestamps and reasonable freshness. **Query at the remote backend**, not at `http://agent:9095/api/v1/query`. If the backend uses tenant isolation, query **the right tenant**. HTTP 2xx on the sender proves sends succeeded, but does not replace checking data visibility on the backend query path.

### 17.5. If the Receiver Fails, the Agent Is Still an Agent

An Agent in the right mode holds backlog in WAL when remote write fails. Do not judge mode solely by `samples_total > 0`: if freshly started, scraping nothing yet, or the receiver is temporarily unavailable, sent metrics can be 0. Mode proof and pipeline proof are **two distinct checks**.

## 18. A Three-Tier Acceptance Methodology

| Tier | Question | Evidence |
|---|---|---|
| **Binary/version** | Which flag does the actual image/bin support? | `--version`, `--help`, build info |
| **Runtime/mode** | Is the live process actually an Agent? | argv/logs, `status/flags`, `features.agent_mode` if supported |
| **Pipeline/data** | Are scraping and remote write actually running? | targets, sender metrics, remote backend query |

**Only mark "Agent accepted" when all three tiers pass.** Pod Running/Ready is a helpful prerequisite, not sufficient proof.

### 18.1. Short Verification Checklist Under 5 Steps

1. `prometheus --version` from **the exact running binary/image**.
2. `--help` confirms the flag for that version; real `argv` contains that flag.
3. Startup logs and `status/flags` contain Agent evidence.
4. `/api/v1/features` on 3.8+ confirms `data.prometheus.agent_mode=true`.
5. Targets/remote-write sender/actual receiver all have evidence.

### 18.2. Example Status Check via `curl` + `jq`

```bash
# Only applies to Prometheus >= 3.8 with /api/v1/features.
# jq must be pre-installed in the shell environment.
curl --fail-with-body --silent --show-error \
  http://127.0.0.1:9095/api/v1/features \
  | jq -e '.status == "success" and .data.prometheus.agent_mode == true'
```

Exit code 0 from `jq -e` in the example indicates the field is strictly `true`. If the command fails, **classify**: endpoint absent due to version, HTTP auth/connection error, invalid JSON, or `agent_mode` not true. Never declare "Server mode" when evidence is missing.

### 18.3. For Versions 3.0–3.7 or 2.x

```bash
# Do not rely on /api/v1/features on unsupported versions.
curl -sS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -sS http://127.0.0.1:9095/api/v1/status/flags
curl -sS http://127.0.0.1:9095/api/v1/status/config
```

Then inspect **startup logs**, `argv`, and disabled query behavior. If evidence is insufficient, return status **UNVERIFIED** and investigate further; never default to PASS.

## 19. Why Not Rely Solely on `prometheus_build_info`?

`prometheus_build_info` (when exposed) reports the process version/build. It **is not a guaranteed "agent_mode=1" metric**. The same Prometheus 3.x binary can run as Server or Agent depending on startup flags; identical build versions do not prove mode.

Similarly:

- `process_start_time_seconds` indicates recent process restarts, not mode.
- `up{job="prometheus"}` only indicates **scraping self-metrics succeeded**.
- `prometheus_tsdb_head_series` if present indicates a Server TSDB, but its absence could be due to metric renaming/filtering.
- `prometheus_remote_storage_samples_total` can appear in **Server mode** with remote write enabled, so its presence does not prove Agent.

**The strongest proof in 3.8+** is the runtime feature `agent_mode`, combined with version/process args.

## 20. Checking the Agent WAL Path and Write Permissions

Agent mode uses the path configured with:

```text
--storage.agent.path=/var/lib/prometheus-agent
```

At startup:

1. The directory must be properly created/mounted.
2. Process UID/GID needs read/write and lock permissions.
3. Disk needs free space for backlog when the remote-write receiver is interrupted.
4. Never share the same path with a Server TSDB or another Agent simultaneously.
5. After restart, inspect WAL replay/recovery logs and sender progress.

### 20.1. Write Permission Errors

Example:

```text
Agent binary has --agent.
YAML config is valid.
Agent WAL path /var/lib/prometheus-agent is not writable.
Result: startup may fail even with the right mode flag.
```

The fix is **correcting permissions/mount path for the runtime account**, not deleting `--agent` just to "make it start." On Kubernetes, check `securityContext.fsGroup`/`runAsUser`/storage class; never run `chmod -R 777` on volumes holding telemetry.

### 20.2. Do Not Leave Storage Path Relative in Production

`--storage.agent.path=data-agent/` is an example relative path. With systemd/containers, working directories can vary. In production, **specify an absolute path** and clear mount/backup policies so the WAL does not land on an unexpected filesystem.

### 20.3. Do Not Disable the Lockfile Recklessly

`--storage.agent.no-lockfile` (if supported) alters file locking behavior. Do not enable it to "bypass" lock errors when two processes share a volume. First identify the process, volume mount, and lock owner; change lock policies only under a proper design confirmed by version documentation.

## 21. Agent WAL Retention by Version and Remote Write Reliability

The Agent WAL buffers data temporarily when the receiver is unavailable, but **is not a historical query store**. Early Agent docs described short buffer windows, while current 3.x CLIs have:

```text
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
```

These are two parameters **applied at WAL truncation time**; values can differ across versions. **Do not turn `max-time=4h` into "an exact 4-hour safety SLA for all samples."** Data-loss scenarios still include:

- Receiver unavailable longer than the WAL can retain.
- Disk full/deleted volume or recreated Pod `emptyDir`.
- Queue backlog growing because receiver capacity is below incoming sample rate.
- Labels/samples dropped by `write_relabel_configs` policy.
- Receiver rejecting 4xx due to auth, timestamps, schema, or quota.
- Older samples truncated from the WAL before remote write can deliver them.

### 21.1. Conditional Retention Configuration

```bash
# ONLY if the binary/version supports the corresponding Agent retention flags.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --storage.agent.retention.min-time=5m \
  --storage.agent.retention.max-time=4h \
  --web.listen-address=127.0.0.1:9095
```

**Do not set `max-time` to 30 days to replace a backend**, because WAL size, CPU/replay, catch-up throughput, and disk must be sized. More importantly, versions may enforce different limits/truncation behaviors, so verify with actual docs/metrics.

### 21.2. Simple Outage Duration Sizing

Suppose an Agent collects 20,000 samples/second and the receiver loses connectivity for 15 minutes:

```text
New samples during outage:
20,000 × (15 × 60) = 18,000,000 samples.
```

Eighteen million samples is the amount **requiring logical buffering/replay**, not 18 MB or 18 million disk bytes; WAL encoding, label/series records, histograms, compression, and overhead make byte size very different.

If the receiver after recovery processes 30,000 samples/s while scraping continues producing 20,000/s:

```text
Net backlog drain throughput = 30,000 - 20,000 = 10,000 samples/s.
Ideal drain time = 18,000,000 / 10,000 = 1,800s = 30 minutes.
```

This calculation assumes zero WAL loss, the receiver accepts all requests, no retries/throttling, and sufficient RAM/disk. If the receiver only handles 15,000/s while incoming is 20,000/s, backlog **continues growing** even after the network recovers.

## 22. Agent Mode Does Not Automatically Replace a Complete Monitoring System

In Server mode, you might use:

```yaml
rule_files:
  - /etc/prometheus/rules.yml
```

Agent mode **does not evaluate these recording/alerting rules**. When migrating Server→Agent, you must:

1. Inventory existing recording rules and alerting rules.
2. Move rule evaluation to a backend with a PromQL/rule engine, or an appropriate central Prometheus Server.
3. Confirm remote metrics include **all labels and series** the rules require.
4. Verify `for`/`keep_firing_for`, delays, evaluation intervals, and Alertmanager routing.
5. Switch Grafana datasources to the central query backend.
6. Maintain monitoring for the **Agent process/remote-write pipeline** even when the receiver malfunctions.

**Without these steps, the Agent may report Ready yet the organization loses alerting capability.**

### 22.1. Do Not Confuse "Agent Is Scraping" with "Alerting Has Migrated"

The Agent still produces scrape metrics (such as `up`) and forwards them remotely per config. Yet `up == 0` **only becomes an alert** if a rule engine elsewhere evaluates it. Self-scraping the Agent is not equivalent to running an alert manager.

## 23. Startup Flag Failure Scenarios Across Versions

| Symptom | Likely cause | First check |
|---|---|---|
| 2.x reports `unknown flag: --agent` | Binary predates standalone flag | `--version`/`--help`; use `--enable-feature=agent` per 2.x |
| 3.x runs Server despite YAML named agent | Missing `--agent` or old 2.x flag dropped | `status/flags`, logs, `features.agent_mode` if available |
| 3.x logs warning about `agent` feature | `--enable-feature=agent` no longer appropriate | Switch to `--agent` in startup args |
| Config rejected in Agent | Contains `rule_files`, `alerting`, or `remote_read` | `promtool check config --agent` and startup error |
| Agent process CrashLoops on start | Wrong flag, WAL permissions, missing mount, invalid config | `kubectl logs --previous`/systemd journal |
| Agent runs yet remote has no data | Missing `remote_write`, filter, TLS/auth, backend error | `status/config`, sender metrics, receiver query |
| Agent UI runs on 9090 instead of 9095 | Configured/default port differs | `--web.listen-address` from process/flags |
| `/-/ready` 200 but local query fails | **May actually be a working Agent** | Verify mode via features/flags/logs; do not treat query as readiness |
| `/api/v1/features` returns 404 | Version before 3.8/different route | `status/buildinfo`, `status/flags`, process logs |
| Agent logs show 3.x while PodSpec says 2.x | Old logs/Pod/container, incomplete rollout | Check imageID, PID, revision, deployment selector |
| Agent WAL placed in Server data path | Wrongly using `--storage.tsdb.path`/volume | Check flags, mounts, prevent overlapping writes |
| Large remote-write backlog after restart | Slow receiver, WAL replay, shard tuning | Sender/receiver metrics and WAL progress |
| `promtool check config` PASSES yet startup fails | Binary mismatch or runtime permissions | Compare versions, WAL path, remote TLS/config |
| `remote_write` loaded yet 0 samples | Targets not scraping, relabel drop, receiver error | Targets + pending/failed/dropped/sent |
| Some Agent Pods in right mode, some wrong | Rolling update/two ReplicaSets active | List **each Pod** and its runtime version/mode |

### 23.1. Handling `unknown flag`

**Never blindly delete the flag and restart.** Removing `--agent` from 2.x so the process comes up in Server mode alters operational semantics. Use the valid flag for the required binary **or upgrade the binary**, then verify mode.

### 23.2. Handling Accepted Config with Wrong Mode

**Never just rename `prometheus.yml` to `agent.yml`.** Fix the actual command line, restart inside a change window, and verify process args, status flags, and backend samples. Have an automated test catching the exact "ready yet `agent_mode=false`" case.

## 24. Runbook: Upgrading Prometheus Agent 2.x → 3.x

This is a general procedure for workloads **already running Agent mode on 2.x**, not for turning a full Server into an Agent while ignoring rules/querying.

### Phase A — Pre-Change Inventory

1. Identify the binary/image tag and `prometheus --version` across all running replicas.
2. Record real `argv`, `/api/v1/status/flags`, loaded scrape config, and `remote_write`.
3. Confirm the `--enable-feature=agent` feature flag currently in use.
4. Capture baselines: queue pending, samples sent/retried/failed, WAL lag, scrape targets, RAM, disk, and receiver freshness.
5. Check receiver protocol and auth/TLS; v3 may introduce default changes **not directly tied to Agent** (e.g., scrape protocols, validation) requiring review against the migration guide.
6. Pin image digests, review target version release notes, and confirm rollback capability.

### Phase B — Updating Flags and Config

Change:

```text
Prometheus 2.x:
  --enable-feature=agent
```

to:

```text
Prometheus 3.x:
  --agent
```

**Do not keep both "just to be safe."** Remove the old Agent flag after switching, ensuring any other feature flags remain valid in 3.x. Keep `--storage.agent.path` pointing to a **compatibly designed** Agent WAL path; do not mix with `--storage.tsdb.path`.

Run beforehand:

```bash
prometheus --version
prometheus --help
promtool --version
promtool check config --agent /etc/prometheus/agent.yml
```

### Phase C — Canary / Rolling Update

1. Deploy one Agent 3.x instance with **controlled non-overlapping scrape scope** or replica labels ensuring downstream dedup.
2. Confirm startup logs identify Agent and `argv` contains `--agent`.
3. On 3.8+, verify `/api/v1/features` returns `data.prometheus.agent_mode=true`.
4. Check target list, scrape success, and relabeling.
5. Observe sender metrics over several scrape/batch cycles, not just at container Ready.
6. Query the receiver in the right tenant to verify series/timestamps and external labels.
7. Expand rollout only when freshness, error rates, and data coverage match accepted baselines.

### Phase D — Acceptance and Rollback

| Acceptance criterion | Requirement |
|---|---|
| Correct binary | `buildinfo.version` matches planned version |
| Correct real flag | `--agent` in 3.x argv |
| Correct mode | Agent mode feature or combination of flags+logs+behavior |
| Correct WAL path | Each Agent writes to its own path with permissions and persistence |
| Correct scrapes | Targets healthy/labels match scope |
| Healthy queue | Backlog, retries/failures within bounds |
| Data received properly | Canary metric visible from receiver |
| Alerting intact | Central owners evaluating rules |
| Rollback | Old image/flags/config saved and WAL compatibility checked |

**Rollback must consider data format.** Never assume an older version can read all WAL written by a newer version, especially if experimental feature flags altered encoding. Across complex versions/features, prepare snapshots/backups and a plan to create a fresh WAL path, accepting the tradeoff of losing backlog if forced to switch.

## 25. Runbook: Migrating Prometheus Server → Agent

This is an **architecturally impactful** change, because Server TSDB and Agent WAL differ. A proper plan must list:

### 25.1. What Is Lost Locally

- Local PromQL queries via `/api/v1/query`/`query_range`.
- Local rule evaluation, recording, and alerting.
- Local TSDB blocks/retention for reading historical data.
- Certain APIs/metrics tied to the Server TSDB/query engine no longer hold the same meaning.

### 25.2. What Must Replace Them

- A central metrics backend supporting **Remote-Write ingestion** and a query interface.
- Recording/alerting rule evaluation elsewhere and Alertmanager routing if used.
- Grafana datasources for dashboards previously pointing to the local Server.
- Observability of the Agent itself, remote-write backlog, and receiver.
- Persistence/retention policies for the Agent WAL, volume sizing, and outage recovery.
- Backup/retirement procedure for the old Server TSDB per retention and compliance.

### 25.3. Do Not Switch Directly Using the Same Data Directory

```text
Running Server:
  --storage.tsdb.path=/var/lib/prometheus
  has block history, Head/WAL, index, rules/query

New Agent:
  --agent
  --storage.agent.path=/var/lib/prometheus-agent
  remote_write → central backend
```

**There is no "flip flag and start Agent on the old Server directory" step considered a safe general migration.** Provision a separate volume, migrate removed capabilities, and shut down the Server only after backend queries show all critical metrics.

### 25.4. Watch Out for Duplicate Data During Parallel Runs

If the old Server and new Agent scrape the same exporter and both remote-write to one receiver **with the same labelset**, the backend may suffer duplicate/out-of-order errors or require deduplication. Use external labels with distinct replica identities, configure product-appropriate HA dedup, and define a clear cutover window. Never attach `replica` without understanding downstream SLO rule `group-by` clauses.

## 26. Automated Mode-Check Patterns Across Two Version Branches

An automated CI/CD preflight should separate **binary capabilities** from **deployment runtime**.

### 26.1. Checking Help Text Before Deployment

```bash
# 3.x: check for standalone --agent flag in help.
prometheus --help | grep -- '--agent'

# 2.x: inspect feature flag list for agent.
prometheus --help | grep -- 'enable-feature'
```

**`grep` suits Linux environments** and is not portable across all shells. Merely matching `enable-feature` does not prove a 2.x binary supports `agent`; inspect both the flag list and version.

### 26.2. Checking 3.8+ Runtime with `curl`/`jq`

```bash
#!/usr/bin/env bash
# Example read-only health assertion for Agent 3.8+.
# Requires curl and jq installed; assumes local HTTP access is authorized.
set -euo pipefail

base="http://127.0.0.1:9095"

curl -fsS "$base/-/ready" > /dev/null

features=$(curl -fsS "$base/api/v1/features")
echo "$features" | jq -e \
  '.status == "success" and .data.prometheus.agent_mode == true' \
  > /dev/null

version=$(curl -fsS "$base/api/v1/status/buildinfo" \
  | jq -r '.data.version // "UNKNOWN"')

echo "Agent mode verified on runtime version: $version"
```

This script only proves **mode** and HTTP readiness; it does **not** verify sender/receiver. In a production pipeline, add a remote-write sample smoke test on the backend and rollback logic.

### 26.3. Handling Versions 3.0–3.7 and 2.x

Instead of forcing calls to a nonexistent features endpoint:

1. Check `version`.
2. Read process `argv` (Agent 2.x has the feature flag, Agent 3.x has `--agent`).
3. Cross-check `status/flags` with the real process command.
4. Inspect latest startup logs and UI/disabled query behavior.
5. Query sample at the remote backend.

If still uncertain, mark "**MODE_UNVERIFIED**" and halt rollout. Never silently report PASS just because no errors were seen.

## 27. Practice Lab A — Selecting Flags from Version

Given the scenarios:

| Case | Version reported by `--version` | Recommended startup flag |
|---|---|---|
| A | `2.31.1` | No official Agent mode; must upgrade version |
| B | `2.32.0` | `--enable-feature=agent` |
| C | `2.55.0` | `--enable-feature=agent` |
| D | `3.0.0` | `--agent` |
| E | `3.8.0` | `--agent`; can inspect `/api/v1/features` |
| F | `3.16.0` | `--agent`; check help as secondary flags may change |

**Exercises:**

1. Write the startup command for each case with `--config.file`, `--storage.agent.path`, and `--web.listen-address`.
2. Explain why Case A cannot be solved by adding `agent: true` to YAML.
3. Explain why Case D should not keep `--enable-feature=agent`.
4. List at least three runtime mode proofs for D, E, F.
5. Plan an upgrade from B→E without using old Server TSDB data as the Agent WAL.

**Key answers:** B/C use the feature flag; D/E/F use the standalone flag; every case must inspect the real binary. E/F have the features endpoint; D requires flags/logs/behavior.

## 28. Practice Lab B — Distinguishing Server Ready from Agent Ready

### Synthetic Data

Two services both return HTTP `/-/ready=200`:

```text
Service 1:
  buildinfo.version="3.16.0"
  status.flags.agent="true"
  /api/v1/features -> data.prometheus.agent_mode=true
  local query API disabled

Service 2:
  buildinfo.version="3.16.0"
  status.flags.agent="false"
  /api/v1/features -> data.prometheus.agent_mode=false
  local query API available
```

**Questions:**

1. Which service is definitely Agent per runtime feature? **Service 1**.
2. Which service is Server per sample data? **Service 2**.
3. Why are both Ready? Because readiness does not indicate a specific mode.
4. Could Service 1 still fail to send `remote_write`? **Yes**: the receiver might return 401/429/503.
5. If Service 1 lacks `/api/v1/features` due to an older version, can you label it Server? **No**; other evidence is required.

### Conclusion

**Ready ≠ Agent verified ≠ Remote write verified.** These are three distinct states in the runbook.

## 29. Practice Lab C — Catching Helm Values Errors

Suppose a Helm chart has the template:

```yaml
# Hypothetical template example (not a specific chart)
args:
  - --config.file=/etc/prometheus/agent.yml
  - {{ .Values.agent.extraFlag | printf "--%s" }}
```

A user fills in:

```yaml
agent:
  extraFlag: --agent
```

**Question:** the template expression prepends `--`. The output becomes `----agent`, which the binary rejects. The fix is entering `agent` **for this specific chart**; for other charts, inspect their templates/schemas.

**Safe practice:**

1. Identify chart version and image tag.
2. Render the manifest with `helm template` in staging.
3. Read rendered `containers[].args`.
4. Check `--version`/`--help` of the image.
5. Compare applied PodSpec with rendered output to catch mutating webhooks/overrides if any.
6. Verify runtime mode and samples at the remote backend.

**Never claim every chart expects `extraFlag: agent`.** It only applies to templates that prepend dashes as shown above.

## 30. Practice Lab D — Checking Mode and Pipeline via HTTP

### Preparation

An Agent 3.8+ running in a **lab**, a Remote-Write-compatible receiver, and read access to status on the proper port. Paths and credentials must belong to an authorized environment.

### Part A: Mode Proof

```bash
curl -sS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -sS http://127.0.0.1:9095/api/v1/status/flags
curl -sS http://127.0.0.1:9095/api/v1/features
```

Record:

| Signal | Value to record |
|---|---|
| Version/runtime | *Per real buildinfo* |
| Mode flag | *Per status/flags* |
| `agent_mode` | `true` / `false` / *not supported* |
| Agent port | *Per process flags* |
| Agent WAL path | *Per process flags* |

### Part B: Targets and Remote

```bash
curl -sS http://127.0.0.1:9095/api/v1/targets
curl -sS http://127.0.0.1:9095/metrics
```

Look for:

- Are targets scraping cleanly?
- Are there remote-write metrics for the named destination?
- How is `samples_pending` rising/falling?
- Are `samples_failed_total`/`samples_retried_total` climbing?
- Are there logs of HTTP 401/403/429/5xx to the receiver?

### Part C: Receiver Query

On the **remote backend**, query:

```promql
up{job="self",cluster="agent-lab"}
```

If there is no data, inspect namespace/tenant/external labels, `write_relabel_configs`, queue lag, and the backend's query API. Do not change Agent flags when mode is verified right and the pipeline is what failed.

**Pass criteria:** evidence of **mode + target scrape + remote sample**. All three pieces of evidence must correspond to the same instance and time window.

## 31. Practice Lab E — Drilling Flag Errors Across Versions

*Simulate only on canary/staging. Never intentionally CrashLoop production Prometheus.*

### Scenario 1 — Binary 2.55 Receives `--agent`

Expect startup to fail with `unknown flag`. Check `--help`; switch to `--enable-feature=agent` for that branch.

### Scenario 2 — Binary 3.x Receives `--enable-feature=agent`

Do not rely on the process starting up. Inspect `status/flags`, `agent_mode`, and logs; if Agent is not enabled, fix startup args to `--agent` and restart canary.

### Scenario 3 — Agent Config Contains `rule_files`

Run `promtool check config --agent` (if supported) or canary startup; resolve by migrating rules to the central backend—**never try to enable a query engine inside Agent**.

### Scenario 4 — Wrong Port

Agent listens on 9095, but Kubernetes Service health-checks 9090; probes fail despite the right binary. Check `--web.listen-address`, `containerPort`, Service `targetPort`, and ingress rewrites.

### Scenario 5 — Right Mode, Receiver Loses Network

`agent_mode=true`, targets remain healthy, `samples_retried_total`/pending grow, remote queries lag. This is a **remote-write pipeline failure**, not an Agent flag failure. Restore network/receiver and monitor WAL retention.

## 32. One-Page Runbook: Agent in Wrong Mode After Deploy

```text
Symptom: Pod Ready, unsure whether Agent or Server
  ↓
[1] Read exact runtime version / image digest
  ↓
[2] Match --agent or --enable-feature=agent per version table
  ↓
[3] Inspect real process argv / PodSpec / systemd ExecStart
  ↓
[4] Read latest startup logs + status/flags
  ↓
[5] If >=3.8: /api/v1/features agent_mode=true?
  ↓
       Yes → Agent verified, proceed to pipeline checks
       No  → Fix startup args and restart canary
       Err → Classify version/API/transport; mode still unassigned
  ↓
[6] Targets scrape → remote_write metrics → receiver query
  ↓
       All 3 tiers present → COMPLETED
       Missing             → BLOCKED/UNVERIFIED with specific evidence
```

**No shortcuts:** process starting cleanly does not mean a feature flag took effect; queue sending samples does not prove mode because Server also supports remote write; Agent UI lacking queries is not enough because a reverse proxy can block queries.

## 33. Common Failure Modes and Fixes

| Finding | Do NOT do | What to do |
|---|---|---|
| `--agent` unknown flag on 2.x binary | Strip all flags and let Server mode run | Inspect binary and use 2.x Agent feature flag |
| 3.x logs deprecation/removal of `agent` feature | Ignore because `/-/ready` passed | Switch to `--agent`, confirm runtime |
| YAML named `agent.yml` yet `agent_mode=false` | Assume filename decides mode | Check real startup args |
| New `promtool` PASSES, old Prometheus won't start | Conclude binary is broken | Compare both versions and flags |
| Agent rejects `rule_files` | Look for hacks to enable rule engine | Move rules to central Server/backend |
| `/api/v1/features` missing on 3.7 | Conclude not running Agent | Use logs, flags, argv, and behavior |
| Agent mode true yet `/-/ready` not OK | Switch back to Server mode | Inspect startup/data path/readiness/network |
| `/-/ready` OK yet remote query has no data | Conclude wrong mode | Inspect targets, write relabeling, queue, receiver |
| WAL path unwritable | `chmod -R 777` as quick fix | Fix UID/GID/PVC/storage policies properly |
| Agent and Server mount same TSDB path | Let two processes co-write for HA | Separate data directories |
| Agent `emptyDir` Pod recreated, WAL lost | Lower retention to "fix" | Re-evaluate persistent volume and RPO |
| Remote write 401/403 | Increase shards and retries | Inspect secret/auth/tenant |
| Remote write 429 | Raise `max_shards` immediately | Investigate receiver quotas/capacity |
| Data appears at receiver with wrong labels | Trust command already sent enough | Inspect `external_labels`/relabeling |
| Server→Agent silenced alerts | Add `--agent` one more time | Restore rule evaluation centrally |
| Rollback to old binary can't read new Agent WAL | Delete WAL without evaluation | Check format compatibility, backup, and backlog-loss risk |
| HTTP ports differ from docs | Force every system to use 9095 | Read `--web.listen-address` from process |
| Two Agent replicas share external labels | Ignore duplicate/out-of-order errors | Design replica label + downstream dedup |
| Grafana query pointing at Agent | Try calling `/api/v1/query` on Agent | Point datasource to remote query backend |
| Container image tag is 3.x, logs show 2.x | Trust tag in manifest | Inspect imageID, process buildinfo, rollout status |

## 34. Self-Check Questions

1. **What flag enables Agent in Prometheus 2.32?** `--enable-feature=agent`.
2. **What is the Agent flag in Prometheus 3.x?** `--agent`.
3. **Can Agent mode be enabled solely via YAML `agent: true`?** No.
4. **Is `--enable-feature=agent` still appropriate for Prometheus 3.x?** No; that feature flag was removed from Agent activation.
5. **Do binaries before 2.32 have official Agent mode?** No.
6. **Why run `prometheus --help` on the exact image?** Because flags/defaults change across versions and distros.
7. **Should `promtool --version` match the Prometheus runtime branch?** Yes, to avoid false validation passes/failures.
8. **Does `promtool check config --agent` prove the process is running as Agent?** No; it only checks config.
9. **Does the Agent still pull-scrape exporters?** Yes.
10. **Does the Agent have a local PromQL query engine like Server?** No.
11. **Does the Agent evaluate local recording/alerting rules?** No.
12. **Is `--storage.tsdb.path` the Agent WAL path?** No.
13. **What is the Agent data path flag?** `--storage.agent.path`.
14. **Does the Agent automatically provide local TSDB block retention?** No; it uses a remote-write-optimized WAL.
15. **Does `/-/ready=200` prove Agent mode?** No.
16. **Can Agent mode be Ready while the receiver is down?** Yes.
17. **Which direct endpoint in 3.8+ exposes `agent_mode`?** `GET /api/v1/features`.
18. **If `/api/v1/features` returns 404 on 3.5, what do you conclude?** API unsupported; verify flags/logs/argv.
19. **What is `/api/v1/status/flags` used for?** Cross-checking configured flag values on the process.
20. **What is `/api/v1/status/buildinfo` used for?** Confirming the binary/version/revision actually listening.
21. **Can a Server process have `remote_write` and `samples_total`?** Yes; remote write does not prove Agent mode.
22. **Does `prometheus_build_info` prove Agent?** No; the same binary runs both modes.
23. **If Agent is in the right mode yet no data arrives remotely, what do you check?** Targets, config, WAL/queue sender metrics, receiver/tenant.
24. **Why not use logs from an old Pod to accept a new Pod?** Version/args/mode can differ after rollout.
25. **Can reloading YAML switch Server→Agent?** No; requires changing startup args and restarting.
26. **Will local dashboards keep working after switching Server→Agent?** No; repoint query datasources to the backend.
27. **What happens if alerting rules weren't moved to the backend?** Local alerts are no longer evaluated.
28. **If `storage.agent.retention.max-time=4h`, is backlog guaranteed preserved for four full hours?** No; must consider WAL lifecycle, disk, receiver, and version.
29. **Can enabling Agent make the container lighter yet still spike RAM on label churn?** Yes.
30. **Does `emptyDir` for Agent WAL preserve backlog when a Pod is deleted?** No.
31. **What can happen when two Agents remote-write the same labelset?** Duplicate/ordering issues and need for an HA dedup policy.
32. **If a chart's `extraFlags` prepends `--`, what does passing `--agent` produce?** `----agent` and a startup crash.
33. **Where do you check the port?** `--web.listen-address` in argv/flags, PodSpec/Service, and listener.
34. **Should HTTP query error status be used as the sole Agent detector?** No; proxies/auth/server errors also cause query failures.
35. **Once Agent mode is verified, what extra evidence is needed for production PASS?** Scrape targets are healthy and the receiver queries samples with proper scope/timestamps.

## 35. Checklist Before Signing Off on an Agent Deployment

| Item | Pass condition |
|---|---|
| Module scope | Confirmed workload only needs scrape + forward, no local query dependency |
| Binary version | Version/revision of the **actual process** recorded |
| Version-matched flag | 2.32–2.55 uses `--enable-feature=agent`; 3.x uses `--agent` |
| Help verification | `--help` of real binary confirms flags |
| Startup command | Actual systemd/PodSpec/container argv correct, not inferred from workload name |
| Config syntax | `promtool check config --agent` when version supports it |
| Unsupported sections | No `rule_files`/`alerting`/`remote_read` in Agent config |
| WAL data path | `--storage.agent.path` absolute, mounted writable |
| TSDB separation | Agent and Server do not share a data path |
| Container persistence | Agent WAL volume matches RPO/RTO; no accidental production `emptyDir` |
| Process logs | Latest startup states right mode, zero config/storage errors |
| Runtime flags | `/api/v1/status/flags` aligns with real command |
| Feature API | For Prometheus ≥3.8, `agent_mode=true` |
| Version fallback | Older versions use argv/logs/behavior; do not treat 404 features as Server |
| HTTP port | `--web.listen-address`, liveness/readiness, and Service `targetPort` align |
| Targets | Service discovery, relabeling, scrape health verified |
| External labels | `cluster`/`replica`/environment sufficiently distinguish sources |
| Remote destination | URL/path, protocol, tenant, and auth/TLS accurate |
| Write relabeling | Not accidentally dropping metrics needed for SLIs/alerts |
| Remote-write sender | Pending, retries, failed/dropped, and sent timestamps observed |
| Receiver readback | Canary sample queryable at the right backend/tenant |
| Alerting migration | Local recording/alerting migrated to a system with rule evaluation |
| Grafana migration | Datasource queries remote backend, not Agent |
| HA policy | No duplicate labelsets outside a supported dedup strategy |
| Resource budget | WAL disk, CPU/RAM, network, and outage headroom sized |
| Security | No tokens in command line/logs; status API access restricted |
| Independent monitoring | Monitor detects Agent process/receiver down outside the Agent itself |
| Rollout | Canary conducted, multiple scrape/batch cycles observed, rollback plan ready |
| Change record | Recorded version, flags, config hash, timestamp, and end-to-end evidence |

## 36. Official References

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): Agent definition, differences from Server, disabled features, and `--agent` flag in 3.x.
- [Prometheus — 3.0 migration guide](https://prometheus.io/docs/prometheus/latest/migration/): replacing `--enable-feature=agent` with `--agent` when upgrading from 2.x to 3.x.
- [Prometheus — Current CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, Agent retention/WAL, Agent-only/Server-only scopes.
- [Prometheus — 2.55 CLI flags](https://prometheus.io/docs/prometheus/2.55/command-line/prometheus/): 2.x branch documentation for cross-checking differences.
- [Prometheus — 2.55 Feature flags](https://prometheus.io/docs/prometheus/2.55/feature_flags/): `--enable-feature=agent` when Agent was experimental.
- [Prometheus — Prometheus 2.32.0 release](https://github.com/prometheus/prometheus/releases/tag/v2.32.0): Agent mode initially supported via feature flag on 2.x branch.
- [Prometheus — Prometheus 3.0 Beta announcement](https://prometheus.io/blog/2024/09/11/prometheus-3-beta/): Agent mode stabilized in the 3.0 release series.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/buildinfo`, `status/flags`, `status/config`, `/api/v1/features` (from 3.8).
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config --agent` where supported.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape/discovery/relabeling, `remote_write`, and reload semantics.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queues/shards/batches, WAL backlog, and operational limits when receiver is down.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): distinguishing local Server TSDB and remote storage.
- [Prometheus — 3.x API stability](https://prometheus.io/docs/prometheus/latest/stability/): Agent mode listed as a stable feature in 3.x, while self-exported metrics carry no equivalent API guarantee.

**Remember:** **Prometheus 2.32–2.55 enables Agent with `--enable-feature=agent`; Prometheus 3.x enables Agent with `--agent`.** Never infer mode solely from YAML filenames, Helm releases, port 9095, readiness, or the presence of remote write. Inspect the **real process version**, read `--help`, verify **argv + startup logs + status/flags**, and on **3.8+**, check `data.prometheus.agent_mode=true` in `/api/v1/features`. Then proceed to prove **scrapes produce data and the receiver actually ingests samples**. Only when all three tiers **binary → runtime mode → data pipeline** pass should an Agent deployment be considered complete.
