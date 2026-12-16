# Designing Reliability, Disruption, and Recovery Scenarios

System reliability is demonstrated by performing functions accurately under expected operating conditions and continuing service or recovering cleanly when incidents strike. A system may run smoothly when all services are healthy yet still fail when a database loses connectivity, an availability zone drops, a queue builds a backlog, a process restarts mid-transaction, or data must be restored from backup.

Reliability test design must turn non-functional commitments into executable, measurable scenarios. Tests must specify which fault is simulated, how the system is expected to react, which data must be preserved, which services may degrade, how recovery time is measured, and what evidence proves the system has returned to a safe state.

This lesson focuses on designing reliability, disruption, and recovery scenarios. Topics include measurable requirements, failure and impact analysis, fault injection, backup and restore, failover, retries, idempotency, graceful degradation, post-recovery data verification, RTO/RPO targets, observability, and acceptance criteria.

## 1. Reliability in Non-Functional Testing

Reliability is a system's ability to perform required functions correctly over a specified duration and under defined operating conditions. Reliability testing examines both normal operation and how the system detects, isolates, handles, and recovers from faults.

A reliable system must:

- Perform functions correctly under committed conditions.
- Detect faults and report meaningful statuses.
- Limit blast radius when a component fails.
- Protect data against loss, duplication, or corruption.
- Maintain critical functions with controlled degradation when feasible.
- Restore service within agreed time targets.
- Restore data to a point matching permitted data-loss bounds.
- Enable operators to diagnose causes and verify recovery state.

### 1.1. Distinguishing Reliability, Availability, and Resilience

Three related concepts describe different aspects:

| Concept | Meaning | Test Question |
|---|---|---|
| Reliability | Ability to operate correctly over defined time and conditions | During the run, does the system operate correctly without exceeding allowed error bounds? |
| Availability | Ability of a service to be ready when requested | Can users use the function during the committed timeframe? |
| Resilience | Ability to withstand faults, adapt, and recover | When a component fails, does the system contain impact and continue or recover safely? |
| Recoverability | Ability to return service and data to proper operating state | Can recovery meet time and data targets? |

A service can have high availability over a short window while suffering severe data corruption. Conversely, a component may become temporarily unavailable while the overall system sustains core functions via failover or degraded mode.

Never use a single metric to represent all dimensions of reliability.

### 1.2. Distinguishing Fault, Error, Failure, and Interruption

- **Fault:** underlying cause or defective state inside a component, e.g., full disk or misconfiguration.
- **Error:** incorrect internal state, e.g., in-memory data diverging from committed data.
- **Failure:** system fails to deliver required behavior, e.g., requests return errors or data is lost.
- **Interruption:** interval during which a service or function is disrupted.
- **Recovery:** process of returning service, data, and dependencies to acceptable operating state.

A fault does not always produce a visible failure. For instance, one node may crash while the load balancer routes traffic to healthy nodes. Tests must verify both fault containment and correct user-facing behavior.

## 2. Turning Reliability Requirements into Test Criteria

Non-functional requirements need conditions, measures, and acceptance thresholds. A statement like "the system must be stable" is insufficient to build test cases.

A requirement can specify:

- In-scope functions or components.
- Load and environmental conditions.
- Type of incident or disruption.
- Behavior to maintain.
- Permitted degradation level.
- Detection and recovery times.
- Maximum data loss.
- Recovery confirmation conditions.
- Measurement sources and evidence collection.

### 2.1. Testable Requirement Example

Vague requirement:

> The system must recover quickly when the database fails.

More testable requirement:

> When the primary database cannot serve write queries, the system must detect the failure, switch to a standby node per configured policy, preserve consistency of committed transactions, and restore write capability within the approved RTO target. Unconfirmed transactions must have queryable statuses and must not be recorded twice when clients retry.

From this requirement, tests can be derived for:

- Detecting database disconnection.
- Failover.
- Write outage duration.
- Transaction integrity.
- Status of in-flight requests.
- Retries after service returns.
- RTO evidence.

### 2.2. Distinguishing SLI, SLO, and SLA

Measurement concepts commonly used to define targets:

- **SLI (Service Level Indicator):** actual measured metric, e.g., successful request ratio or latency.
- **SLO (Service Level Objective):** internal target for an SLI over a defined window.
- **SLA (Service Level Agreement):** service commitment to customers or users, potentially with remedies if missed.

Tests must clarify which metric is being verified and its formula. For example, availability may be computed by successful requests, service uptime, or synthetic probes. Never invent a formula when a contract already defines one.

### 2.3. Writing Measurable Acceptance Criteria

| Component | Example Criterion |
|---|---|
| Scope | Order creation and status query APIs |
| Condition | Steady load per approved profile |
| Fault | One application instance terminated |
| Behavior | New requests handled by healthy instances |
| Data | Zero loss of committed orders |
| Duration | Outage duration within approved threshold |
| Evidence | Request traces, health checks, database records, and metrics |
| Exit condition | Service stable after failover and backlog drained |

Exact numbers must come from project requirements. Never impose one generic threshold across all systems.

## 3. Risk Analysis and Blast Radius

You cannot test every fault in every component at every moment. Prioritize scenarios by likelihood, impact, and detectability.

### 3.1. Identifying Critical Assets and Functions

List:

- Essential user functions.
- High-value data.
- Transactions requiring atomicity.
- External dependencies.
- Single points of failure.
- Stateful components or local state.
- Recovery paths and operational permissions.
- Systems requiring resynchronization after reconnection.

Example for a learning platform:

- Login and authentication.
- Course enrollment.
- Learning progress tracking.
- Payments.
- Assessment result persistence.
- Sending notifications.
- Reporting and exports.

Payments and assessment grading may need stronger data protection than read-only views that can simply reload.

### 3.2. Mapping Dependencies

A function may rely on multiple components:

~~~text
Client
  |
  v
API Gateway
  |
  +------> Identity Service
  |
  +------> Application Service
               |
               +------> Database
               |
               +------> Message Broker
               |
               +------> Payment Provider
               |
               +------> Object Storage
~~~

When a dependency fails, determine:

- Which functions are affected?
- Is there an alternative path?
- Can in-flight requests continue?
- Is already-written data safe?
- Can the system return controlled errors?
- Can it recover automatically or does it need intervention?

### 3.3. Prioritizing by Risk

Evaluate each scenario by:

- Severity if it occurs.
- Likelihood of occurrence.
- Detectability.
- Scope of affected users or data.
- Recovery time and cost.
- Potential for cascading failures.

| Risk | Impact | Test Priority |
|---|---|---|
| Database disconnects | Cannot read/write data | High |
| Payment provider times out after receiving transaction | Payment may enter ambiguous state | High |
| Message broker stops accepting messages | Backlog grows, delayed processing | High |
| One worker stops | Can retry or redistribute | Medium to High |
| Cache lost | Increased DB load, data re-read | Depends on cache reliance |
| Notification service fails | Notifications delayed while core business proceeds | Per product requirements |
| One logging node fails | Reduced diagnostic visibility | Per operational requirements |

This priority table is illustrative. Teams must base ratings on actual architecture, data, and business impact.

## 4. Modeling the Incident Lifecycle

A reliability scenario should cover before, during, and after the incident.

Phases to use:

1. **Healthy:** system operates normally.
2. **Fault introduced:** a component or connection fails.
3. **Detection:** health check, timeout, or monitor detects it.
4. **Containment:** isolate faulty component, cap retries, or shift traffic.
5. **Degraded operation:** system continues permitted functions.
6. **Recovery:** component is restored or replaced.
7. **Reconciliation:** synchronize data, drain backlog, and check discrepancies.
8. **Stable:** system returns to normal operating state.

Not every incident passes through every phase. One fault may fail over immediately; another may require backup restoration and data verification.

### 4.1. Each Phase Needs an Oracle

| Phase | What to Verify |
|---|---|
| Healthy | Baseline metrics and initial data are valid |
| Fault introduced | Fault applies strictly within intended scope |
| Detection | System detects within threshold |
| Containment | Failure does not spread to independent components |
| Degraded | Critical functions still obey contract |
| Recovery | Component resumes operation |
| Reconciliation | Data and backlog synchronize accurately |
| Stable | Metrics, error rates, and invariants return within thresholds |

Checking only the final state can miss excessively long outages or data corruption occurring mid-recovery.

### 4.2. Recording Timestamps

Record milestones:

- T0: fault start time.
- T1: system detection time.
- T2: failover or containment start time.
- T3: critical function restoration time.
- T4: data reconciliation time.
- T5: system stabilization time.

Milestones must share a clock source or use known synchronization tolerances. Do not subtract unsynchronized timestamps across machines to claim exact recovery times.

## 5. Designing a Disruption Scenario Matrix

A matrix helps cover multiple fault classes and expected system reactions.

| Category | Fault or Disruption | Behavior to Verify |
|---|---|---|
| Process | Process crashes abruptly | Restart and recover in-flight requests |
| Host | Server or container lost | Scheduler or load balancer shifts traffic |
| Network | Disconnection or packet loss | Timeouts, retries, and request status |
| Database | Primary unresponsive | Failover, transactions, and data |
| Storage | Slow or unwritable storage | Backpressure, controlled errors, and recovery |
| Broker | Queue refuses or stops delivering messages | Backlog, retries, and zero message loss |
| Dependency | External API times out | Circuit breaker and degraded mode |
| Capacity | CPU, memory, or disk exhausted | Impact containment and alerting |
| Configuration | Bad or expired config | Detection and config rollback |
| Deployment | New release fails startup | Rollback or traffic shift |
| Region | Region unavailable | Regional failover and consistency |
| Data | Corrupted or missing records | Detection, isolation, and recovery |

Do not combine multiple simultaneous faults into a single test before understanding individual causes and oracles. Start with single faults, then test high-risk interacting faults.

## 6. Fault Injection Testing

Fault injection deliberately introduces a defect or adverse condition to observe system behavior. It can occur at application, network, database, storage, container, or dependency layers.

Example injectable faults:

- Dependency request times out.
- Database connection drops.
- Worker crashes before acknowledging a message.
- Response lost after server commit.
- Disk returns write errors.
- Replica lags behind.
- Node removed from load balancer.
- New config fails health checks.

### 6.1. Defining a Hypothesis Before Injecting Faults

An experiment must state:

- Fault-tolerance hypothesis.
- Affected component.
- User or data scope.
- Initial conditions.
- Fault injected and timing.
- Expected behavior.
- Monitored metrics.
- Stop conditions.
- Environment cleanup plan.
- Evidence to collect.

Example:

**Hypothesis:** When an application instance terminates, new requests route to healthy instances; already-committed requests are never executed twice.

**Fault:** Stop one instance in a test environment under representative load.

**Oracle:** Zero loss of confirmed records; zero duplicates; error rate and outage duration remain within defined thresholds.

### 6.2. Verifying Fault Scope

After injecting the fault, verify:

- The target component actually failed.
- Out-of-scope components remain healthy.
- Shared environments were not accidentally damaged.
- The fault is logged with an ID or timestamp.
- The fault can be halted and reverted as planned.

If the fault never took effect, a passing test proves nothing about fault tolerance.

### 6.3. Fault Injection Is Not Random Destruction

Experiments need explicit scope, bounds, and stop rules. Begin in isolated or staging environments. Run in production only under approved procedures with bounded blast radius, live monitoring, and emergency kill switches.

Never inject uncontrolled faults into shared systems or real user data just to see what happens.

## 7. Testing Restarts and Crash Recovery

Processes can stop due to crashes, deployments, automatic restarts, or OS kills. Verify the system recovers cleanly upon restart.

### 7.1. Critical Stopping Points

For a multi-step workflow, simulate stops:

- Before receiving the request.
- After receiving the request but before writing data.
- Inside the transaction before commit.
- After commit but before returning the response.
- After writing data but before acknowledging the message.
- After updating a checkpoint but before finishing the batch.
- While flushing buffers or writing files.
- While the process drains requests during shutdown.

Each stopping point can produce a different state.

### 7.2. Post-Restart Conditions

- Service starts and passes health checks.
- Dependency connections re-establish.
- Committed requests do not execute a second time.
- Uncommitted requests resolve per contract.
- Unacknowledged messages redeliver or recover.
- Checkpoints do not skip unprocessed items.
- Caches or local states rebuild accurately.
- No hanging transactions or locks persist outside policy.
- Logs and metrics confirm recovery.

### 7.3. Graceful Shutdown vs. Abrupt Termination

Graceful shutdown typically stops accepting new work, completes or cancels in-flight work per policy, closes connections, and frees resources.

Abrupt termination gets no cleanup chance. Tests must cover both:

| Scenario | Expectation |
|---|---|
| Graceful shutdown under idle load | Clean exit, restarts cleanly |
| Graceful shutdown with in-flight requests | Requests finish or return deterministic status |
| Abrupt termination before commit | No partial data persisted |
| Abrupt termination after commit | Retries produce no duplicate effects |
| Restart with existing backlog | Messages continue processing accurately |
| Repeated consecutive restarts | No checkpoint corruption or escalating errors |

Never assume cleanup handlers always execute when a process is killed.

## 8. Testing Disconnections and Network Faults

Network failures take many forms:

- Connection refused.
- Connection reset.
- Timeouts.
- Packet loss.
- High latency.
- Unresolvable DNS.
- Asymmetric one-way packet drops.
- Flapping connections.
- Reconnected links where stale sessions fail.

### 8.1. Distinguishing Failures Before vs. After Server Processing

Clients can time out before the server receives the request, during processing, or after the server commits. Each case carries different consequences.

Tests should inspect:

- Did the request reach the server?
- Did the server begin processing?
- Did the transaction commit?
- Did the client receive the response?
- Do retries reuse the same request ID or idempotency key?
- Can results be queried via a status API?

A network error does not prove a business operation did not happen.

### 8.2. Connection Recovery

Once the network returns:

- Connection pools evict broken connections.
- Clients open fresh connections.
- DNS or service discovery updates per policy.
- Request retries remain bounded.
- Non-idempotent operations are not blindly re-sent without checking state.
- Queues and backlogs drain at a safe pace.
- Error rates return to normal levels.

### 8.3. Testing Timeouts

Timeouts must fit each dependency and operation type. Overly long timeouts hold resources and exhaust pools; overly short timeouts trigger unnecessary retries.

Tests should verify:

- Timeouts enforce at the right layers.
- Expired requests terminate or transition state per contract.
- Resources are released.
- Retries do not trigger request storms.
- Total user wait time stays within goals.
- Timeouts are never confused with guaranteed non-commits.

## 9. Testing Database Failover and Transaction Integrity

Databases typically hold high-value state. Failover must restore read/write access without diverging data or confirming non-durable transactions.

### 9.1. Scenarios to Test

- Primary loses connectivity.
- Primary crashes abruptly.
- Replica lags behind.
- Replica stops receiving new logs.
- Failover occurs mid-transaction.
- Clients still hold stale connection pools.
- Former primary rejoins after new primary promotion.
- Risk of two nodes accepting writes concurrently (split brain).

### 9.2. Outcomes to Verify

- Standby node promoted per policy.
- Only one valid writer is accepted.
- Committed transactions are not lost beyond RPO.
- Unconfirmed transactions reach deterministic or queryable states.
- Unique constraints and foreign keys hold.
- No transaction applies twice.
- Connection pools reconnect to the right node.
- Application resumes service within RTO.

### 9.3. Split Brain and Fencing

Split brain occurs when multiple nodes believe they are primary or accept writes simultaneously, creating two conflicting data histories.

Tests must verify quorums, leases, fencing tokens, or equivalent safeguards prevent old writers from continuing writes post-failover. Verifying the new node accepts writes is not enough; verify the old node cannot fork data history.

### 9.4. Checking In-Flight Transactions

For payments or registrations:

- If commit succeeded, data survives failover.
- If rolled back, no partial side effects remain.
- If client missed the response, status remains queryable.
- Retrying with the same idempotency key creates no second transaction.
- Ledgers or audit tables match business state.

## 10. Backup, Restore, and Point-in-Time Recovery

Backups have value only when restorable and when restored data meets requirements. An existing backup file or green backup job does not prove restore works.

### 10.1. Backup Types

Depending on the system, backups may include:

- Full backups.
- Incremental backups.
- Differential backups.
- Volume or database snapshots.
- Transaction log backups.
- Application-level data exports.
- Cross-region replication.

Each type differs in restore steps, duration, and recovery points. Tests must match the actual strategy used.

### 10.2. Testing Restorability

A restore test should verify:

- Backup comes from the right source and version.
- Files or snapshots are readable.
- Encryption and access permissions work.
- Decryption keys are accessible per procedure.
- Restore finishes within target time.
- Schema and data are consistent.
- Indexes, constraints, and relations are intact.
- Application connects and performs reads/writes.
- Recovery evidence is retained.

### 10.3. Point-in-Time Recovery

Point-in-time recovery (PITR) restores data to a chosen timestamp within valid logs and backups.

Tests must verify:

- Target timestamp can be selected.
- Data prior to that timestamp is restored.
- Transactions after that timestamp do not appear in restored state.
- Committed transactions before that timestamp are not missing.
- Timezone and timestamp precision are handled properly.
- Steps to reopen writes and switch traffic follow runbooks.

For instance, if an accidental deletion occurred at time T, PITR tests must prove restoration right before T within the platform's supported granularity. Never assume millisecond precision if the tool supports coarser granularity.

### 10.4. Application-Consistent Backups

Backing up individual databases or files independently may not yield a consistent global state when related data spans multiple stores.

Verify:

- Are snapshots transactionally synchronized?
- Do files and databases share the same point in time?
- How are queued messages handled?
- Does object storage use versioning or manifests?
- Must writes pause or checkpoints be taken before backup?

Restore tests must verify cross-system relationships, not just isolated components.

## 11. RTO and RPO in Test Design

RTO and RPO are distinct recovery objectives:

- **RTO (Recovery Time Objective):** maximum acceptable time to restore a service or function.
- **RPO (Recovery Point Objective):** maximum tolerable data loss, typically expressed as a time span prior to the incident.

RTO measures how long service cannot perform its defined function; RPO measures the recoverable data point. A system can meet RTO while missing RPO, or vice versa.

### 11.1. Defining How to Measure RTO

Specify:

- Whether timing starts at fault onset, detection, or service unavailability.
- Whether timing ends at green health checks or real business transactions succeeding.
- Which functions count as recovered.
- Whether reconciliation and backlog drain times are included.
- Whether partial recovery counts as recovered.

A practical definition typically ends when critical functions succeed per contract and the system meets defined stability thresholds—not merely when a process boots.

### 11.2. Defining How to Measure RPO

Clarify:

- Last confirmed durable data milestone.
- Incident timestamp.
- Timestamp or transaction sequence source.
- Whether requests that received commit confirmation must be strictly preserved.
- How in-flight requests are classified.
- Whether data generated in secondary systems is included.

If a request received commit confirmation, contracts may forbid losing that record even if overall RPO allows losing a brief window of recent unconfirmed data. Document exceptions and durability rules explicitly.

### 11.3. RTO/RPO Evaluation Example

Suppose approved requirements specify:

- Order writes must recover within specified max RTO.
- Transaction data loss must not exceed specified RPO.
- Every order returning a success response must survive recovery.

In the test:

1. Record transaction timestamps and sequences.
2. Inject fault.
3. Record when writes stop serving.
4. Execute failover or restore.
5. Send business probes.
6. Record when probes succeed stably.
7. Reconcile transactions before and after the recovery point.
8. Compute RTO and any lost data interval.
9. Compare against approved targets.

Never treat illustrative numbers from examples as default thresholds for other systems.

## 12. Retries, Backoff, and Circuit Breakers

Retries help ride out transient errors, yet unbounded retries can overload an already struggling system.

### 12.1. Controlled Retries

Tests must verify:

- Only errors classified as transient are retried.
- Maximum retry counts are obeyed.
- Appropriate backoff is applied.
- Jitter is included if designed to avoid synchronized client retries.
- Non-idempotent requests are never blindly resent.
- Total retry duration stays bounded.
- Final errors return or route to next handling step per contract.

### 12.2. Exponential Backoff

A policy may increase wait time after each retry:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n)
\]

Jitter may be added to spread retry timing. Exact formulas and caps must match system configuration.

Tests should verify trends and time bounds, avoiding brittle exact-millisecond assertions where schedulers or networks introduce variance.

### 12.3. Circuit Breakers

A circuit breaker transitions across states:

- Closed: requests flow to the dependency.
- Open: requests fail fast when the dependency repeatedly errors.
- Half-open: allows limited probes to test recovery.

Tests must verify:

- Trip thresholds are enforced.
- When open, requests execute fallback or controlled errors.
- No heavy traffic hits the failing dependency.
- After wait intervals, probes are bounded.
- Circuit closes once dependency recovers.
- A failed probe does not mis-transition state.
- Metrics and logs reflect circuit state.

### 12.4. Avoiding Retry Storms

A retry storm happens when many clients retry simultaneously, further crushing a dependency. Check:

- Request volume hitting the dependency during faults.
- Effect of backoff and jitter.
- System-wide retry budgets.
- Queues and connection pools.
- Recovery once the dependency returns.
- Backlogs remain within processing capacity.

## 13. Graceful Degradation and Fallbacks

Graceful degradation maintains core functions when part of the system is unavailable by reducing or pausing non-essential functions per contract.

Examples:

- When recommendations fail, users still browse course lists.
- When notifications fail, enrollments still save and notifications queue.
- When analytics is down, primary transactions still complete.
- When cache drops, the system reads the database under load limits or protection mode.
- When search fails, users access content via basic categories.

### 13.1. Identifying Core vs. Auxiliary Functions

| Function | When Dependency Fails | Behavior to Verify |
|---|---|---|
| Login | Identity provider fails | Clear error or approved fallback mechanism |
| Course enrollment | Notification fails | Enrollment succeeds; notification queues for later |
| Payment | Provider state unknown | Never falsely confirm; allow lookup or reconciliation |
| Recommendations | Recommendation service fails | Hide widget or show fallback |
| Reporting | Analytics fails | Show unavailable notice; do not block data writes |
| Search | Search index fails | Use fallback if contract permits |

Never let degraded mode bypass security or data integrity rules. For example, if the identity provider fails, never auto-admit unauthenticated users.

### 13.2. Testing Fallbacks

Fallbacks need explicit oracles:

- Is fallback content valid?
- Is stale or unrefreshed data clearly indicated?
- Are disabled capabilities clearly communicated?
- Does cached fallback avoid exposing sensitive data?
- Can the system return to full functionality once the dependency recovers?

### 13.3. Testing Post-Degraded Recovery

Once the dependency returns:

- New requests follow normal paths.
- Queues or backlogs process properly.
- Fallback data does not overwrite accurate primary data.
- Caches refresh per policy.
- No unintended side effects replay.
- Degraded-mode metrics return to normal.

## 14. Bulkheads and Fault Isolation

Bulkheads partition resources into independent pools so overload or failure in one area does not topple the whole system.

Examples:

- Separate connection pools for payments and reporting.
- Separate thread pools for background tasks.
- Per-dependency concurrency limits.
- Separate queues for notifications and transactions.
- Per-tenant or per-request-group quotas.

### 14.1. Test Scenarios

- One slow dependency exhausts its own pool.
- One tenant generates massive traffic.
- One queue builds a huge backlog.
- A background worker hangs.
- Reporting queries consume heavy CPU.
- One request group exhausts its quota.

### 14.2. Expected Results

- Critical tasks still retain resources.
- Faults do not bleed into independent pools.
- Throttled requests receive clear responses.
- Other tenants or functions suffer no starvation.
- When load subsides, resources free up and the system recovers.

Tests must specify which bounds are committed. Do not inspect only the failing request—observe independent functions too.

## 15. Testing Storage and Resource Capacity

Storage can fill up, slow down, go read-only, or disconnect. CPU and memory can exhaust, rendering the system unresponsive even while dependencies remain healthy.

### 15.1. Disk and Object Storage

Scenarios to consider:

- Unable to write files.
- Slow file reads.
- Object storage timeouts.
- Upload finishes yet response drops.
- Temp files left after a crash.
- Capacity hits warning thresholds.
- Write permissions change.
- File checksum mismatches.

Tests must verify:

- Incomplete uploads are never published as complete files.
- Upload retries do not create duplicate objects outside policy.
- Temp files are cleaned up or resumable.
- Checksums and metadata match.
- Capacity alerts fire.
- Service never overwrites valid files with corrupted ones.

### 15.2. CPU and Memory Pressure

Simulate controlled CPU or memory load in test environments. Verify:

- Health checks reflect actual state.
- Timeouts and queues do not grow unboundedly.
- Memory leaks are caught in sufficiently long runs.
- Workers obey resource limits.
- OOMs or restarts lose zero committed data.
- When load drops, the system recovers without skewed manual state.

Do not track averages alone. p95/p99 latency, error rates, and recovery durations often matter more during faults.

## 16. Testing Message Brokers and Backlog Recovery

Message brokers can stop accepting publishes, stop delivering messages, or slow down. Upon recovery, backlogs must drain without overloading the system.

### 16.1. Scenarios

- Broker rejects publishes.
- Consumers lose connection.
- Message delivered yet worker crashes before ack.
- Broker failover.
- Partition loses leader.
- Backlog grows past threshold.
- Poison or schema-invalid messages loop on retries.
- Dead-letter queue fills up.

### 16.2. Outcomes to Verify

- Confirmed published messages are not lost per delivery guarantee.
- Unacknowledged messages redeliver per policy.
- Consumers behave idempotently.
- Committed ordering scopes hold.
- Poison messages do not block the queue forever.
- Backlog drains after broker and consumers recover.
- Drain throughput does not exhaust databases or downstream services.
- Dead letters and retries remain traceable.

### 16.3. Backlog Drain

A system may restore connectivity yet take hours to clear its backlog. Tests must measure:

- Backlogged message count.
- Post-recovery processing throughput.
- Error rate.
- Retry rate.
- End-to-end latency from publish to completion.
- Impact on databases and dependencies.

Backlog criteria must align with processing SLAs and capacity. Never scale workers infinitely to clear backlogs fast, as that can trigger secondary outages.

## 17. Testing Deployments and Version Rollbacks

New releases can break startup, introduce schema incompatibilities, or spike error rates. Application rollback must be tested alongside data compatibility.

### 17.1. Scenarios

- New version fails startup health checks.
- Subset of instances fails post-deploy.
- New schema breaks older version.
- Config or secret missing.
- Readiness probe fails.
- Code rolled back after data migrations already ran.
- Old and new versions coexist during rolling deploy.

### 17.2. Criteria

- Traffic never routes to unready instances.
- Failing instances leave the load balancer.
- Releases can halt or roll back per runbook.
- Data created by the new version remains readable by the rolled-back version if required by contract.
- Zero committed transactions lost.
- No unplanned backward-breaking migrations run.
- Versions and configurations are logged clearly.

### 17.3. Readiness and Liveness

- **Liveness:** process is alive and not deadlocked per health criteria.
- **Readiness:** instance is ready to serve traffic.
- **Startup probe:** gives the application time to boot before regular health checks evaluate it.

Tests must verify probes reflect real state. An instance with a live process that cannot yet connect to the database is not necessarily ready for traffic.

## 18. Verifying Data Integrity During and After Recovery

Restoring service while data is wrong is still a failure. Verify business states before and after incidents.

### 18.1. Data Types to Reconcile

- Confirmed records.
- In-flight records.
- Committed transactions.
- Rolled-back transactions.
- Published and acknowledged messages.
- Checkpoints and offsets.
- Parent-child relationships.
- Balances, inventory, and seat counts.
- Files and checksums.
- Audit logs and state histories.

### 18.2. Classifying Requests at Fault Time

| Request State | Expectation to Verify |
|---|---|
| Never reached server | Zero business effect |
| Received but uncommitted | Rolled back or resumed per contract |
| Committed, response succeeded | Effect must persist |
| Committed, response lost | Queryable; retry creates no duplicate |
| Rolled back | Zero partial effects |
| Ambiguous status | Reconciliation or status query mechanism exists |

### 18.3. Post-Recovery Invariants

Examples:

- Total debits and credits balance per ledger rules.
- No duplicate orders sharing an idempotency key.
- No enrollments exceeding capacity.
- No messages lost within delivery guarantees.
- All foreign references point to existing records.
- Workflow states never regress illegally.
- Post-recovery data never lets stale versions overwrite newer versions.

Never check row counts alone. A dataset can match total counts yet have wrong owners or corrupted states.

## 19. Testing Security in Recovery Scenarios

Recovery workflows often involve elevated privileges, backups, and staging artifacts. Tests must verify recovery does not weaken security.

- Only authorized roles can initiate restores or failovers.
- Backups and data copies remain encrypted per policy.
- Secrets and encryption keys remain accessible via approved procedures.
- Post-restore access permissions are never broader than before.
- Tenant boundaries stay intact.
- Logs exclude sensitive content.
- Temporary copies are cleaned up per policy.
- Audits record who executed what and the scope.
- Quarantined items stay inaccessible to unauthorized users.

A successful restore that exposes all tenants' data to everyone is a critical security defect.

## 20. Observability in Reliability Testing

Detection, containment, and recovery cannot be evaluated without observable evidence.

### 20.1. Observation Sources

- Metrics.
- Structured logs.
- Distributed traces.
- Health checks.
- Event or audit records.
- Database transaction logs.
- Queue depth and consumer lag.
- Deployment and orchestration events.
- Alert histories.

### 20.2. Useful Metrics

| Metric | Purpose |
|---|---|
| Request success/error rate | Measure user impact |
| Latency percentiles | Detect performance degradation |
| Availability | Measure readiness per definition |
| Restart count | Spot unstable processes |
| Queue depth | Track backlog |
| Consumer lag | Measure processing delay |
| Connection pool usage | Detect connection exhaustion |
| Database replication lag | Assess failover data-loss risk |
| Retry count | Spot abnormal retry spikes |
| Circuit state | Identify isolated dependencies |
| Recovery duration | Measure recovery time |
| Data reconciliation errors | Detect data discrepancies |

Metrics need clear units, labels, and formulas. Avoid high-cardinality labels or putting sensitive data into labels.

### 20.3. Testing Alerts

- Do critical faults trigger alerts?
- Do alerts fire within thresholds?
- Do alerts distinguish single-request errors from service-wide outages?
- Do alerts avoid excessive noise causing alert fatigue?
- Do alerts auto-resolve properly upon recovery?
- Are there alerts for backlogs, replication lag, or RPO risk?
- Do runbooks point to the right components and actions?

Alert tests must verify both the signal and its context, not merely that a notification arrived.

## 21. Chaos Engineering and Safety Boundaries

Chaos engineering tests hypotheses about fault tolerance by introducing controlled disruptions in production or representative environments.

A sound chaos experiment requires:

- Clear hypothesis.
- Small initial blast radius.
- Pre-experiment baseline.
- Metrics and stop conditions.
- Proper authorization.
- Recovery plan.
- Logging faults and outcomes.
- Gradual expansion only after evidence supports safety.

### 21.1. Distinguishing Chaos Experiments from Controlled Test Cases

Test cases typically define concrete data, steps, and expected results to verify a requirement. Chaos experiments can probe complex systems where not every interaction is known beforehand.

Both require evaluable oracles or hypotheses. Chaos is never an excuse for random fault injection followed by passive dashboard watching.

### 21.2. Blast Radius

Blast radius is the scope of users, data, or components affected by a fault.

It can be bounded via:

- One instance.
- One worker.
- One partition.
- One test tenant.
- One staging region.
- One mocked dependency.
- A tiny traffic slice in an approved experiment.

Expand scope only when prior runs proved safe and reliable kill switches exist.

### 21.3. Stop Conditions

Abort the experiment if:

- Data risks loss or corruption outside scope.
- Error rate breaches abort thresholds.
- Critical functions stop serving.
- Fault spreads past the blast radius.
- System state becomes unobservable.
- Rollback or recovery mechanisms fail.
- User impact exceeds approved limits.

Stop conditions must be defined before execution.

## 22. Practical Example: Database Failover

Suppose the application has a primary database and an eligible failover replica. The system commits to zero loss of confirmed transactions and write recovery within approved RTO.

### 22.1. Preconditions

- Test data has known initial keys and balances.
- Replication lag is recorded.
- Application handles representative load.
- Write transaction requests and read requests are active.
- Health, transaction, and timing monitoring tools run.
- Post-test environment restoration procedure is ready.

### 22.2. Steps

1. Record baseline and transaction sequences.
2. Send transactions with unique idempotency keys.
3. Inject fault rendering primary unavailable.
4. Observe detection and failover.
5. Continue sending business probes per policy.
6. Query requests with unknown responses.
7. Verify single writer post-failover.
8. Reconcile confirmed and in-flight transactions.
9. Verify old primary causes no split brain upon return.
10. Measure recovery time and any data loss.
11. Confirm stability after normal load resumes.

### 22.3. Representative Test Cases

| Test ID | Objective | Expected Result |
|---|---|---|
| TC-REL-DB-01 | Detect primary failure | Alerts fire and failover starts within threshold |
| TC-REL-DB-02 | Preserve confirmed transactions | Transactions returning success remain persisted |
| TC-REL-DB-03 | Retry unknown-status requests | Zero duplicate transactions created |
| TC-REL-DB-04 | Single writer | Old node cannot write after fencing |
| TC-REL-DB-05 | Recover within RTO | Business probes succeed within threshold |
| TC-REL-DB-06 | Verify RPO | Recovered data point meets target |
| TC-REL-DB-07 | Post-failover reconciliation | Counts, ledgers, and relations remain consistent |

### 22.4. Detailed Test Case

**TC-REL-DB-02 — Confirmed Transactions Are Not Lost After Failover**

- **Requirement ID:** NFR-DB-DURABILITY-01.
- **Objective:** Verify confirmed data stays durable after primary failure.
- **Preconditions:** Database healthy; test accounts have known balances; replication and durability policies configured per environment.
- **Execution steps:** Send transaction with idempotency key; wait for success response; record transaction ID and ledger values; inject fault on primary; wait for failover; query transaction on new writer.
- **Expected result:** Confirmed transaction exists exactly once; balances and ledger match; lookup request returns committed status.
- **Assertions:** Transaction ID exists; idempotency key creates no second record; debit/credit totals balance; no competing writer exists.
- **Evidence:** Request/response, transaction ID, sequence, replication metrics, failover events, and reconciliation results.

## 23. Practical Example: Message Broker Disruption

Suppose the application records learner enrollments and emits events to send notifications. If the broker is temporarily unavailable, enrollments must still persist; events save to an outbox or equivalent mechanism for later delivery.

### 23.1. Contract

- Enrollment succeeds once business data commits.
- Corresponding event is never lost.
- When broker recovers, events publish.
- Consumers process idempotently.
- Notifications are not sent twice outside policy.
- Backlog drains within defined time target.

### 23.2. Test Case

**TC-REL-MSG-01 — Broker Outage Loses Neither Enrollments Nor Events**

- **Preconditions:** Broker refuses publishes; database and API remain healthy.
- **Action:** Send valid enrollment request.
- **Expected result:** Enrollment commits; event is written to outbox or durable queue per design.
- **Assertions:** Exactly one enrollment exists; exactly one logical event exists; response does not claim notification was sent if unsent.
- **Recovery:** Restore broker and let dispatcher resume.
- **Post-recovery assertions:** Event publishes and consumer processes it; zero duplicate enrollments or notifications.

### 23.3. Checking the Backlog

Record event counts pre-fault, mid-fault, and post-recovery. Verify:

- Zero committed events lost.
- Backlog grows matching emitted volume.
- Backlog shrinks once consumers run.
- Drain throughput does not overload database.
- Failed messages retry or dead-letter per policy.
- Processing latency returns to acceptable thresholds.

## 24. Testing Backup Restoration

Suppose a database must be restored from backup and transaction logs to a selected point in time.

### 24.1. Data Preparation

Create a dataset with:

- Records prior to backup time.
- Records after backup but before restore point.
- Records after restore point.
- Parent-child relationships.
- Transactions with ledger entries.
- Records updated multiple times.
- A deletion operation to test PITR.

Record data snapshots and sequences.

### 24.2. Criteria

- Correct backup restored.
- Transaction logs applied up to target point.
- Records committed before target point exist.
- Records after target point do not appear in restored state.
- Relations and constraints remain valid.
- Application connects and passes probes.
- RTO meets target.
- RPO stays within bounds.
- Temporary copies and logs handled per policy.

### 24.3. Do Not End Tests at "Database Online"

Database online only proves database process restoration reached one milestone. Verify the application reads/writes, background jobs run, permissions stay accurate, and business data is consistent.

## 25. Reliability Test Cases and Traceability

A test case must link requirement, fault, reaction, data outcome, and evidence.

| Field | Content |
|---|---|
| Test ID | Test identifier |
| NFR ID | Source reliability requirement |
| Risk ID | Mitigated risk |
| Component | Affected component |
| Initial state | Starting state |
| Workload | Active load and operations |
| Fault | Injected disruption |
| Fault scope | Scope and blast radius |
| Expected behavior | Behavior during fault |
| Allowed degradation | Functions permitted to degrade |
| Data invariant | Data conditions that must hold |
| Recovery action | Failover, restart, retry, or restore |
| RTO/RPO | Applicable targets |
| Observability | Metrics, logs, traces, and alerts |
| Stop condition | Experiment abort rules |
| Evidence | Data and reports |
| Result | Pass, Fail, or Blocked |

### 25.1. Bidirectional Traceability

From an NFR, you must be able to locate:

- Fault scenarios.
- Test cases.
- Metrics and thresholds.
- Evidence.
- Residual risks.

From a failed test, you must trace back to:

- Component and fault.
- Violated requirement.
- Affected data or users.
- Related metrics and traces.
- Remediation decision and regression tests.

Never mark a reliability requirement as tested simply because a similarly named test exists. Measurements must align with the exact commitment.

## 26. Reliability Scenario Design Process

Apply the following process:

1. **Read NFRs:** identify functions, operating conditions, and reliability commitments.
2. **Clarify measurements:** identify relevant SLI, SLO, SLA, RTO, and RPO.
3. **Map dependencies:** locate components, single points of failure, and data flows.
4. **Analyze risks:** prioritize faults by impact and likelihood.
5. **Select faults:** specify fault types, injection points, and scopes.
6. **Establish baselines:** record initial states, load, data, and metrics.
7. **Write hypotheses:** describe expected behavior when the fault occurs.
8. **Define oracles:** responses, invariants, availability, timing, and data.
9. **Set guardrails:** stop conditions, blast radius, and environment recovery.
10. **Execute faults:** inject controlled disruptions and log timestamps.
11. **Observe reactions:** detection, containment, degraded mode, and recovery.
12. **Reconcile:** verify transactions, messages, files, and data relations.
13. **Measure targets:** compute RTO/RPO and relevant SLIs.
14. **Verify stability:** keep probing after recovery.
15. **Retain evidence:** traces, metrics, logs, snapshots, and reports.
16. **Create regression tests:** keep failure-inducing scenarios and re-verify after fixes.

### 26.1. Fault Hypothesis Template

Record using this structure:

- **Context:** which functions is the system serving?
- **Fault:** which component fails and how?
- **Expected impact:** which functions may be affected?
- **Expected behavior:** how does the system detect, isolate, or degrade?
- **Invariants:** which data or states must never be violated?
- **Recovery:** which conditions prove recovery?
- **Measurement:** which metrics and thresholds are used?
- **Stop condition:** when must the experiment abort?

## 27. Classifying Test Results

Not every incomplete experiment is Pass or Fail.

| Result | Meaning |
|---|---|
| Pass | Fault applied accurately, oracles checked, all criteria met |
| Fail | Evidence shows system violated requirements or invariants |
| Blocked | Cannot execute because environment, permissions, or dependencies are unready |
| Inconclusive | Fault failed to trigger properly, evidence missing, or oracle unclear |
| Aborted | Stopped by safety conditions or unexpected incidents |

If fault injection failed and the system never experienced the fault, never record Pass for fault tolerance. If aborted to protect the environment, record the reason and untested scope.

### 27.1. Separating Product Failures from Environment Failures

A test may fail because:

- Fault did not apply.
- Test environment lacked resources.
- Clocks were unsynchronized.
- Out-of-scope dependencies failed.
- Test harness disconnected.
- Metrics or logs were missing.
- The product genuinely failed to recover properly.

Retain evidence to classify accurately rather than blaming the product or environment without data.

## 28. Common Pitfalls

**Checking only health endpoints:** Green health does not prove business functions work. Send probes exercising critical flows and verify data.

**Checking only process restarts:** A restarted process does not prove requests, transactions, queues, and caches recovered properly.

**Equating backup success with restore success:** Conduct restore rehearsals and verify post-restore data.

**Leaving RTO/RPO undefined:** You cannot claim "fast recovery" or "minimal data loss" without start points, end points, and measurement rules.

**Using RTO instead of RPO:** A service can recover fast while losing unacceptable amounts of data. Measure them separately.

**Confusing committed and uncommitted requests:** Timeouts can happen after commit. Check status lookups and idempotency.

**Unbounded retries:** Retries can trigger cascading overload. Verify backoff, caps, and circuit breakers.

**Testing only one component:** One dependency failure can exhaust thread or connection pools system-wide. Verify blast radius and bulkheads.

**Skipping degraded-mode tests:** Services may stay up while returning bad data or bypassing security rules. Specify which functions may degrade.

**Skipping backlog reconciliation:** Queues may resume while losing, duplicating, or misordering messages.

**Using fixed sleeps while waiting for recovery:** Fixed sleeps create flaky tests. Poll conditions with explicit criteria and deadlines.

**Omitting baselines:** Without pre-fault figures, degradation severity and recovery duration are hard to judge.

**Injecting too many simultaneous faults too soon:** Obscures root causes. Start with single faults and escalate complexity gradually.

**Missing stop conditions:** Experiments can spill out of bounds. Define blast radius and kill conditions upfront.

**Ending as soon as metrics turn green:** Backlogs, stale data, or lingering errors may persist. Verify steady state and reconciliation.

**Skipping permission checks after restore:** Restores can alter owners, tenants, or ACLs. Verify security alongside data.

## 29. Reliability, Disruption, and Recovery Acceptance Checklist

- Are reliability requirements paired with clear conditions and measures?
- Are reliability, availability, and resilience distinguished?
- Are relevant SLI/SLO/SLA defined?
- Are critical functions and vital data inventoried?
- Are dependencies and single points of failure identified?
- Do fault scenarios have clear scope and hypotheses?
- Are baselines and initial states recorded?
- Can applied faults be verified?
- Are detection and containment within thresholds?
- Does degraded mode preserve business and security rules?
- Are restart and crash recovery tested at critical commit points?
- Are retries, backoff, circuit breakers, and idempotency verified?
- Does database failover guarantee a single writer and consistent data?
- Have backups been tested via actual restore?
- Does PITR restore to the exact target data point?
- Are RTO and RPO calculated per approved definitions?
- Are queue backlogs and message retries reconciled?
- Do data, ledgers, relations, and audit trails preserve invariants?
- Are permissions, tenants, and sensitive data protected post-recovery?
- Do metrics, logs, traces, and alerts provide adequate evidence?
- Are stop conditions and environment restoration steps in place?
- Has the system stabilized after recovery and backlog drain?
- Do failed tests retain traces and data for reproduction?
- Are untested risks documented?

## Conclusion

Designing reliability scenarios must start from measurable commitments and the risks of critical functions, data, and dependencies. Every test must specify the fault, blast radius, expected reactions, data invariants, recovery steps, and measurement evidence. Testing restarts, failover, backup/restore, retries, degraded modes, and backlogs must verify both service restoration and post-incident data integrity. When RTO, RPO, stability criteria, and stop conditions are explicitly defined, teams can evaluate fault tolerance and recovery with reproducible results instead of relying solely on health statuses or backup job success flags.
