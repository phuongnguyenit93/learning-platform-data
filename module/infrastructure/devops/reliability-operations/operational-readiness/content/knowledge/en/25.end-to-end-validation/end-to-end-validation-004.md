# Testing Startup, Shutdown, Restart, and Connection Loss

A service can work fine under steady-state conditions yet fail when processes start up, receive stop commands, restart, or lose connectivity to dependencies. These transition moments often expose defects missed by ordinary functional testing: applications accepting traffic before they are ready, shutdowns cutting off active transactions, restarts losing in-flight work, connection pools holding dead sockets, or simultaneous reconnects overloading dependencies.

End-to-end (E2E) lifecycle testing verifies the entire path from control signals, runtimes, and dependencies through to user behavior and data. Testing must observe not only whether a process is running, but also when the service is ready for traffic, how it stops accepting new work, how it finishes or hands off active work, how it restores connections, and how business state correctness is proven.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this is part of comprehensive pre-production validation. Results must provide evidence that startup, shutdown, restart, and connection recovery exhibit predictable behavior, bounded durations, telemetry, runbooks, and safe stop conditions. Tests must execute in approved environments with test data, explicit scope, and a recovery plan.

## 1. Lifecycle Testing Objectives and Scope

Four main behavioral groups require validation:

- **Startup:** process starts, loads configuration, validates dependencies, opens listeners, and accepts traffic only after meeting readiness conditions.
- **Shutdown:** stops accepting new work, drains active requests/jobs, closes connections, and exits within time limits.
- **Restart:** old process exits, new process starts, necessary state is restored, and the system resumes without losing or duplicating work.
- **Connection loss/recovery:** application detects lost connections, handles in-flight requests, reconnects under control, and verifies dependencies and business operations resume.

Test objectives must be written as observable outcomes, such as:

- After deploying a new instance, traffic routes to it only once readiness passes.
- Upon receiving a shutdown signal, the instance stops accepting new requests, completes in-flight requests within the allowed deadline, and closes connections cleanly.
- When a worker restarts mid-job, the job resumes or retries per defined semantics without duplicate side effects.
- When a database connection resets, the application does not retain broken pooled connections indefinitely or retry endlessly.
- When the network returns, reconnect traffic does not cause retry storms or breach dependency quotas.
- After recovery, synthetic transactions succeed, backlogs return within thresholds, and data reconciles.

### System Scope

An E2E test may need to inspect:

- Application processes, containers, pods, or VMs.
- Load balancers, ingress, service discovery, and health probes.
- Databases, caches, message brokers, object storage, and external APIs.
- DNS, TLS, mTLS, firewalls, proxies, and network routes.
- Workers, schedulers, consumer groups, and background jobs.
- Persistent volumes, local state, checkpoints, and queues.
- Secret/configuration providers and identity services.
- Deployment controllers, orchestrators, and autoscalers.
- Monitoring, alerting, logs, traces, and incident tooling.

Not every dependency must be tested in one run. Select dependencies on the critical path and failure modes that could prevent clean startup, safe shutdown, or recovery.

## 2. Distinguishing Process State, Health, and Service Readiness

A running process does not mean the service is ready. Clearly define the states used by systems and operators.

| State | Meaning | Usage |
|---|---|---|
| Process alive | Runtime/process still exists | Detects dead or crashed processes |
| Liveness | Whether the process can continue or needs restart | Orchestrator decides whether to replace an instance |
| Startup probe | Whether the app has finished a slow initialization phase | Prevents liveness probes from killing slow-starting processes |
| Readiness | Whether the instance can receive new traffic or work | Load balancer/orchestrator adds or removes instance from pool |
| Dependency health | Whether dependencies meet necessary conditions | Informs degradation, retry, or failover decisions |
| Business readiness | Whether representative business journeys work properly | Confirms the service truly serves users |

Do not tie readiness to every auxiliary dependency if doing so drops the entire service from traffic whenever a non-essential feature fails. Conversely, if a database is mandatory to process requests, readiness may need to reflect database usability. Decisions must follow functionality, degraded modes, and failure policies.

### Designing Health Checks

Health endpoints should:

- Return clear, meaningful statuses for orchestrators.
- Avoid heavy queries or side effects.
- Have short timeouts and bounded resource usage.
- Avoid exposing secrets, connection strings, or sensitive topology.
- Separate liveness from readiness.
- Avoid circular dependencies: a health check calling an endpoint that calls the health check back.
- Emit metrics/logs explaining why readiness turned false.

Health checks do not replace synthetic transactions. An endpoint returning HTTP 200 may only prove the web server is up—not that payments, database writes, or message processing succeed.

## 3. Defining Startup Preconditions

Startup needs clear preconditions so applications do not take traffic when configurations or dependencies are unready.

Common conditions:

- Artifact, image, and runtime versions are correct.
- Configuration loads completely and is valid.
- Secrets/certificates are readable and valid.
- DNS, network routes, and service discovery work.
- Database schema is compatible with the application version.
- Database connection pool initializes.
- Message broker and consumer groups are ready if required by workload.
- Cache or object storage is in a suitable state.
- Migrations or initialization steps have completed per procedure.
- Listeners bind to the right ports/interfaces.
- Readiness flips to true after critical initialization finishes.

### Startup Ordering and Dependencies

Do not assume every dependency must be up before a process can start. Some apps can boot in degraded mode and recover when dependencies return; some workloads must fail fast because they cannot operate safely without them.

Documentation must state:

- Dependencies mandatory for process startup.
- Dependencies needed only before serving specific traffic types.
- Dependencies that can be temporarily absent in degraded mode.
- Timeouts for each init step.
- Retry counts and backoff.
- Fail-fast conditions.
- How init failures are recorded.
- Who is paged if startup fails.

### Avoiding Infinite Startup Retries

If a database is unavailable, a process might retry forever, holding resources and flooding logs. Startup policies need a sensible deadline or retry limit, jittered backoff, and clear exit outcomes. Orchestrators can restart per policy, but avoid rapid crash/restart loops that amplify load or obscure root causes.

## 4. Testing Cold Starts and Warm Restarts

Cold starts and warm restarts can produce different behaviors.

- **Cold start:** new process lacks in-memory caches or state; must load configs and build connections from scratch.
- **Warm restart:** external state or dependencies persist; caches, DNS, connection pools, or sessions can influence behavior.
- **Scale-out start:** many instances boot concurrently when autoscalers or rollouts add replicas.
- **Crash recovery:** process dies abruptly without running full shutdown hooks.
- **Host/node restart:** runtime and local ephemeral state are lost simultaneously.

### Cold Start Checks

- Time from process start to startup completion.
- Time to readiness.
- Time to first successful synthetic transaction.
- Number of dependency calls during init.
- Connection pool warm-up and DNS lookups.
- Cache warm-up or initial data loads.
- Migrations/leader elections if present.
- Memory/CPU spikes and timeout errors.
- Behavior when multiple instances cold-start concurrently.

### Warm Restart Checks

- Config and secret versions load properly.
- New instances avoid stale connections or stale DNS caches.
- Old leases/locks are released or expire safely.
- Consumer groups rebalance cleanly.
- Sessions or checkpoints restore as designed.
- No two instances execute a singleton task simultaneously by mistake.

Do not measure startup from a single run. Repeat under representative conditions and record timing distributions, especially for services with many dependencies or large caches.

## 5. Testing Readiness and Traffic Admission

Readiness is the traffic gate. If enabled too early, requests hit unready instances; if false too long, available capacity drops and instances may be pulled from load balancers needlessly.

### Test Scenario

1. Start a new instance.
2. Observe startup, liveness, and readiness probes.
3. Send requests or synthetic checks during init.
4. Confirm the instance receives no business traffic before readiness passes.
5. Once critical dependencies are ready, confirm readiness flips true.
6. Confirm the load balancer/orchestrator starts routing traffic.
7. Verify requests succeed and telemetry looks normal.
8. Disconnect a critical dependency per an approved scenario.
9. Confirm readiness/degraded behavior matches policy.
10. Restore the dependency and confirm the instance rejoins the pool cleanly.

### Common Bugs

- Readiness endpoint always returns 200 even when the database is disconnected.
- Liveness depends on the database, causing orchestrators to restart all instances during a DB outage and worsen the incident.
- Startup takes several minutes while liveness kicks in too early.
- Readiness flips true before consumer groups receive partitions.
- Load balancer keeps routing traffic while the instance is draining.
- Health checks have overly short timeouts, causing flapping.

### Criteria

Specify expected state transitions and maximum durations for each state. If readiness flaps, define hysteresis, consecutive failure/success thresholds, and cooldown policies. Never tweak probes merely to make dashboards green when the service is not actually ready.

## 6. Testing Graceful Shutdown

Graceful shutdown lets applications exit cleanly during deployments, scale-ins, maintenance, or stop signals. The goal is to stop accepting new work, complete or hand off active work, release resources, and terminate before the runtime deadline.

### Reference Shutdown Sequence

1. Receive shutdown signal or lifecycle event.
2. Mark instance unready.
3. Stop receiving new requests from load balancer/ingress.
4. Stop polling or pulling new messages/jobs.
5. Drain in-flight requests, transactions, and jobs.
6. Commit/ack work only after safe completion conditions are met.
7. Close producer/consumer clients, database pools, and outbound clients.
8. Flush necessary telemetry/logs.
9. Release leases, locks, and resources.
10. Exit process before termination deadline.

Exact ordering depends on framework and workload. Workers may need to pause consumers before closing DB pools; API servers must stop accepting new requests before waiting for in-flight requests to finish.

### Drain and Timeouts

Define:

- Wait time for load balancers to stop routing.
- Maximum duration for in-flight requests/jobs.
- Maximum concurrent requests/jobs to drain.
- Orchestrator/service manager shutdown deadline.
- Behavior when a job cannot finish before the deadline.
- How jobs are marked retryable or checkpointed.
- How to avoid committing/acking before side effects complete.

If shutdown timeouts are shorter than maximum job durations, processes risk getting killed mid-flight. Align application timeouts, load balancer drain timeouts, orchestrator termination grace periods, and job deadlines.

### Testing

- Send continuous traffic and trigger shutdown.
- Confirm the instance stops receiving new requests.
- Track whether in-flight requests finish or return defined errors.
- Confirm messages/jobs are neither lost nor acked prematurely.
- Check that connections and file descriptors close.
- Confirm the process exits within the deadline.
- Check logs for unexpected teardown exceptions.

## 7. Distinguishing Graceful Shutdown from Abrupt Crashes/Kills

Production experiences process crashes, node failures, OOM kills, container evictions, and power losses. These bypass full shutdown hooks.

Test both categories:

- **Graceful termination:** app receives signals and gets drain time.
- **Abrupt termination:** process vanishes instantly or cannot complete cleanup.

For abrupt termination, systems rely on durability, transaction boundaries, lease expiry, idempotency, and retries to recover.

For example, a worker pulls a message and dies before acking. The broker redelivers the message. The consumer must tolerate duplicate delivery or deduplicate. If the app acks before durable persistence, work can be lost.

### Verification Points

- Do in-flight requests time out and do clients retry safely?
- Do database transactions roll back when connections/processes die?
- Are unacked messages redelivered?
- Do leases/locks expire so other workers can take over?
- Can job checkpoints resume without duplicating side effects?
- Are temp files and partial outputs cleaned up or identified?
- Are idempotency keys preserved across retries?
- Does recovery trigger backlogs or retry storms?

Do not treat a successful restart as proof that crash recovery is safe. Verify data and business outcomes.

## 8. Testing Restarts and Rolling Replacements

Restarts can be triggered manually or by orchestrators, deployments, health controllers, autoscalers, or crash recovery. Identify the exact mechanism and scope.

### Single-Instance Restart

- Select a test instance and verify environment/resources.
- Ensure spare capacity exists if availability is required.
- Record baselines for traffic, latency, error rate, and saturation.
- Restart per runbook.
- Confirm the old instance leaves the pool.
- Confirm the new instance reaches readiness.
- Monitor traffic redistribution.
- Verify no lost requests or duplicate side effects.
- Compare SLIs and business transactions before/after.

### Rolling Restart

With multiple replicas:

- Define minimum available replicas and rollout surge.
- Check disruption budgets or equivalent controls.
- Ensure replicas do not all restart simultaneously.
- Confirm each new replica reaches readiness before proceeding.
- Monitor capacity and dependency connection counts.
- Check session affinity, consumer rebalances, and leader elections.
- Verify rollback if new replicas fail health checks.

### Restart Loops

If processes repeatedly crash/restart, inspect:

- Exit codes and termination reasons.
- Startup logs and dependency errors.
- Liveness/readiness probe configurations.
- OOMs, CPU throttling, or resource limits.
- Config/secret versions and permissions.
- Schema/API incompatibilities.
- Crash loop backoff and alerts.
- Differences across nodes/regions.

Do not increase restart limits or disable liveness checks merely to mask a startup bug. Preserve enough evidence to determine root cause.

## 9. Testing Network and Dependency Connection Loss

Connection loss takes many forms. Simply shutting down an endpoint entirely does not represent all failure modes.

| Failure Mode | Observable Behavior | Risk |
|---|---|---|
| Connection refused | TCP rejected immediately | Rapid retries amplify load |
| Connect timeout | No response during connection setup | Long requests hold threads/sockets |
| Read timeout | Connection open, response never arrives | Business outcome may be indeterminate |
| Connection reset | Socket closes unexpectedly | In-flight requests fail |
| Packet loss | Partial packet drops | Latency, retransmissions, and timeouts |
| High latency | Dependency responds slowly | Thread/connection pools exhaust |
| DNS failure/stale record | Unresolvable or points to old endpoint | Reconnects hit wrong target |
| TLS/certificate failure | Handshake rejected | Connections fail to establish |
| Partial network partition | One-way or single-zone unreachable | Divergent state on either side |
| Rate limiting | Provider returns 429 or throttles | Retry amplification and backlog |
| Provider outage | Endpoint or zone unavailable | Requires degraded mode/fallback |

### Fault Injection Principles

- Use approved environments and explicit targets.
- Inject only on in-scope dependencies or network paths.
- Define blast radius, duration, and stop conditions beforehand.
- Assign a monitor and injection rollback owner.
- Avoid real data loss or impact on other tenants.
- Start with small faults and scale scope carefully.
- Log injection start and recovery timestamps.
- Confirm the system returns to normal state afterward.

Do not run broad network-blocking commands or change production firewalls in routine testing. Use fault injection tools, test proxies, mock dependencies, or staging environments via approved procedures.

## 10. Designing Timeouts, Retries, and Reconnects

When connections drop, retries must be bounded and respect operation semantics.

### Timeouts

Separate timeouts for:

- DNS resolution.
- TCP connect.
- TLS handshake.
- Request/read.
- Database statement/transaction.
- Connection acquisition.
- Overall request deadline.
- Shutdown/drain.

Lower-level timeouts must not exceed upper-level request deadlines. If individual dependency calls have independent timeouts without a shared deadline, a request can drag on far too long.

### Retries

Retries fit only recoverable errors and operations safe to repeat. Ensure:

- Classification of transient/permanent/unknown errors.
- Bounded attempts and total duration.
- Exponential backoff with jitter.
- Respecting `Retry-After` or provider guidance.
- No infinite retries on auth/config errors.
- Idempotency keys or deduplication when side effects exist.
- Avoiding multi-layer stacked retries.
- Retry budgets and circuit breakers when dependencies degrade.

### Reconnects

When reconnecting:

- Evict known stale/broken connections.
- Use jittered backoff to avoid thundering herds.
- Cap concurrent new connections.
- Re-check credentials/certificates and DNS resolution.
- Safely recreate pools or clients.
- Watch connection churn and handshake failures.
- Re-admit traffic only when dependencies and service readiness pass.

When networks recover after an outage, all instances may reconnect at once. Pool warm-up, token refreshes, and backlog replay must be throttled to prevent overloading the dependency a second time.

## 11. Handling Requests with Indeterminate Outcomes

A connection can drop after the server executes a side effect but before the client receives the response. The client does not know whether the transaction committed.

For example, a client sends an order-creation request; the server commits to the database, but the response is lost. If the client retries as a brand-new request, two orders may be created.

Determine:

- Is the operation idempotent?
- Is there a stable idempotency key or business reference?
- Can status be queried by transaction ID?
- Are there transaction boundaries and durable records?
- Do retries cause duplicate side effects?
- When outcomes remain unknown, is there a reconciliation procedure?

### Handling Pattern

1. Assign a stable request/operation ID before calling the dependency.
2. Record intent state per an appropriate transaction model.
3. Send the request with an idempotency key if supported.
4. On timeout, do not automatically spawn a new operation.
5. Query status or await webhooks/reconciliation.
6. Retry with the same key per policy if status stays unclear.
7. Confirm final state before returning an outcome to the user.

Never assume an HTTP timeout means the server never processed the request.

## 12. Testing Database Connection Loss

Databases are critical dependencies for most services. Connection loss happens during failover, idle timeouts, network partitions, credential rotations, pool exhaustion, or server restarts.

### Scenarios to Test

- Connection reset mid-query.
- Database restart during active transactions.
- Primary failover to another node.
- DNS/endpoint changes.
- Connection pool holding stale sockets.
- Pool exhaustion from slow queries.
- Authentication credential rotation.
- Transaction timeouts or deadlocks.
- Read replica lag or unavailability.

### Expected Behavior

- Application does not hold broken connections forever.
- Connection acquisition has a timeout.
- Pools evict stale connections and create replacements at a bounded rate.
- Failed transactions roll back or enter a deterministic state.
- Retries do not cause unintended duplicate side effects.
- Readiness/degraded modes reflect actual capability.
- Database failover does not trigger reconnect storms.
- Post-recovery, queries and business transactions succeed.

### Connection Pools

Track active/idle/pending connections, acquisition wait times, creation rates, validation failures, and timeouts. Do not immediately raise pool size on exhaustion if the database is already near capacity. Investigate leaks, query latency, concurrency, and total connection budgets across all application replicas.

## 13. Testing Message Brokers and Background Workers

Workers have different lifecycles and semantics from API servers. When stopping or restarting, control polling, leases, acknowledgements, offsets, and in-flight messages.

### Graceful Consumer Stop

- Stop polling/pulling new messages.
- Complete or checkpoint active messages.
- Commit offsets/acks only after side effects meet durability requirements.
- Leave consumer groups or release leases cleanly.
- Close producer/consumer connections.
- Allow other workers to take over.
- Monitor rebalances and lag post-restart.

### Mid-Processing Crashes

Test crash points:

- Dying before receiving a message.
- Dying after receipt but before side effect.
- Dying mid-side-effect.
- Dying after commit but before ack.
- Dying after ack but before logging/metrics.

Each point carries different semantics. Where redelivery is possible, consumers need idempotency/deduplication. Acking before durable persistence risks losing work.

### Recovery

After reconnect/restart:

- Consumer groups stabilize.
- Partitions/leases distribute properly.
- Lag and oldest message age decline.
- Retries/DLQs do not spike abnormally.
- Message ordering and duplicate policies hold.
- Representative business transactions complete.
- No messages are skipped or processed twice with duplicate side effects.

## 14. Testing Caches, Object Storage, and External APIs

Each dependency has distinct semantics; pick failure modes matching how the service uses it.

### Caches

- Cache timeouts or connection resets.
- Cache node failover.
- Stale data or cache miss storms.
- Cold caches after restarts.
- Cache invalidation during reconnects.
- Rate-limited fallbacks to databases to avoid overload.

### Object Storage

- Mid-transfer upload interruptions.
- Incomplete multipart uploads.
- Reset download streams.
- Expired credentials or pre-signed URLs.
- Whether retries create duplicate objects or unwanted overwrites.
- Object metadata/checksum verification after retries.

### External APIs

- DNS/TLS failures.
- 429/rate limits.
- Provider timeouts after request receipt.
- Delayed, duplicate, or out-of-order webhook deliveries.
- Single-region provider outages.
- Credential rotation during active requests.

Do not apply one retry policy to all dependencies. Account for idempotency, quotas, deadlines, and business impact per integration.

## 15. Verifying Data and In-Flight Work

Lifecycle tests must verify data is neither lost, duplicated, nor left half-completed.

Checks can include:

- Accepted vs. completed/failed request counts.
- Transaction IDs and idempotency keys.
- Accepted, acked, redelivered, and DLQ message counts.
- Database rows/state transitions.
- Outbox/inbox or event delivery records.
- Queue lag and oldest age.
- File/object checksums and metadata.
- Job checkpoints and lease ownership.
- Reconciliation between source and target systems.
- Audit trails and timestamps.

### Invariants

Define business invariants before testing. For example:

- A payment reference is never captured twice.
- An order transitions from pending to confirmed at most once.
- No message is acked before durable side effects.
- Processed record totals match accepted + explicitly rejected + still pending.
- Uploaded files have matching checksums.
- A job has at most one valid owner at a time, unless concurrency is explicitly designed.

Do not compare aggregate counts alone; inspect individual states and identities of key test operations.

## 16. Testing Multi-Instance and Orchestrator Behavior

In distributed systems, restarting one instance affects routing, membership, leader election, locks, and distributed coordination.

Check:

- New instances register cleanly with service discovery.
- Old instances deregister from routing during shutdown.
- Per-replica readiness updates accurately.
- Load balancers stop sending traffic to draining instances.
- Pod disruption budgets or equivalents preserve minimum capacity.
- Rolling updates do not disrupt the entire service.
- Leader election never produces split leaders.
- Leases/locks expire or transfer cleanly.
- Consumer group rebalances do not drop or duplicate work.
- Autoscalers do not spin up excessive instances while dependencies are broken.
- Restart policies do not trigger crash loops or restart storms.

### Capacity During Restarts

When one replica leaves, remaining replicas absorb extra load. Check headroom for CPU, memory, connection pools, thread pools, queue concurrency, and dependency quotas. A service with enough steady-state capacity can overload during rolling restarts if surge or max-unavailable settings are misconfigured.

## 17. Testing Network Partitions and DNS/TLS Changes

Disconnection is not always a total endpoint outage. Asymmetric network partitions can cause clients to see timeouts while servers already processed the work.

### DNS

- Unresponsive resolvers.
- Updated records while clients hold stale caches.
- Excessively long or short TTLs.
- Split-horizon DNS returning network-dependent answers.
- Cross-region endpoint moves with mismatched certificates/SANs.

### TLS/mTLS

- Expired certificates.
- Missing intermediate chains.
- Stale trust stores.
- Rotated client certificates not yet trusted by servers.
- Clock skew making certificates/tokens invalid or prematurely expired.
- SNI/hostname mismatches.

### Network Paths

- Firewall/security group changes.
- NAT/ephemeral port exhaustion.
- Proxy or service mesh sidecar restarts.
- MTU/fragmentation issues.
- Packet loss or elevated latency.
- Unavailable egress routes or private endpoints.

Test results must specify whether failure occurred at DNS, TCP, TLS, application protocol, or business layer. A generic "connection failed" message is insufficient for diagnosis.

## 18. Designing a Test Matrix

A matrix covers lifecycle behaviors by service type and dependency.

| Category | Scenario | Expected Result | Evidence |
|---|---|---|---|
| Startup | Cold start with all dependencies healthy | Readiness reached within budget | Startup timeline, probe history |
| Startup | Critical dependency unavailable | Fail fast or degraded per policy | Init logs, readiness state |
| Startup | Invalid secret/certificate | Takes no traffic; alerts right owner | Auth/TLS error, alert event |
| Readiness | Dependency lost post-startup | Readiness/degradation per design | Probes, routing history |
| Shutdown | SIGTERM with in-flight requests | Drains or returns controlled errors | Request traces, shutdown logs |
| Shutdown | Worker stops mid-message | Acks/checkpoints per semantics | Broker events, job state |
| Crash | Abrupt process kill | Requests/jobs recover safely | Restart events, reconciliation |
| Restart | Single replica restart | Capacity and routing stay stable | Replica state, SLIs |
| Rolling | Multi-replica rollout restart | Minimum capacity maintained | Deployment history |
| Network | Connect timeout | Bounded timeout and retries | Client metrics, logs |
| Network | Read timeout after side effect | No duplicate operation | Idempotency records |
| Network | Connection reset | Pool drops bad socket, reconnects | Pool metrics, traces |
| Network | Stale/failed DNS | Recovers once resolver returns | DNS lookup telemetry |
| TLS | Certificate/trust failure | Fails closed per policy and alerts | Handshake errors, cert details |
| Dependency | Database failover | Reconnects, transaction correctness | DB events, query metrics |
| Dependency | Broker outage | Backpressure/buffering and recovery | Lag, retries, DLQ |
| Recovery | Network restored | Reconnects without storms | Connection rate, dependency load |
| Business | Post-recovery synthetic transaction | Business journey succeeds | Transaction ID/result |
| Data | Post-crash replay/retry | Data invariants preserved | Reconciliation report |

### Selecting Depth

Not every service needs every test. Stateless APIs focus on request drain and dependency reconnects; workers need ack/lease/idempotency tests; DB-backed services need transaction recovery; stateful systems need volume and recovery tests. Document untested branches clearly.

## 19. Controlled E2E Execution Sequence

General workflow:

1. Identify service, version, environment, dependencies, and owner.
2. Read lifecycle runbooks and identify side-effecting operations.
3. Choose scenarios, expected outcomes, pass/fail, and stop conditions.
4. Confirm synthetic data, test targets, and blast radius.
5. Check capacity, rollback, and human monitors.
6. Capture baseline SLIs, health, queues, connections, and business states.
7. Execute startup/shutdown/restart/connection injections in order.
8. Log timestamps, actions, outputs, and state transitions.
9. Verify service readiness and business transactions.
10. Reconcile requests/jobs/messages and data.
11. Restore environment, remove fault injection, and verify resources.
12. Observe through the monitoring window.
13. Log gaps, owners, deadlines, and evidence.
14. Retest after fixing critical gaps.
15. Feed results and limitations into ORR.

### Stop Conditions

Stop immediately if:

- Test targets the wrong environment or resource scope.
- Production or out-of-scope tenants show impact.
- Real data risks unintended loss or alteration.
- Blast radius exceeds approved bounds.
- No monitor or rollback mechanism is available.
- Fault injection fails to disengage cleanly.
- Error rates, latency, saturation, or backlogs exceed stop thresholds.
- In-flight transaction states become indeterminate.
- Credentials or certificates leak into evidence.
- Dependencies show overload caused by the test.

After stopping, record the state and switch to recovery procedures; never keep injecting faults just to "finish the test."

## 20. Metrics, Logs, and Traces to Observe

Telemetry must distinguish slow startups, incomplete shutdowns, broken reconnects, and overloaded dependencies.

### Process/Lifecycle Metrics

- Process start and restart counts.
- Startup duration and time-to-ready.
- Readiness/liveness transitions.
- Shutdown duration and timeout counts.
- Graceful termination successes/failures.
- Crash/OOM/exit reasons.
- Available/unavailable replica counts.

### Request/Job Metrics

- Request rate, error rate, and latency percentiles.
- In-flight requests and requests rejected during drain.
- Job durations, active jobs, checkpoints, and retries.
- Consumer lag, oldest message age, redeliveries, and DLQ.
- Duplicate/idempotency conflict counts.
- Accepted/completed/failed/pending operation counts.

### Connection/Dependency Metrics

- Connect attempts, failures, and durations.
- DNS lookup duration/failures.
- TLS handshake failures.
- Active/idle/pending pool connections.
- Connection creation/close rates.
- Timeouts, resets, refusals, and retry counts.
- Circuit breaker states.
- Dependency latency, quota responses, and saturation.
- Reconnect bursts and recovery durations.

### Logging/Tracing

Log lifecycle events with service, instance, version, environment, reason, and correlation ID. Traces should link pre- and post-reconnect requests where possible. Never log credentials, raw tokens, private keys, or sensitive payloads. Use structured fields and redaction.

### Essential Alerts

- Startup exceeding budget or crash loops.
- Readiness flapping.
- Shutdown timeouts or forced kills.
- Abnormal restart rate spikes.
- Connection pool exhaustion.
- Rising dependency timeouts/resets.
- Reconnect rates or retry budgets exceeding thresholds.
- Queue lag/oldest age climbing post-restart.
- Synthetic transactions failing post-recovery.
- Data reconciliation mismatches.

Alerts should link runbooks and owners. Do not page on single handled connection resets if they are expected noise; alert on severity and impact trends.

## 21. Defining Pass/Fail Criteria

Define criteria prior to execution and align them with service tiers/SLOs.

### Startup

- Process starts within budget.
- Critical configs/secrets/dependencies verified.
- Readiness does not flip prematurely.
- Synthetic transactions succeed after readiness.
- No crash loops or retry storms.

### Shutdown

- Stops receiving new traffic/jobs at the right time.
- In-flight operations finish, checkpoint, or return safe errors.
- No acks/commits prior to durability requirements.
- Process exits within deadline.
- Resources are closed or released.

### Restart

- Minimum capacity maintained per design.
- New instances achieve readiness before taking traffic.
- No lost or duplicate operations beyond allowed semantics.
- Consumer/lease/leader state stabilizes.
- SLIs recover within target duration.

### Connection Loss/Recovery

- Failures detected promptly.
- Timeouts, retries, and backoffs are bounded.
- Unknown outcomes handled via idempotency/reconciliation.
- Reconnects do not cause overload.
- Service returns healthy and business transactions succeed.
- No lingering abnormal connection/queue backlogs.

### Conclusion Statuses

- **PASS:** all critical objectives met with evidence.
- **PASS WITH ACTIONS:** minor gaps remain with owners and deadlines, without compromising safety or critical capabilities.
- **FAIL:** data loss, unintended duplicate side effects, unsafe operations, or failure to recover within criteria.
- **BLOCKED/NOT VERIFIED:** insufficient environment, dependency, or test tooling to conclude.

Never convert BLOCKED to PASS, and never lower criteria after observing failures without an approved change decision.

## 22. Example: API Service Restart During Database Connection Loss

An Order API runs three replicas. During a database failover, one replica is actively processing an order-creation request while two others continue serving traffic. The scenario tests connection resets and a single-instance restart within the same test window.

### Initial State

- Three replicas Ready.
- Database healthy.
- Synthetic order transaction succeeds.
- Request rate, latency, error rate, and pool usage at baseline.
- Test data uses dedicated idempotency keys and transaction references.

### Sequence

1. Fault injector resets connections from one replica to the database.
2. In-flight request hits a timeout; client does not know if the transaction committed.
3. Application logs the operation ID and queries state before deciding to retry.
4. Replica readiness transitions per policy; load balancer stops routing new requests if the instance cannot serve.
5. Operator restarts the replica per runbook.
6. New replica starts, checks configs/secrets, builds a fresh pool, and turns Ready only after valid DB connectivity.
7. Synthetic request is retried using the same idempotency key.
8. Team verifies only one order record exists and payment/order states are consistent.
9. Monitor connection creation rate, DB load, latency, and error rate.
10. Fault injection is removed and all three replicas return to Ready.

### Evaluation Criteria

- No duplicate orders created.
- No committed transactions lost.
- Requests do not hang indefinitely.
- Connection pool evicts broken connections.
- Restart does not cause all replicas to lose readiness simultaneously.
- Database avoids reconnect storms.
- Synthetic order flow succeeds.
- Timeline, operation IDs, and metrics are saved as evidence.

If the app restarts cleanly yet creates two orders for one idempotency key, the test still FAILS on business correctness.

## 23. Example: Worker Stop and Restart While Processing Messages

A consumer worker processes shipment status update messages. During a rollout, the orchestrator sends a shutdown signal while the worker is mid-message.

### Behaviors to Verify

1. Worker stops polling new messages.
2. Current message finishes through its transaction boundary.
3. Side effects are committed or checkpointed.
4. Ack/offset is committed only after state is durable.
5. Worker closes connections and exits within the termination deadline.
6. Replacement worker joins the consumer group.
7. If unacked, broker redelivers per semantics.
8. Consumer idempotency/deduplication prevents duplicate side effects.
9. Lag and oldest message age decline post-restart.
10. A test shipment reaches the right final state with exactly one valid transition.

### Additional Branches

- Process killed before commit.
- Process killed after commit but before ack.
- Consumer loses broker connection while polling.
- Rebalance occurs concurrently with shutdown.
- New worker starts while the database is not yet ready.

Each branch needs its own expected outcome. Never lump all cases under "the message gets retried."

## 24. Managing Test Risk and Safety

Lifecycle tests can drop service traffic, restart workers, reset connections, or trigger retries. Appropriate risk review is required.

Before running:

- Select environment and resource scope.
- Confirm test data and zero impact on real customers.
- Document blast radius and involved dependencies.
- Obtain approval per change policy.
- Configure stop thresholds and monitoring.
- Assign monitors and facilitators.
- Prepare rollbacks or fault-removal steps.
- Notify related teams and avoid maintenance conflicts.
- Confirm no active production incidents can be impacted.
- Identify where redacted evidence will be stored.

Controlled production tests require separate procedures, tight scope limits, canaries, and authorized approvers. Never assume an action safe in staging is permitted in production.

## 25. Gap Analysis and Corrective Actions

When tests fail, classify root causes before assigning work.

| Gap Category | Examples | Remediation Direction |
|---|---|---|
| Application lifecycle | Missing drain or misordered shutdown hooks | Fix lifecycle handling and retest |
| Probe/routing | Readiness turns true early or LB routes during drain | Adjust probes, propagation, and routing |
| Dependency | Improper timeouts/reconnects | Fix client policies, pools, and fallbacks |
| Data correctness | Retries duplicate or drop operations | Idempotency, transaction boundaries, reconciliation |
| Orchestration | Rolling restarts deplete capacity | Surge/unavailable policies, disruption budgets |
| Configuration/secret | New process loads old secrets/certificates | Fix reloads, version references, and rollouts |
| Observability | Invisible restarts, resets, or drain timeouts | Add metrics/logs/traces/alerts |
| Runbook/process | Operators lack stop conditions or recovery steps | Update runbooks and re-exercise |
| Capacity | Cold starts or reconnects cause overload | Cap concurrency, add warm-up and headroom |
| Test environment | Non-representative simulation or wrong injection scope | Fix exercise design and note limitations |

Every corrective action needs:

- Gap ID and scenario.
- Expected vs. actual with evidence.
- Severity and readiness impact.
- Root cause and contributing factors.
- Concrete action.
- One accountable owner.
- Due date and dependencies.
- Acceptance criteria.
- Retest plan and verifier.
- Status: open, in progress, blocked, ready for retest, verified, or accepted risk.

Never close an action just because code merged or config deployed. Retest the failed outcome and verify related regressions.

## 26. Operational Runbooks for Startup, Shutdown, Restart, and Connection Loss

Runbooks must specify applicability, required permissions, targets, step-by-step actions, expected outcomes, and stop conditions.

### Startup Failure

- Identify instance, version, environment, and exit reason.
- Check startup logs, configs, secrets, certificates, and dependencies.
- Distinguish fail-fast from temporary dependency unavailability.
- Check restart loops, resource pressure, and probes.
- Do not increase retries or keep restarting if a dependency is overloaded.
- Escalate to the proper owner and save evidence.

### Incomplete Shutdown

- Determine whether the process is draining or hung.
- Inspect in-flight requests/jobs, threads, connections, and deadlines.
- Decide whether to wait per policy or terminate.
- Do not force kill before assessing data-loss risk, unless under approved emergency conditions.
- Record job/message states and reconcile if needed.

### Unrecovered Restart

- Check readiness and routing.
- Check new versions/configs/secrets.
- Compare dependency connections and pools.
- Inspect crash loops, OOMs, and startup timeouts.
- Roll back or restore per release procedures if the new build is faulty.
- Verify business flows after recovery.

### Connection Loss

- Pinpoint the failing layer: DNS, TCP, TLS, protocol, or dependency application.
- Check timeouts, resets, pool exhaustion, and retry budgets.
- Check provider status and network paths.
- Engage degraded mode/fallback per runbook.
- Prevent reconnect storms and retry amplification.
- Once connectivity returns, reconcile operations with indeterminate outcomes.
- Verify SLIs and business transactions before closing the incident.

## 27. Evidence Required in Operational Readiness Review

ORR must confirm the service can start, stop, restart, and recover connections under representative conditions.

| Evidence Group | Contents | Review Question |
|---|---|---|
| Lifecycle design | Startup sequence, readiness/liveness, shutdown order, and timeouts | Are states and transitions clear? |
| Startup tests | Cold/warm starts, init failures, and time-to-ready | Do instances take traffic only when ready? |
| Shutdown tests | Drain, in-flight requests/jobs, acks/commits, and termination deadlines | Does it exit safely without losing work? |
| Restart tests | Single instance, rolling restart, crash recovery, and capacity | Do restarts preserve availability and state accuracy? |
| Network/dependency tests | Timeouts, resets, DNS, TLS, partitions, and provider outages | Does the service detect and handle all connection-loss modes? |
| Recovery behavior | Retries, backoff, reconnects, circuit breakers, and fallbacks | Is recovery bounded and overload-safe? |
| Data integrity | Idempotency, transactions, queues, checkpoints, and reconciliation | Are there lost or duplicate side effects? |
| Observability | Lifecycle metrics, connection telemetry, logs, traces, and alerts | Can operators see states and root causes? |
| Runbooks | Startup/shutdown/restart/connection-loss steps and stop conditions | Can on-call operate and escalate safely? |
| Capacity | Headroom, pools, threads, queues, and reconnect bursts | Can the system sustain lifecycle transitions? |
| Exercise records | Scenarios, timestamps, environments, owners, and actual outcomes | Are results reproducible and auditable? |
| Corrective actions | Gaps, severities, owners, deadlines, acceptance, and retests | Have critical gaps been fixed and verified? |
| Residual risks | Untested items, environment diffs, and approved exceptions | Does the readiness decision reflect evidence limits? |

Evidence may include test plans, deployment/termination events, probe histories, dashboards, traces, broker/DB audits, reconciliation reports, runbooks, change records, and retest reports. Never put secrets, private keys, or real customer data into ORR packs.

### Pre-Go-Live Review Questions

- Does the startup sequence specify mandatory dependencies, timeouts, and fail-fast/degraded policies?
- Do liveness, startup, and readiness probes have distinct purposes and get tested?
- Is traffic blocked until instances are genuinely ready?
- Does shutdown stop accepting new requests/jobs before draining?
- Are application timeouts compatible with orchestrator termination deadlines?
- Do in-flight requests/jobs have clear completion, checkpoint, retry, and ack semantics?
- Were abrupt crashes/kills tested in addition to graceful shutdown?
- Do single and rolling restarts preserve minimum capacity?
- Did connection-loss tests cover connect timeouts, read timeouts, resets, DNS, and TLS failures?
- Do retries/reconnects use bounded attempts, backoff, jitter, deadlines, and budgets?
- Do indeterminate-outcome requests have idempotency or reconciliation?
- Did database/broker/worker recovery check data integrity and duplicate side effects?
- Do connection pools and reconnects avoid load spikes when dependencies recover?
- Do telemetry and alerts reveal startup, shutdown, restart, and connection recovery?
- Do runbooks cover owners, permissions, stop conditions, escalation, and post-checks?
- Does test evidence state environments, versions, limitations, and unverified items?
- Do Critical/High gaps have owners, deadlines, acceptance criteria, and retests?

## 28. Common Pitfalls

- **Checking only process alive:** misses unready states and broken business flows.
- **Coupling liveness to dependency health:** database outages cause orchestrators to restart all instances.
- **Enabling readiness too early:** routes traffic to uninitialized instances.
- **Sending shutdown signals and merely waiting:** fails to confirm requests/jobs drained and state persisted.
- **Acking messages before commit:** crashes lose work.
- **Testing only graceful shutdown:** misses crashes, OOMs, and abrupt kills.
- **Restarting all replicas simultaneously:** drops capacity and causes outages.
- **Infinite retries when dependencies are down:** amplifies load and prolongs outages.
- **Thundering-herd reconnects post-network recovery:** causes connection storms.
- **Assuming timeouts mean unprocessed requests:** retries duplicate transactions.
- **Testing only total endpoint shutdown:** misses latency, packet loss, stale DNS, and TLS failures.
- **Increasing pool sizes to fix pool exhaustion:** can overload the database further.
- **Checking only HTTP 200:** does not prove business transaction accuracy.
- **Skipping infrequently scheduled workers:** stale credentials or broken connections go unnoticed.
- **Skipping post-restart data reconciliation:** lost or duplicated work goes undetected.
- **Closing tests when dashboards turn green:** misses recovery completion and business invariants.
- **Omitting environment limitations:** stretches conclusions beyond what was actually tested.

## 29. Pre-Go-Live Lifecycle Testing Checklist

1. Are the service, version, environment, dependencies, and test owner identified?
2. Does startup validate configs, secrets, certificates, schemas, and mandatory dependencies?
3. Are liveness, startup probes, and readiness separated and validated?
4. Is traffic blocked until instances achieve readiness?
5. Are there separate scenarios for cold starts, warm restarts, and dependency-not-ready?
6. Does shutdown stop new work, drain requests/jobs, and exit within deadlines?
7. Are request, job, load balancer, and orchestrator timeouts compatible?
8. Are both graceful shutdown and abrupt termination tested?
9. Are single restarts, rolling restarts, and crash loops verified?
10. Is connection loss tested across databases, brokers, caches, and external APIs for relevant failure modes?
11. Are DNS, TLS/mTLS, timeouts, resets, latency, and partial network failures covered?
12. Do retries/reconnects have bounded attempts, exponential backoff, jitter, and retry budgets?
13. Do in-flight operations have proper idempotency, checkpoints, acks/commits, and reconciliation?
14. Are queues, transactions, and business invariants verified post-recovery?
15. Do reconnects and backlog drains cap concurrency to prevent dependency overload?
16. Can metrics, logs, traces, and alerts show lifecycle transitions and recovery failures?
17. Do runbooks specify permissions, owners, pre-checks, stop conditions, escalation, and post-checks?
18. Do tests have safe environments, data, blast radius, approvals, and rollbacks?
19. Do results include expected/actual outcomes, timestamps, evidence, and unverified limits?
20. Do corrective actions have owners, deadlines, acceptance criteria, and retest evidence?
21. Does the ORR decision reflect open gaps and the true extent of validation?

Testing startup, shutdown, restart, and connection loss proves a service behaves safely during error-prone state transitions. When readiness is verified separately from liveness, shutdown drains honor transaction boundaries, restarts neither drop nor duplicate work, reconnects are bounded, and business flows are verified post-recovery, the organization holds real evidence to judge production operational readiness.
