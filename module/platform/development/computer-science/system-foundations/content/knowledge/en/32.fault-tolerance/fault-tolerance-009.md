# Liveness Checks, Readiness Checks, and Cascading Restart Risks

A running process is not guaranteed to be capable of serving requests. It may be deadlocked, its event loop may have stalled, its connection pool may be exhausted, initialization data may still be loading, or a dependency may be overloaded. Conversely, a service unable to reach a database for a few seconds does not necessarily need to be restarted: the process may still be healthy and simply waiting for the database to recover.

Operational systems typically use three probe types to distinguish these states:

- **Liveness:** is the process still making enough progress to keep running? If not, is a restart likely to recover it?
- **Readiness:** can this instance safely accept new requests right now?
- **Startup:** has the application completed its initial startup phase?

Poor design can turn a minor blip into a **cascading failure**. For example, a slow database causes health checks to fail across every instance; the orchestrator restarts them all at once; simultaneous startups create a connection storm, cold caches, and even heavier load on the database. Therefore, health checks must reflect the exact condition meant to be controlled, and restarts need bounds and recovery pacing.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects fault tolerance, processes, networking, and service reliability. We will distinguish liveness/readiness/startup, design probes with sensible timeouts and thresholds, understand failure detectors and false positives, apply them to Kubernetes/systemd, manage restart loops, graceful shutdown, circuit breakers, and bulkheads, and drill scenarios risking cascading restarts.

## 1. A running process does not mean a healthy service

A process with a PID consuming CPU and RAM can be in many different states:

- Processing requests normally.
- Waiting on I/O or waiting on a dependency.
- Deadlocked and no longer processing work.
- Event loop blocked by a long synchronous operation.
- Thread pool out of workers.
- Internal queue full and unable to accept more items.
- Initializing configuration, caches, or connections.
- Disconnected from a mandatory service.
- Still serving partial features while some features are degraded.

A check that merely verifies the process answers HTTP or opens a TCP port may fail to reflect business-processing capability. Conversely, if a health check requires every single dependency to be perfect, an external hiccup can mark every instance unhealthy even though they could still serve other requests.

Before selecting a probe, determine precisely what question the probe answers and what action triggers when it fails.

## 2. Liveness: is the process still making progress?

Liveness checks whether the process remains in a state where restarting might recover it.

Signals worth checking:

- Main loop or event loop continues advancing.
- Critical worker threads are not hung indefinitely.
- Process has not entered an unrecoverable internal error state.
- A watchdog heartbeat updates while main work progresses.
- Runtime can respond to the probe within a bounded time.

Liveness should focus on internal process health. A temporary outage in an external database or API is usually not sufficient reason to conclude the process itself is dead.

### When does restarting help?

Restarting can help when:

- The process is deadlocked or stuck in an unrecoverable internal state.
- The main event loop is hung.
- An internal resource is leaked or corrupted with no self-healing path.
- The process enters a state unable to serve any requests even though dependencies are healthy.

Restarting rarely helps—and often hurts—when the cause lies outside the process, such as an overloaded database, broken DNS, or a network partition. Restarting clients only creates extra load and discards usable caches and connections.

## 3. Readiness: can the instance accept new requests?

Readiness checks current serving capability. An instance can be alive yet not ready:

- Still loading configuration or startup data.
- Connection pool has not yet established its minimum connections.
- Database replica has not caught up to the required data point.
- Internal queue hit its cap and the instance needs backpressure.
- A mandatory dependency for core endpoints is unavailable.
- Instance is draining for shutdown or maintenance.

When readiness fails, the orchestrator or service discovery typically stops routing new requests to that instance. The process keeps running so it can recover and become ready again.

Readiness does not necessarily require every feature to work. If the service supports degraded mode, it may still accept requests independent of the failing component. In that case, readiness policy should reflect which request types the instance can serve and how routers select endpoints.

## 4. Startup: has the application finished initializing?

Startup probes target applications with long or variable initialization times:

- Reading large configurations.
- Warming caches.
- Replaying journals or WALs.
- Loading models or datasets into RAM.
- Waiting on schema migrations or service discovery.
- JIT/runtime warm-up.

If liveness activates too early, a slow-but-normal starting application can be restarted repeatedly before finishing initialization.

Startup probes grant a dedicated initialization window. In Kubernetes, when `startupProbe` is configured, liveness and readiness probes do not execute for the container until the startup probe succeeds. If the startup probe fails past its threshold, kubelet restarts the container.

## 5. Comparing the three probe types

| Probe | Question | Failure typically leads to | Should not be used to |
|---|---|---|---|
| Startup | Has initial startup finished? | Restart after exceeding startup failure threshold | Measure per-request quality post-startup |
| Liveness | Is the process still progressing? | Supervisor restarts container/process | Monitor every external dependency |
| Readiness | Can the instance take new requests? | Marked unready; stop routing new traffic | Automatically restart the process |

A service may need all three probes. A small, stateless program that starts fast might only need simple readiness/liveness. Choose probes based on application behavior rather than blindly copying framework templates.

## 6. Health endpoints: separate liveness and readiness

A common HTTP design uses distinct endpoints:

- `/livez`: checks whether the process is still making progress.
- `/readyz`: checks conditions for accepting traffic.
- `/startupz`: checks startup completion.

Endpoint names are conventions; frameworks or platforms may use other paths.

Example responses:

~~~http
GET /livez
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

~~~http
GET /readyz
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"not_ready","reason":"draining"}
~~~

Health endpoints should:

- Respond quickly with clear timeouts.
- Avoid creating heavy load or running expensive queries.
- Never expose secrets, connection strings, or sensitive data.
- Use consistent status codes.
- Emit metrics and logs on state transitions.
- Avoid strict dependence on external clocks or external nodes unless necessary.

Do not let a health endpoint run the same heavy database query every second from every replica. When the database slows down, the health checks themselves add even more load.

## 7. Shallow probes vs. deep probes

A **shallow probe** checks fast, local signals:

- Process responds.
- Event loop executes probe callback.
- Worker pool can accept work.
- Server socket is active.

A **deep probe** additionally checks dependencies or features:

- Database can run a query.
- Broker can publish/consume.
- Object storage is reachable.
- Replica has caught up.
- A small business workflow completes.

Deep probes can help determine feature readiness, but easily introduce tight coupling between service and dependencies. Keep scope tight: check only dependencies strictly required to handle the traffic routed to that instance.

A `/livez` endpoint should normally be shallow. `/readyz` can include critical dependency conditions while avoiding turning external outages into triggers that restart the entire process.

## 8. Dependency checks: separate alive from ready

Suppose service A requires database D:

- If D is temporarily unreachable, process A may still be running fine and able to reconnect automatically.
- A may not be ready for endpoints requiring D.
- A can still serve cache-read or status endpoints that do not need D.
- When D recovers, A can return to ready without restarting.

Therefore, dependency failures should generally affect readiness or degraded state rather than liveness.

If a service cannot handle any requests when D fails, readiness can switch to false. Still, evaluate what happens if every replica goes not-ready together: load balancers may have zero endpoints left; client retries may flood another region; outages can spread.

### Non-critical dependencies

An email-sending service might depend on an analytics system to record metrics. Analytics failing should not strip readiness from the email service if sending continues safely. Only dependencies on the request's critical path should affect its corresponding readiness.

## 9. Failure detectors and false positives

Probes cannot always distinguish a dead process from a merely slow process. Timeouts can happen due to:

- CPU contention.
- Garbage collection pauses.
- Slow disk I/O.
- OS scheduler delaying threads.
- Network packet loss or congestion.
- Slow DNS or TLS handshakes.
- Host memory pressure.

Marking a node failed when it is merely slow is a **false positive**. If many probes time out together during a load spike, the orchestrator may pull or restart instances, shrinking capacity right when the system needs capacity most.

Failure detectors should therefore be viewed as state estimators based on timeouts, heartbeats, and thresholds—not absolute proof that a machine died.

## 10. Timeout, period, and failure threshold

A probe typically has these parameters:

- **Period / interval:** time between checks.
- **Timeout:** maximum wait time for a response.
- **Failure threshold:** consecutive failures before changing state.
- **Success threshold:** consecutive successes needed to restore state (varies by probe/platform).
- **Initial delay / startup grace:** delay or dedicated startup period.

If timeout is too short, high load or network jitter triggers false positives. If timeout is too long, real failure detection lags.

Approximate detection time can be estimated from interval, timeout, and failure threshold, though exact timing depends on probe scheduling, how the platform counts failures, and whether checks overlap. Do not treat a simplified formula as an exact timing SLA.

### Choosing thresholds

- Base them on high-percentile normal latency, not just average latency.
- Measure under high CPU, memory, and network load.
- Use a probe timeout shorter than request deadlines yet generous enough for the probe.
- Avoid running probes more frequently than the endpoint can handle.
- Use recovery thresholds to prevent state flapping.
- Test startup duration on cold starts and under loaded nodes.

## 11. Flapping: state oscillating back and forth

An instance can flip repeatedly between ready and not-ready when queue depth hovers near a threshold or a dependency flickers. This is **health flapping**.

Consequences:

- Routers continually add and remove endpoints.
- Connection pools and clients reconnect repeatedly.
- Traffic piles onto remaining instances.
- Metrics and alerts become noisy.
- A newly recovered instance immediately gets slammed with traffic.

Flapping can be dampened with:

- High/low watermarks or hysteresis.
- Requiring multiple consecutive successes before becoming ready again.
- Minimum stabilization windows.
- Rate-limiting state transitions.
- Readiness factoring in queue age and in-flight capacity instead of a single sample.

## 12. Kubernetes: livenessProbe, readinessProbe, and startupProbe

Kubernetes supports three primary probes in container specs:

- `livenessProbe`: when consecutive failures exceed `failureThreshold`, kubelet restarts the container.
- `readinessProbe`: when failing, the container is marked not ready; the Pod is not considered Ready and endpoint controllers/service routing stop picking it once endpoints update.
- `startupProbe`: protects startup time; liveness/readiness do not run until the startup probe succeeds.

Common probe handlers:

- HTTP GET.
- TCP socket.
- Exec command inside the container.
- gRPC health checking on supported platforms.

Illustrative example:

~~~yaml
containers:
  - name: api
    image: example/api:1.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 36
    livenessProbe:
      httpGet:
        path: /livez
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

These values are illustrative only, not universal recommendations. Tune them for startup duration, latency, workload type, and replica count. `failureThreshold` has distinct semantics across liveness/startup vs. readiness; examples do not replace documentation for your deployed Kubernetes version.

### Key points to remember

- Liveness failure restarts the container, not necessarily spinning up a brand-new Pod immediately.
- Readiness failure does not restart the container.
- Startup probes prevent liveness from restarting applications legitimately still starting.
- Probe endpoints must listen on an interface/port reachable by kubelet.
- Exec probes incur process-creation overhead; avoid heavy commands.
- Many Pods probing one dependency together can generate substantial probe load.

## 13. Readiness and Service endpoints

When a Pod turns not ready, Kubernetes updates endpoint status so Services stop selecting that Pod for new traffic per the endpoint controller and data plane. Propagation takes time; existing open connections are not automatically severed immediately.

Readiness alone does not handle all in-flight requests. The application still must:

- Stop accepting new requests during shutdown.
- Complete or cancel in-flight requests within deadlines.
- Close listeners or stop accepting in order.
- Ensure client retries use backoff.

If every Pod turns not-ready due to a shared dependency, the Service may have zero endpoints. That may be desired to fail fast, or it may bring the whole service down. Weigh degraded mode and fallback policies carefully.

## 14. systemd watchdogs and supervisors

Container orchestrators are not the only tools monitoring health. Process supervisors like systemd can watch services via a watchdog:

- The service sends periodic heartbeats over the notify/watchdog protocol.
- If a heartbeat misses the configured window, systemd treats the service as hung and performs configured actions such as restarting.
- Watchdog heartbeats should be emitted only when critical processing actually makes progress.

Conceptual configuration example:

~~~ini
[Service]
Type=notify
WatchdogSec=30s
Restart=on-failure
RestartSec=5s
~~~

This is an illustrative config; the service must implement systemd notifications and send watchdog keep-alives per protocol. If a separate timer thread keeps firing heartbeats while the main worker is deadlocked, the watchdog will report healthy falsely. Heartbeats must reflect progress of the component being protected.

## 15. Watchdog heartbeats and progress signals

A simple heartbeat may prove only that the process is still running. A stronger **progress signal** ties directly to work advancing:

- Consumer completes or receives a unit of work within a reasonable window.
- Event loop executes queued callbacks.
- Scheduler tick or worker generation counter keeps incrementing.
- A state machine advances through valid checkpoints.

Do not demand continuous business throughput: an idle application might receive zero requests. Use event-loop heartbeats or lightweight internal task execution rather than requiring constant business transactions.

## 16. Liveness checks should not deeply call every dependency

A common anti-pattern:

~~~text
/livez:
  -> query database
  -> ping message broker
  -> call payment service
  -> check object storage
  -> return 200 only if all succeed
~~~

If the database goes down, every instance fails liveness and restarts. When the database recovers, every instance simultaneously opens fresh connections and warm-up traffic.

Liveness should answer: "Is this process stuck enough that restarting could help?" Dependency readiness should be assessed separately and affect only the relevant routes/features.

## 17. Deep readiness can strip cluster-wide capacity

Suppose a service has 10 replicas sharing one database. The database slows down, causing readiness probes across all 10 replicas to fail together:

1. Router removes all 10 replicas from the endpoint pool.
2. Clients receive errors and retry against another region or service.
3. Replicas not yet pulled absorb surging traffic.
4. Queues and connection pools on remaining replicas fill up.
5. Other probes also time out.

Readiness accurately reflected an unhealthy dependency, yet removing every instance can make the system worse. Decide whether to:

- Keep some replicas ready to fail fast or serve features independent of the DB.
- Enforce concurrency limits and load shedding inside the app.
- Expose separate endpoints for separate feature groups.
- Keep readiness true while rejecting per request if the service can protect itself.

Readiness policies must align with router behavior and application degradation capabilities.

## 18. Restart loops and CrashLoopBackOff

A restart loop occurs when a process/container starts and fails repeatedly. Causes include:

- Bad configuration or missing secrets.
- Unavailable dependencies.
- Failed migrations or startup tasks.
- OOM kills.
- Overly aggressive liveness probes.
- Crashes from bugs or malformed inputs.
- Wrong file permissions or broken mounts.

Restarting cannot fix bad configuration or downed dependencies. If a supervisor restarts continuously, it generates heavy load and massive logs.

Kubernetes uses backoff states like `CrashLoopBackOff` to space out consecutive restarts. Other supervisors support `RestartSec`, start limits, or similar controls.

## 19. Exponential backoff and jitter for restarts/retries

If many instances restart together and wait a fixed duration, they boot back up in lockstep. **Exponential backoff** progressively lengthens wait times after consecutive failures:

\[
t_n=\min(t_{\max},t_0\cdot 2^n)
\]

Where \(t_0\) is the initial wait, \(t_{\max}\) is the maximum cap, and `n` is consecutive failure count. This formula is an illustrative model; real systems may use different multipliers and caps.

**Jitter** adds randomness to wait times so instances do not resynchronize at the same instant:

\[
t'_n \sim U(a_n,b_n)
\]

Backoff gives dependencies breathing room to recover; jitter dampens synchronized retries/restarts. A reset policy is needed once a service runs stably long enough so a brief past glitch does not keep backoff huge forever.

## 20. Restart storms and cascading restarts

A **restart storm** occurs when many instances or multiple services restart within a short window. It can happen when:

- Health checks share a dependency and time out together.
- A bad release introduces a startup crash.
- A node or zone reboots simultaneously.
- Bad secrets/certificates/configs crash every instance.
- Probe timeouts are too tight under load spikes.
- A network issue drops heartbeats cluster-wide.

Restarts carry heavy costs:

- Losing warm caches.
- Rebuilding connection pools.
- Replaying logs or warming models.
- Fetching configs and secrets.
- Running migrations/startup tasks.
- Creating a connection burst against databases/brokers.
- Temporarily shrinking available worker capacity.

If restarts overload an already slow dependency further, the system falls into a self-amplifying loop.

## 21. Graceful shutdown: leaving traffic cleanly

Safe restarts require an orderly shutdown sequence:

1. Mark the instance not ready so routers stop sending new requests.
2. Stop pulling new jobs from queues/brokers or listeners.
3. Wait for in-flight requests to finish within a bounded grace period.
4. Cancel work past deadline or save resumable checkpoints.
5. Flush required buffers and close resources.
6. Exit the process before the termination deadline.

Killing a process immediately can fail in-flight requests, cause unacked messages to redeliver, and roll back open transactions. Graceful shutdown reduces disruption, though it does not replace idempotency or durability.

## 22. Readiness false before shutdown

Upon receiving SIGTERM or a stop signal:

- Flip readiness to false.
- Wait long enough for endpoints/routing to propagate.
- Stop accepting new requests.
- Drain active connections and in-flight requests.
- Terminate before the grace period expires.

In Kubernetes, `terminationGracePeriodSeconds` bounds Pod/container termination time. Lifecycle hooks like `preStop` can be used, though hooks consume time from that same grace period. Applications must budget both endpoint propagation time and drain time.

Do not simply sleep a fixed duration and assume every router has updated. Where the platform supports it, track draining state and monitor remaining in-flight requests/connections.

## 23. Readiness and existing connections

Readiness mainly affects endpoint selection for new traffic. It does not guarantee:

- Existing TCP connections close immediately.
- HTTP keep-alive connections stop sending further requests.
- Long-lived WebSockets or streams terminate automatically.
- Messages already delivered to a worker are canceled.

Applications may need to signal clients, set stream deadlines, reject new requests on old connections, or drain per protocol. For HTTP/2 or gRPC, multiple multiplexed streams on a single connection must be handled cleanly.

## 24. Circuit breakers: stopping calls to failing dependencies

A **circuit breaker** monitors dependency call outcomes and transitions through states:

- **Closed:** allows requests through; records errors and latency.
- **Open:** temporarily blocks requests to the dependency to avoid adding load.
- **Half-open:** permits a small number of test requests to check recovery.

When a dependency suffers prolonged failures, circuit breakers let the service fail cleanly or use fallbacks. They ease pressure on the dependency and prevent threads/connections from staying tied up.

Circuit breakers do not replace timeouts, retry policies, or readiness. A service can stay ready overall while its breaker for one specific dependency is Open; the service can continue serving other endpoints.

## 25. Bulkheads and resource limits

A **bulkhead** divides resources into isolated compartments so one dependency or workload cannot consume all capacity:

- Dedicated thread pools per dependency.
- Bounded connection pools.
- Separate queues per job class.
- Semaphores capping concurrency.
- CPU/memory quotas per container or worker group.
- Per-tenant rate limits.

If all requests share one thread pool and the database slows down, unrelated requests stall too. Bulkheads preserve capacity for healthy features.

Bulkheads must pair with timeouts and queue limits. A dedicated pool with an unbounded queue can still accumulate memory and latency.

## 26. Timeouts, retries, and health probes must align

A request having a 2-second deadline while a health check waits 10 seconds on a dependency makes no sense. Probes can hang threads and pile up overlapping checks.

Align these parameters:

- Dependency call timeout.
- End-to-end request deadline.
- Health probe timeout.
- Probe interval.
- Consecutive failure threshold.
- Retry budget and backoff.
- Startup and shutdown durations.

Health probes should have short, bounded timeouts and perform no lengthy retries. Failed probes must report state within predictable time without tying up heavy resources.

## 27. Health checks should not synchronize load onto dependencies

If 500 instances query a database every second with a heavy check, health checks become a sizable periodic workload. When the database slows down, health queries slow down too, triggering cascading timeouts and restarts.

Reduce impact by:

- Using a lightweight query if one is truly needed.
- Lengthening intervals and adding jitter where supported.
- Caching dependency check results briefly.
- Using a single background health monitor rather than opening a fresh connection per probe.
- Bounding concurrent checks.
- Monitoring dependencies via observability/alerts rather than stuffing everything into readiness.

Cached health results need timestamps/freshness bounds. Stale healthy status must not persist indefinitely once a dependency disconnects.

## 28. Per-feature health and degraded mode

A large service often hosts multiple features with different dependencies:

| Feature | Main dependency | When dependency fails |
|---|---|---|
| View cached profile | Cache | Keep serving if data remains valid |
| Update profile | Database | Reject temporarily or wait within bounds |
| Send email | Mail provider / queue | Enqueue durable job if queue has capacity |
| Analytics report | Data warehouse | Return cached report with timestamp |

A single `/readyz` can be too coarse for multi-endpoint services. You can keep the service ready overall while individual APIs return degraded states or categorized errors. If routers support capability-based routing, readiness can be split per endpoint group.

Degraded mode must be communicated transparently to clients: data may be stale, writes may be paused, or results may be best effort. Never return HTTP 200 with fake-success payloads when business operations failed to complete.

## 29. Startup storms and warm-up control

When many instances boot simultaneously:

- They may download the same large model or file.
- Open thousands of database connections at once.
- Run migrations or warm caches concurrently.
- Hammer service discovery and secret stores.

To prevent startup storms:

- Limit rollout concurrency.
- Add jitter to warm-up and reconnect logic.
- Limit initial connection pool sizing.
- Warm only caches essential for initial traffic.
- Use shared artifacts/caches where suitable.
- Avoid running uncoordinated migrations from every replica.
- Use startup probes with generous yet bounded windows.

Startup probes protect apps from premature liveness checks; they do not speed up startup and do not stop all instances from booting at once.

## 30. Readiness in rolling updates

During rolling updates, orchestrators replace old instances with new ones in batches. Readiness ensures new instances receive traffic only after sufficient initialization.

Factors to coordinate:

- Minimum serving replicas.
- `maxUnavailable` and `maxSurge` in rollout strategies.
- Startup duration.
- Readiness success thresholds.
- Old instance drain time.
- Schema compatibility between old and new versions.

If readiness is too loose, new instances take traffic before warm-up completes. If too strict, rollouts stall even though the service could serve in degraded mode. Design readiness around real serving criteria.

## 31. Observability: tracking states and actions

Monitor these metrics:

| Group | Metrics |
|---|---|
| Probe | Success/failure counts, latency, timeouts, failure reasons |
| Liveness | Restarts triggered by liveness, duration process lacked progress |
| Readiness | Ready replica count, not-ready duration, flapping |
| Startup | Startup duration, startup failure count |
| Restart | Restart rate, backoff duration, CrashLoopBackOff |
| Dependency | Latency, error rate, connection pool usage, circuit state |
| Capacity | CPU, memory, queue depth/age, in-flight requests |
| Shutdown | Drain duration, canceled requests, message redeliveries |
| Rollout | Available replicas, unavailable replicas, rollout duration |

Alerts should distinguish:

- One instance not ready.
- Many instances losing readiness simultaneously.
- Rising liveness restarts.
- Startup failures after deployment.
- Dependency latency rising while processes remain alive.
- Simultaneous or periodic restarts.

A generic "health check failed" alert is insufficient to decide action. Logs should capture probe type, instance, endpoint, latency, timeout, and relevant dependency state.

## 32. Investigating widespread instance restarts

When restart rates spike unexpectedly:

1. Identify which probe failed: startup, liveness, or readiness.
2. Check start timestamp and correlate with deploys/config changes.
3. Compare probe failures against CPU, memory, GC pauses, I/O, and network.
4. Inspect dependency latency, connection pools, and error rates.
5. Determine whether restarts came from app crashes, OOM, watchdogs, or the orchestrator.
6. Check whether instances restarted simultaneously or in waves.
7. Inspect backoff, jitter, and rollout concurrency.
8. Inspect startup tasks, migrations, warm-ups, and connection storms.
9. Restore capacity safely: roll back, lower concurrency, pause rollouts, or tune probes if false positives are proven.
10. Once stable, reproduce in staging and update runbooks.

Do not immediately bump `failureThreshold` or disable liveness without finding the root cause. Raising thresholds can mask genuinely hung processes.

## 33. Drill: slow database while processes stay healthy

Scenario:

- Service runs 6 replicas.
- Database latency climbs from 20 ms to 3 seconds.
- API has one cache-read endpoint and one database-write endpoint.
- Current liveness runs a database query.

Analyze:

1. Why can liveness cause all 6 replicas to restart?
2. Which endpoint's readiness should be affected?
3. Can the cache-read endpoint keep serving in degraded mode?
4. What concurrency/retry limits protect the database?
5. When the database recovers, under what conditions should instances turn ready again?

Hints:

- Liveness should not depend directly on the database while the process still progresses.
- Readiness or per-capability checks can reflect database-write availability.
- Cache endpoints can continue serving if freshness and semantics are communicated.
- Use timeouts, circuit breakers, bulkheads, and retry backoff.
- Resume traffic only when dependency health stabilizes and queues/pools retain capacity.

## 34. Drill: restart storm after rolling update

Scenario:

- 20 replicas are updated.
- Each instance takes 90 seconds to warm its cache.
- Liveness starts after 15 seconds with a 1-second timeout.
- The database sustains at most 30 new connections per second.
- Instances warm caches and open full pools immediately at start.

Determine:

1. What conditions should the startup probe reflect?
2. When should liveness begin?
3. How should rollout concurrency be bounded?
4. Should connection pools open fully right at startup?
5. How can jitter and warm-up progress tracking be added?

Hints:

- Set a startup probe covering realistic cold-start times.
- Liveness should check only internal progress after (or appropriately alongside) startup.
- Limit surge and concurrent warming instances.
- Create connections on demand or ramp up gradually.
- Measure startup duration, DB connection rate, readiness, and restart rate.

## 35. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| A process having a PID means the service is healthy | Processes can be deadlocked or unable to accept requests |
| Liveness should check every dependency | Dependency outages should usually affect readiness/capabilities, not auto-restart processes |
| Readiness failure restarts containers | Readiness normally only removes the instance from new traffic routing |
| Startup probes make applications boot faster | They only shield startup from premature liveness/readiness probes |
| More deep health checks are always better | Heavy checks generate load and amplify incidents |
| Restarts always aid recovery | Restarts drop warm caches, trigger connection storms, and shrink capacity |
| Short timeouts detect failures faster with no downside | Overly short timeouts cause false positives when hosts or networks slow down |
| Readiness false closes all existing connections | It mainly affects endpoint selection for new traffic |
| Circuit breakers replace health probes | Circuit breakers throttle dependency calls; probes drive instance lifecycle control |
| Backoff only slows recovery | Backoff prevents synchronized retries/restarts from overwhelming dependencies |

## 36. Probe and restart design checklist

### Liveness

- [ ] Does the probe measure meaningful internal progress?
- [ ] Were external dependencies kept out of liveness checks?
- [ ] Can a restart actually recover the fault the probe detects?
- [ ] Do timeouts and thresholds tolerate high load, GC pauses, and scheduler delays?

### Readiness

- [ ] Are traffic-acceptance criteria defined per feature?
- [ ] Are queue capacity, connection pools, and critical-path dependencies considered?
- [ ] Is degraded mode supported and clearly communicated?
- [ ] Is behavior defined for when all replicas become not-ready?

### Startup and shutdown

- [ ] Does the startup probe allow enough time for cold starts and recovery?
- [ ] Are warm-ups/migrations coordinated across replicas?
- [ ] Does shutdown flip to not-ready before draining?
- [ ] Are deadlines enforced for in-flight requests and termination?

### Restart safety

- [ ] Do restarts apply backoff, jitter, and rate limits?
- [ ] Are concurrent restarts and rollout concurrency bounded?
- [ ] Do connection pools and warm-ups ramp up?
- [ ] Are circuit breakers, bulkheads, timeouts, and load shedding in place?
- [ ] Do metrics distinguish probe failures, crashes, OOMs, and dependency failures?
- [ ] Have dependency slowdowns, network partitions, startup storms, and graceful shutdowns been drilled?

## 37. Connecting to fault tolerance and reliability

Liveness, readiness, and startup answer three distinct questions. Liveness determines whether a process still makes progress and whether restarting might help. Readiness determines whether an instance should accept new requests. Startup protects legitimate initialization before operational probes begin.

Health checks are merely failure detectors driven by signals and timeouts; they can produce false positives when hosts, networks, or dependencies slow down. When liveness deeply couples to dependencies, an external outage can trigger mass restarts. Restarts wipe warm caches, create connection storms, and intensify dependency load, producing restart storms and cascading failures.

Well-designed fault-tolerant systems separate process health from dependency health, contain failure blast radius via readiness, timeouts, circuit breakers, bulkheads, and load shedding, and control instance lifecycles with backoff/jitter and graceful shutdown. When designing a probe, always ask: **what is the probe measuring, what action does failure trigger, and does that action help the system recover or spread the incident further?**
