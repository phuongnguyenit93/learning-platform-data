# Traffic Shifting, Health Checks, and Rollback

Deploying a Tomcat application does not end once the WAR is copied and the Context switches to running. A release is safe only when the system brings new instances into service step by step, verifies application readiness, observes live traffic, and can shift traffic back to a stable version if errors appear.

Three activities must be coordinated:

- **Health checks:** determine whether an instance has started and meets conditions to accept requests.
- **Traffic shifting and draining:** control the load balancer to route new requests to eligible instances while giving in-flight requests time to finish.
- **Rollback:** restore the prior artifact, configuration, or traffic route when a release fails operational criteria.

Tomcat provides the Servlet container, Connectors, Context lifecycle, JMX, and access logs. Readiness endpoints, traffic-shifting strategies, and rollback decisions typically belong to application design and the deployment platform or load balancer. Coordinate these layers rather than treating Tomcat reporting `RUNNING` as sole proof that the new version is ready for users.

## 1. Controlled deployment model

In a multi-instance Tomcat system, a load balancer or reverse proxy distributes requests across backends. Each backend can be in one of the following operational states:

| State | Meaning | Accepts new requests? |
|---|---|---|
| Starting | JVM/Tomcat is starting, deploying apps, or warming up | No |
| Not ready | Process is running yet fails serving criteria | No |
| Ready | Health checks pass and backend is in the pool | Yes |
| Draining | Stopped accepting new requests; waiting for old requests/connections to finish | No new traffic per LB policy |
| Failed | Health checks or release gates failed | No |
| Stopped | Instance has stopped | No |

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> NotReady: JVM/Tomcat started
    NotReady --> Ready: startup + readiness checks pass
    Ready --> Draining: deploy / maintenance
    Draining --> Stopped: active work drained
    Ready --> Failed: health or release gate fails
    Failed --> Draining: remove from pool
    Failed --> NotReady: repair and restart
    Stopped --> Starting: deploy new version
```

The deployment flow should keep a serving backend set available while new instances are prepared. Only when a new instance passes readiness should it enter the pool. When replacing an old instance, transition it to draining before stopping the JVM or swapping the WAR.

## 2. Health checks: startup, readiness, and liveness

Health checks answer different questions. Using a single endpoint for every purpose often triggers unnecessary restarts or routes traffic to an unready application.

| Check type | Question | Action on failure |
|---|---|---|
| Startup | Has the application completed initialization and warm-up? | Do not put into service yet; keep waiting within startup timeout |
| Readiness | Can the instance accept business requests right now? | Remove instance from pool; retry later |
| Liveness | Is the process still alive and capable of self-recovery? | Platform may restart the process after consecutive failures |

Tomcat does not provide complete Kubernetes or load balancer startup/readiness/liveness semantics out of the box. Typically, the application implements dedicated health endpoints while the orchestrator or LB polls them periodically.

### 2.1. Startup check

Startup checks help when Tomcat needs time to deploy a WAR, run compatible migrations, load caches, initialize metadata, or warm up classes/JIT. During this phase, the process may already exist and listen on its port while the app cannot yet serve requests properly.

Startup checks should:

- Succeed only after the Context finishes initializing and mandatory steps complete.
- Have a timeout wide enough for realistic cold starts.
- Distinguish unrecoverable startup failures from ongoing warm-up progress.
- Never leak configuration details, stack traces, or secrets externally.

### 2.2. Readiness check

Readiness determines whether a backend may receive new requests. A readiness endpoint can check:

- The application finished bootstrapping and is not shutting down/deploying.
- Mandatory configurations are loaded and valid.
- Connection pools or critical clients are initialized.
- Essential dependencies respond within a short timeout, if business functions truly cannot run when that dependency fails.
- The instance has not exceeded overload thresholds or been marked draining.

Readiness should not run heavy queries or chain long calls across dependencies on every probe. Use short timeouts, appropriate check caching, and bounded probe rates. If a database blips briefly, pulling a backend from the pool can protect requests; however, consider the impact if all replicas fail readiness simultaneously over one shared dependency.

Minimal Servlet endpoint example:

```java
@WebServlet("/health/ready")
public class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        boolean ready = ApplicationState.isReady()
                && !ApplicationState.isDraining();

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");

        if (ready) {
            response.setStatus(HttpServletResponse.SC_OK);
            response.getWriter().println("ready");
        } else {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.getWriter().println("not ready");
        }
    }
}
```

`ApplicationState` is an application-managed state holder; this example is not a built-in Tomcat API. In practice, ensure state updates via lifecycle listeners and readiness gates, and prevent external clients from reading internal diagnostics.

### 2.3. Liveness check

Liveness determines whether a process is still alive or stuck badly enough to require a restart. It should inspect local, lightweight, reliable signals—such as whether the endpoint responds, internal event loops/workers make progress, or abnormal shutdown state.

Do not tie liveness directly to every database, message broker, or external API. If a shared database experiences a transient outage, all Tomcat instances could fail liveness at once and enter a restart loop, worsening the outage. Dependency health fits readiness or alerting better; liveness should fail only when the process itself cannot continue operating.

### 2.4. Separating endpoints and access control

You can expose `/health/startup`, `/health/ready`, and `/health/live`, or a single endpoint with parameters/representations depending on your platform. Never expose sensitive details like JDBC URLs, internal hostnames, schema names, exceptions, tokens, or environment variables. Health endpoints should return only status and brief codes; diagnostic detail belongs in logs and access-controlled monitoring systems.

If endpoints are internal-only, restrict access via network policies, internal listeners, or appropriate authentication. Never leave a public readiness endpoint as an enumeration vector for infrastructure state.

## 3. From Tomcat state to application readiness

Tomcat may start Connectors and deploy the Context while the application is still unready. For example:

- `ServletContextListener.contextInitialized()` is still loading configuration.
- Background warm-up has not completed.
- A `DataSource` is declared yet database connectivity has not succeeded.
- Required caches are still unpopulated.
- Consumers or schedulers have not reached a valid state.
- The application is running migrations or schema compatibility checks.

Applications should manage an explicit readiness state. A common pattern is:

1. Default `ready=false` when Context initialization begins.
2. Initialize mandatory components and validate dependencies within bounded timeouts.
3. Execute warm-up or minimal business checks.
4. Set `ready=true` only after all serving prerequisites pass.
5. On receiving shutdown/deploy signals, set `draining=true` and `ready=false` before releasing resources.

Never block request threads inside health endpoints waiting on bootstrap. If initialization fails, log the root cause server-side and keep readiness false; depending on severity, let the container report deployment failure or let the orchestrator replace the instance.

## 4. Load balancers and traffic shifting

The load balancer manages the backend pool. A backend should enter the pool only after startup and readiness checks pass. When a backend fails or needs deployment, the LB must stop sending new requests to that backend.

Typically required capabilities:

- Active health checks polling the readiness endpoint periodically.
- Passive health checks driven by connection errors, timeouts, or error response rates.
- Backend enable/disable or weights to control traffic.
- Connection draining so active requests/connections have time to finish.
- Timeouts and retries tuned to request semantics.
- Observability into which backend received each request, response codes, and latencies.

Not all load balancers define draining identically. Some stop opening new connections while allowing old connections to send new requests; others close idle connections or send close signals. Verify your specific LB's behavior, especially with HTTP/2 and WebSockets.

### 4.1. Sequence to add a new instance to the pool

1. Start the new Tomcat instance with verified artifacts and configurations.
2. Wait for startup checks to pass.
3. Call the readiness endpoint from the LB's network perspective; confirm networking, TLS, and paths work.
4. Run internal smoke tests on the new instance.
5. Add the instance to the pool with low weight or enabled status.
6. Monitor error rates, latency, logs, JVM, and dependencies.
7. Increase traffic incrementally while release gates remain green.

### 4.2. Sequence to drain an old instance

1. Mark the instance not-ready or disable the backend so the LB stops dispatching new requests.
2. Confirm the LB updated state and no longer routes new traffic to the instance.
3. Wait for active requests, async requests, and retained connections to complete within the drain window.
4. Monitor WebSockets, SSE, long polling, and session affinity; these can outlive regular requests.
5. When little or no work remains, stop the Context/Tomcat via the platform workflow.
6. Verify the process stopped, ports are released, and the instance is out of the pool.

Draining does not automatically migrate in-flight requests to another node. Force-stopping while requests remain active causes client errors or retries. For requests with side effects, retries can trigger duplicate execution; enforce idempotency keys or deduplication at the business layer.

## 5. Traffic-shifting strategies

### 5.1. Rolling deployment

Rolling deployment replaces instances one by one or in small batches while the rest keep serving.

```mermaid
flowchart TD
    A[Pool: A1 A2 A3 serving v1] --> B[Drain A1]
    B --> C[Deploy v2 and verify A1]
    C --> D[Add A1 back to pool]
    D --> E[Drain A2]
    E --> F[Deploy v2 and verify A2]
    F --> G[Add A2 back to pool]
    G --> H[Drain and update A3]
    H --> I[Pool: A1 A2 A3 serving v2]
```

The advantage is not needing to double all infrastructure while preserving most capacity throughout. The main risk is two versions running concurrently for a period. APIs, session formats, message formats, and database schemas must stay backward-compatible during the mixed-version window.

Do not update all instances at once if availability must be maintained. Choose batch size based on remaining capacity and acceptable disruption limits.

### 5.2. Blue-green deployment

Blue-green uses two independent backend groups:

- **Blue:** the current version actively receiving traffic.
- **Green:** the new version deployed and tested while not receiving public traffic.

Once Green passes readiness and smoke tests, switch the LB from Blue to Green. If bugs appear, shift traffic back to Blue while Blue remains intact and compatible with current data.

```mermaid
flowchart LR
    U[Users] --> LB[Load balancer]
    LB -->|Before cutover| B[Blue pool - v1]
    LB -.->|Green ready| G[Green pool - v2]
    G --> DB[(Shared database, compatible schema)]
    B --> DB
```

Blue-green requires capacity for two pools during cutover. If both versions write to the database, schemas and transactions must be compatible. Local in-memory sessions, active uploads, and WebSockets do not automatically move from Blue to Green; plan a shared session store, replication, sticky routing, or controlled connection termination.

### 5.3. Canary deployment

Canary exposes the new version to a small percentage of traffic or a subset of users before expanding. For example, start at 1–5% traffic, then ramp through predefined stages if metrics stay healthy.

Canary requires:

- Routing capability by weight, header, cookie, or cohort.
- Comparing canary metrics against a baseline over the same timeframe.
- Splitting metrics by version/backend so aggregates do not hide issues.
- Predefined halt and rollback conditions.
- Validating data compatibility while two versions run concurrently.

Canary is ineffective if traffic is split yet you cannot tell which requests hit the new version. Attach version/build IDs to metrics, logs, or non-sensitive internal response headers.

### 5.4. Choosing a strategy

| Strategy | Suitable when | Things to watch |
|---|---|---|
| Rolling | Multiple replicas exist with capacity to swap batches | Mixed-version, session, and schema compatibility |
| Blue-green | Can run two pools in parallel and need rapid cutover | Infrastructure cost, shared data, sessions, and schema rollback |
| Canary | Want validation on a slice of live traffic | Accurate routing, per-version metrics, and halt criteria |

Strategies can be combined—for instance, rolling updates within a small canary group, then expanding rolling updates once verified.

## 6. Sessions, keep-alive, and long-lived connections during drain

A Tomcat instance can hold state that cannot migrate automatically:

- HTTP sessions stored in local memory.
- WebSocket sessions and client state.
- Open SSE or long-poll responses.
- Async requests waiting on callbacks or dependencies.
- TCP keep-alive connections reused by proxies.

### 6.1. HTTP sessions

With sticky sessions, the LB tries to send subsequent requests of a session to the same backend. When draining a backend, check whether the LB keeps routing old sessions to the draining node or shifts them elsewhere. If sessions reside solely in the old node's memory, shifting traffic can drop user sessions or force re-login.

Options include:

- Session replication/clustering per Tomcat config and app requirements.
- External shared session store such as database or cache.
- Sticky sessions with a drain window long enough for old sessions to finish or expire.
- Accepting controlled session resets if business rules allow.

Never assume session replication turns on automatically just because multiple Tomcats are used. Verify Cluster/Manager settings, serialization, networking, and cross-version session object compatibility.

### 6.2. WebSockets, SSE, and long polling

WebSockets keep connections open after HTTP Upgrade; SSE and long polling can keep responses open for a long time. The LB may stop opening new connections while old ones linger. Define drain windows, reconnect policies, and explicit close messages. Clients should reconnect with backoff and jitter to avoid post-deploy connection bursts.

If waiting out long-lived connections is infeasible, perform controlled closes and ensure clients can restore state or resume from an appropriate cursor/offset.

### 6.3. HTTP keep-alive and HTTP/2

A backend keep-alive connection can be reused by a proxy across many requests. With HTTP/2, one TCP connection carries multiple streams. Hence, disabling a backend in the LB does not necessarily halt all requests on existing connections immediately. Verify how your LB handles connection reuse, GOAWAY (for HTTP/2), idle timeouts, and active streams.

## 7. Smoke tests after deployment

Smoke tests confirm critical paths work on the newly deployed build. They should be brief, deterministic, and free of irreversible side effects.

A typical smoke test suite covers:

1. Health endpoints return the right status.
2. Critical pages or APIs return expected status codes and response schemas.
3. Login or service account authentication works.
4. Read-only database queries succeed.
5. Critical integrations such as caches, message brokers, or HTTP dependencies respond.
6. A safe test transaction in a sandbox/test tenant if the write path needs checking.
7. Checking version/build ID to confirm requests genuinely hit the new artifact.

Example checking health and business endpoints with `curl`:

```bash
curl --fail --silent --show-error \
  https://orders.example.com/health/ready

curl --fail --silent --show-error \
  -H 'Accept: application/json' \
  https://orders.example.com/api/version
```

These commands test endpoints via the public hostname; to validate a specific node before adding it to the pool, use an internal hostname/route or platform-supported backend test mechanism. Never bypass TLS verification in production smoke tests.

Smoke tests do not replace integration tests, load tests, or data validation. They serve as a fast gate right after startup and before ramping traffic.

## 8. Observing after traffic shifting

During canary or after adding an instance to the pool, monitor at minimum:

| Category | Metrics/logs to watch | Warning signs |
|---|---|---|
| Traffic | Request rate by version/backend, actual traffic split | Traffic misses the new node or skews off weight |
| HTTP | 4xx/5xx, timeouts, resets, retries | Elevated 5xx/timeouts vs. baseline |
| Latency | p50, p95, p99 per route | Tail latency spikes even if average looks steady |
| Tomcat | Context state, busy threads, connection count, request processing time | Thread pool saturation, Connector slot exhaustion |
| JVM | CPU, heap, GC pauses, allocation, thread count | Long GC pauses, climbing heap, abnormal thread growth |
| Dependencies | DB pool waits, query latency, HTTP client errors, broker lag | Slow dependencies or pool exhaustion |
| Application | Exceptions, business failures, queue depth, async timeouts | Business failures despite green health endpoints |
| Deployment | Restart count, startup duration, deploy logs | Context deploy errors or restart loops |

Tomcat JMX and access logs provide part of the picture; application metrics and tracing add business indicators. Tag build/version IDs on logs and metrics to compare canary against the stable build.

Define observation windows and acceptance thresholds ahead of time—for example, error rate within a small delta of baseline, p95 within limits, zero critical business errors, and sufficient dependency pool headroom. Exact thresholds must match your system's SLOs, traffic, and baselines.

## 9. Criteria to halt rollout and roll back

Do not wait until all users are impacted to decide on a rollback. Define release gates prior to deployment:

- Readiness fails within the allowed startup window.
- 5xx, timeout, or connection reset rates exceed thresholds during the observation window.
- Sustained significant spike in p95/p99 latency.
- Business failures such as orders failing to create, incorrect payments, or data inconsistency.
- Database pool, thread pool, heap, or GC crossing safety limits.
- Canary exhibits noticeably higher errors than the baseline group.
- Signs of security leaks or faulty data migrations.

When a gate fails:

1. Stop ramping traffic or pause the next rollout batch.
2. Pull the faulty instance/version out of the pool.
3. Scope the issue: new node only, entire new version, or shared dependency.
4. Shift traffic back to the stable version if it remains compatible with current data.
5. Confirm readiness and smoke tests on the stable version.
6. Monitor error rates/latency until returning to baseline.
7. Preserve logs, metrics, artifacts, configs, and deployment IDs for root-cause analysis.

Traffic rollback is usually faster than data rollback. Never assume pointing the LB back to the old version restores a database schema altered by breaking changes.

## 10. Rolling back artifacts, configuration, and databases

### 10.1. Immutable artifacts

Retain previously released artifacts alongside checksums, build IDs, and dependency manifests. Never rebuild from the current source branch and call that a rollback; the verified old artifact restores the exact binary known to run stably.

Example storage layout:

```text
releases/
├── orders-2026.11.20.war
├── orders-2026.11.27.war
└── checksums.sha256
```

Keep a record for each release containing:

- Artifact version and SHA-256.
- Environment-specific configuration or config bundle version.
- Deployment timestamp, approver/operator, and deployment ID.
- Applied database migrations.
- Related feature flags and routing changes.

### 10.2. Versioned configuration

An artifact may roll back cleanly while new configuration still breaks the old build. Store configuration as a versioned artifact, review diffs, and tie configs to releases. On rollback, restore the matching known-good artifact/config pair together.

Never store plaintext secrets in Git or logs. When restoring configuration, reference the right secret version and verify access permissions. If secrets were rotated, the old version may no longer be valid; coordinate rollbacks with credential rotation policies.

### 10.3. Backward-compatible database migrations

Databases are usually the hardest part to roll back because data may already have been written by the new build. Use the **expand-and-contract** strategy:

1. Expand: add new columns/tables/indexes in a way the old version still runs with.
2. Deploy new code that reads/writes compatibly with both old and new schemas during transition.
3. Migrate/backfill data in controlled batches.
4. Shift all traffic to the new code and validate data.
5. Contract only later: drop old columns or constraints in a future release once no old code needs them.

Never run destructive migrations before confirming whether a code rollback remains compatible. If a migration is irreversible, prepare backup/restore, replay, or forward-fix plans; database restores may lose transactions committed after the backup point.

### 10.4. Session and message compatibility

Coexisting versions may read sessions or messages produced by the other version. Keep serialization schemas and message contracts compatible during rollout/rollback windows. Avoid renaming session classes, removing fields, or changing message formats in ways the old version cannot parse.

For message brokers, manage consumer versions, retries, and dead-letter queues. When rolling back consumers, confirm in-flight messages are neither lost nor duplicated.

## 11. Example blue-green workflow on Tomcat

Suppose you have two independent Tomcat pools:

```text
Blue pool (v1):  tomcat-blue-1, tomcat-blue-2
Green pool (v2): tomcat-green-1, tomcat-green-2
Public route:    orders.example.com -> load balancer
```

Workflow:

1. Confirm Blue is healthy and record its current artifact/config version.
2. Deploy WAR v2 onto Green with its own `CATALINA_BASE` and configuration.
3. Wait for Context deploy success, startup checks, and readiness checks to pass.
4. Run smoke tests directly against Green, covering health, version endpoint, and critical database paths.
5. Shift a small slice of traffic to Green or verify via an internal route.
6. Compare error rates, latency, business metrics, and dependency metrics between Green and Blue.
7. If gates pass, shift remaining traffic to Green.
8. Put Blue in draining state and wait for in-flight requests and long connections to finish.
9. Retain Blue for the defined rollback window before stopping or releasing resources.

If Green fails in steps 5–7, disable Green in the LB and shift traffic back to Blue. If Green already wrote data under a new schema, confirm Blue can read that data before shifting traffic back. Do not shut down Blue before completing the observation and rollback window.

## 12. Example rolling deployment

With three Tomcat nodes A, B, and C:

| Step | Node A | Node B | Node C | Traffic |
|---|---|---|---|---|
| Initial | v1 Ready | v1 Ready | v1 Ready | A/B/C |
| 1 | Draining | v1 Ready | v1 Ready | B/C |
| 2 | Deploy v2, Not ready | v1 Ready | v1 Ready | B/C |
| 3 | v2 Ready | v1 Ready | v1 Ready | A/B/C (optionally canary A) |
| 4 | v2 Ready | Draining | v1 Ready | A/C |
| 5 | v2 Ready | Deploy v2, Not ready | v1 Ready | A/C |
| 6 | v2 Ready | v2 Ready | v1 Ready | A/B/C |
| 7 | v2 Ready | v2 Ready | Draining then v2 | A/B then A/B/C |

At each step, proceed to the next node only once the newly deployed node passes readiness, smoke tests, and release gates. If A v2 fails, halt rollout, remove A from the pool, and restore A to the compatible v1 artifact/config while keeping B/C serving.

## 13. Automating health checks and release gates

A deployment pipeline can be divided into stages:

```mermaid
flowchart TD
    A[Build and store immutable artifact] --> B[Deploy to new node/pool]
    B --> C[Wait for startup check]
    C --> D{Startup pass?}
    D -->|No| X[Stop rollout and investigate]
    D -->|Yes| E[Readiness check]
    E --> F{Ready?}
    F -->|No| X
    F -->|Yes| G[Smoke test]
    G --> H{Smoke test pass?}
    H -->|No| X
    H -->|Yes| I[Canary / shift partial traffic]
    I --> J[Observe errors, latency, and business metrics]
    J --> K{Release gate pass?}
    K -->|No| R[Remove new backend and roll back traffic]
    K -->|Yes| L[Shift remaining traffic]
    L --> M[Drain old version]
    M --> N[Complete rollout]
```

Pipelines should halt automatically when startup/readiness/smoke tests fail. During canarying, require a minimum observation window and sufficient request volume before raising weights. Avoid making decisions from the first few requests or overly brief observation windows.

## 14. Common deployment issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Tomcat runs yet LB keeps node out of pool | Wrong readiness endpoint path, non-2xx status, or network policy blocking probe | Call endpoint from LB network; inspect access logs and probe config |
| Node added to pool too early | Checking only TCP port or process without waiting for app warm-up | Tie startup/readiness gates to application state |
| All nodes marked unhealthy simultaneously | Readiness depends on a failing shared database/service | Separate readiness from liveness; review shared dependencies and failure policies |
| Requests fail during deployment | Tomcat stopped before LB finished draining | Disable backend first; wait for active requests and long connections |
| Users lose sessions after node switch | Sessions stored in local memory only or sticky routing changed | Design session replication/shared store or session-aware draining |
| WebSockets disconnect during rollout | LB/Tomcat closed long connections | Implement reconnect/backoff, drain windows, and state recovery |
| Canary looks fine yet production fails at full rollout | Small traffic slice unrepresentative or aggregated metrics hid issues | Ramp traffic gradually; break down by route/cohort/version and watch business metrics |
| Code rolled back yet DB errors persist | Migration broke backward compatibility | Use expand-and-contract, forward-fix, or restore per data plan |
| New node serves 5xx while health endpoint stays green | Health check verifies process only, not critical business functions | Add smoke tests and app metrics; keep liveness lightweight |
| Traffic stays off old node after rollback | Connection pools, DNS/cache, or routing state stale | Check LB config, backend connection reuse, and per-node traffic |

## 15. Pre-, during-, and post-release checklist

### Before release

- [ ] Artifacts and configs have versions, checksums, and a prior stable build.
- [ ] Database migrations are compatible with both current and new versions during the rollout window.
- [ ] Startup, readiness, and liveness serve distinct purposes.
- [ ] Health endpoints leak no secrets or internal details.
- [ ] Smoke tests and release gates are defined.
- [ ] LB supports disabling/weighting/draining cleanly for HTTP/2, WebSockets, and sessions.
- [ ] Sufficient capacity exists while one or more nodes drain.

### During release

- [ ] Add new nodes to the pool only after readiness and smoke tests.
- [ ] Shift traffic in predefined batches or weights.
- [ ] Monitor metrics per build/version and per backend.
- [ ] Halt rollout when gates fail.
- [ ] Drain old nodes before stopping Tomcat or swapping WARs.
- [ ] Monitor async requests, sessions, WebSockets, and long-lived connections.

### After release

- [ ] Error rate, latency, and business metrics remain stable through the observation window.
- [ ] No retained requests or connections remain on drained nodes.
- [ ] Prior artifact/config stays ready for rollback for the required retention window.
- [ ] Data migrations and feature flags are in their documented state.
- [ ] Deployment record logs version, timestamp, outcome, and operator.
- [ ] Conduct a post-deployment review if release gates triggered alerts or rollbacks.

## Conclusion

Safe Tomcat deployment coordinates health checks, load balancers, and rollback procedures. Startup confirms the application finished initializing, readiness determines whether an instance can accept traffic, and liveness detects a process unable to keep running. When shifting traffic, add new nodes after smoke tests, drain old nodes before stopping, and monitor metrics by version. Rollbacks must consider artifacts, configuration, sessions, messages, and database schemas together; shifting traffic back to old code is safe only when data remains compatible. These practices keep rolling, blue-green, and canary deployments controllable, observable, and recoverable when incidents occur.
