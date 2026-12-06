# Post-Deployment Handoff of Logs, Health, and Version Information

## 1. Post-deployment handoff: why "the deploy command ran" is not enough

A `docker compose up -d` command can return exit code 0 once containers are created, even while the application fails during startup, cannot reach the database, returns HTTP 500, or runs **a different image than the approved release**. Even when `docker ps` shows containers as `Up`, the on-call operations team still needs to know **which version was deployed, how health was verified, where logs and dashboards live, what triggers a rollback, and who owns an incident**.

The **post-deployment handoff** step transitions responsibility from the person or automation executing the change to the person or system responsible for operating the service. It is not merely a "deploy done" message, but a **traceable evidence package** and an **acceptance decision for the new state**.

Example: A development team deploys the `orders` API via Docker Compose on a Linux host. CI reports building and pushing `registry.example.com/team/orders:2.4.0`. However, tags are mutable; one container is still running an older image, the healthcheck only tests whether the process is alive, and HTTP 503 logs are climbing. If the report only says "Deployed 2.4.0," the on-call engineer lacks enough data to validate correctness or recover safely.

**Minimum questions after every deployment:**

1. **What changed?** Source commit, release ID, image repository/digest, Compose/Swarm spec, and applied configs/migrations.
2. **What is actually running?** Container/service/task IDs, node or host, replica count, image identity of **current instances**, and rollout timestamps.
3. **Is the application healthy?** Container state, healthcheck, readiness, dependency checks, request-level smoke tests, and SLI/SLO trends.
4. **Where do we observe it?** Logs, metrics, traces, dashboards, alert rules, correlation IDs, retention, and incident access permissions.
5. **What open risks remain?** Warnings, failed tasks, schema migrations, degraded dependencies, resource limits, and exceptions.
6. **Who owns it?** Executor, approver, primary/secondary on-call, and escalation criteria.
7. **How do we revert?** Previous release digest, previous configuration, re-pull/recreate feasibility, backup/migration compatibility, and rollback triggers.

### 1.1. Learning outcomes

After this lesson, you will be able to:

- Distinguish **deployed**, **running**, **healthy**, **ready**, and **serving user requirements**.
- Design a handoff package capturing source commit, image digest, config revision, container/node identity, timestamps, and release decision.
- Collect logs via `docker logs`, `docker compose logs`, or centralized logging while preserving timestamps and avoiding secret leaks.
- Verify Docker `HEALTHCHECK`, health status, container exits/restarts, readiness/smoke tests, dependency connectivity, and golden signals.
- Distinguish **image tag**, **image config ID**, **registry manifest/index digest**, and OCI labels such as `org.opencontainers.image.revision`.
- Inspect the **actually running** version on specific containers rather than trusting CI push logs or desired YAML alone.
- Author a handoff template containing owners, verification timestamps, evidence links, watch thresholds, and rollback/recovery constraints.
- Run a minimal Nginx Docker Compose lab with healthchecks, logging, and version labels, verifying end-to-end without touching production workloads.
- Handle scenarios where deployment technically succeeds yet healthchecks FAIL, 5xx spikes, logs go missing, or one replica remains on an older image.
- Build a runbook and release acceptance checklist tying CI/CD, Docker Engine, monitoring, and incident response together.

This lesson belongs to the **Deployment and Recovery** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects Docker Engine, container lifecycle, Dockerfile/BuildKit, Compose, networking, volumes, supply-chain security, and diagnostics to a practical requirement: **an on-call engineer taking over a shift can prove what is running and recover proactively when degradation occurs**.

> **Scope:** Examples target Docker Engine Linux containers, Docker Compose v2, and selected Swarm commands where relevant. Parameters, SLI values, and sample outputs are **illustrative**, not real command results. Practice only on authorized daemons/hosts; never deploy, restart, prune, or roll back in production just to study. Never put credentials, PII, or sensitive logs into handoff records.

### 1.2. Handoff is an "information contract" across roles

| Role | Provides | Confirms |
| --- | --- | --- |
| CI/CD or release operator | Build/release digest, commit, change IDs, deploy command, outcome | No failed jobs/steps skipped |
| Application owner | Health/readiness semantics, migration impact, smoke tests, and SLO thresholds | Business functions work properly |
| Infrastructure/SRE | Host/node, networking/storage, CPU/RAM/disk, monitoring links, alert status | Operational and recovery readiness |
| Security/release approver (if applicable) | Image provenance, vulnerability exceptions, secret/config changes | Release satisfies security gates |
| Receiving on-call | Shift coverage, escalation path, runbook, rollback triggers | Sufficient evidence and access to respond |

If a role is unassigned, mark that section **NEEDS_REVIEW** rather than assuming "verified." A good handoff is **independently reviewable**, not dependent on the deployer staying online.

## 2. Four evidence layers and the release acceptance flow

### 2.1. From build to handoff

```mermaid
flowchart TD
    Source["Source commit + reviewed change"] --> CI["CI build/test/scan"]
    CI --> Registry["Published image digest\n+ provenance"]
    Registry --> Deploy["Deploy Compose/Swarm\napproved config + secret refs"]
    Deploy --> Inventory["Observe actual containers/tasks\nIDs, image IDs, replicas"]
    Inventory --> Health["Health/readiness\nsmoke test + dependencies"]
    Health --> Telemetry["Logs, metrics, traces\nbaseline vs current"]
    Telemetry --> Gate{"Acceptance criteria met?"}
    Gate -->|Yes| Handoff["Record handoff\nowner + evidence + watch window"]
    Gate -->|No| Triage["Contain/diagnose\nfix or rollback per plan"]
    Triage --> Health
    Handoff --> Monitor["On-call monitoring\nalerts and escalation"]
```

A complete workflow does not model only a happy path. It explicitly defines what happens when **evidence is insufficient** or a check **cannot be observed**:

- **PASS:** Objective evidence confirms the specific condition is met.
- **FAIL:** Evidence shows a condition is not met.
- **PENDING:** Waiting on startup, warmup, migration, or observation window; cannot yet be declared successful.
- **NOT_OBSERVABLE:** Tooling, permissions, or logging driver do not expose the signal; use an alternative source and never mark PASS by assumption.
- **WAIVED/EXCEPTION:** Permitted only with an owner, rationale, compensating controls, expiration, and policy approval.

### 2.2. Four layers must align

| Layer | Example question | Common evidence |
| --- | --- | --- |
| **Release intent** | Which artifact and config did CI intend to deploy? | Git commit, release ID, registry digest, approved Compose/stack spec |
| **Runtime reality** | Is the Engine running the exact artifact on the right hosts? | `docker inspect`, `docker compose ps`, `docker service ps`, node/container IDs |
| **Behavioral health** | Is the service ready to serve valid business traffic? | Healthcheck, HTTP smoke, DB connectivity, error rate, p95/p99 latency |
| **Operational continuity** | When errors arise, can we observe, alert, and recover? | Logs/metrics/traces links, on-call/owner, alert rules, rollback/test record |

A release can PASS layer 1 yet FAIL layer 2 because a worker failed to pull the new image; PASS layer 2 yet FAIL layer 3 due to schema incompatibility; or PASS layer 3 briefly while failing layer 4 because logs/alerts never reached monitoring.

### 2.3. Do not treat a single command output as the whole conclusion

Common misconceptions:

- `docker compose up -d` exit code 0 -> **does not** prove every HTTP request returns 2xx.
- `docker ps STATUS Up` -> **does not** prove the healthcheck passed.
- `docker inspect .State.Health.Status=healthy` -> **does not** prove business queries or the dependency chain are healthy.
- `docker service ls REPLICAS 4/4` -> **does not** prove p95 latency did not spike.
- `docker compose config` matching the release tag -> **does not** prove running containers use that digest.
- An image tag `:stable` -> **is not** an immutable identifier if the tag can be moved.
- Empty logs -> **do not** prove zero errors: the app might not log to stdout, the driver/collector may be dropping data, or time filters may be wrong.

**Acceptance definitions must tie to service objectives**, and evidence must measure the corresponding layer.

### 2.4. Pre- and post-deploy observation windows

A release handoff can be structured in phases:

1. **T-15 minutes (baseline):** Error rate, latency, saturation, container restarts, disk/memory, log ingestion, and dependency status.
2. **T0 (start):** Record run ID, actor, approved artifact digest, and config revision.
3. **T1 (orchestrator rollout complete):** Expected containers/tasks created, running, with matching image IDs/digests.
4. **T2 (app acceptance):** Health/readiness/smoke tests PASS, SLIs back in acceptable ranges.
5. **T3 (watch window):** Observe long enough to catch application failure modes given traffic/load patterns.
6. **T4 (handoff):** Attach outcomes, dashboard/log queries, receiving on-call engineer, and rollback criteria.

These timestamps illustrate sequence only; **there is no universal rule that a 15-minute baseline or 10-minute watch window is always sufficient**. Low-traffic services or hourly batch jobs need tailored verification.

## 3. Version information: from Git commit to actual container

### 3.1. Identifiers that are easily confused

| Identifier | Example | Meaning | Immutable? |
| --- | --- | --- | --- |
| Source revision | Git commit SHA `5a3f...` | Snapshot of built source code | Commit hash identifies the source object, though repo trust is still required |
| Build/run ID | `ci-2026-11-30-1842` | Pipeline execution | ID alone does not prove image bytes |
| Semantic version | `2.4.0` | Team-assigned release label | Version name alone does not guarantee image bytes |
| Image tag | `team/api:2.4.0` | Reference in a registry | Mutable unless registry enforces tag immutability |
| **Registry digest** | `sha256:<manifest-hash>` | Content-addressed registry manifest or multi-platform index | Digest uniquely identifies the bytes of that manifest/index |
| Image config ID | `docker inspect .Image` or `docker image inspect .Id` | ID of the image config JSON used by Engine | Not automatically equal to the registry manifest/index digest |
| Container ID | `7a13...` | Running instance on an Engine | Changes on recreate |
| Swarm task ID | `task123...` | Execution unit per desired state | Changes when task is replaced |
| Config revision | `config-commit` or spec SHA | Runtime configuration version | Meaningful only when stored immutably |
| Schema/migration version | `20261130_03` | DB/application data state | **Does not** automatically revert on image rollback |

**Distinguish two `sha256` hashes:** `docker image inspect .Id` typically reflects the image config ID; registry reference `image@sha256:...` reflects the manifest or index. Differing values are **not a bug**.

### 3.2. Embedding build-time metadata via OCI image labels

**Illustrative** Dockerfile example:

```dockerfile
FROM nginx:alpine

ARG APP_VERSION=0.1.0
ARG GIT_REVISION=local-demo

LABEL org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$GIT_REVISION" \
      org.opencontainers.image.title="Handoff demo" \
      org.opencontainers.image.description="Demo only"

COPY index.html /usr/share/nginx/html/index.html
```

`APP_VERSION`/`GIT_REVISION` are **non-sensitive** metadata fit for `ARG` and `LABEL`. Never place API tokens, CI secrets, or DB passwords into labels—anyone permitted to inspect the image can read them.

Production images should pin base images by digest or managed base-update policy, record genuine Git commits, and build on trusted runners. Self-declared Dockerfile labels **do not prove provenance on their own**; CI attestation/signatures are required per security policy.

### 3.3. Inspecting which image a container is actually running

On the **target Docker daemon** with a real container ID:

```bash
docker context show

docker inspect --format \
  'container={{.Id}} name={{.Name}} config_image={{.Config.Image}} image_config_id={{.Image}}' \
  CONTAINER_ID_HERE

docker inspect --format \
  'image_version={{index .Config.Labels "org.opencontainers.image.version"}} image_revision={{index .Config.Labels "org.opencontainers.image.revision"}}' \
  CONTAINER_ID_HERE

docker image inspect --format \
  'id={{.Id}} repo_digests={{json .RepoDigests}}' \
  IMAGE_NAME_HERE
```

Keep in mind:

- `.Config.Image` on a container reflects the image reference used at creation time; if that was a tag, the tag may later point to another digest.
- `.Image` on a container is the image config ID used to instantiate it; it does not automatically equal the registry digest.
- Labels appear in container config if the image includes them, though container labels can also be overridden at creation time; verify source and trust.
- `.RepoDigests` is populated only when Engine holds registry-digest references; locally built, unpushed/unpulled images may show an empty list.
- For multi-platform releases, record both index digest and platform manifest digest when granular traceability is required.

**The source of truth should form a continuous chain:** reviewed source revision -> CI build ID -> pushed registry digest -> approved deployment spec -> actual container image ID/digest + application version endpoint/log. Do not stop at tag names.

### 3.4. Version endpoint and startup logs should match the image

APIs can expose an internal/authenticated endpoint such as `/internal/version`:

```json
{
  "service": "orders",
  "version": "2.4.0",
  "revision": "5a3f...",
  "build_id": "ci-2026-11-30-1842"
}
```

This is **illustrative JSON**, not a mandatory API format. Never leak sensitive configuration, host credentials, private source paths, or secret IDs/values in a version endpoint. If an endpoint is public, restrict metadata to safe non-sensitive version/build info.

Emit **one structured startup log** containing `service`, `release`, `revision`, `instance_id`, and `config_revision`. When multiple replicas run concurrently during canary/rolling deploys, version identity on requests/traces helps attribute error rates to the right version.

### 3.5. Version drift across replicas

A service running four replicas:

```text
api.1 image digest D2, version 2.4.0  healthy
api.2 image digest D2, version 2.4.0  healthy
api.3 image digest D1, version 2.3.9  healthy
api.4 image digest D2, version 2.4.0  starting
```

**Never** declare "2.4.0 rolled out successfully" merely because Compose YAML or the Swarm service spec specifies D2. Define policies for canary/mixed versions and cutover timing. During a rolling update, brief mixed versions may be **intentional**, not an error; by completion, **all desired instances must run the approved revision**, unless intentionally kept as a canary.

Record the mapping instance ID -> revision/digest, note snapshot timestamps, and slice logs/metrics by version. If the app does not tolerate mixed-version backward compatibility, control update ordering and migrations accordingly.

## 4. Preflight: preparing the handoff package before deploying

### 4.1. Minimum information to lock down

Before mutating runtime state, record:

- **Target:** service/stack/project name, environment, region/host/cluster, owner, change ID, and maintenance window.
- **Image:** repository, release tag, *approved digest*, platform, source revision, CI run, and SBOM/provenance/signature per policy.
- **Runtime spec:** Compose file/stack spec revision, env/config *references* (not secret values), resources/mounts/networks/ports.
- **Dependencies:** DB schema state, feature flags, migration plan, external services, and storage backup/restore status.
- **Baseline:** Current metrics, alerts, known issues, log/trace queries, and uptime/error budget.
- **Acceptance:** Replica count, expected health/readiness, smoke test cases, and approved SLI/SLO thresholds.
- **Recovery:** Previous *known-good* digest/config, migration rollback compatibility, backup checkpoint, rollback triggers, and authorized decision owner.
- **Accountability:** Release operator, reviewer, on-call contact, escalation path, and acceptable limits.

If a previous known-good digest or pull path is missing, mark **ROLLBACK_RISK** explicitly rather than claiming "just revert the tag."

### 4.2. Baselines must measure the same scope

Sample baseline table (**not production values**):

| Signal | Pre-deploy | Post-deploy acceptance criteria |
| --- | ---: | --- |
| Running/desired replicas | 3/3 | 3/3 on new revision |
| Readiness success | 99.9% | At or above service-owner approved threshold |
| 5xx error rate | 0.2% | Within release/SLO threshold |
| p95 latency | 110 ms | No increase beyond expected/budgeted margin |
| Container restarts | 0 in 30 minutes | No new restart loops |
| Log ingestion | 100% instances shipping logs | Exact instance count with correlation |
| DB connection failures | 0 | No abnormal increase |
| Disk/inode headroom | Healthy operating margin | Safe from warning thresholds |

Values like 99.9%, 0.2%, or 110 ms are purely illustrative. Low-traffic systems, batch workloads, or 1% canaries require tailored measurements and watch windows. **Never copy example table values as universal thresholds.**

### 4.3. Verify Docker context and project before running anything

```bash
docker context show
docker version

# If using Docker Compose v2:
docker compose config --services
docker compose config --images

# Read-only current state inspection:
docker compose ps --all
```

`docker compose config` can interpolate environment variables/secrets and expose sensitive data if shared verbatim. Store only **redacted** config output; never paste raw env dumps into handoff notes. When Compose deploys use multiple `-f` flags or `--project-name`, record the exact flag combination; running from another directory can spin up **a separate project** instead of updating the existing app.

### 4.4. Capture pre-deploy state for post-deploy comparison

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
docker compose ps --all
docker compose images
docker compose logs --since 15m --timestamps --tail 100
```

These commands are read-only, though `logs` can contain sensitive data. In Docker Desktop or PowerShell environments, `date -u` syntax may differ; capture a UTC timestamp using that shell's equivalent.

A snapshot is valid only when tied to the **exact daemon, project, service, timestamp, and release**. Never compare pre-deploy staging metrics against post-deploy production metrics to claim a regression.

## 5. Collecting post-deploy logs: right source, timestamps, and permissions

### 5.1. Why are logs mandatory in handoff?

Logs help answer: when did the service start, were there dependency connection errors, which requests failed, which task/container logged errors, which release emitted the event, and can it link to a trace/request ID?

Still, logs are **one observability signal**, not a substitute for SLI/SLO metrics. An app might serve HTTP 503s without logging errors, or log noisy warnings while functioning normally. Handoff needs **queries and log access links**, not multi-gigabyte log attachments.

### 5.2. Docker logging drivers and log locations

Containerized apps should emit operational logs to **stdout/stderr** per logging contract. Docker Engine captures and forwards streams via a logging driver such as `local`, `json-file`, `journald`, `syslog`, or an external collector driver.

Inspection commands (targeting verified Engine and container ID):

```bash
docker info --format '{{.LoggingDriver}}'

docker inspect --format \
  '{{json .HostConfig.LogConfig}}' \
  CONTAINER_ID_HERE
```

The `docker info` value shows the Engine default driver; individual containers can override it. Whether `docker logs`/`docker compose logs` works depends on the driver and local-read support; with external drivers, logs may reside only in the centralized store unless Docker's local cache/dual-logging is supported and enabled.

Do not conclude "empty `docker logs` means zero errors"; verify container identity, stdout/stderr behavior, driver/collector health, and retention.

### 5.3. Log commands for containers and Compose services

```bash
# Specific container on verified Engine:
docker logs --timestamps --since 30m --tail 200 CONTAINER_ID_HERE

# All containers of a Compose service in the selected project:
docker compose logs \
  --timestamps \
  --since 30m \
  --tail 200 \
  --no-color \
  api

# Follow live during shift handoff (stop with Ctrl+C):
docker compose logs --follow --timestamps --tail 50 api
```

Explanation:

- `--timestamps` aligns logs with rollout markers and metrics (typically RFC3339/RFC3339Nano per Engine).
- `--since 30m` selects a relative window; during incidents with fixed times, use explicit timestamps supported by the tooling for deterministic queries.
- `--tail 200` bounds output volume, reducing noise and PII leakage risk when sharing.
- `docker compose logs api` scopes strictly to that Compose project/service; it **does not automatically span** Swarm tasks or multi-host cluster regions.
- `--follow` holds an open terminal stream; do not place it in CI jobs without timeout/termination controls.

If `api` is a placeholder, replace it with the real service name. **Never paste raw production logs into public channels**; share access-controlled logging query links instead.

### 5.4. Structured logs and correlation IDs

**Hypothetical** structured log event:

```json
{
  "timestamp": "2026-11-30T13:15:02.448Z",
  "level": "ERROR",
  "service": "orders",
  "release": "2.4.0",
  "revision": "5a3f...",
  "container_id": "7a13...",
  "request_id": "req-9f2e",
  "trace_id": "2b7e...",
  "event": "db_connection_timeout",
  "duration_ms": 1500,
  "error_code": "DB_TIMEOUT"
}
```

A useful schema includes `timestamp`, severity, service, version/revision, instance/node identity, environment, request/trace correlation, and error codes **without exposing user data**.

Avoid logging passwords, Authorization/Cookie headers, access tokens, private keys, full connection strings, PII query parameters, or sensitive request payloads. Where production debugging requires deeper logs, apply strict redaction, access controls, and bounded retention.

### 5.5. Timestamps and clock synchronization

Handoff timelines typically compare pre/post rollout in UTC. Watch out for:

- Docker/collector log timestamps differing from app-emitted event timestamps due to clock skew or processing lag.
- Never using the engineer's browser/client clock as the server execution timestamp.
- Recording explicit timezones and time ranges; standardize on UTC across environments.
- Collector ingestion lag across multiple replicas making ingestion time appear later than event time.
- Dropped log batches or collector stalls looking like gaps unrelated to app downtime.

If a log emitted by the new image appears "before the deploy timestamp," verify host clocks, container start/image correlation, and ingestion lag before concluding the rollout timeline is wrong.

### 5.6. Distinguishing a quiet app from a broken log pipeline

| Symptom | Possible explanation | Verification |
| --- | --- | --- |
| `docker logs` is empty | App does not log to stdout/stderr; non-readable driver; wrong container ID | Driver, LogConfig, app logging contract, aggregator |
| Startup logs exist but zero request logs | Access logging disabled or traffic not reaching instance | HTTP smoke test, routing, log level |
| Only one replica shows logs | Stale collector/pod/node labels or task ID filter | Filter per instance against runtime inventory |
| Missing first minutes after deploy | Collector lag, startup buffering, clock skew | Compare event time vs ingestion time and health timeline |
| Log growth causing disk pressure | Misconfigured log level/rotation or tight error loop | Driver settings, retention, disk telemetry |
| 5xx rising without ERROR logs | Unlogged error path or upstream proxy generating errors | App + proxy logs, metrics/traces, synthetic checks |
| ERROR logs present while SLIs stay normal | Non-fatal path, successful retries, or background task | Assess severity/impact; do not ignore blindly |

### 5.7. Retention, protection, and linking logs in handoff

A handoff should record:

- Log platform/index/stream plus **pre-filtered queries by service, environment, release/digest, and time range**.
- Correlation fields (`request_id`/`trace_id`).
- Retention period and access permissions; logs may carry sensitive context.
- Log ingestion coverage: are logs arriving from **every active instance**?
- Deploy marker timestamp and known error signatures to monitor.
- How to retrieve logs if a container exited or got recreated, including collector retention.

Never truncate or delete logs to "tidy up" after deploying. Incidents depend on historical logs; log rotation is a **pre-configured operational policy**, not an ad-hoc cleanup command during failures.

## 6. Post-deploy health: container Up, healthy, and ready are distinct

### 6.1. Five verification levels to separate

| Level | Question | Example evidence | What remains unproven |
| --- | --- | --- | --- |
| **Created** | Was the container/task created? | `docker ps -a`, task object | Process running or able to serve |
| **Running** | Is PID 1/process still running? | `State.Running=true`, `docker ps` | Process isn't deadlocked or failing requests |
| **Healthy** | Did Docker `HEALTHCHECK` pass? | `.State.Health.Status=healthy` | All dependencies, endpoints, and business SLIs work |
| **Ready** | Can the instance accept live requests? | Readiness endpoint over real network path | End-to-end user transactions meet SLO |
| **Serving correctly** | Do user flows succeed with acceptable quality? | Synthetic transactions, 5xx, p95 latency, traces | Future failures will not occur |

Docker Engine provides native **health status** when an image/container declares `HEALTHCHECK`; orchestrator-style "readiness" is **not a universal standalone Docker Engine field**. A custom `/readyz` endpoint means only what its implemented contract checks. Never label a `/health` probe as readiness if it simply returns 200 whenever the web process is alive.

### 6.2. What does an image `HEALTHCHECK` define?

Dockerfile example:

```dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=10s --timeout=3s \
  --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:80/ || exit 1
```

- The probe runs **inside the container's filesystem/network namespace**, hitting `127.0.0.1:80` locally inside that container.
- Exit code 0 signals probe success; non-zero signals failure.
- `--interval` sets probe cadence; `--timeout` caps single-probe duration; `--retries` sets consecutive failures before transitioning to `unhealthy` under engine semantics.
- `--start-period` gives startup grace for early failures; **it does not** guarantee warmup or DB migrations finished.
- This probe relies on `wget`; the actual image must ship a compatible binary and flags. Standard `nginx:alpine` includes BusyBox `wget`, which still must be verified on the exact digest/platform used.
- If the app returns HTTP 200 on `/` even without DB connectivity, this probe can pass while core functionality fails.

Keep healthchecks **lightweight, time-bounded, side-effect free**, and free of credentials in args or logs. Never run database writes every few seconds as a health probe.

### 6.3. Inspecting current health status

```bash
docker ps --format \
  'id={{.ID}} name={{.Names}} status={{.Status}}'

# On a container with Healthcheck configured:
docker inspect --format \
  'status={{.State.Status}} running={{.State.Running}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  CONTAINER_ID_HERE

# View configured healthcheck metadata only:
docker inspect --format '{{json .Config.Healthcheck}}' \
  CONTAINER_ID_HERE
```

Interpretation:

- `running=true` with `health=starting` means healthy status is not yet established.
- `health=unhealthy` means probes are failing per Docker semantics, without diagnosing root cause by itself.
- `health=not-configured` means no Docker healthcheck is defined; **this does not equal healthy**.
- `docker inspect` can show `.State.Health.Log` with recent probe outputs; sensitive data may appear there if the probe script is careless. Never copy raw output blindly into public tickets.
- Containers showing `State.ExitCode!=0` after exiting usually warrant checking startup commands, logs, and dependency/permission errors.

### 6.4. Standalone Docker does not always auto-replace unhealthy containers

A dangerous misconception: "We added `HEALTHCHECK`, so if the app turns unhealthy Docker will automatically restart it."

In standalone Docker Engine, health status is an **observational signal**; restart policies like `unless-stopped` primarily evaluate **container process exits**. A container that remains `Running` while `unhealthy` **will not necessarily be restarted automatically**. Compose `depends_on: condition: service_healthy` (where implemented) governs **startup ordering**, without turning Compose into a self-healing runtime for post-deploy readiness drops.

In Swarm, the orchestrator manages task lifecycles and health failure/restart policies per service config and version semantics; still verify actual task replacement, app readiness, and live traffic impact. Handoffs must state explicitly **which mechanism acts on unhealthy status**: on-call alerting, controlled auto-remediation, or orchestration policy.

### 6.5. Liveness, readiness, and startup checks have distinct goals

- **Liveness:** Can the process still make progress? If failing, orchestration may restart it *when an appropriate policy exists*.
- **Readiness:** Is the instance ready to serve traffic right now (DB pools, migrations, config loaded)?
- **Startup:** Is a slow initialization still progressing, preventing premature liveness kills?
- **Synthetic transaction:** From outside, does a representative request/transaction succeed across routing, auth, service, and dependencies?

These are **design concepts** that do not map 1-to-1 to Docker Compose flags. If an app exposes only one health endpoint, document explicitly which dependencies it validates and which it skips.

### 6.6. Smoke testing across the real entry path

Suppose an HTTP service publishes on host loopback `127.0.0.1:18081`:

```bash
# On the Docker host or an environment with the proper network path:
curl --fail --silent --show-error \
  --max-time 5 \
  http://127.0.0.1:18081/
```

This HTTP probe checks the host-published port and HTTP response—different from a Dockerfile healthcheck calling container-internal loopback. When using a remote Docker context, `127.0.0.1` on your laptop is **not** the daemon host's loopback. Execute smoke tests from a valid network vantage point per security policy.

For real APIs, smoke tests should exercise meaningful business behavior without corrupting state: check response schema, auth path, a read-only transaction, and if policy allows, an isolated test write. **Never place real orders or charge payment cards** purely to verify a release.

### 6.7. Diagnosing probe anomalies

| Current health | Likely causes | Next steps |
| --- | --- | --- |
| Prolonged `starting` | Slow startup/migration, wrong start-period/probe, resource squeeze | Check startup logs/metrics and readiness criteria rather than raising timeouts indefinitely |
| `unhealthy` right after init | Wrong probe path, missing `curl/wget` binary, or crashed process | Inspect `.Config.Healthcheck`, probe output/exit code, app logs |
| `healthy` while proxy returns 502 | Local container passes while ingress/DNS/port/firewall fails | External smoke test, proxy logs/metrics, published port config |
| `healthy` while DB fails | Overly shallow probe, failing request handlers | Dependency-aware readiness, request metrics/traces |
| Rising `RestartCount` | Process crash, OOM, or daemon restart | Inspect `.RestartCount`, exit code, `OOMKilled`, memory metrics |
| `not-configured` | No Docker healthcheck declared | Add external health contract/checks; report `NOT_OBSERVABLE` |
| Back to `healthy` while 5xx stays high | Probe path differs from traffic path, or canary mixed versions | Compare request route, release identity, SLO metrics |
| Single replica unhealthy | Host-specific mount/secret/network/resource issue or rollout drift | Inspect instance-level health/logs and node identity |

## 7. Metrics, traces, and golden signals in the post-deploy window

### 7.1. Why logs and healthchecks alone are insufficient

Suppose three containers are all `healthy`, yet API p95 latency climbs from 120 ms to 2.5 s. The healthcheck takes 4 ms calling `/health` without hitting the DB, so it continues passing. Release acceptance based solely on healthchecks misses a severe regression.

Track at minimum these signal groups:

- **Traffic:** Requests/s, messages consumed, batch throughput.
- **Errors:** Semantic 5xx/4xx rates, timeouts, error budgets, queue failures.
- **Latency:** p50/p95/p99 per endpoint or critical flow; avoid relying on averages alone.
- **Saturation:** CPU throttling, memory pressure, OOM events, disk/inodes, connection pools, queue depth.
- **Dependency health:** Database latency/errors, outbound HTTP, DNS, message brokers, object storage.
- **Deployment signals:** Container restarts, desired/running replicas, image revisions, rollout status, migration events.

You cannot infer full application SLOs from `docker stats` alone, as it measures container resources without understanding HTTP transactions. Conversely, a clean p95 under negligible traffic can mislead; record sample sizes and request counts.

### 7.2. Correlating metrics by release identity

Example dashboard layout:

```text
Dashboard: Orders API / production
Release cutover: 2026-11-30T13:15:00Z
Slices:
  environment=production
  service=orders
  revision=5a3f...
  version=2.4.0
  instance_id=<container_or_task_id>
Panels:
  request rate, 5xx, p95, p99, CPU, memory, restart count
  queue depth, DB errors, log ingestion, deployment events
```

**This is a conceptual layout**, not labels or metric names emitted automatically by Docker. Instrumentation must attach release labels consistently; avoid putting unbounded high-cardinality labels like per-request IDs into metrics, which explodes cardinality and cost. Request/trace IDs belong in logs and traces.

During rolling updates, compare SLIs for **aggregate traffic** and **per running version**; averaging across versions hides errors on a low-traffic canary.

### 7.3. Traces separate application faults from dependency faults

A trace or request correlation might look like:

```text
request_id=req-9f2e
release=2.4.0
GET /orders/summary
  -> auth service: 35 ms
  -> orders handler: 40 ms
  -> database query: 1500 ms (timeout)
result: HTTP 503
```

Timings and IDs above are illustrative. Handoff notes should explain how to look up traces by request/trace ID, sampling rates, retention, and access permissions. Never copy raw payloads containing customer data into handoff notes.

### 7.4. Isolating regressions introduced after rollout

A disciplined comparison flow:

1. Establish pre-deploy baseline across matching traffic hours/load or reference intervals.
2. Emit a deploy event marker on dashboards/tracing tools when rollout begins.
3. Slice traffic by `release_version`/`instance` to correlate errors with the new digest.
4. Check dependencies: DB, message brokers, upstream APIs, feature flags, schema state.
5. Correlate logs using timestamps, correlation IDs, and container/task identity.
6. If regressions cross approved thresholds, execute the pre-agreed release gate or rollback.

Never conclude "caused by the new image" from mere temporal proximity. Equally, never wait for exhaustive root-cause proof once **mandatory safety rollback thresholds** are breached and rollback is assessed safe.

### 7.5. Acceptance windows must cover representative traffic and flows

By workload type:

| Workload type | Representative function | Signals to monitor |
| --- | --- | --- |
| HTTP API | Auth + read-only business transaction | 5xx, p95/p99, dependency responses, routing |
| Background worker | Authorized test message/job | Queue lag, retries, dead-letter, duplicate side effects |
| Hourly batch job | Dry run or scheduled verification job | Completion, data quality, runtime, exit code |
| Web server | Static/dynamic endpoint via external ingress | Status/body, TLS, 404/502, latency |
| Database service | Connection and read-only schema check | Replication lag, WAL, disk, availability |
| Stateful app | Synthetic upload/download test in sandbox | Persistence, volume mount, data integrity |

Without traffic, "zero 5xx errors" may simply mean **zero requests**. For low-traffic services, run meaningful synthetic checks or extend the watch window until live workload arrives.

### 7.6. Observability spans multiple layers across Compose and Swarm

- Compose: `docker compose ps`/`logs` inspect the project on the local daemon; app metrics usually rely on separate collectors.
- Swarm: `docker service ls/ps/inspect` report manager desired/task state, while container logs/metrics sit per worker/collector depending on drivers.
- Host level: OS disk/inodes/memory/network and Docker daemon health can degrade while app processes stay up.
- External ingress: Load balancer/reverse proxy metrics show true edge traffic; a healthy container does not prove ingress routes requests to it.

Handoffs should link directly to **the properly scoped dashboards** (cluster/project/service/env), rather than telling on-call to run arbitrary `docker ps` commands and guess.

## 8. Acceptance criteria: setting clear release gates

### 8.1. A pragmatic decision matrix

| Gate | Expected condition | Evidence | If unmet |
| --- | --- | --- | --- |
| Artifact identity | Exact digest, source revision, and release | Registry/CI metadata + container inspect | Do not declare rollout complete; investigate drift |
| Runtime inventory | Correct service/project, replicas, and nodes | Compose/Swarm `ps`, container/task IDs | Triage scheduling/startup/restarts |
| Health | Healthcheck PASS or verified health contract | Inspect health status and probe output | PENDING/FAIL per startup policy |
| Readiness | Endpoint/contract satisfies dependencies | Smoke test via real network entrypoint | Hold traffic or roll back per policy |
| Traffic & errors | Within error budget/threshold | SLI dashboard with sample size and window | Rollback/containment if breached |
| Latency | No out-of-budget regression | p95/p99 on critical endpoints | Trace analysis, shed traffic, or roll back |
| Logs/traces | Queryable, full instance coverage, zero secrets | Log/trace links + redacted samples | Do not accept complete if logging is mandatory |
| Storage/data | Valid schema/data integrity and backup state | DB checks, migration record, backup/restore evidence | Prevent blind rollback or data mutation |
| Security | No unresolved release blockers | Scan/attestation/exception approval | Hold/rollback/exception per policy |
| Recovery | Known-good artifact + usable runbook | Prior digest, config, recovery dry run | Mark explicit `ROLLBACK_RISK`/hold |

High-assurance environments may add compliance gates. Release acceptance criteria must be **approved by owners prior to deployment**; never relax thresholds post-hoc after a regression appears just to "keep the board green."

### 8.2. Decision states: ACCEPTED, WATCHING, FAILED, ROLLED_BACK

- **ACCEPTED:** Required gates passed with evidence recorded and on-call ownership transferred.
- **WATCHING:** Immediate checks passed, awaiting full observation window or long-running jobs. Owner, end time, and rollback triggers are explicit.
- **FAILED/HOLD:** A mandatory gate failed or lacks approved waiver evidence; deployment must not be declared successful.
- **ROLLED_BACK:** Planned recovery/revert executed; **re-verify actual artifacts, data, and health** afterward rather than equating rollback command exit 0 with full recovery.

If rollback is blocked by database schema incompatibility, **escalate with a data recovery plan** instead of blindly rolling the app back to an incompatible version.

### 8.3. Thresholds are illustrative and must reflect SLOs

*Hypothetical* HTTP API criteria:

```text
acceptance:
  expected_instances: 3
  rollout_revision: approved_digest_D2
  health_instances: 3/3 healthy
  smoke_test: 3/3 critical endpoints pass
  post_deploy_watch: 30 minutes
  abort_if:
    - service_5xx_rate_above: 2% for 5 minutes
    - p95_latency_above: 2x approved baseline for 10 minutes
    - new_critical_errors: yes
  owner: <RELEASE_OWNER>
```

These numbers are not universal benchmarks. Account for request volume, baseline stability, canary coverage, release window, and severity. Critical security or financial defects may require immediate containment without waiting 5 minutes. Automated stop/rollback thresholds in monitoring must be pre-approved and tested beforehand.

### 8.4. Handoff must state "who decides" and "who executes"

A concise responsibility model:

- Release operator monitors rollout until initial gates PASS.
- On-call accepts `ACCEPTED`/`WATCHING` only with dashboard/log links and release digests.
- Service owner makes business decisions on data compatibility, schema migrations, or partial rollouts.
- Incident commander/process coordinates during user-facing impact.
- Authorized deployment operator executes rollback (who may differ from the approver).
- All decisions and timestamps enter the audit record, never just ephemeral chat messages.

In small teams, one person may wear several hats, yet **responsibilities and escalation paths must still be documented**.

## 9. Compose lab: collecting logs, health status, and version from a release

This lab builds a simple HTTP container, embeds version metadata in image labels and the webpage, defines a healthcheck, inspects logs, and verifies the actual container image. **No registry credentials, private data, cloud deployments, or production Swarm clusters are used.**

### 9.1. Prerequisites and safety boundaries

- Run only on an **authorized lab Docker Engine/Compose v2 host**, never on a host serving live workloads.
- Use a fresh directory `handoff-lab` and Compose project name `handofflab`. If directory/project, tag, or port already exist, choose distinct names/ports consistently—**never overwrite or delete existing resources**.
- Ensure `nginx:alpine` can be pulled from a trusted registry with sufficient disk/CPU/memory; bare tags are for lab use only. Production requires pinned digests and scanning.
- Bind host loopback `127.0.0.1:18081` if free; otherwise pick an authorized free port.
- No Docker socket mounts, privileged mode, host networking, service credentials, or prune commands.
- Commands below use POSIX shell syntax; adjust quoting/commands in PowerShell or other shells.

### 9.2. Three files created by the learner inside the lab directory

```text
handoff-lab/
├── Dockerfile
├── compose.yaml
├── index.html
└── .dockerignore     # optional, recommended
```

Contents of `index.html` — public placeholder data only:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Handoff lab</title></head>
<body>
  <h1>Handoff demo</h1>
  <p>Release: 0.1.0</p>
</body>
</html>
```

Dockerfile in the same directory:

```dockerfile
FROM nginx:alpine

ARG APP_VERSION=0.1.0
ARG GIT_REVISION=local-lab

LABEL org.opencontainers.image.title="Handoff lab" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$GIT_REVISION"

COPY index.html /usr/share/nginx/html/index.html

HEALTHCHECK --interval=10s --timeout=3s \
  --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:80/ || exit 1
```

A suitable `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
**/secrets/**
```

Avoid `COPY . .` copying unnecessary context files. `index.html` is copied explicitly; secret files are excluded from the build context. `HEALTHCHECK` validates only the container-internal root HTTP path, **not a database or business logic**.

### 9.3. Compose defining release build and lab published port

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        APP_VERSION: "0.1.0"
        GIT_REVISION: "local-lab"
    image: local/handoff-lab:0.1.0
    ports:
      - "127.0.0.1:18081:80"
    restart: "no"
```

Explanation:

- `build.context: .` builds from the lab directory; `image` is a **local mutable tag** with no registry digest.
- `APP_VERSION`/`GIT_REVISION` populate labels using public strings, not tokens.
- Loopback publishing limits external exposure, though host firewall/security rules still apply. Note that a remote Docker Engine's loopback is **on the daemon host**, not your laptop.
- `restart: "no"` simplifies the lab so Compose won't loop on exit. This is not a production recommendation.
- No named volumes or external DBs are created, keeping cleanup isolated if scoped properly.

### 9.4. Verify context/project, then deploy

From inside the **`handoff-lab` directory**:

```bash
docker context show
docker compose version

# Inspect resolved config and service name.
docker compose -p handofflab config --services
docker compose -p handofflab config --images

# Only after confirming this is the isolated lab daemon and a new project:
docker compose -p handofflab up -d --build
```

`up -d --build` builds the image and starts the service—it **modifies runtime state**, not a read-only inspection. If project `handofflab` already exists with other workloads/data, **stop and do not run**. Pick a distinct project name and inspect `config` first.

### 9.5. Wait and inspect container/health

```bash
docker compose -p handofflab ps --all

# Capture the single container ID for service web in the lab project:
CID=$(docker compose -p handofflab ps -q web)

# Confirm ID is non-empty before inspecting:
printf 'container_id=%s\n' "$CID"

docker inspect --format \
  'running={{.State.Running}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}} image_config_id={{.Image}}' \
  "$CID"
```

Expected states over time:

- Immediately after `up`, `health=starting` may appear.
- Once the web server is up and probes succeed, `health=healthy`.
- If `unhealthy`, inspect logs and healthcheck outputs rather than equating `up -d` exit 0 with acceptance.
- `CID` is a **runtime instance ID**; it changes upon recreate.
- If a Compose service scales or matches multiple containers, `ps -q` returns multiple lines; this lab intentionally runs one replica. Do not reuse this single-ID snippet verbatim in multi-replica production.

**Never poll forever in an infinite loop** for health. If not healthy within the acceptable window, capture logs/state and report `PENDING`/`FAIL`.

### 9.6. Read the actual container version and revision

```bash
docker inspect --format \
  'version={{index .Config.Labels "org.opencontainers.image.version"}} revision={{index .Config.Labels "org.opencontainers.image.revision"}}' \
  "$CID"

docker inspect --format \
  'created_from={{.Config.Image}} image_config_id={{.Image}}' \
  "$CID"

docker image inspect --format \
  'image_id={{.Id}} repo_digests={{json .RepoDigests}}' \
  local/handoff-lab:0.1.0
```

Expect `version=0.1.0`, `revision=local-lab` per Dockerfile/Compose. `RepoDigests` may be empty because this is a **locally built, unpushed image**; **never fabricate a fake registry digest** for the lab. The container image config ID proves the bytes instantiated on the daemon, whereas production relies on CI-recorded registry digests and provenance.

If tag `local/handoff-lab:0.1.0` is overwritten later with another build, `docker image inspect` by tag reflects the **new** image while `CID` still points to the old image config ID. Therefore **always inspect the running container instance**, not just the tag.

### 9.7. Collect logs and run HTTP smoke test from the right host

```bash
docker compose -p handofflab logs \
  --timestamps --since 10m --tail 100 web

# Run on the lab daemon host itself or an environment reaching its host port:
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18081/

# Read logs again after the request to see the Nginx access entry.
docker compose -p handofflab logs \
  --timestamps --since 5m --tail 100 web
```

Expect the response body to include `Handoff demo` and `Release: 0.1.0`. Official Nginx images typically route access/error logs to stdout/stderr; verify actual behavior on the chosen image. If `curl` runs on a laptop pointing at a remote Docker context, the laptop's `localhost` is not the daemon host; **confirm network location before declaring an app failure**.

Based on lab output, a handoff record might look like:

```text
environment: disposable lab
project: handofflab
service: web
expected_version: 0.1.0
actual_version_label: 0.1.0
source_revision_label: local-lab
container_id: <ACTUAL_CID>
image_config_id: <ACTUAL_SHA256_CONFIG_ID>
registry_digest: NOT_APPLICABLE (local image only)
health_status: healthy (at <UTC_TIMESTAMP>, if measured)
smoke: HTTP 200 with expected body
logs: docker compose -p handofflab logs --timestamps --since 10m web
owner: <LAB_OPERATOR>
```

Never fill in `healthy` if the container was `starting` or `unhealthy` when inspected. This template shows **how to record evidence**, not pre-measured claims.

### 9.8. Positive and negative acceptance checks

The lab exercises two positive checks:

1. In-container health probe PASSES and reports `healthy`.
2. HTTP via the expected host entry point returns `Release: 0.1.0`.

You can test **version-mismatch detection** by comparing expected version in handoff criteria against actual container labels, **without inducing production faults**. For example, if the release operator expects `0.2.0` while actual reports `0.1.0`, the **artifact identity gate FAILS** despite HTTP 200 and healthy status.

Never alter nginx configs recklessly or cut production daemon networking just to watch healthchecks fail. To experiment with failing probes, use a separate disposable container/directory with clean teardown.

### 9.9. Scoped lab cleanup without broad deletion

Only after confirming you are inside the **target lab directory/project**:

```bash
docker compose -p handofflab ps --all

# Removes containers and network belonging strictly to the lab project.
# Avoid -v (removes volumes), --rmi all, or system prune.
docker compose -p handofflab down
```

`down` by default does not wipe unrelated local images or named volumes; this lab declares no volumes. If you want to keep the built image for practicing inspect checks, leave it intact. Never run `docker system prune -a --volumes`, whose blast radius reaches far beyond this lab.

**Key lab takeaway:** Handoff requires **deploy command, running container identity, version/revision labels, healthcheck outcome, HTTP smoke test, log query, timestamps, and owner**—never just "`up -d` completed."

## 10. Fillable, reviewable post-deploy handoff template

A handoff should be concise enough for immediate operational use while retaining every decision-critical field. Exclude plaintext secrets, raw env/log dumps, and unnecessary PII.

### 10.1. Markdown template

```markdown
# Post-deploy handoff — <SERVICE> / <ENVIRONMENT>

## Identity & changes
- Change/ticket: <CHANGE_ID>
- Release owner / approver: <OWNER> / <APPROVER>
- On-call receiving / backup: <ONCALL> / <SECONDARY>
- Deployment start (UTC): <START>
- Deployment completed (UTC): <END>
- Docker context / Compose project / Swarm cluster: <IDENTITY>
- Service(s) and nodes: <SERVICE_AND_NODE_SCOPE>
- Source commit & CI run: <COMMIT>, <RUN_URL>
- Image repository + approved registry digest: <IMAGE@SHA256>
- Image config ID(s) on instances: <ACTUAL_CONFIG_ID_LIST>
- Runtime spec/config revision: <CONFIG_REVISION>
- Database migration/feature flag revisions: <MIGRATION_OR_NA>

## Runtime & application status
- Desired/running replicas: <X/Y>
- Containers/tasks: <INSTANCE_IDS_AND_NODES>
- Observed version labels/app version endpoint: <VALUES>
- Healthcheck: <PASS/FAIL/PENDING/NOT_OBSERVABLE>
- Readiness/smoke tests: <TEST_NAMES_RESULTS_LINKS>
- 5xx / p95 / queue/backlog: <BEFORE_AFTER_AND_TIME_WINDOW>
- Dependencies/storage/backup state: <SUMMARY>

## Observability
- Logs link/query + time window: <LOGS_LINK>
- Metrics dashboard + release filter: <METRICS_LINK>
- Trace query/correlation method: <TRACES_LINK>
- Monitoring/alert coverage: <ALERTS_STATUS>
- Known warnings/open issues: <ITEMS_OR_NONE>

## Decision & recovery
- Status: <ACCEPTED|WATCHING|FAILED|ROLLED_BACK>
- Watch window end (UTC): <END_TIME>
- Rollback triggers & decision owner: <TRIGGERS/OWNER>
- Previous known-good image digest/spec: <DIGEST/SPEC>
- Backup/migration compatibility: <BACKUP/COMPATIBILITY>
- Rollback commands/runbook link: <APPROVED_RUNBOOK_LINK>
- Escalation channel & SLA: <CONTACT_AND_POLICY>
- Evidence/approvals references: <LINKS>
```

Placeholders are intentional; replace them with measured values or justified `NOT_APPLICABLE` entries. Never write `PASS` simply because no dashboard exists. Log/trace links must point to access-controlled systems, never public URLs embedding access tokens.

### 10.2. Abbreviated example for a hypothetical release

```text
Service/environment: orders / staging
Release request: CHG-1012 (illustrative)
Source: commit 5a3f... / CI run-1842
Approved image: registry.example.com/team/orders@sha256:<DIGEST>
Actual running: 3/3 instances, 3/3 correct image revision
Runtime config: compose spec revision c81b...
Health: 3/3 healthy; readiness: 3/3 pass
Smoke: GET /orders/summary 200; response schema pass
SLI: 5xx 0.2% -> 0.3% (within approved threshold)
p95: 110 ms -> 116 ms (within approved threshold)
Logs: <RESTRICTED_LOG_QUERY>, UTC T0..T0+30m
Known issue: NONE confirmed
Status: WATCHING until <UTC_TIME>
Known-good release: prior approved digest D1, re-pull verified
Data change: no migration
Handoff from/to: release-operator -> oncall-primary
```

This is a hypothetical example; 0.2%, 0.3%, 110 ms, and 116 ms are neither real metrics nor recommended targets. Under `Status=WATCHING`, the receiving engineer has active monitoring responsibility until the explicit watch end time.

### 10.3. Evidence packages should be links or IDs, not giant log files

| Evidence | Recorded in handoff | Purpose |
| --- | --- | --- |
| CI run | Run ID/URL, commit, test summary | Trace build provenance |
| Registry artifact | Repository, manifest/index digest, signature/provenance refs | Redeploy exact bytes |
| Runtime state | Container/task IDs, node, image config ID, timestamps | Compare desired state vs reality |
| Logs | Query link scoped by release/time/instance | Diagnose post-shift handover |
| Health | Health status, probe contract, and timestamps | Know exactly what passed |
| Functional test | Request/Test ID, assertion, timing | Prove business behavior |
| Metrics | Dashboard/SLO snapshot/baseline link | Detect regressions |
| Config/data | Config revision, secret version *reference*, migration/backup state | Explain runtime/data changes |
| Rollback | Previous digest, runbook, owner/approver, tests | Verify recovery feasibility |
| Open issues | Risk/exception ID, assignee, follow-up date | Prevent context loss across shifts |

**Never include plaintext secrets**, session tokens, or sensitive customer payloads in evidence. Where attachment retention is restricted, link to permissioned centralized telemetry with active retention rather than pasting uncontrolled logs.

### 10.4. Accurately document observability coverage

If a service omits a Docker healthcheck in favor of an external readiness probe:

```text
docker_healthcheck: NOT_CONFIGURED
external_readiness: PASS (3/3; endpoint /readyz)
observability_note: Docker inspect health status unavailable by design
```

Never fabricate `docker_healthcheck: healthy`. If Swarm logs are unreadable locally due to an external logging driver, record the collector query and confirm coverage. Recording observability boundaries prevents on-call from **mistaking an evidence gap for healthy status**.

### 10.5. Handoff when multiple services change simultaneously

In a Compose/Swarm stack with `frontend`, `api`, `worker`, and `db`, maintain one **umbrella release record** for the change plus individual **service records** for image/version, replicas, health, and logs. A single stack-level summary can mask a stalled queue worker while the API stays healthy.

When database migrations span service updates, document execution order and the dependency/compatibility matrix. Never mark a whole stack healthy after checking only one HTTP service.

## 11. Rollback and recovery: handing over the path back to safety

### 11.1. Rollback is multi-dimensional

A deployment change can touch:

- **Application image:** From digest D1 to D2.
- **Runtime spec:** Env/config references, resource limits, networking, mounts, healthcheck.
- **Secrets:** Credential version, TLS certificate, runtime secret reference.
- **Database:** Schema migrations, backfills, data written post-deploy.
- **Feature flags:** User-segment toggles, rollout percentages.
- **External dependencies:** Cache formats, message schemas, event contracts, third-party configs.

Reverting the image to D1 **does not** automatically revert DB schema/data, secrets, or external side effects. Every handoff must clarify **rollback scope**: revert image only? Revert config? Require forward-fix/restore or disabling feature flags? What happens to completed transactions?

### 11.2. Prerequisites before promising "one-command rollback"

| Condition | Questions to answer |
| --- | --- |
| Artifact | Does the registry still hold digest D1? Can all nodes pull it? Are signatures/provenance valid? |
| Spec | Is the pre-release Compose/Swarm configuration stored immutably? |
| Secrets | Are old credentials/certificates still valid or safely rotatable? |
| Data | Is the migration backward-compatible? Are there irreversible writes? Which backup restores cleanly? |
| Traffic | Can traffic drain/route cleanly during rollback? Do ports/connection states align? |
| Observability | Are logs/metrics and smoke tests ready to verify **post-rollback** state? |
| Responsibility | Who approves, who executes, who handles incidents, and when to escalate? |

If any key condition fails, record **ROLLBACK_RISK** alongside mitigation options—never default to "roll back using the previous tag."

### 11.3. Docker Compose: reverting spec and recreating the right artifact

Compose recovery typically involves:

1. Identifying the prior accepted release: image digest D1 and config revision C1.
2. Ensuring deployment source files explicitly declare **D1/C1**, with required secrets/mounts intact.
3. Checking `docker compose config` and recreate/down/up impact.
4. On the approved host, pulling the image by digest if needed and recreating the service within the same Compose project.
5. Re-verifying container image identity, health/readiness/smoke/logs just like a **new release**.
6. Assessing data/schema integrity and logging the verified rollback version.

**Illustrative** syntax—DO NOT run on production without change approval:

```bash
# Assumes Compose file has been reverted to approved image digest D1
# and config C1 on the right project/daemon; D1 must be a real digest.
docker compose config --images
docker compose pull api

# Only after impact assessment and approval:
docker compose up -d --no-build api

# Re-verify:
docker compose ps --all
docker compose logs --timestamps --since 15m --tail 100 api
```

`docker compose up -d --no-build` applies the current Compose spec, recreating containers if image/config changed; **it does not "revert" anything** if the Compose file still points to D2. Never use `docker compose down -v` as a default rollback step: it risks wiping named volumes and persistent data. And never run `docker compose restart` expecting the app to load an older image digest, because container restarts keep existing image bytes.

### 11.4. Swarm: service rollback does not roll back data

On an authorized manager:

```bash
# Mutates cluster state; use only under an approved runbook.
docker service rollback SERVICE_NAME_HERE

# Read-only post-action inspection:
docker service inspect --pretty SERVICE_NAME_HERE
docker service ps --no-trunc SERVICE_NAME_HERE
```

Swarm uses service update/rollback specs to revert task definitions. Verify replacement tasks' image digests, update/rollback state, health, and logs; availability still depends on nodes, registry access, constraints, and resources. Service rollback does not revert DB migrations or bring local volumes back from other nodes.

In multi-node Swarm, terminated historical tasks remain visible in `docker service ps`. Do not mistake historical rows for current Running replicas.

### 11.5. Rolling forward can be safer than rolling back

If a database already migrated to a new schema incompatible with D1, reverting the app binary can **cause data corruption or a larger outage**. Options may include:

- Turning off a feature flag.
- Shipping a forward-fix patch on top of D2.
- Shifting traffic away from the broken version if canary routing supports it.
- Restoring backups in a separate workflow after assessing **RPO/RTO and post-checkpoint writes**.
- Pausing ingest/queues per policy to limit loss while fixing.

This is a decision for service/data owners and incident command—never assume "Docker images are immutable so rollback is always safe."

### 11.6. Re-handoff is still required after rollback

A post-recovery report needs:

```text
incident: INC-2026-001 (illustrative)
reason: p95 latency exceeded approved release gate
previous desired release: D2
rollback action: deploy known-good D1 + approved config C1
observed running: 3/3 containers on D1 (at verified UTC time)
smoke: PASS
dependency/data integrity: PASS or documented exception
metrics: 5xx/p95 returned within accepted range
logs: linked incident query with D1/D2 filters
operator and approver: recorded
open actions: root cause, pipeline fix, follow-up monitoring
```

**Never** write `Status=ROLLED_BACK; healthy` without verifying actual running instances and business functionality. Exit code 0 on a rollback command is only one piece of evidence.

## 12. Watch windows and shift handoff after release

### 12.1. Who holds responsibility between deploy and steady state?

An operational model:

1. **Release operator** monitors rollout and initial acceptance immediately after deployment.
2. **Application owner** confirms functionality, dependency compatibility, and schema state.
3. **On-call** accepts the release only with the evidence package and escalation/rollback runbook.
4. During `WATCHING`, **name the on-duty owner** and the exact review deadline.
5. If alerts cross triggers, on-call opens an incident per policy, pages the owner/release operator, and executes safe containment/rollback.
6. At the end of the watch window, re-check metrics/logs and close status to `ACCEPTED` or `FAILED`—never leave tickets stuck in "watching" indefinitely.

No single watch window fits all services. A daily batch job requires observing its execution cycle or an appropriate synthetic run; "10 quiet minutes" proves nothing about tomorrow's cron run.

### 12.2. Receiving engineer's first-two-minute checklist

The incoming shift can rapidly verify:

- What are the service, environment, Docker context/cluster, and release ID?
- What are the approved registry digest and **actual running image IDs/digests**?
- Are all replicas present, with no restarting/rejected/unhealthy tasks?
- Does the health contract check critical dependencies or just process liveness?
- Did smoke tests pass via the real network entrypoint?
- Are dashboards/logs/traces linked to the right environment, release, and time window?
- Are alerts active rather than stuck in expired silences/maintenance windows?
- Are there active migrations, feature flags, or known issues to watch?
- Are rollback triggers, previous digest, and rollback approvers/executors defined?
- When does the watch window end, and who is the escalation contact?

If a key field is blank, flag the gap for completion rather than blindly acknowledging with "seen."

### 12.3. Alerts and notifications must be actionable

A useful alert provides:

- Clear environment/service and severity.
- SLO-based threshold/window, baseline context, and start time.
- Release change event and image revision labels if present.
- Links to dashboards, logs, and traces for triage.
- Runbook or first-response steps and on-call target.
- User or dependency impact.
- Required acknowledgement/escalation SLA per policy.

An alert reading only "Container unhealthy" is inadequate across many projects/hosts without instance/container IDs. Conversely, putting raw database URLs or passwords into alert payloads is **forbidden**.

### 12.4. Handling log gaps and dashboard lag

Telemetry pipelines may lag briefly post-deploy. Handoffs should distinguish:

- **App not emitting:** No traffic or logger misconfigured.
- **Collector not ingesting:** Agent/driver/network fault keeping logs stranded on nodes.
- **Query mismatch:** Filters using old container IDs, old versions, wrong timezone, or wrong project.
- **Retention expired:** Data aged out or misconfigured rotation.
- **Permissions denied:** On-call lacks read permissions on the index/dashboard.

A 5-minute log pipeline delay is not an app outage itself, yet **it compromises incident investigation**. Where log coverage is a mandatory gate, mark `WATCHING`/`FAIL` or seek an approved exception rather than reporting `PASS`.

### 12.5. Deployment markers and annotations

Where supported by the monitoring platform, attach release markers:

```text
event: deploy
service: orders
environment: production
timestamp: 2026-11-30T13:15:00Z
source_revision: 5a3f...
image_registry_digest: sha256:<MANIFEST_DIGEST>
config_revision: c81b...
deployment_id: deploy-1842
```

Markers help correlate regressions visually, yet **do not prove causality**. Validate correlation using request logs, traces, instance versions, and dependencies.

### 12.6. Handoff across teams and time zones

When handing off across remote teams or time zones:

- Use **UTC timestamps and fixed permalink ranges** instead of "earlier" or "this morning."
- Include full dates in change IDs and watch-end timestamps.
- Never share unlabeled screenshots missing axes or timezones.
- Document current release status and who checks next at what exact UTC time.
- Use audited change/incident workflows rather than private DMs.
- Verify on-call has read permissions on dashboards/registries/runbooks and designated backups if owners are offline.
- If rollbacks need formal approval, document the approval channel and procedure up front.

### 12.7. Handoff does not absolve release responsibility

Even after on-call takes the shift, the release operator may still need to engage when:

- A regression correlates with newly shipped code or config.
- A migration needs forward-fixing or data recovery.
- An image disappears from the registry or signing/provenance breaks.
- Feature flags or canary weights require tuning.
- New alert rules miss signals or logs fail to correlate.
- Root-cause analysis or follow-up action items remain open.

Playbooks should spell out ownership boundaries so neither team wrongly assumes the other already handled it.

## 13. Troubleshooting runbook during post-deploy handoff

### 13.1. Rapid triage: which layer failed?

| Symptom | Likely cause | First action |
| --- | --- | --- |
| `docker compose up -d` succeeds, app returns HTTP 503 | Process running, app not ready/dependency failing | Check health contract, app/proxy logs, external smoke, DB connectivity |
| `docker compose ps` shows `Up` yet health `unhealthy` | Probe path/command failing or app broken | Inspect `.State.Health`, health logs, and stdout/stderr |
| Stuck in `health=starting` | Slow startup/migration, bad start-period/probe, resource constraints | Review startup timeline, health outputs, CPU/memory, dependencies |
| `health=not-configured` | Image/container defines no Healthcheck | Mark `NOT_CONFIGURED`; rely on external readiness/smoke, never report healthy |
| Repeated container exits/restarts | Crash, `OOMKilled`, permission error, missing config | Inspect `.State.ExitCode`, `.State.OOMKilled`, `.RestartCount`, and logs |
| App healthy while public endpoint returns 502 | Published ports/ingress/DNS/edge proxy mismatch internal probe | Check external routing/network, LB logs, TLS, and upstream health |
| App healthy yet 5xx/p95 high | Overly shallow probe, dependency regression, or buggy code | Check SLI dashboard, traces, and business smoke tests |
| One instance runs old release | Partial rollout/canary, failed image pull/recreate | Inspect per-instance image IDs/revisions and deployment state |
| `docker image inspect RepoDigests` empty | Locally built image without push/pull or missing metadata | Check CI registry release digest; never invent a digest |
| Compose YAML shows new tag, container runs old image ID | Container not recreated, mutable tag, or wrong context/project | Check container `.Image`, `.Config.Image`, Compose project/history |
| `docker logs` empty | Non-readable driver, app logs to internal file, wrong container | Check `LogConfig`, collector logs, app logger, instance scope |
| Logs lack timestamps or correlation | Misconfigured logger/collector format or unparsed query | Verify RFC3339 event time, structured fields, trace/request IDs |
| Logs from only one of four replicas | Stale container ID filter or collector node failing ingestion | Verify instance-to-node mapping and log coverage |
| Dashboard "all green" with zero traffic | Zero incoming requests or broken instrumentation | Verify request counts, synthetic tests, and SLO sample size |
| Alerts silent despite rising 5xx | Silenced rule, wrong label filter, monitoring outage | Inspect alert rule status, routing, deploy markers, escalation |
| Swarm `service ls 4/4` while users hit errors | Running tasks do not guarantee readiness/business health | Inspect `service ps`, service logs, external SLIs |
| Swarm task errors cut off | Truncated `service ps` output | Run `docker service ps --no-trunc` and inspect worker logs |
| App missing files post-rollout | Runtime bind/volume shadows image files or changed config path | Inspect `docker inspect .Mounts`, spec revision, ownership |
| Image rollback passes, DB queries fail | Schema/state moved forward incompatibly | Engage data/migration owner for backup/forward-fix plan |
| Logs exist in platform, on-call denied access | Missing permissions/retention/link scope | Validate link under recipient identity; update read access |
| Metrics vanish post-deploy | Broken instrumentation export or stale collector version filter | Inspect metric pipeline, scrape endpoints, instance labels |
| Cannot pull rollback artifact | Registry digest purged or auth/network/platform missing | Check release registry ledger and node pull test |
| Tag `:stable` points to D2 while container runs D1 | Mutable tag, un-recreated container, or cache | Compare container image config ID and registry manifest digest |
| OOM-killed container intermittently shows healthy | Restart loop with transient health between crashes | Track `OOMKilled`/restarts over time and memory limits/cgroups |
| Handoff `ACCEPTED` before watch window ended | Premature sign-off with no follow-up owner | Reset to `WATCHING` + owner + follow-up timestamp |
| Deployed at 09:00 while logs show 02:00 | UTC vs local timezone mismatch or clock skew | Align timestamps, timezones, and ingestion delay |

### 13.2. Six response steps when a gate fails

**Step 1 — Hold scope tightly.** Confirm Docker context/daemon, Compose project or Swarm cluster, environment, service, release ID, and timestamps. Avoid "fixing staging/prod by mistake" from a shell in the wrong directory.

**Step 2 — Snapshot before mutating.** Capture service/container/task IDs, image config IDs/revision labels, health, restarts/exits, and release-window logs/metrics. Avoid immediate deletion/recreation that wipes logs or runtime evidence.

**Step 3 — Pinpoint the failed layer.** Missing registry artifact? Containers not Running? Health probe failing? External ingress failing? SLI regression? Log collector failing? Data/volume/migration mismatch? Each layer requires a tailored fix.

**Step 4 — Weigh impact and time budget.** If severe errors breach release abort gates, trigger approved incident containment. Do not wait for exhaustive forensics during active user harm, yet never roll back blindly across an incompatible database schema.

**Step 5 — Apply the smallest planned change.** Fix ingress routing, restore secret reference, roll out exact image digest, adjust rollout/health paths, revert image/config, or ship a forward-fix per owner call. Avoid `docker system prune`, `down -v`, dropping healthchecks, or adding `privileged` as shortcuts without risk sign-off.

**Step 6 — Re-verify and update handoff.** Post-remediation, re-measure actual image identity, health/readiness/smoke/SLIs/log coverage, data integrity, watch window, and owner. Update status to `ACCEPTED`/`WATCHING`/`FAILED`/`ROLLED_BACK` with evidence.

### 13.3. Concise Compose inspection commands

On an authorized project/service:

```bash
docker context show
docker compose ps --all
docker compose images
docker compose logs --timestamps --since 15m --tail 100 api

# Inspect actual container (substitute real container ID):
docker inspect --format \
  'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  CONTAINER_ID_HERE

docker inspect --format \
  'image={{.Config.Image}} config_id={{.Image}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  CONTAINER_ID_HERE
```

If `api` does not exist, verify exact names with `docker compose config --services`. These commands are read-oriented, though `docker compose logs` can surface sensitive fields. Never run `docker compose down`/`up` during triage without change authorization.

### 13.4. Concise Swarm inspection commands

On an authorized manager:

```bash
docker node ls
docker service ls
docker service inspect --pretty SERVICE_NAME_HERE
docker service ps --no-trunc SERVICE_NAME_HERE

# Logs if supported by logging driver/setup:
docker service logs --timestamps --since 15m --tail 100 SERVICE_NAME_HERE
```

- `docker service ls` displays desired/running counts (per mode/CLI).
- `docker service ps` reveals active and historical tasks, node placement, and errors.
- `docker service logs` depends on the logging driver/collector and is unavailable in some deployments.
- `docker ps` on a manager lists only containers on that manager daemon, **not all worker containers**.
- Losing Raft quorum restricts orchestration/rollback; use cluster recovery runbooks rather than service commands alone.

### 13.5. Never "fix" problems by destroying evidence

Avoid these as default first responses:

- `docker rm -f` on failing containers before saving logs/inspect details.
- `docker compose down -v` or `docker volume prune` when data ownership is unclear.
- `docker system prune -a` to "clear cache before checking images."
- Pasting unredacted `docker logs` into public tickets.
- Running `docker exec cat /run/secrets/*` to "verify secrets loaded."
- Copying raw `docker inspect .Config.Env` containing passwords.
- Running `docker login -p TOKEN` into shell history to retry registry auth.
- Enabling `privileged: true`, mounting the Docker socket, or stripping LSM/healthchecks just to turn indicators green.
- Silencing alerts or loosening SLOs post-deploy because dashboards turned red.
- Running `docker compose restart` to pick up new images without recreate semantics.
- Testing health by curling localhost on the **wrong Docker host**.

Triage exists to preserve diagnostic evidence, fix root causes safely, and protect data—not erase logs or fabricate green dashboards.

## 14. Fifteen post-deploy handoff analysis scenarios

### 14.1. Scenario A — Deploy exits 0 while health stays starting

Right after `docker compose up -d`, the operator posts "deploy succeeded." Meanwhile the service spends two minutes on schema migrations, health remains `starting`, and requests return 503.

**Prompt:** Distinguish CREATED/RUNNING/HEALTHY/READY. Choose `PENDING`/`WATCHING` timing and post-migration acceptance criteria. What details does the incoming shift need instead of "command succeeded"?

### 14.2. Scenario B — Container healthy while users cannot connect

Dockerfile healthcheck hits `127.0.0.1:8080/health` inside the container. External users arrive via a TLS reverse proxy and public DNS; the proxy returns 502 due to a wrong upstream port.

**Prompt:** Explain why passing healthcheck does not prove ingress. Design an external-vantage smoke test checking proxy/ingress logs, published ports, and timestamps; clarify ownership of the fix.

### 14.3. Scenario C — Tag 2.4.0 deployed yet old container keeps running

CI pushed `api:2.4.0` today and Compose YAML already lists `api:2.4.0`. The tag's digest changed in the registry, yet the live container runs last week's image config ID.

**Prompt:** Compare `.Config.Image`, `.Image`, registry digest, and release ledger. Explain why restarts do not automatically pull new image bytes, how to recreate per approved spec/digest, and how to verify instance versions.

### 14.4. Scenario D — One replica misses logs post-deploy

A service runs four containers; centralized logging shows only three `container_id` values. The fourth container serves live traffic normally.

**Prompt:** Investigate collector/driver/permissions/filters, retention, and coverage requirements. Can the release pass the logging gate? If waived, who approves it and when must it be resolved?

### 14.5. Scenario E — Healthcheck healthy while queue worker stalls logically

A background worker stays alive with a Docker healthcheck running `true`. Queue lag and dead-letter counts climb rapidly while the container reports `healthy`.

**Prompt:** Specify a meaningful health contract, synthetic/test job checks, queue metrics, error logs, release version tracking, and rollback/forward-fix triggers. Explain why `docker stats` cannot substitute for business health.

### 14.6. Scenario F — Image rollback fails to restore data compatibility

Deploying D2 ran a schema-breaking migration. D2 fails; the operator rolls the image back to D1, which fails reading the new schema.

**Prompt:** Classify `ROLLBACK_RISK`, migration compatibility, backups/RPO/RTO, and roll-forward feasibility. Why shouldn't backups be restored before evaluating post-deploy writes?

### 14.7. Scenario G — Mismatched log timezones

Release timestamp was 13:15 UTC, local app logs display 20:15, and collector ingestion records 13:18 UTC. An engineer misattributes errors to the previous release.

**Prompt:** Normalize event time, ingestion time, and UTC+7 offsets correlated by container ID/revision. How can timezone-less timestamps derail root-cause analysis?

### 14.8. Scenario H — Service 3/3 while HTTP 500s spike

Swarm reports `3/3` Running tasks. The new version calls a private dependency with stale credentials, failing 10% of requests with HTTP 500.

**Prompt:** Which metrics, correlation fields, and traces isolate errors by version? Are replica counts and healthchecks sufficient for acceptance? Define an error-budget-aware rollback/containment trigger.

### 14.9. Scenario I — On-call lacks access to logs and dashboards

The release operator viewed dashboards with admin privileges, while the night on-call lacks permissions on the log index and trace service.

**Prompt:** Does the handoff satisfy operational continuity? Verify links under the recipient's identity, provision least-privilege read roles, and avoid sharing admin credentials as a workaround.

### 14.10. Scenario J — Local image lacks RepoDigests

In a lab, `docker image inspect local/app:dev` outputs `RepoDigests: []`. An engineer fills `registry_digest=sha256:image_id` from `.Id` just to complete the form.

**Prompt:** Explain image config ID vs registry manifest digest. What should the handoff record prior to registry push/pull? When in a real release is the digest captured?

### 14.11. Scenario K — Synthetic test passes amidst zero real traffic

An order service passes synthetic GET `/health` 200 checks for 5 minutes, while zero real users have exercised checkout since deploy.

**Prompt:** Use `WATCHING` status and plan monitoring of request volume, live/business transactions, or safe sandbox checks—never run unauthorized real financial writes as synthetic probes.

### 14.12. Scenario L — Rollback succeeded yet version endpoint still reports D2

After an approved rollback, the new Docker container runs image config ID D1, yet `/internal/version` still returns `2.4.0` because an environment variable kept D2's value.

**Prompt:** Analyze metadata drift across image labels, config, endpoints, and release ledger; how do we bind reported app version reliably to the built artifact? Does image ID alone prove rollback success?

### 14.13. Scenario M — Disk alert fires during post-deploy watch

Post-deploy disk utilization climbs by 20GB on the Docker host due to surging logs while container writable layers stay small and the app stays healthy.

**Prompt:** Explain when to check `docker system df`, logging driver/rotation, host filesystems, and inodes. Why avoid `docker system prune --volumes` right after handoff? Can the release stay `ACCEPTED` if disk headroom breaches critical thresholds?

### 14.14. Scenario N — Swarm task reschedules to another worker

A stateful service stores data in a local volume on worker-1. After draining worker-1, Swarm starts the replacement on worker-2; HTTP probes return 200 yet user data disappears.

**Prompt:** Separate task/version health from data integrity, locality, and replication. Require storage/data checks and node placement verification in handoff beyond "service healthy."

### 14.15. Scenario O — Release job finishes before on-call accepts

The CI pipeline finishes on schedule with passing logs/health, yet the handoff ticket leaves primary on-call, watch window end, and rollback decision owner blank.

**Prompt:** Why is operational handoff incomplete? Who owns `WATCHING`, how does escalation work if an owner is unreachable, and what evidence must bind to the change record?

## 15. Exercises, questions, and handoff completion checklists

### 15.1. Exercise 1 — Design a minimal handoff

Given a two-replica HTTP service on Compose deploying digest D2 with a DB schema migration, draft a minimal handoff covering:

- Service/environment, change ID, release owner, and receiving engineer.
- Source revision/CI run, registry digest D2, runtime config revision, and migration ID.
- Both container IDs, actual image IDs, health statuses, and per-instance log queries.
- External smoke test, before/after error rate and p95, and watch window.
- Previous known-good digest D1, schema compatibility, rollback owner, and triggers.
- Status (`ACCEPTED`/`WATCHING`/`FAILED`) with evidence and timestamps.

Mark PASS only when actual version, health, data, and observability align with release intent.

### 15.2. Exercise 2 — Detect version drift

A deployment spec specifies `image: app:2.4.0`; container A uses image config ID X while container B uses ID Y. Registry holds approved digest D2.

**Prompt:** Identify which commands/sources prove whether X or Y corresponds to D2 for the target platform. Why can't you rely solely on `:2.4.0` strings or equate X/Y directly with the manifest digest? Document evidence cleanly during a mixed rollout.

### 15.3. Exercise 3 — Interpret health status conditionally

A container shows `State.Running=true`, `State.Health.Status=unhealthy`, `RestartCount=0`. Root `/` returns HTTP 200 while DB-backed transactions routinely time out.

**Prompt:** Determine what the current health contract checks, why `RestartCount=0` is consistent with `unhealthy`, and how to probe dependencies/transactions safely. Enforce release gates rather than stripping `HEALTHCHECK` to fake green status.

### 15.4. Exercise 4 — Write handoff-ready log queries

Suppose logs carry `service`, `environment`, `release`, `container_id`, `request_id`, `timestamp`, `level`, and `error_code`. Formulate query logic for:

- All error logs from release D2 in the 30 minutes post-deploy.
- Failed requests matching trace/request ID `req-9f2e`.
- Log coverage across each currently Running container.
- DB timeout events compared against baseline D1.

Keep tokens and PII out of query URLs and reports.

### 15.5. Exercise 5 — Rollback decision

A release breaches 5xx gates and is marked `FAILED`. Previous digest D1 remains in the registry, yet D2's migration is non-backward-compatible and new data exists.

**Prompt:** Build a decision tree weighing containment, feature flags, roll-forward patches, or restores per owner policy. Account for RPO/RTO, backup integrity, new writes, downtime, approvals, and why image-only rollback risks failure.

### 15.6. Exercise 6 — Compare internal health against user paths

Container healthcheck to `127.0.0.1:80/` PASSES while load-balancer probes to the TLS endpoint return 502.

**Prompt:** Map differences across container loopback, Docker published ports, firewall/LB setup, and external traffic. Specify proxy logs/metrics to attach to the handoff.

### 15.7. Exercise 7 — Canary mixed-release handoff

A 10% canary runs D2 alongside 90% D1; D2 sees 1% 5xx while D1 sees 0.1%. Aggregate 5xx remains below the global threshold.

**Prompt:** Explain why metrics must be sliced **by version**, traffic-weighted sample size, and user segment. Propose canary guardrails prior to ramping traffic rather than masking flaws in cluster averages.

### 15.8. Exercise 8 — Independent operational acceptance

A night shift has a newly onboarded on-call engineer without root SSH access, needing to verify a deploy and execute an approved rollback if needed.

**Prompt:** Design read-only dashboards/logs/CI release ledgers plus an authorized delegated deploy/rollback workflow without handing over root Docker sockets or admin PATs. Identify what evidence must be pre-attached so on-call does not depend on the original deployer.

### 15.9. Self-check questions

1. Why is `docker compose up -d` returning exit code 0 insufficient to accept a release?
2. How does a post-deployment handoff differ from a "deployed" notification in terms of evidence?
3. Who besides the release operator must be named in a handoff?
4. Distinguish Created, Running, Healthy, Ready, and Serving correctly.
5. Does a Docker Healthcheck validate an end-to-end business transaction by default?
6. Does `health=starting` mean health already passed?
7. Should a container without `HEALTHCHECK` be marked `healthy` or `NOT_CONFIGURED`?
8. In standalone Docker, does `unhealthy` automatically restart a container in all cases?
9. Why does `restart: unless-stopped` not replace readiness and rollback policies?
10. How do internal loopback probes differ from external ingress smoke tests?
11. What does Compose `depends_on: condition: service_healthy` handle, and what does it leave unsolved?
12. Which `docker inspect .State` fields aid diagnosing crashes, restarts, and OOMs?
13. How does `docker logs --timestamps` aid timeline correlation?
14. Why can application timestamps differ from collector ingestion timestamps?
15. How does `docker info .LoggingDriver` differ in scope from `container.HostConfig.LogConfig`?
16. When `docker logs` is empty, what causes must be ruled out before assuming zero errors?
17. Why should dashboard/log URLs never embed credentials or tokens?
18. Which fields should structured logs include to link requests to releases and instances?
19. What data must never appear in logs or handoff documents?
20. How does an image tag differ from a registry manifest/index digest?
21. Do `docker inspect .Image` and `image@sha256:...` always match?
22. Why can `docker image inspect .RepoDigests` be empty for locally built images?
23. How do you verify the actual running version on each replica in multi-instance rollouts?
24. How can version endpoints and OCI image labels drift out of sync?
25. Why does a `3/3` service not guarantee healthy business functionality?
26. When three replicas are Running yet p95 triples, what signals must be checked?
27. What are the golden signals, and how do they complement logs?
28. When traffic is near zero post-deploy, does `5xx=0` prove success?
29. Why slice SLIs per canary version rather than checking cluster averages alone?
30. Which items belong in a pre-deploy baseline?
31. How does `WATCHING` differ from `ACCEPTED` in ownership and time bounds?
32. When a required gate is `NOT_OBSERVABLE`, may you mark it `PASS`?
33. What risks arise when rolling back an application image across an incompatible DB migration?
34. Does `docker compose restart` load new image bytes if the source tag updated?
35. Does `docker service rollback` automatically restore database volumes?
36. Which metadata must be saved to redeploy or roll back deterministically by digest?
37. Why avoid `docker compose down -v` in default rollback runbooks?
38. How should logs/metrics/traces be linked in handoff, and with what access controls?
39. If on-call cannot view logs, who owns resolving access before handoff completes?
40. After a rollback command finishes, what must be re-verified?
41. Why can internal healthchecks pass while a reverse proxy returns 502?
42. Why monitor disk/inodes, CPU throttling, and OOMs after release?
43. In Swarm, does `docker ps` on a manager show all worker containers?
44. Why must release evidence identify Docker context, Compose project, or Swarm cluster?
45. What must the receiving engineer do when a handoff lacks a previous known-good digest?
46. How does divergence between release intent and runtime reality impact rollback?
47. Why can a log link filtering only by `service` without `release`/`environment` mislead diagnosis?
48. During an incident, why preserve failing containers until logs/metadata are captured?
49. When is a feature flag or roll-forward preferable to an image rollback?
50. What criteria determine that a release is **operationally handed over**, not just technically deployed?

### 15.10. Pre-deployment checklist

**Identity and access**

- [ ] Verified service/environment, Docker context/daemon, project/stack/cluster, and owner.
- [ ] Recorded change/release ticket, approver, deployment window, and on-call.
- [ ] Saved source commit, CI run, tests/scans, and approved image **registry digest**.
- [ ] Locked runtime spec/Compose files, config revision, and secret references without plaintext secrets.
- [ ] Confirmed image carries compliant version/revision metadata or version endpoint.
- [ ] Confirmed nodes/workers can pull the exact digest under auth/network rules.

**Data, health, and rollback plan**

- [ ] Captured baseline logs/5xx/p95/traffic, error budget, restarts, and dependency states.
- [ ] Documented `HEALTHCHECK`, readiness/smoke tests, and expected replicas.
- [ ] Verified backup/restore status, schema migration compatibility, data state, and RPO/RTO where relevant.
- [ ] Retained and confirmed pullability/redeployability of previous known-good digest/config.
- [ ] Approved rollback triggers, decision owner, and runbook.
- [ ] Verified monitoring, log collectors, and alerts are operational prior to changes.
- [ ] Set a workload-appropriate watch window rather than an arbitrary short habit.

### 15.11. Immediate post-deployment checklist

**Runtime**

- [ ] Recorded UTC deploy start/end, CI run ID, and change ID.
- [ ] Verified target Docker context/Compose project/Swarm cluster to avoid inspecting the wrong environment.
- [ ] Confirmed desired/running replica counts with no unexplained pending or rejected tasks.
- [ ] Recorded container/task IDs, node IDs/hostnames, and image config IDs.
- [ ] Verified **every instance's** actual version/revision matches the approved release or canary plan.
- [ ] Confirmed zero new restart loops/exits/OOMs; CPU/memory/disk/inodes remain healthy.

**Health and functionality**

- [ ] Evaluated healthchecks per contract; marked `NOT_CONFIGURED` if absent.
- [ ] Confirmed startup/readiness PASS for business goals and dependencies.
- [ ] Executed smoke tests through the real network entrypoint in the target environment.
- [ ] Confirmed error rates and p95/p99 did not regress past approved limits.
- [ ] For workers/batches, validated job/queue/synthetic tests with no abnormal dead-letter spikes.
- [ ] For data services, confirmed owner sign-off on migration/integrity/persistence.
- [ ] For canary/mixed releases, compared per-version metrics and traffic weights.

**Logs and operational telemetry**

- [ ] Verified logs include UTC timestamps/correlation across all active instances.
- [ ] Verified logging driver/collector behavior rather than trusting empty output.
- [ ] Confirmed dashboard/trace/log links filter cleanly by release, environment, and time window.
- [ ] Verified release markers/annotations plus alert routing, retention, and access permissions.
- [ ] Scrubbed tokens and PII from screenshots, reports, and metadata.
- [ ] Assigned owners, severities, next steps, and due dates to known warnings/alerts.

### 15.12. On-call shift-handoff checklist

- [ ] Handoff records change ID, owner/approver, and named primary/backup on-call.
- [ ] Source commit, build ID, release digest, config/migration revisions, and timestamps are complete.
- [ ] Actual container/task versions and health states rest on inspected evidence, not tags.
- [ ] Log/metric/trace links work under the recipient's permissions.
- [ ] Watch window end time and follow-up review owner are explicit.
- [ ] Release status (`ACCEPTED`/`WATCHING`/`FAILED`/`ROLLED_BACK`) states clear rationale.
- [ ] Rollback/forward-fix triggers, decision owners, and execution owners are named.
- [ ] Previous digest/config, data compatibility, and backup/recovery rules are explicit.
- [ ] Incident/escalation channels and relevant alerts are linked.
- [ ] Remaining limitations are tracked as owned issues/action items.
- [ ] Replaced vague promises ("we'll roll back if broken") with concrete artifact/data plans.
- [ ] Recipient confirmed operational sufficiency, not just message receipt.

### 15.13. Post-rollback/recovery checklist

- [ ] Recorded incident/change reference, trigger reason, and approval.
- [ ] Explicitly scoped image, config, feature flag, or data recovery without conflating them.
- [ ] Confirmed live running containers/tasks match the **selected recovery release**.
- [ ] Verified consistency across registry digest, OCI revision labels, and app version endpoints.
- [ ] Re-passed health/readiness/smoke tests at the real entry point.
- [ ] Confirmed error rates, latency, queues, and dependencies returned within bounds.
- [ ] Verified database/schema/data integrity plus backup/replication state.
- [ ] Kept logs/traces queryable for both the faulty and recovered versions.
- [ ] Maintained an active post-recovery watch window with an explicit owner rather than closing upon rollback exit 0.
- [ ] Scheduled root-cause follow-up, lessons learned, preventive tests, and review before the next release.

### 15.14. Quick decision reference for on-call

| Question at shift pickup | Starting source | Follow-up analysis |
| --- | --- | --- |
| Is this the right host/project for the deploy? | `docker context show`, `docker compose ps` | Project/cluster identity, release run |
| Which version is running in the container? | `docker inspect .Image`, labels | Registry digest/source commit mapping |
| Was the exact release image pushed? | CI run + registry digest/attestation | Tag immutability, manifest/index |
| Is the process running? | `docker ps`, `.State.Running` | Exit code/restart count/OOM |
| Did Docker healthcheck pass? | `docker inspect .State.Health` | Probe contract, health log |
| Can users reach the app? | External smoke test + ingress metrics | Proxy/LB/network and business SLIs |
| Is there a post-deploy regression? | 5xx/p95/traffic + release marker | Revision-scoped traces/logs |
| Are logs complete and queryable? | Compose/container logs + collector | Driver, retention, permissions |
| Is traffic too low to judge? | Request volume + synthetic tests | `WATCHING`/extended window |
| Can the image roll back cleanly? | Previous digest/config + registry | Migration/data compatibility, backups |
| Rollback ran—are we fully recovered? | Actual revision + smoke/SLIs | Data health, watch window |
| Should this escalate? | Gate status + error budget + runbook | Owner/on-call/approver |
| What must on-call keep watching? | Handoff ticket + alerts + dashboards | Watch end and next review |

### 15.15. Compact yet verifiable completion report example

```text
CHANGE: CHG-1012 / orders / staging
INTENDED: commit 5a3f..., registry digest D2, config C2
ACTUAL: 3/3 instances verified at D2 (container IDs linked)
HEALTH: 3/3 healthy; readiness + external smoke PASS
SLO: 5xx/p95 within approved gate for measured traffic
LOGS: dashboard link scoped to revision and UTC deployment window
DATA: migration none; backup check N/A
WATCH: until <UTC_TIMESTAMP>, owner <ONCALL>
RECOVERY: previous approved D1 + C1, re-pull tested
STATUS: WATCHING (not yet ACCEPTED)
OPEN: confirm end-of-window SLI and update ticket
```

This is an **illustrative report**, not real measurements. For unmeasured fields, write `NOT_OBSERVABLE`/`PENDING` with reasons rather than substituting target expectations.

### 15.16. Key points to remember

- **Right release:** Never trust tags alone; trace source revision -> CI run -> registry digest -> actual container image -> app version.
- **Right health:** Never stop at `Up` or `healthy`; validate readiness, synthetic/functional flows, metrics, and dependencies.
- **Right logs:** Know the driver/collector path, ensure UTC timestamps, correlation, instance/release labels, retention, and access rights.
- **Right recoverability:** Have a previous known-good artifact, config/data compatibility plan, rollback triggers, and authorized decision owners.
- **Right accountability:** Handoff requires owners, shift recipients, watch windows, status, and evidence—never just "deploy done."

**Remember:** After a Docker deployment, a system is only truly **handed over for operations** when the receiving engineer can prove with evidence **which version runs on which instance, whether the application serves business requests properly, where logs/metrics/traces live, and who authorizes which safe recovery if things go wrong**. Track versions by digest and revision, observe health **alongside** business behavior, attach UTC timelines and correlation IDs to logs, and transfer ownership with an explicit watch window and rollback plan. **A deployment command succeeding does not substitute for application success and recoverability.**
