# Post-Deployment Verification Using Logs, Application Health, and Sample Business Operations

## Context and objectives

A deployment succeeding at the tooling level does not guarantee the application is functioning properly. `docker compose up` can return success while the application process crashes seconds later. A Kubernetes Deployment can complete rollout while a business endpoint still returns incorrect data. A container can show `Running` while the application fails to reach its database, load configuration, or accept traffic.

Post-deployment verification is the process of gathering evidence that the new version launched correctly, is ready to serve, and executes critical business operations cleanly. Verification must combine multiple layers:

- **Deployment state:** exact image, digest, configuration, replicas, and revision applied.
- **Process and application health:** process alive, startup finished, readiness passing, and key dependencies reachable.
- **Logs:** zero unexpected startup errors, config faults, exceptions, or abnormal retry loops.
- **Metrics:** error rate, latency, traffic, restarts, CPU, memory, and operational indicators within bounds.
- **Sample business operations:** a representative end-to-end flow executes cleanly, verifies results, and cleans up test data safely.

No single signal suffices to verify an entire system. `Running` only proves the container runtime launched the process; a healthcheck might check just one endpoint; error-free logs do not prove requests succeed; HTTP 200 does not guarantee business data committed properly.

This lesson belongs to the **Safe Application Deployment and Update Lifecycle** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Build a layered post-deploy verification checklist.
- Confirm the running image, digest, configuration, and revision.
- Distinguish Running, Started, Ready, Healthy, and Available states.
- Design suitable startup, readiness, and liveness probes.
- Read logs by timestamp, container instance, and correlation ID.
- Compare pre- and post-rollout metrics.
- Execute safe smoke tests and sample business operations.
- Verify business outcomes rather than checking HTTP status alone.
- Define criteria to continue, pause, or roll back a rollout.
- Store deployment evidence and verification results for post-release audits.

## What questions must post-deploy verification answer?

A verification workflow can be structured as five sequential questions:

1. **Was the right version deployed?** Do image reference, digest, configuration, secret references, and revision match the approved release?
2. **Did the application start stably?** Is the process still running, startup finished, and health/readiness passing?
3. **Is the application receiving and processing traffic properly?** Are endpoints, networks, dependencies, and error rates normal?
4. **Do critical business flows succeed?** Does a representative operation produce accurate results, persist expected data, and return the expected state?
5. **Is there sufficient evidence to continue the rollout?** Are logs, metrics, traces, test outcomes, and infrastructure health within acceptable bounds?

These questions progress from configuration and runtime up to user-facing behavior. If one layer fails, halt rollout expansion and diagnose the root cause before moving to the next layer.

## Confirming version and deployment status

### Inspecting the actual image

First confirm the workload runs the approved image. With Docker:

    docker ps --no-trunc
    docker inspect api

Extract key fields:

    docker inspect --format \
      'image={{.Config.Image}} image_id={{.Image}} status={{.State.Status}} started={{.State.StartedAt}}' \
      api

If deploying by digest, cross-check the reference against the release record. Tags can move; viewing just the displayed tag does not verify image content. Inspect RepoDigests or runtime metadata when needed.

With Docker Compose:

    docker compose ps
    docker compose images
    docker compose config

`docker compose config` shows the merged and interpolated configuration; `docker compose images` lists images attached to services; `docker inspect` confirms metadata on created containers.

### Inspecting rollouts in Kubernetes

For a Deployment:

    kubectl rollout status deployment/api -n production
    kubectl rollout history deployment/api -n production
    kubectl get deployment api -n production -o wide
    kubectl get pods -n production -l app=api -o wide

`rollout status` reports that the controller met Kubernetes rollout conditions. It does not validate all business operations inside the application.

Inspect the declared image:

    kubectl get deployment api -n production \
      -o jsonpath='{.spec.template.spec.containers[*].image}'

Inspect running container imageIDs:

    kubectl get pods -n production -l app=api \
      -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'

Cross-check Pod template, imageID, revision, ConfigMap/Secret references, and replica counts. If a Pod still runs an old image during rollout, verify whether that reflects normal rolling progress or a stalled rollout.

### Checking runtime configuration

A release can run the right image with wrong environment variables, ports, mounts, resource limits, or secret references.

Docker:

    docker inspect api

Kubernetes:

    kubectl get deployment api -n production -o yaml
    kubectl describe pod POD_NAME -n production

Never print secret values to terminals or verification logs. Only verify secret references, existing keys, and that the app uses credentials cleanly during a controlled test.

## Distinguishing process, container, and application states

### Running does not mean Ready

A container runtime can report Running immediately after launching the main process. The application may still be:

- Loading configuration.
- Running database migrations.
- Warming caches.
- Building connection pools.
- Reading certificates or secrets.
- Loading models or initialization data.
- Waiting for dependencies to become ready.

Routing traffic too early fails requests even though the container reports Running.

### Docker healthchecks

Docker supports HEALTHCHECK in Dockerfiles or runtime container healthchecks. Example:

    HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
      CMD ["/app/healthcheck"]

Healthchecks can invoke an executable inside the image. For distroless images, do not assume curl, wget, or shells exist for shell commands. Use a small healthcheck binary built with the app or check externally.

Inspect status:

    docker inspect --format '{{json .State.Health}}' api

Health status can be starting, healthy, or unhealthy. Docker marks health status, yet Docker Engine does not automatically restart containers solely because healthcheck flips to unhealthy. Restart policies primarily react to container process exits; external orchestration or automation may implement separate behaviors.

In Compose, healthchecks can pair with depends_on conditions to order startup. They do not replace application handling for runtime dependency disconnects.

### Kubernetes startupProbe

`startupProbe` protects applications needing long startup times. While startupProbe has not passed, Kubernetes holds off running liveness and readiness probes per probe lifecycle rules.

Example:

    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30

This configuration grants an approximate 150-second startup budget if probes fail consecutively at that interval. Size thresholds from measured startup times and avoid overly generous windows that delay failure detection.

### Kubernetes readinessProbe

`readinessProbe` determines whether a container is ready to receive traffic. When readiness fails, the Pod is marked unready; the endpoint controller removes unready endpoints from Service traffic per Kubernetes behavior.

Example:

    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3

Readiness should reflect request-serving capability. It can check critical dependencies when the app genuinely cannot process requests without them. Avoid gating readiness on optional dependencies if doing so pulls the entire service out of traffic when a non-essential feature degrades.

### Kubernetes livenessProbe

`livenessProbe` detects hung processes or unrecoverable application states. After configured consecutive failures, kubelet restarts the container.

Example:

    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3

Liveness should not depend directly on external databases or services if dependency outages would mass-restart all replicas simultaneously. Continuous restarts cannot fix a downed dependency and can widen the outage.

### Probe comparison table

| Mechanism | Question | Action on failure |
|---|---|---|
| Startup probe | Has the app finished starting? | Kubernetes keeps waiting up to threshold; exceeding restarts container |
| Readiness probe | Should the container receive traffic? | Pod marked unready and endpoint removed from normal traffic |
| Liveness probe | Is the app still alive and able to self-recover? | Kubelet restarts container after configured consecutive failures |
| Docker healthcheck | Did the container pass its health command? | Docker updates health status; further action depends on runtime/orchestrator/automation |

Probes must verify meaningful conditions. An endpoint always returning 200 without inspecting app state creates false confidence. Conversely, overly complex or coupled probes mark workloads unhealthy whenever minor components slow down.

## Post-deployment verification via logs

### Scoping the time window

Post-rollout, focus logs around:

- Rollout start time.
- Container or Pod creation time.
- Process start time.
- Readiness achievement time.
- Traffic intake start time.
- Smoke test or sample business operation execution time.

Use consistent timezones on timestamps. If centralized logging lags, distinguish application-emitted timestamps from collector ingestion timestamps.

### Docker logs

    docker logs --since 10m --timestamps api
    docker logs --tail 200 --timestamps api
    docker logs --follow --tail 100 api

If a container restarted or was replaced, confirm exact container IDs and runs. Container names can be reused; old container logs do not belong to the new container.

`docker logs` typically prints stdout/stderr per the logging driver. Application logs written to files inside volumes require separate collection.

### Kubernetes logs

    kubectl logs POD_NAME -n production -c api --since=10m
    kubectl logs POD_NAME -n production -c api --tail=200
    kubectl logs POD_NAME -n production -c api --previous

`--previous` fetches logs from the prior container instance if retained by the runtime. Once Pods are deleted or nodes disappear, local logs may vanish; centralized logging preserves history across Pod lifecycles.

Inspect related events:

    kubectl describe pod POD_NAME -n production
    kubectl get events -n production --sort-by=.lastTimestamp

Watch for indicators:

- Missing or invalid configuration.
- Authentication/authorization failures.
- Database connection refused or timed out.
- Migration failures.
- Port bind failures.
- Repeated retries or crash loops.
- Out of memory or SIGKILL terminations.
- Certificate, DNS, or secret-loading errors.
- Errors processing sample business operations.

### Structured logs and correlation IDs

Structured logs simplify filtering by service, version, environment, severity, and trace ID. Example record:

    {
      "timestamp": "2026-12-01T10:15:30Z",
      "level": "INFO",
      "service": "orders-api",
      "version": "2.4.2",
      "event": "order_created",
      "order_id": "test-order-001",
      "correlation_id": "deploy-check-20261201-01"
    }

This illustrates structure only; avoid logging personal data, credentials, or sensitive payloads. Correlation IDs link requests, logs, and traces across a test run.

### Error-free logs do not prove success

An application may emit zero logs when requests drop at ingress, get blocked by NetworkPolicies, or never reach the process. Some errors get swallowed or return error codes silently. Always combine logs with request outcomes, metrics, and business data.

Also monitor log rates. A retry loop can flood thousands of log lines without improving request handling.

## Verification via metrics and telemetry

### Key metrics to watch

A post-deploy dashboard should cover at least:

| Category | Metrics | What to observe |
|---|---|---|
| Traffic | Request rate, throughput | Does traffic reach the right service and replicas? |
| Errors | HTTP 5xx, business failures, exception rates | Did errors rise post-rollout? |
| Latency | p50, p95, p99 | Did latency cross SLOs or baselines? |
| Availability | Ready replicas, unavailable replicas | Are enough replicas ready to serve? |
| Runtime | Restart counts, OOMKilled, exit codes | Are containers restarting or killed abnormally? |
| Resources | CPU, memory, throttling | Is the workload hitting limits or throttling? |
| Dependencies | DB pools, queue lag, cache errors | Did a dependency become a bottleneck? |
| Business | Order success, payment auth, job completion | Are business actions completing cleanly? |

Not every application exports business metrics out of the box. Instrument key business events in code or derive them from synthetic checks.

### Comparing against baseline

Never compare metrics solely against static thresholds. Check against:

- The same service on the previous release.
- Equivalent time of day or traffic patterns.
- Same environment and workload profile.
- Error ratio per request rather than absolute error counts alone.
- Latency percentiles rather than averages alone.
- Resources per request or per job.

A service handling double the traffic may show higher absolute error counts while its error ratio holds steady. Conversely, a few errors in low-traffic services can signal a severe error ratio.

### Monitoring during rollout

For canary or rolling deployments, split metrics by version/revision whenever possible. Aggregating metrics solely by service makes regressions from the new release hard to spot.

Signals requiring rollout halt:

- Significant error ratio rise over baseline.
- p95/p99 latency breaching thresholds.
- Readiness failures or falling Ready replica counts.
- Rising restarts/OOM kills.
- Rising queue lag or dependency errors.
- Sample business operations returning wrong outputs.
- Logs indicating incompatible migrations or configurations.

Define exact thresholds before rollout based on SLOs and workload traits—never improvise thresholds mid-incident.

## Smoke tests and sample business operations

### What do smoke tests verify?

Smoke tests are a small check suite confirming core functionality works post-deploy. They target critical paths and run quickly.

Examples:

- Health endpoint returns expected state.
- API reads configuration or reference data.
- API authenticates using a test account.
- One request creates a test resource successfully.
- The newly created resource reads back properly.
- A worker picks up and completes one test job.

Smoke tests are not full regression suites. They cover a minimal set of behaviors to catch severe faults early.

### Sample business operations must verify final state

Returning HTTP 200 does not prove a business operation succeeded. An order API can return 200 while storing the wrong status, failing to commit, or failing to emit queue events.

An end-to-end verification should:

1. Create test data using a dedicated test tenant/account.
2. Submit requests with unique correlation IDs or idempotency keys.
3. Confirm responses return expected resource IDs and statuses.
4. Read back the resource via supported APIs or query paths.
5. Verify required side effects like events, jobs, or downstream state.
6. Confirm no duplicate records were created.
7. Clean up test data if procedures allow.

If the system supports idempotency keys, use unique keys per test run and store them to prevent retries from creating duplicate transactions.

### Example test order creation

Suppose an API exposes order creation and lookup endpoints. In staging, you might run:

    curl -i \
      -H "Content-Type: application/json" \
      -H "Authorization: Bearer <test-token>" \
      -H "Idempotency-Key: deploy-check-20261201-01" \
      -H "X-Correlation-ID: deploy-check-20261201-01" \
      -d '{"sku":"TEST-SKU","quantity":1}' \
      https://staging.example.com/api/orders

Extract the order ID from the response and query it back:

    curl -i \
      -H "Authorization: Bearer <test-token>" \
      https://staging.example.com/api/orders/<order-id>

Verify:
- Response status code and schema match expectations.
- Order ID is returned and readable.
- SKU, quantity, and initial status are accurate.
- Related events or jobs fired if required by business rules.
- Retrying with the same idempotency key creates no duplicate records.

Tokens and endpoints above are lab placeholders. Never write real tokens into shell history, docs, or CI logs. Use secret stores and least-privilege test accounts.

### Avoiding real-world side effects

Never run verification tests that could:
- Charge or refund real money.
- Send emails/SMS to real customers.
- Place real fulfillment orders.
- Dispatch commands to external devices or partners.
- Delete or corrupt unrecoverable production data.

If production verification is mandatory, use dry-run flags, sandbox tenants, approved test accounts, or read-only checks without side effects. If real records must be created, establish controlled cleanup procedures beforehand.

### Synthetic checks and real user monitoring

Synthetic checks run simulated requests on schedules or post-deploy from fixed locations. They catch endpoint and core-flow faults, yet may miss nuances of real user traffic.

Real user monitoring captures actual client behavior. It shows live impact after real traffic hits the new release, yet does not replace proactive checks before scaling out rollouts.

Combine:
- Immediate post-deploy smoke tests.
- Periodic synthetic checks.
- Live traffic metrics and logs.
- Business KPIs confirming business outcomes.

## Step-by-step post-deploy verification workflow

### Step 1: Capture release baseline

Before deploying, record:
- Release version and image digest.
- Deployment revision or Compose config.
- Start timestamp.
- Replica counts and resource requests/limits.
- Baseline metrics: traffic, error ratio, latency, restarts, and resource usage.
- Health and dependency status.
- Sample business operations and test data.

Baselines enable before/after comparisons and separate new regressions from pre-existing issues.

### Step 2: Confirm rollout completion

Docker Compose:

    docker compose ps
    docker compose images

Kubernetes:

    kubectl rollout status deployment/api -n production
    kubectl get pods -n production -l app=api

Confirm replica counts, images, revisions, and Pod conditions. If rollout is incomplete, hold off full-traffic business validation.

### Step 3: Check health and readiness

Docker:

    docker inspect --format '{{json .State.Health}}' api

Kubernetes:

    kubectl get pods -n production -l app=api
    kubectl describe pod POD_NAME -n production

Confirm all expected replicas are Ready, startup probes succeeded, and no repeated liveness failures appear.

### Step 4: Inspect startup and error logs

Filter to the post-deploy window. Look for:
- Config parsing errors.
- Unreadable secrets or certificates.
- Failed migrations.
- Connection pool initialization failures.
- DNS/connection timeouts.
- Crashes or restarts.
- New warnings appearing post-release.

Match container IDs, Pod UIDs, and versions so old revision logs do not mix in.

### Step 5: Run smoke tests

Verify:
- Health/readiness endpoints.
- Read endpoints.
- Authentication.
- A key business API.
- A critical dependency path.

Execute from locations matching real clients: inside the network, through ingress, or from synthetic runners. Verify TLS, DNS, and routing if within release scope.

### Step 6: Run sample business operations

Use test tenants/accounts and identifiable test data. Create or execute a representative operation, read back the outcome, and verify side effects. Save correlation IDs to trace matching logs and traces.

### Step 7: Observe metrics over an observation window

Monitor long enough for live traffic to flow and background jobs to execute. Window length depends on workload: continuous-traffic services need enough samples; batch jobs need at least one execution cycle.

Do not declare victory from a single test request if the release touches schedulers, queue consumers, or periodic jobs that have not run yet.

### Step 8: Decide whether to continue, pause, or roll back

Continue rollout when:
- Ready replicas hold steady.
- Zero unexpected startup errors or restarts occur.
- Error ratio and latency stay within bounds.
- Smoke tests and sample business operations pass.
- Dependencies and queues show no degradation.
- No critical new security or resource alerts trigger.

Pause or roll back on user-impacting bugs, corrupted data, loss of availability, incompatible migrations, or breached thresholds. Record evidence and the decision maker.

### Step 9: Archive evidence and close release

Save release ID, digest, revision, timestamps, dashboard snapshots or query links, test correlation IDs, smoke test outputs, business test outcomes, and rollout decisions. Update runbooks if gaps in probes, metrics, or logs surfaced.

## Verifying with Docker Compose

### Confirm services and health

    docker compose ps
    docker compose logs --since=10m --timestamps api
    docker inspect api

If the service defines a healthcheck, inspect health state. When Compose uses `depends_on` with `service_healthy`, remember that primarily coordinates startup; it does not replace runtime readiness.

### Run smoke tests from the right network

If the API publishes host ports, call via the host port. If testing from a container on the Compose network, use service name and container port:

    docker run --rm \
      --network project_default \
      curlimages/curl:8.12.1 \
      -fsS http://api:8080/health/ready

Network names depend on project name and Compose config. Verify via `docker network ls/inspect` before running.

### Verify business operations

Run sample requests from an authorized runner or test host against staging endpoints using test tokens. Read back the created resource and locate the correlation ID in logs.

When Compose runs multiple services, inspect dependencies like databases, queues, and workers too. The API can return success while async workers fail to finish processing.

## Verifying with Kubernetes

### Check rollout and replicas

    kubectl rollout status deployment/api -n production
    kubectl get deployment api -n production
    kubectl get replicasets -n production
    kubectl get pods -n production -l app=api -o wide

Check desired, current, ready, and available replicas. If rollout stalls, inspect events, image pulls, probe failures, scheduling, and resource constraints.

### Check Service endpoints

    kubectl get svc api -n production
    kubectl get endpointslice -n production \
      -l kubernetes.io/service-name=api

Pod Ready status normally gates endpoint inclusion in Services. If endpoints are missing, check selectors, labels, readiness, and targetPort.

### Run requests inside the cluster

Use a test Pod or ephemeral runner with HTTP tools to call Service DNS:

    curl -fsS http://api.production.svc.cluster.local:8080/health/ready

Cluster domains may vary from defaults. Use your cluster's actual namespace and Service names.

To verify externally, query through the ingress/load balancer using real client URLs. Check TLS, routing, authentication, and response bodies.

### Monitor canary rollouts

With canary deployments, break down metrics by version label or revision. Compare error rates, latency, and business success between canary and stable. Never expand canary traffic merely because Pods are Ready if business checks or metrics show anomalies.

## Acceptance criteria and rollback decisions

### Define acceptance criteria upfront

A sample checklist:

| Category | Example criterion | Evidence |
|---|---|---|
| Artifact | Approved image digest running | Deployment spec, inspect/imageID |
| Rollout | Sufficient Ready/Available replicas | rollout status, Pod conditions |
| Startup | Zero startup failures | Probe status, startup logs |
| Health | Stable readiness, no liveness restarts | Pod status, healthcheck |
| Errors | Error ratio within release threshold | Metrics dashboard |
| Latency | p95/p99 within SLO or baseline | Metrics |
| Resources | No abnormal CPU/memory spikes | Runtime/cgroup metrics |
| Logs | Zero critical new errors | Version-filtered log query |
| Smoke test | Essential endpoints succeed | Test report |
| Business flow | Test create/read/complete works accurately | Business record, correlation ID |
| Dependencies | DB, queues, and downstream healthy | Metrics, logs, tests |
| Rollback | Prior artifact/revision and recovery path ready | Release record/runbook |

Specific numbers must match service SLOs and workload traits. Never apply one-size-fits-all thresholds to every service.

### Rollback is more than reverting an image

Rollbacks must weigh:
- Prior image digest and configuration.
- ConfigMap/Secret compatibility.
- Database schema migrations.
- Message schemas or event contracts.
- Persistent data formats.
- Side effects already emitted by the new release.
- Producer/consumer compatibility during rolling updates.

If the release ran a migration breaking old-schema reads, rolling back container images alone can worsen outages. Expand-and-contract migrations preserve compatibility across deployment steps.

### Still verify after a rollback

When rolling back:
1. Confirm the old revision/image applied.
2. Wait for replicas to become Ready.
3. Read logs to verify startup.
4. Run smoke tests.
5. Run safe read or test business operations.
6. Monitor error rates, latency, and dependencies.
7. Confirm data was not corrupted or duplicated.

Controller-level rollback completion does not prove service recovery.

## Common post-deploy verification mistakes

| Misconception | Consequence | Correct check |
|---|---|---|
| Container Running means app is healthy | Traffic hits before app is ready | Readiness/health and test requests |
| Rollout status succeeded means business logic works | Controller never checks business outcomes | Sample business operations and data read-backs |
| HTTP 200 proves transaction committed | Response may not reflect final persisted state | Query resource and inspect side effects |
| No ERROR logs means no errors | Requests may drop silently or skip logging | Metrics, synthetic checks, responses, and traces |
| Liveness checks database directly | Dependency outage triggers mass restarts | Separate liveness from readiness/dependencies |
| Readiness only checks process existence | Process runs without handling requests properly | Verify essential serving capability |
| kubectl rollout status suffices to close release | Ignores latency, errors, and business KPIs | Dashboards and smoke/functional tests |
| Localhost tests represent real clients | Skips ingress, DNS, TLS, auth, and routing | Test along user-equivalent access paths |
| One passing test request proves everything works | Misses queues, workers, or batch jobs | Monitor across a proper observation window |
| Image rollback is always safe | New schema/data may be incompatible | Verify migrations and compatibility |
| Testing production with real transactions is fine | Creates real charges, alerts, or orders | Sandboxes, test tenants, dry-runs, and cleanup |
| Skipping correlation IDs | Hard to link requests to logs/traces | Tag verification operations with unique IDs |

## Post-deployment verification report template

A concise report should capture:

    Release: api-2.4.2
    Image: registry.example.com/team/api@sha256:<digest>
    Environment: staging
    Deployment revision: 42
    Started at: 2026-12-01T10:00:00Z
    Rollout: complete
    Ready replicas: 3/3
    Startup/readiness: pass
    Restart/OOM: none observed
    Error rate: within threshold
    p95 latency: within SLO
    Smoke test: pass
    Business test: pass
    Test correlation ID: deploy-check-20261201-01
    Decision: continue rollout
    Evidence: dashboard, log query, test result

Values illustrate format. Real reports must record measured numbers, real digests/revisions, timestamps, and evidence links. If an item was not measured, explicitly mark it unverified rather than passing it.

## Guided exercise: verifying a release in staging

The objective is confirming a newly deployed service runs the right image, is Ready, shows zero new errors, and executes a sample business operation.

### Step 1: Prepare the release record

Record image digest, version, revision, replica counts, deploy timestamp, and baseline metrics. Confirm endpoints and authorized staging test accounts.

### Step 2: Check workload status

Docker Compose:

    docker compose ps
    docker compose images

Kubernetes:

    kubectl rollout status deployment/api -n staging
    kubectl get pods -n staging -l app=api

Verify right image and full replica counts.

### Step 3: Check health and logs

Docker:

    docker inspect --format '{{json .State.Health}}' api
    docker compose logs --since=10m api

Kubernetes:

    kubectl describe pod POD_NAME -n staging
    kubectl logs POD_NAME -n staging -c api --since=10m

Scan for startup, dependency, and abnormal restart errors.

### Step 4: Run smoke tests

Call health/readiness endpoints and a read API from an appropriate runner. Verify response codes, bodies, latency, and TLS/routing along expected access paths.

### Step 5: Execute a sample business operation

Create a test resource under a test tenant using a unique idempotency key and correlation ID. Read back the resource and verify status and side effects. Never hit real payment gateways or live notification systems.

### Step 6: Cross-check logs and metrics

Search logs for the correlation ID. Review error rate, latency, restart counts, resource usage, and dependency metrics over the observation window.

### Step 7: Make a decision

If all criteria pass, mark pass and continue the planned rollout. If any criterion fails, halt traffic expansion, preserve evidence, and evaluate rollback or hotfix.

### Step 8: Clean up test data

Delete or flag test records per environment rules. Confirm cleanup affects no real data and save final results in the release record.

## Key takeaways

Post-deployment verification must confirm the exact artifact and configuration, completed rollout, healthy processes and applications, logs free of serious new errors, metrics within thresholds, and accurate results from sample business operations. Running, Healthy, Ready, and Available are distinct states; probes must align with startup, readiness, and liveness purposes.

CLIs like `docker inspect/logs` or `kubectl rollout/describe/logs` verify runtimes and Pods. Metrics and centralized logs supply baselines, history, error rates, latency, and per-version correlation. Smoke tests validate essential paths; sample business operations must read back outcomes and confirm side effects rather than trusting HTTP status alone.

Use test tenants, test accounts, idempotency keys, and correlation IDs to avoid live side effects and simplify debugging. Define acceptance criteria upfront, observe across adequate windows, and store release evidence. When verification fails, stop expanding the rollout and assess rollback alongside data/schema compatibility; always re-verify after a rollback completes.
