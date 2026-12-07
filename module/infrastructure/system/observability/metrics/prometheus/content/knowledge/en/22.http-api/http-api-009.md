# Checking /-/healthy, /-/ready, and Lifecycle APIs Requiring Opt-In Flags

## 1. Lesson goals and HTTP API scope

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus scrapes metrics, stores time series in TSDB, evaluates PromQL, executes recording/alerting rules, and supplies data to Grafana. When running Prometheus on VMs, Docker, or Kubernetes, reliable operations require knowing **whether the process is alive**, **whether the server is ready to serve queries**, and **whether configuration/lifecycle control should be exposed over HTTP**.

This lesson focuses on special endpoints:

- `GET/HEAD /-/healthy`: health check signal **at the HTTP handler level**.
- `GET/HEAD /-/ready`: **readiness** signal indicating Prometheus can accept and serve queries.
- `POST/PUT /-/reload`: requests **reloading** Prometheus config and rule files; requires enabling lifecycle control.
- `POST/PUT /-/quit`: requests **controlled graceful shutdown**; requires the same lifecycle flag.
- TSDB Admin HTTP APIs `/api/v1/admin/tsdb/...`: controlled by a **separate** opt-in flag, distinct from lifecycle endpoints.

**Learning objectives:** after this lesson, learners can explain HTTP response semantics, pick suitable Kubernetes probes, run checks with `curl`/`promtool`, establish a verified reload workflow, and design safe management access without accidentally exposing data deletion or server shutdown.

> **Safety rule:** Read checks against `/-/healthy` and `/-/ready` may be used against authorized endpoints. Invoking `/-/reload`, `/-/quit`, sending OS signals, or enabling management flags should happen only in **labs** or under authorized change-management procedures. This lesson performs no actions against any running Prometheus.

## 2. Endpoint classification: health, readiness, lifecycle, and TSDB admin

| Endpoint | Official methods | Default | Meaning | Risk |
| --- | --- | --- | --- | --- |
| `/-/healthy` | `GET`, `HEAD` | Available | Prometheus web handler can respond | Low, though exposed endpoint/metadata can be scanned |
| `/-/ready` | `GET`, `HEAD` | Available | Server is ready to serve queries | Low, used for readiness probes |
| `/-/reload` | `POST`, `PUT` | **Disabled** | Reloads config and rule files | Alters jobs/rules/alerts; adds load and operational risk |
| `/-/quit` | `POST`, `PUT` | **Disabled** | Requests graceful shutdown | **High**: halts scraping and rule evaluations |
| `/api/v1/admin/tsdb/snapshot` | `POST`, `PUT` | **Disabled** | Creates TSDB data snapshot | Disk writes, consumes storage |
| `/api/v1/admin/tsdb/delete_series` | `POST`, `PUT` | **Disabled** | Marks series data for deletion | **Very high**: data loss |
| `/api/v1/admin/tsdb/clean_tombstones` | `POST`, `PUT` | **Disabled** | Removes deleted data tombstones | **Very high**: mutates TSDB on disk |

**The two flags are independent:**

```text
--web.enable-lifecycle   -> enables /-/reload and /-/quit
--web.enable-admin-api   -> enables /api/v1/admin/tsdb/...
```

**Neither flag is needed to call `/-/healthy` or `/-/ready`.** Likewise, enabling `--web.enable-lifecycle` **does not enable** series deletion APIs; enabling admin API **does not enable** reload/quit.

### Why do paths differ from `/api/v1`?

`/api/v1/query` and `/api/v1/targets` return a **JSON envelope** with `status` and `data`. `/-/healthy` and `/-/ready` are **management endpoints**, outside `/api/v1`, typically returning plain text or just an HTTP status code.

```text
Prometheus HTTP web server (:9090 default)
├── /api/v1/query          -> PromQL queries / JSON
├── /api/v1/targets        -> targets list / JSON
├── /metrics               -> Prometheus self-metrics
├── /-/healthy             -> health check
├── /-/ready               -> readiness check
├── /-/reload              -> lifecycle (disabled by default)
└── /-/quit                -> lifecycle (disabled by default)
```

Never build a generic client assuming **every Prometheus URL returns `{"status":"success","data":...}`**. For probes, check HTTP status codes; for query APIs, check both HTTP code and the JSON contract.

## 3. `/-/healthy`: liveness signal, not an end-to-end test

Prometheus Management API docs state:

```http
GET /-/healthy
HEAD /-/healthy
```

This endpoint **always returns 200 when requests are served by the web handler**. Read-only check example:

```bash
curl -i 'http://127.0.0.1:9090/-/healthy'
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Prometheus Server is Healthy.
```

**The body text is illustrative only**; do not match exact wording. Checking the **status code** suffices for a liveness signal. Text strings may vary across versions or packaging.

### What is guaranteed?

The server is responding to HTTP requests at the `/-/healthy` handler on the addressed endpoint. This confirms the web process is alive and network connectivity to it works.

### What is not guaranteed?

`/-/healthy` **does not** prove:

1. TSDB finished opening and the query engine is ready.
2. Scrape targets succeed, exporters are alive, or service discovery works.
3. `/api/v1/query` returns accurate/complete data.
4. Rule groups evaluate on schedule or alerts reach Alertmanager.
5. Remote write/remote storage isn't backed up.
6. Disk has free space, WAL is healthy, or retention behaves properly.
7. Monitored applications meet user SLOs.

**Principle:** `healthy=200` is an **HTTP liveness** signal, not a “comprehensive certificate of Prometheus operational health.”

## 4. `/-/ready`: is the server serving queries yet?

Official docs:

```http
GET /-/ready
HEAD /-/ready
```

When Prometheus is **ready to serve requests/queries**, the endpoint returns **200**. While starting up, transitioning states, or shutting down request handling, standard Prometheus deployments return **503 Service Unavailable**.

```bash
curl -i 'http://127.0.0.1:9090/-/ready'
```

Example when ready:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Prometheus Server is Ready.
```

Example when not ready:

```http
HTTP/1.1 503 Service Unavailable

Service Unavailable
```

**Do not automatically assume `503` from any hop means Prometheus NotReady.** Reverse proxies, load balancers, or ingresses also return `503` when no upstream is reachable. When debugging, verify whether the request actually reached **Prometheus itself**.

### What are readiness limits?

`/-/ready` indicates the server is ready **to serve queries**, not that all jobs have `up=1`. A completely ready Prometheus can return `up{job="api"} == 0` because an API target is down. There is no contradiction here.

```text
/-/ready = 200       : Prometheus is ready to process queries
up{job="api"} = 0    : a specific target failed scraping
API business SLO bad : application users are seeing errors
```

**Three signals with separate scopes.** Prometheus probes never replace monitoring targets and SLOs.

## 5. Comparing `healthy` and `ready` across states

| Situation | `/-/healthy` | `/-/ready` | Proper interpretation |
| --- | --- | --- | --- |
| Prometheus starting, web handler open, TSDB not ready yet | Usually **200** | Usually **503** | Alive but not accepting queries yet |
| Prometheus running normally, queryable | **200** | **200** | Web alive and queryable |
| All targets `up=0` yet Prometheus queryable | **200** | **200** | Scrape/application failure, not server readiness |
| Prometheus alert delivery failing yet web running | **200** | Possibly **200** | Inspect notification pipeline separately |
| Prometheus not listening on HTTP or process dead | No HTTP response | No HTTP response | **Connection refused/timeout**, not handler HTTP 503 |
| Reverse proxy blocks request lacking credentials | Possibly 401/403 | Possibly 401/403 | Auth/proxy error, not Prometheus internal state |
| Graceful shutdown in progress, web still answering | Depends on handler state | Possibly **503** | Should stop routing new queries |

**“Always 200” for `/-/healthy` applies when the web handler actually receives the request**, not when the process is dead or the network path is broken.

## 6. `GET` and `HEAD`: when to use which?

Both endpoints support `GET` and `HEAD`:

```bash
# GET: fetches response body too
curl -i 'http://127.0.0.1:9090/-/healthy'

# HEAD: fetches headers/status only, no body
curl -I 'http://127.0.0.1:9090/-/healthy'

curl -I 'http://127.0.0.1:9090/-/ready'
```

**`HEAD` makes sense when monitoring only checks status codes**. Some proxies route or restrict `HEAD` differently from `GET`; if `HEAD` fails while `GET` succeeds, inspect proxy rules and allowed methods rather than assuming Prometheus is broken.

### Capturing HTTP codes in automation

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'healthy HTTP=%{http_code}\n' \
  --max-time 5 \
  'http://127.0.0.1:9090/-/healthy'

curl --silent --show-error \
  --output /dev/null \
  --write-out 'ready HTTP=%{http_code}\n' \
  --max-time 5 \
  'http://127.0.0.1:9090/-/ready'
```

**Separate connection failures from HTTP responses:** on DNS/connection/TLS failure, `%{http_code}` can be `000` instead of 503. Automation must check both **curl's process exit code** and the HTTP status, not just the last three digits.

## 7. `promtool check healthy` and `promtool check ready`

`promtool` provides dedicated commands to check a Prometheus server:

```bash
promtool check healthy --url=http://127.0.0.1:9090
promtool check ready --url=http://127.0.0.1:9090
```

If Prometheus requires **Basic Auth or TLS client configuration**, `promtool` supports `--http.config.file`:

```bash
promtool check ready \
  --url=https://prometheus.example.internal \
  --http.config.file=./promtool-http.yml
```

**`promtool-http.yml` must be created/approved under organizational security policy** without committing credentials; this is illustrative syntax, not assuming such a file exists. Check options on your `promtool` version via `promtool check ready --help`.

### Do not confuse with config validation

| Command | Checks |
| --- | --- |
| `promtool check healthy` | Health HTTP endpoint of a running server |
| `promtool check ready` | Readiness HTTP endpoint of a running server |
| `promtool check config ./prometheus.yml` | Syntax and references of configuration file |
| `promtool check rules ./alerts.yml` | Structure/syntax of rule files |

A config file that **parses cleanly** does not prove the server is running; and a server reporting `ready=200` does not prove a new config **was reloaded successfully**.

## 8. Using Kubernetes liveness and readiness probes properly

For a Prometheus container listening on port 9090, an abbreviated example:

```yaml
containers:
  - name: prometheus
    image: prom/prometheus:YOUR_PINNED_VERSION
    ports:
      - name: web
        containerPort: 9090

    startupProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 5
      failureThreshold: 60

    livenessProbe:
      httpGet:
        path: /-/healthy
        port: web
      periodSeconds: 10
      timeoutSeconds: 3
      failureThreshold: 3

    readinessProbe:
      httpGet:
        path: /-/ready
        port: web
      periodSeconds: 5
      timeoutSeconds: 3
      failureThreshold: 3
```

This is an **illustrative container spec snippet**, not a complete Deployment. Replace `YOUR_PINNED_VERSION` with an approved image tag/digest; never copy verbatim into production. When using Prometheus Operator/Helm, prefer chart/operator-managed probes and tune only as needed for your environment.

### Why separate the three probes?

- **Startup probe**: gives TSDB/WAL replay enough startup budget before liveness takes over. The example grants a startup window based on failure count × period; tune to actual restore duration.
- **Liveness probe**: if the Prometheus HTTP server hangs long-term, kubelet restarts the container per policy. `/-/healthy` **does not catch all internal failures**; it primarily verifies the HTTP handler responds.
- **Readiness probe**: while `/-/ready` fails, Kubernetes avoids routing Service traffic to the Pod.

**Never use `/-/ready` for liveness by default if TSDB replay is slow.** Long startups can cause liveness to kill the process repeatedly in a crash loop before it ever finishes becoming ready.

## 9. A `ready` 503 probe should not auto-restart the Pod

Timeline scenario:

```text
t0: Pod starts.
t1: Prometheus HTTP handler begins returning /-/healthy=200.
t2: Prometheus is replaying WAL; /-/ready=503.
t3: Prometheus finishes init; /-/ready=200.
t4: /api/v1/query begins receiving Service traffic.
```

Using `/-/ready` as **readiness**, during `t2` the Pod sits in `NotReady` without **getting killed by liveness** simply because readiness hasn't passed yet. If `startupProbe` also uses `/-/ready`, give it enough budget so liveness doesn't fire prematurely.

### When must you investigate?

`/-/ready` returning 503 longer than expected requires checking:

1. Prometheus startup logs.
2. TSDB/WAL recovery, volume mounts, and disk I/O.
3. Memory usage, OOMKilled events, limits, and free disk space.
4. Whether the HTTP address/port is bound correctly.
5. Whether probe policies and auth/HTTPS match.

Blindly cranking up `failureThreshold` only **masks latency**, never fixing the root cause.

## 10. Docker Compose: HTTP checks without enabling lifecycle

Illustrative Compose snippet using a **pinned image version** without lifecycle flags:

```yaml
services:
  prometheus:
    image: prom/prometheus:YOUR_PINNED_VERSION
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    healthcheck:
      test:
        - CMD
        - /bin/sh
        - -c
        - "wget -q -O /dev/null http://127.0.0.1:9090/-/ready"
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 30s

volumes:
  prometheus-data: {}
```

**Template only**: your chosen Prometheus image may lack `/bin/sh` or `wget`; many distroless/minimal images exclude shells and HTTP tools. In that case, run **host/orchestrator-level healthchecks** or a tool compatible with the image rather than assuming commands work inside every container.

### Reading the result

- Docker HEALTHY simply means **the healthcheck command exited 0**; in this example, HTTP `/-/ready` was reachable from inside the container.
- HEALTHY **does not** prove all scrape targets are `up=1`.
- Docker Engine does not automatically restart containers on UNHEALTHY in all modes; understand your restart policy and orchestrator.

Binding `127.0.0.1:9090` limits host exposure, yet **is not a sole authentication boundary**. Container networks, routing, firewalls, and reverse proxies still need checking.

## 11. Paradox: healthy 200 yet queries fail or run slowly

Example:

```text
GET /-/healthy                -> 200
GET /-/ready                  -> 200
GET /api/v1/query?query=...   -> 503 timeout
GET /api/v1/targets          -> JSON shows many targets up=0
```

Both health checks **make no promise** that arbitrarily complex queries will succeed or targets will scrape cleanly. `/-/ready` checks server readiness to accept traffic; individual queries can still time out due to high cardinality, long historical scans, low RAM, or heavy load.

### Distinction workflow

| Question | Check source |
| --- | --- |
| Is HTTP handler responding? | `/-/healthy` |
| Is server accepting queries? | `/-/ready` |
| Does a trivial query run? | `/api/v1/query?query=vector(1)` |
| Are targets scraping cleanly? | `/api/v1/targets` and `up` |
| Do metrics have fresh samples? | `timestamp(metric)`, `count_over_time(...)` |
| Are rule groups evaluating cleanly? | `/api/v1/rules`, `ALERTS`, rule self-metrics |
| Is query/TSDB bottlenecked? | Prometheus self-metrics, logs, query `stats` |
| Are alerts dispatching? | Alertmanager status/routing/receiver metrics |

**Never make a healthcheck run a heavy PromQL query**, or the monitor itself will induce load on Prometheus.

## 12. `/-/reload`: mutating configuration operation, disabled by default

Per Management API docs:

```http
POST /-/reload
PUT  /-/reload
```

Function: instructs Prometheus to **reload configuration and referenced rule files**. This HTTP endpoint is **disabled by default**. To enable it, Prometheus must be started with:

```text
--web.enable-lifecycle
```

**Do not use `GET /-/reload`**. This is not a read-only endpoint; valid methods are **POST** or **PUT**. On modern servers, `GET` is rejected as an invalid method.

### Why is an opt-in flag required?

Anyone authorized to call reload can alter scrape jobs, recording/alerting rules, service discovery, and operational behavior once files on disk change. Exposing a management endpoint openly lets attackers or unauthorized users trigger unintended configs or cause load via repeated reloads.

**Never enable the flag merely because a CI job wants to reload.** Ensure dedicated management channels, authentication/authorization, logging, rate limiting, and change control exist first.

## 13. `/-/quit`: controlled Prometheus shutdown, never use as a healthcheck

Per Management API docs:

```http
POST /-/quit
PUT  /-/quit
```

Function: requests Prometheus perform a **graceful shutdown**. This endpoint is also **disabled by default** and shares the exact same flag:

```text
--web.enable-lifecycle
```

**Operational warning:** calling `/-/quit` on a live server halts scraping, stops alerting rule evaluation, and breaks Grafana queries. Never test it “to see if the API works” on production or shared Prometheus servers.

### Comparison with OS signals

| Stop method | Meaning | Requirement |
| --- | --- | --- |
| `SIGTERM` to Prometheus process | Graceful shutdown from OS/orchestrator | Process management privileges |
| `POST /-/quit` | Graceful shutdown over HTTP | `--web.enable-lifecycle` enabled and HTTP auth |
| `SIGKILL` | Immediate forced termination | May skip cleanup; last resort only |

In Kubernetes, prefer **orchestrator rollouts/scaling/restarts** with controlled grace periods over calling `/-/quit` directly. When documenting HTTP shutdown, **never write scripts invoking `/-/quit` indiscriminately**.

## 14. Which HTTP methods are valid, and what codes return?

| Request | Lifecycle disabled | Lifecycle enabled | Notes |
| --- | --- | --- | --- |
| `GET /-/healthy` | 200 when handler alive | 200 when handler alive | Read-only |
| `HEAD /-/healthy` | 200 when handler alive | 200 when handler alive | No body |
| `GET /-/ready` | 200 if ready, 503 if not | Same | Read-only |
| `HEAD /-/ready` | 200 if ready, 503 if not | Same | No body |
| `GET /-/reload` | Usually 405 Method Not Allowed | Usually 405 Method Not Allowed | Wrong method |
| `POST /-/reload` | Typical **403 Forbidden** | Performs reload if permitted | Requires access-layer auth |
| `PUT /-/reload` | Typical **403 Forbidden** | Performs reload if permitted | Mutates state |
| `GET /-/quit` | Usually 405 Method Not Allowed | Usually 405 Method Not Allowed | Wrong method |
| `POST /-/quit` | Typical **403 Forbidden** | Requests process stop | High risk |
| `PUT /-/quit` | Typical **403 Forbidden** | Requests process stop | High risk |

These `403`/`405` codes reflect Prometheus behavior documented/implemented when requests reach the handler; **proxies, auth layers, path rewrites, or differing versions can alter returned status codes**.

**Never treat `POST /-/reload` returning 2xx as proof all scrape targets are healthy.** HTTP success only indicates the reload request was accepted/processed; verify config/rules/scrapes afterward.

## 15. Proper reload flow: prepare, validate, trigger, and verify

A disciplined reload includes:

```mermaid
flowchart TD
    A["Config / rule change<br/>under review & version control"] --> B["promtool check config / check rules"]
    B --> C{"Passes validation?"}
    C -->|No| R["Fix errors, do not reload"]
    C -->|Yes| D["Deploy file to exact server path"]
    D --> E["Trigger reload<br/>SIGHUP or authorized HTTP POST"]
    E --> F["Verify reload succeeded<br/>metrics + Status + logs"]
    F --> G["Verify targets/rules/alerts<br/>per change contract"]
    G --> H{"Regression?"}
    H -->|Yes| I["Rollback file per runbook<br/>and reload again"]
    H -->|No| J["Record change complete"]
```

### W1 — Validate syntax before applying

```bash
# Config validation command in test/CI environments with promtool.
promtool check config ./prometheus.yml
promtool check rules ./alerts.yml
```

`promtool check config` checks file structure and referenced resources within supported scope. If `rule_files` points to multiple files, validate the entire set being deployed. Passing syntactic validation **does not** prove every token, TLS cert, DNS name, cloud credential, or service discovery rule will work at runtime.

### W2 — Deploy files atomically and intact

When Prometheus runs in a container, `./prometheus.yml` on the host **isn't necessarily** `/etc/prometheus/prometheus.yml` read by the process. Check:

- Actual `--config.file`.
- Volume mounts and file read permissions.
- `rule_files` resolution from inside the process's filesystem view.
- Config updates written **atomically** if possible, preventing Prometheus from reading half-written files.
- Config reviewed and backed up/rollback-ready per policy.

### W3 — Trigger only via authorized paths

Two supported mechanisms exist:

```text
SIGHUP to the exact Prometheus process
or
POST /-/reload (if --web.enable-lifecycle is enabled)
```

**Do not run either action in this lesson.** They belong solely in authorized, controlled deployment workflows.

### W4 — Verify after reload

Only after triggering cleanly, check:

1. `prometheus_config_last_reload_successful`: when present in your version, 1 indicates the last reload succeeded and 0 indicates failure.
2. Prometheus logs: config load, rule, and target discovery errors.
3. `GET /api/v1/status/config`: inspect loaded config per version, noting fields may be redacted/masked; never rely on it to inspect secrets.
4. `GET /api/v1/targets` and `up`: confirm new jobs/targets scrape cleanly.
5. `GET /api/v1/rules`: confirm recording/alerting rules appear in expected state.
6. Check dashboards/alerts against the expected change, not just the reload's HTTP code.

```promql
# Common self-monitoring metric; confirm on your running version.
prometheus_config_last_reload_successful
```

**Permission to trigger reload and permission to inspect status are separate concerns.** Read-only automation can query `/-/ready` and scoped `/api/v1/status/config` **without** permission to invoke `/-/reload`.

## 16. How does reloading via SIGHUP differ from restarting the process?

On Linux/Unix, Prometheus supports **SIGHUP** to reload config/rules. This process-management mechanism **does not require** `--web.enable-lifecycle`.

```text
SIGHUP:
  -> tells running process to re-read config and rule files
  -> does NOT start a new process

SIGTERM:
  -> tells process to stop gracefully
  -> orchestrator may replace the process/container

POST /-/reload:
  -> requests reload over HTTP when lifecycle is enabled

POST /-/quit:
  -> requests shutdown over HTTP when lifecycle is enabled
```

**Key distinction:** reload is not restart. Startup flags like `--web.listen-address`, `--web.enable-lifecycle`, `--web.enable-admin-api`, and `--storage.tsdb.path` are bound at process launch; **you cannot toggle those flags simply by editing `prometheus.yml` and sending SIGHUP**.

### Reference commands in ops docs, never run blindly on production

```bash
# USE ONLY AFTER VERIFYING PID AND OBTAINING AUTHORIZATION.
# SIGTERM stops the process; NEVER test on production.
kill -TERM <prometheus_pid>

# SIGHUP reloads only, NOT a graceful stop.
# kill -HUP <prometheus_pid>
```

Inside Kubernetes or Docker, container PIDs differ from host PIDs. Operational runbooks must use the orchestrator's proper mechanism and verify PIDs rather than blindly sending HUP by process name.

## 17. Failed reload: why does HTTP liveness stay green?

Suppose a team deploys YAML with an invalid `scrape_interval`. `promtool check config` can catch it beforehand; otherwise, on reload:

- Prometheus logs a config load/reload error.
- Invalid configuration **is not applied** per the reload contract.
- Prometheus keeps serving queries using the previous valid configuration.
- `/-/healthy` still returns **200** because the web handler is alive.
- `/-/ready` may still return **200** because the server remains queryable.

**Critical takeaway:** `ready=200` does not prove the **new** config took effect. Check reload status and actual jobs/rules state.

### Interpretation table

| Signal | Likely value on failed reload? | Conclusion |
| --- | --- | --- |
| `/-/healthy` | 200 | Web server still alive |
| `/-/ready` | 200 | Server still serves queries |
| HTTP `/-/reload` | May return 5xx when applying fails | Read handler error message |
| `prometheus_config_last_reload_successful` | Likely 0 | Latest reload failed |
| `/api/v1/status/config` | Still holds old config | Compare against expected config |
| `/api/v1/targets` | Still shows old jobs | Deployment did not reach target state |

Do not try to “fix” it by spamming reload hundreds of times. Fix the config file, validate with `promtool`, and **reload once under control**.

## 18. TSDB Admin API: requires `--web.enable-admin-api` separately

The `/api/v1/admin/tsdb/...` APIs manage stored data, distinct from health probes or lifecycle reload:

| Endpoint | Effect | Warning |
| --- | --- | --- |
| `/api/v1/admin/tsdb/snapshot` | Creates a snapshot of TSDB blocks | Uses extra disk space and needs backup management |
| `/api/v1/admin/tsdb/delete_series` | Marks samples matching selector & time range deleted | Can lose data needed for SLOs/troubleshooting |
| `/api/v1/admin/tsdb/clean_tombstones` | Cleans up data marked deleted | Modifies data on disk |

**Opt-in flag:**

```text
--web.enable-admin-api
```

**Disabled** by default per official command-line flags. **Never enable** admin API just to call `/-/healthy`, `/-/ready`, read `/api/v1/query`, or reload via SIGHUP.

> **This lesson omits `curl POST` commands for `delete_series` or `clean_tombstones`** because they are data-destructive operations. When TSDB cleanup is truly necessary, run it under separate backup/retention procedures and approvals—never test on live production monitoring data.

### Do not confuse with remote-write receivers

`--web.enable-remote-write-receiver` and `--web.enable-otlp-receiver` are **different flags** enabling remote data ingestion endpoints. They do not imply lifecycle reload/quit or TSDB admin is enabled. Never open them for health probes.

## 19. Security: HTTP lifecycle is a separate privilege boundary

Realistic threat model:

```mermaid
flowchart LR
    U["Untrusted network / internet"] --> GW["Ingress / reverse proxy"]
    GW -->|GET /-/healthy, GET /-/ready| P["Prometheus HTTP server"]
    GW -. "DENY POST/PUT /-/reload<br/>DENY POST/PUT /-/quit" .-> P
    A["Trusted controller / operator"] -->|Private management path<br/>authorized lifecycle| P
    P --> TSDB["TSDB + rules + scrape state"]
```

### Fundamental safeguards

1. **Keep `--web.enable-lifecycle=false`** unless a workflow specifically requires HTTP reload.
2. **Keep `--web.enable-admin-api=false`** unless TSDB operations have a clear owner and runbook.
3. If HTTP lifecycle is truly needed, allow only **trusted controllers/automation** via network policy, loopback/internal interface, or authenticated/authorized reverse proxies.
4. Enable TLS where encryption is needed, validate certificates/CAs, and never use insecure-SSL permanently.
5. Block unneeded HTTP methods/paths at ingress; allow read-only probes where appropriate.
6. Restrict CIDR/source identity for the management plane separately from Grafana's data plane.
7. Record **audit logs** for reload/quit calls at gateway/controller: who, when, change ID, result—without logging bearer tokens.
8. Account for rate limiting and CSRF/SSRF: high-privilege management URLs must never be reachable by arbitrary external triggers.

**Ingress blocking isn't the sole boundary**: in Kubernetes, internal Pod-to-Pod traffic can reach Service/Pod IPs directly, bypassing ingress. NetworkPolicy, RBAC/controller permissions, and bind addresses must align.

## 20. Reverse proxies, path prefixes, and auth causing misleading results

Suppose Prometheus is exposed at:

```text
https://metrics.example.internal/prometheus/
```

If a proxy rewrites prefixes, the external endpoint may be:

```text
https://metrics.example.internal/prometheus/-/ready
```

while **inside** the Pod the path remains `/-/ready`. Behavior depends on:

- `--web.external-url`, when carrying a path component.
- Prometheus's `--web.route-prefix`.
- Rewrite rules, location blocks, and HTTP methods on the proxy.
- TLS/authentication at the proxy or Prometheus web config.

**Never hardcode one URL for both Pod-local probes and external/proxy probes.** Verify from **each client's exact vantage point**:

```bash
# Inside node/pod/container:
curl -I 'http://127.0.0.1:9090/-/ready'

# Via authorized internal proxy (example):
curl -I 'https://metrics.example.internal/prometheus/-/ready'
```

For HTTPS with private CAs, supply `--cacert` and valid certs; never bypass TLS checks with `-k`. If proxies require auth, supply credentials via secret managers rather than embedding them in example URLs.

### HTTP 401/403 does not mean “Prometheus unhealthy”

If `/-/ready` via a proxy returns `401` while hitting the Pod directly returns 200, **the proxy's auth policy is blocking it**. Adjust probe identity or path allowances following least privilege, rather than disabling auth across all of `/api/v1`.

## 21. Which source should answer which check?

| Operational question | Right signal | Do not substitute |
| --- | --- | --- |
| Is HTTP process/web handler responding? | `/-/healthy` | PromQL `up` of targets |
| Is server ready to handle queries? | `/-/ready` | Plain TCP port ping |
| Did new config load cleanly? | Reload status metrics, logs, config API | `/-/healthy=200` |
| Are targets scraping cleanly? | `up`, Targets UI/API | `/-/ready` |
| Are recording rules evaluating? | Rules API, self-metrics, rule logs | `/-/healthy` |
| Is Alertmanager receiving/sending pages? | AM health, config/routing, notifier metrics | `/-/ready` |
| Does TSDB have disk and healthy WAL? | Host/storage metrics, TSDB self-metrics, logs | `/-/healthy` alone |
| Are apps meeting user SLOs? | User-facing SLIs, probes, gateway metrics | Prometheus health probes |
| Need graceful restart/stop? | Orchestrator/SIGTERM or authorized lifecycle | Calling `/-/quit` as a probe |

**Never build a “super health endpoint” running heavy API calls** to trigger liveness restarts of Prometheus: the probe itself can cause load and downtime.

## 22. Runbook: `/-/healthy` does not respond

Scenario: monitoring calls `GET /-/healthy` and receives no HTTP response.

### Step 1 — Separate connectivity failures from HTTP error codes

```bash
curl --verbose --max-time 5 'http://127.0.0.1:9090/-/healthy'
```

Outcomes:

- **Connection refused**: server not listening on port, process died, or TCP refused.
- **Timeout**: firewall/network, CPU starvation, hung handler, or stalled proxy path.
- **401/403**: proxy/server auth/authz, not health logic.
- **502/503 from gateway**: upstream/network route broken; don't blame Prometheus's `/-/healthy` handler.
- **200**: handler responded.

### Step 2 — Inspect infrastructure layer

In an authorized environment, check:

1. Process/container state, restart count, OOMKilled.
2. Listen address and port mappings (Pod port, NodePort/Service, reverse proxy).
3. Prometheus startup logs.
4. TLS certificates, hostname/SNI.
5. Host CPU/RAM/disk and volume mounts.
6. Kubernetes NetworkPolicy, ingress, firewall, DNS.

### Step 3 — Avoid infinite restart loops

If liveness keeps failing due to tight timeouts or heavy GC, tune probe latency carefully only with supporting evidence—never hide TSDB or OOM issues behind restart loops.

## 23. Runbook: `/-/healthy=200` yet `/-/ready=503`

This can be **normal during startup**, yet an incident if prolonged.

```text
healthy = 200 -> web handler alive
ready = 503   -> Prometheus not ready to serve queries yet
```

Investigate in order:

1. **Startup time:** How long ago did the Pod start? How long did WAL replay historically take?
2. **Logs/TSDB:** Any errors opening blocks, WAL, mmap, file permissions, or disk?
3. **Resources:** Any OOM pressure, CPU throttling, or slow disk I/O?
4. **Probe policy:** Does `startupProbe` have enough time budget?
5. **Access path:** Same Pod/URL and auth? A proxy may return 503 independently.
6. **With multiple Prometheus replicas:** one NotReady replica doesn't prove cluster-wide query outage; route/check readiness per Pod.

**Never enable `--web.enable-lifecycle` to “fix” readiness.** Lifecycle flags have nothing to do with TSDB readiness to serve queries.

## 24. Runbook: `POST /-/reload` rejected

Scenario: a deployment workflow reports reload failed:

| Code/symptom | Causes to check | Appropriate action |
| --- | --- | --- |
| HTTP 403 from Prometheus | `--web.enable-lifecycle` disabled | Decide between HTTP lifecycle vs. SIGHUP/operator |
| HTTP 405 on GET | Wrong HTTP method | Fix caller: endpoint only accepts POST/PUT |
| HTTP 401/403 from proxy | Missing identity or blocked by policy | Fix auth on **management path**; never expose publicly |
| HTTP 404 | Wrong path/prefix or wrong service | Verify URL, route-prefix, and proxy rewrites |
| HTTP 500 from reload handler | Bad config/rules or reload execution error | Read error, logs, `promtool check config`/`rules` |
| HTTP 502/504 from gateway | Proxy/upstream error/timeout | Inspect proxy and Prometheus; avoid infinite retries |
| HTTP 2xx yet jobs/rules unchanged | Reloaded stale file, wrong mount, or wrong expected config | Check `--config.file`, mounts, config API, and deployed artifacts |

**First action is always investigating and verifying**, not spamming POST reload or restarting Prometheus blindly.

### Checking flags without exposing secrets

Inspect deployment args/command line or `prometheus --help` for that version. When using the status flags API, restrict access since it reveals config details. Never dump full runtime config into public tickets.

## 25. How can a reload change alerts or scrapes?

Example edit in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-1:8080", "api-2:8080"]
```

A valid reload can alter:

- Jobs/targets when `scrape_configs` or discovery changes.
- `job`, `instance`, `cluster` labels when relabeling changes.
- Recording rules and alerting rules loaded from `rule_files`.
- Alert identities when labels, thresholds, or grouping change.
- Scrape/evaluation cadences for reloadable settings.

**Reload does not conjure data from non-existent targets.** Post-reload, inspect `up`, scrape errors, rule states, and dashboards.

### An example affecting metric cardinality

Adding a relabel rule that attaches a high-churn `pod_uid` label can spike time-series counts. `/-/reload` returns success while Prometheus subsequently surges in memory and TSDB head series. This proves **reload success is only a technical step, not quality assurance**.

## 26. When should you keep the lifecycle API disabled?

Keeping lifecycle **off** is appropriate when:

1. Prometheus is managed by Operator/Helm where the controller manages config reloads/restarts.
2. A safe mechanism exists to send **SIGHUP** from an authorized control plane.
3. Network isolation and auth cannot be strictly guaranteed for `/-/quit`.
4. Prometheus is shared/multi-tenant and many clients send HTTP requests.
5. The only goal is health checks; `/-/healthy`/`/-/ready` are **already enabled**.

If you must enable lifecycle, never treat it as a **reload-only flag**: **the exact same flag unlocks both reload and quit**. To grant a client reload while blocking quit, enforce proxy/controller policies **denying** `/-/quit` for that client and block bypass routes around the gateway.

## 27. Lab A — Read-only health/readiness checks

**Lab requirements:** a test Prometheus or server the learner is authorized to access; `--web.enable-lifecycle` is not needed. These commands are **read-only HTTP**, changing no configuration.

### Step 1 — Health via GET

```bash
curl -i --max-time 5 'http://127.0.0.1:9090/-/healthy'
```

Expected: if the HTTP handler can respond, **200**, typically plain text containing “Healthy”.

### Step 2 — Readiness via GET

```bash
curl -i --max-time 5 'http://127.0.0.1:9090/-/ready'
```

Expected: **200** when ready, possibly **503** when not ready. Not a JSON `status/data` envelope.

### Step 3 — HEAD

```bash
curl -I --max-time 5 'http://127.0.0.1:9090/-/ready'
```

Expected: headers/status only; no body to parse.

### Step 4 — Promtool

```bash
promtool check healthy --url=http://127.0.0.1:9090
promtool check ready --url=http://127.0.0.1:9090
```

Expected: exits 0 when the probe reports valid status; on failure, inspect output/exit code.

### Step 5 — Compare with a lightweight query

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)'
```

Expected when query API works: JSON `status="success"` and a one-sample vector with value `"1"`. This query needs no scrape targets, separating **query engine functioning** from **complete target data**.

### Step 6 — Check a target

```promql
up{job="prometheus"}
```

If Prometheus **does not self-scrape** with `job="prometheus"`, the vector may be empty; that is not a bug in `/-/ready`. Substitute the real job/labels configured in your lab.

## 28. Lab B — Understanding lifecycle without calling shutdown

**Goal:** distinguish configs enabling lifecycle, validate files pre-reload, and understand verification signals—without invoking `/-/quit` or altering production state.

### Step 1 — Compare two illustrative CLI invocations

```text
Case 1: default
  prometheus --config.file=/etc/prometheus/prometheus.yml

Case 2: lab with trusted control plane
  prometheus --config.file=/etc/prometheus/prometheus.yml \
    --web.enable-lifecycle
```

Note: `--web.enable-lifecycle` is a **CLI flag**, not a key inside `prometheus.yml`.

### Step 2 — Validate config files in lab

```bash
promtool check config ./prometheus.yml
promtool check rules ./alerts.yml
```

You don't necessarily have an `alerts.yml` file; validate only files actually part of your deployment.

### Step 3 — Remember exact HTTP reload syntax

```http
POST /-/reload
PUT /-/reload
```

Only when **lifecycle is enabled, network/auth are verified, and a change is approved**, should automation call either method. This lesson avoids providing copy-paste mass-reload scripts to prevent accidental triggering on shared servers.

### Step 4 — Never test `/-/quit` carelessly

`/-/quit` stops the process. Shutdown testing belongs in **isolated unit/integration tests** managed by the platform team, never invoked casually against a shared running endpoint.

### Step 5 — Verify after an approved reload

```promql
prometheus_config_last_reload_successful
```

Compare `/api/v1/status/config`, `/api/v1/rules`, `/api/v1/targets`, and logs. Record **version, expected configuration, and timestamp**. Never use readiness 200 as a substitute for this check.

## 29. Real-world scenarios and reasoning

### Scenario 1 — Healthy 200, Ready 503 for 2 minutes

**Context:** Pod just restarted; WAL is sizable.

**Interpretation:** Web handler is up while TSDB isn't queryable yet. Inspect startup logs and historical WAL replay durations; don't declare it broken while within startup budget.

### Scenario 2 — Healthy 200, Ready 200, error ratio rising

**Context:** Prometheus serves queries cleanly, yet app APIs emit rising HTTP 5xx.

**Interpretation:** Prometheus is healthy at the management layer; the app has an SLO incident. Debug the app service—never restart Prometheus because app 5xx spiked.

### Scenario 3 — Ready returns 200 from Pod, 401 from ingress

**Context:** Reverse proxy enforces Basic Auth or OIDC.

**Interpretation:** The proxy rejects unauthenticated probes. Configure safe probe identity/routing policy rather than disabling auth globally.

### Scenario 4 — HTTP reload returns 403

**Context:** Automation sends POST, yet server lacks the flag.

**Interpretation:** Default safety posture. Evaluate using controller/SIGHUP vs. enabling HTTP lifecycle on a dedicated secured management path.

### Scenario 5 — HTTP reload returns 5xx, both probes remain 200

**Context:** New config has a syntax error.

**Interpretation:** Query server kept running the old valid config; inspect with `promtool`, logs, and reload-success metric instead of trusting healthchecks alone.

### Scenario 6 — Liveness uses `/-/ready` causing a Pod restart loop

**Context:** Startup WAL replay exceeds liveness timeout/failureThreshold.

**Interpretation:** Misclassified probe. Use `startupProbe` with enough budget, `/-/healthy` for liveness, and `/-/ready` for readiness.

### Scenario 7 — Enabled lifecycle intending reload-only

**Context:** Team overlooked that the same flag unlocks `/-/quit`.

**Interpretation:** Expanded HTTP risk surface. If keeping the flag, block quit at proxy policy and prevent direct Pod access bypassing the gateway.

### Scenario 8 — Enabled admin API for health checks

**Context:** Team assumed `--web.enable-admin-api` was required for `/-/ready`.

**Interpretation:** Completely unnecessary. Disable admin API and run read-only probes instead of leaving data-deletion endpoints open.

### Scenario 9 — Prometheus ready yet a target disappeared

**Context:** Kubernetes discovery removed one replica from targets.

**Interpretation:** Prometheus readiness doesn't track expected target inventory. Check `/api/v1/targets`, expected replicas, and appropriately scoped `absent(up{job=...})`.

### Scenario 10 — TCP port ping passes while HTTP healthy fails

**Context:** Load balancer runs TCP checks only.

**Interpretation:** TCP connect doesn't prove the HTTP handler returns 200. Switch to an HTTP probe targeting the proper path and method.

### Scenario 11 — `curl` hides body and exits 22

**Context:** Used `curl -f` when endpoint returned 503.

**Interpretation:** `-f` suppresses HTTP error bodies. Use `curl -i` or `--write-out` to see status and body during debugging, still protecting secrets.

### Scenario 12 — Prometheus queries work yet rules stay outdated

**Context:** Edited `alerts.yml` on a host path different from the Pod's volume mount.

**Interpretation:** Health/readiness stay green and reload re-reads the old mounted file. Check mount path, `rule_files`, Rules API, and actual deployed artifact.

## 30. Exercises with answers

### Exercise 1 — Do the two health endpoints need `--web.enable-lifecycle`?

**Prompt:** You want liveness/readiness probes for Prometheus.

**Answer:** No. `GET/HEAD /-/healthy` and `GET/HEAD /-/ready` are available without enabling the lifecycle flag.

### Exercise 2 — Difference between healthy and ready

**Prompt:** Prometheus returns healthy 200, ready 503.

**Answer:** Web handler is alive while the server is not yet ready for queries—likely startup/recovery/shutdown. Check startup time, logs, and TSDB.

### Exercise 3 — Which Kubernetes probes to use?

**Answer:** Liveness `/-/healthy`, readiness `/-/ready`, `startupProbe` `/-/ready` with budget covering WAL replay. Platforms may require further policy adjustments.

### Exercise 4 — HTTP 403 on `POST /-/reload`

**Answer:** Reaching Prometheus handler, this typically means `--web.enable-lifecycle` is off. Behind a proxy, distinguish from proxy access-policy 403s.

### Exercise 5 — Can you use GET to reload?

**Answer:** No. Supported methods are `POST` and `PUT`; GET typically returns 405.

### Exercise 6 — Should you test HTTP reachability using `/-/quit`?

**Answer:** No. It requests shutdown and stops Prometheus. Use `/-/healthy`/`/-/ready` as read-only checks.

### Exercise 7 — Which flag enables TSDB snapshot/delete APIs?

**Answer:** `--web.enable-admin-api`, independent from `--web.enable-lifecycle`. Never enable it just for health probes.

### Exercise 8 — Reload finished and ready is 200; how to verify the new config?

**Answer:** Check `prometheus_config_last_reload_successful`, logs, config API, and live targets/rules against expected changes. Ready 200 only means queryable.

### Exercise 9 — Reload vs. restart

**Answer:** Reload re-reads config/rules in the current process; restart launches a new process and reinitializes everything. CLI flags normally require restart to change.

### Exercise 10 — Which OS signal reloads config?

**Answer:** `SIGHUP` sent to the right Prometheus process, needing no HTTP lifecycle flag. `SIGTERM` requests graceful shutdown, not reload.

### Exercise 11 — Does server healthy 200 prove `up==1`?

**Answer:** No. `up` reflects **individual target** scrape status, not Prometheus server health.

### Exercise 12 — Proxy returns 502 when calling `/-/ready`

**Answer:** Investigate proxy/upstream errors, network, ports, auth, TLS, or Pod readiness. Never assume Prometheus `/-/ready` itself emitted 502.

### Exercise 13 — Is a HEAD probe valid?

**Answer:** Yes; `HEAD /-/healthy` and `HEAD /-/ready` are officially supported. Ensure proxies permit HEAD and inspect status codes.

### Exercise 14 — Enabling lifecycle for reload while blocking quit

**Answer:** The lifecycle flag unlocks **both reload and quit**. Enforce authenticated proxy/network policies blocking `/-/quit` and preventing gateway bypass; if unachievable, prefer SIGHUP/controllers.

### Exercise 15 — Is StartupProbe mandatory?

**Answer:** Not strictly required by Kubernetes syntax, yet invaluable when WAL replay is slow. Without it, tune liveness thresholds carefully to avoid restart loops.

### Exercise 16 — Should you enable admin API just to call `/api/v1/query`?

**Answer:** No. Read-only query APIs work independently without unlocking TSDB admin functions.

### Exercise 17 — Where should an alert about Prometheus being down run?

**Answer:** It cannot rely solely on rules inside **the dead Prometheus itself**. Run external/HA monitoring or an independent system tracking liveness/readiness and alerting.

### Exercise 18 — Healthchecks through a path prefix

**Prompt:** Proxy exposes Prometheus under `/prometheus`, while the Pod listens at root.

**Answer:** Pod-internal probes may hit `/-/ready`, whereas external clients may need `/prometheus/-/ready`. Verify `--web.external-url`, `--web.route-prefix`, and proxy rewrite rules rather than guessing.

## 31. Safe deployment checklist

1. Verified Prometheus version and endpoint behavior in the matching docs?
2. Are HTTP health/readiness paths strictly `/-/healthy` and `/-/ready`?
3. Are `GET`/`HEAD` used properly without parsing JSON envelopes for plain-text healthchecks?
4. Do clients distinguish **200**, **503**, **401/403**, and no-response errors?
5. Does liveness use `/-/healthy` with thresholds preventing needless restarts?
6. Does readiness use `/-/ready` while understanding it only tracks **queryability**?
7. Does `startupProbe` allow enough budget for reasonable worst-case TSDB/WAL recovery?
8. Does the container image actually include the binary used by Docker healthchecks?
9. Are Kubernetes/Compose health policies aligned with ports, HTTPS, auth, and path prefixes?
10. Do scripts check both HTTP status and exit code, never treating `000` as 503?
11. Avoided equating `healthy=200` with targets `up=1` or healthy rule evaluations?
12. Avoided equating `ready=200` with healthy downstream queries/alerts/business SLOs?
13. Before reloads, always run `promtool check config`/`check rules`?
14. Verified exact `--config.file`, volume mounts, and rule file paths?
15. Distinguished SIGHUP reload from restart/`SIGTERM`?
16. Have a rollback plan ready if new config/rules fail?
17. Post-reload, verified metrics/logs/config/targets/rules rather than HTTP status alone?
18. Aware `--web.enable-lifecycle` is off by default and unlocks **both reload + quit**?
19. If lifecycle is enabled, restricted network/auth/authz to trusted sources?
20. Blocked ingress-bypass routes to Pod/Service management HTTP ports?
21. Kept `--web.enable-admin-api` off unless TSDB admin is explicitly required?
22. Never tested `/-/quit` or TSDB deletion APIs on production/shared servers?
23. Under change management, defined who approves changes and who verifies acceptance?
24. Enabled audit logging for reload/quit events (excluding secrets) and rate limiting?
25. Configured valid TLS/CAs whenever traversing untrusted networks?
26. Separated errors emitted by Prometheus handlers from proxy/ingress errors?
27. Monitored self-metrics, disk, WAL, scrapes, rule evaluations, and Alertmanager separately?
28. Deployed an **external monitor** to detect when Prometheus itself goes down?
29. Tested startup/reload/rollback on staging prior to production changes?
30. Documented response semantics, vantage-point URLs, and access boundaries?

**Summary:** `/-/healthy` and `/-/ready` are **two read-only HTTP checks** available with no management flags: healthy shows the web handler responds, while ready shows Prometheus is ready to serve queries. Neither verifies targets, rule evaluations, or application SLOs. Conversely, `/-/reload` and `/-/quit` are **lifecycle actions** requiring `--web.enable-lifecycle` and strict access controls; TSDB admin APIs use `--web.enable-admin-api` **separately**. Safe operations mean choosing the right probes, validating syntax before reloads, verifying real state post-change, and never turning an HTTP check into an accidental path to mutate or stop the system.

### Official documentation and references

- [Prometheus – Management API: healthy, ready, reload, and quit](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – Command-line flags: web.enable-lifecycle and web.enable-admin-api](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus – Configuration: reloading via SIGHUP or HTTP](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – HTTP API: status/config, targets, rules, and TSDB Admin APIs](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Promtool: check healthy, ready, config, rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – HTTP client configuration for promtool](https://prometheus.io/docs/prometheus/latest/configuration/promtool/)
- [Prometheus – Security model and admin endpoints](https://prometheus.io/docs/operating/security/)
- [Prometheus – Getting started: configuration reload and graceful shutdown](https://prometheus.io/docs/prometheus/latest/getting_started/)
- [Kubernetes – Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
