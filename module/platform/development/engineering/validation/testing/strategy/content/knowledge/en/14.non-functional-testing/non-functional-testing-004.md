# Selecting Evidence for Fault Tolerance, Recovery, and Availability

A system may pass functional testing yet still fail user needs when a dependency goes down, the network drops, data gets corrupted, or traffic spikes. Users care about whether work can continue, whether data is preserved, and whether the service returns within an acceptable time. Therefore, non-functional testing must collect direct evidence on fault tolerance, recoverability, and availability.

Within **VALIDATION_TESTING_STRATEGY**, selecting evidence means defining the property to prove, representative failure scenarios, observable signals, pass criteria, and conclusion boundaries. A single successful restart does not prove a system can recover from a region outage; a dashboard without red alerts does not prove users can reach the service. Teams need to combine controlled test results with operational data, recovery drills, and business journey validation.

## 1. Distinguishing Fault Tolerance, Recoverability, and Availability

### Fault Tolerance

Fault tolerance is the ability to maintain defined functionality when one or more components fail. The system may continue with full functionality, degrade partial functionality, or switch to standby components.

Examples:

- An application instance stops, and new requests are routed to remaining instances.
- A cache node becomes unavailable, and the application still reads from the primary source within load limits.
- A consumer stops mid-processing, and messages are redelivered without creating duplicate side effects.
- A deployment zone fails, and traffic shifts to another zone per design.

Fault tolerance does not mean every failure is invisible to users. A system might temporarily slow down or reject a non-critical feature to protect core transactions. What must be validated is controlled degradation and preservation of critical invariants.

### Recoverability

Recoverability is the ability to return the system and data to an appropriate operational state after disruption or corruption. Recovery may require restarts, failovers, backup restores, event replay, data synchronization, or compensating actions.

Examples:

- Restoring a database from backup and applying transaction logs up to a target point in time.
- Restarting workers and resuming unacknowledged messages.
- Restoring a service after rolling back a bad configuration.
- Reconciling transactions with indeterminate outcomes after a payment-provider outage.

Recovery must be evaluated on both time and correctness. A service may restart rapidly while missing or corrupting data; conversely, data may be preserved while recovery takes longer than the business can tolerate.

### Availability

Availability describes the degree to which a service can be used when needed. Availability is usually measured over a time window by the proportion of time or requests meeting agreed service conditions.

A service may boast high infrastructure uptime yet still be unavailable to users if login, payment, or key queries fail. Therefore, measure from a journey perspective and clearly define what constitutes a successful request.

### Distinguishing Related Attributes

| Attribute | Core question | Typical evidence |
|---|---|---|
| Fault tolerance | When a component fails, which functions continue? | Failover tests, fault isolation, degraded mode |
| Recoverability | After an incident, how soon do system and data return to a correct state? | Restore drills, RTO/RPO, data reconciliation |
| Availability | Can users complete tasks when needed? | SLI/SLO, synthetic journeys, successful request rate |
| Reliability | Does the system maintain correct behavior over time? | Error rate, incidents, consistency, and operational trends |
| Maintainability | Can the team diagnose and modify the system safely? | Runbooks, recovery time, release and rollback quality |

These attributes are related but not interchangeable. A system with good redundancy can still have poor data recovery; good backups still do not keep the service available while the primary database is down.

## 2. Starting from Critical Journeys and Service Targets

### Identifying Work Users Need to Continue

Before choosing tests, identify which functions must keep working during failures. A product often has multiple criticality tiers:

- Login and identity authentication.
- Reading or updating core data.
- Creating transactions, payments, or business state changes.
- Viewing transaction history and status.
- Sending notifications or generating reports.
- Analytics, search, or personalization features.

Not every feature needs the same availability level. A report may tolerate delayed processing; a payment capture operation may demand strict correctness and traceability over immediate continuation.

For each journey, specify:

1. Who needs to use it and when?
2. Which action is core?
3. Which outcomes must be preserved during failure?
4. Which features can pause or degrade?
5. What should users be informed of?
6. Can work resume or complete once the service recovers?

### Defining Target Service Levels

Service targets should connect to meaningful outcomes. Indicators can include:

- Proportion of valid requests processed successfully.
- Journey completion rate within a defined time.
- Response latency at p95 or p99 percentiles.
- Incident detection time.
- Service recovery time.
- Maximum acceptable data loss.
- Maximum time to sync or reconcile state after recovery.

Do not pick thresholds simply because technology can achieve them. Thresholds must come from user impact, business needs, service commitments, and operational cost.

### Classifying Service Criticality

A simple approach groups journeys by consequence level:

| Tier | Characteristics | Illustrative examples |
|---|---|---|
| Critical | Disruption causes severe consequences or blocks essential operations | Transaction auth, payment capture, core data access |
| High | Disruption significantly impacts operations or experience | Order creation, member management, work-status updates |
| Medium | Can be delayed or handled by workaround for a period | Reporting, search syncing, non-urgent notifications |
| Low | Can pause with minimal impact on core journeys | Auxiliary analytics or convenience features |

This classification is illustrative. Define tiers based on product context, contracts, and risk appetite. A secondary feature can become critical if it is the sole channel for users to receive alerts or fulfill obligations.

## 3. Identifying Types of Evidence to Collect

### Fault Tolerance Evidence

Fault tolerance evidence shows how the system reacts when a component stops functioning normally. Verification may cover:

- Requests route to healthy standby instances or nodes.
- Failed components are isolated and do not exhaust resources of other components.
- Retries are bounded, use backoff, and do not cause cascading load.
- Circuit breakers or equivalent mechanisms stop sending requests to failing services.
- Non-essential features are reduced or paused cleanly.
- Core data and transactions are neither lost nor duplicated.
- The system emits signals so operations recognize degradation.

Results should capture observed behavior, failover time, number of affected requests, and post-event data state.

### Recoverability Evidence

Recoverability evidence must show the system can return to operation with accurate data. Questions to answer:

- Can failed components be restarted or replaced?
- Can data be restored from backups and logs?
- How are in-flight transactions or uncompleted messages handled?
- Can cross-system data drift be detected and repaired?
- Can journeys continue without requiring users to re-create transactions?
- Is recovery time within agreed targets?

Recovery tests must validate restored data using business rules—not merely verify that processes or servers restarted.

### Availability Evidence

Availability evidence must demonstrate the service can perform useful work during the measurement period. Sources include:

- Synthetic monitoring executing representative journeys.
- Successful request ratios from logs or metrics.
- Transaction or job completion rates.
- Response time and timeout rates.
- Signals across multiple regions or networks when relevant.
- Incident reports and user-facing downtime duration.

Process health checks prove only a narrow layer. A passing health endpoint does not guarantee users can log in, read data, or complete payments.

### Operational Evidence

Fault tolerance and recovery depend on operations teams being able to detect, diagnose, and act properly. Operational evidence can include:

- Alerts triggered when SLIs breach thresholds.
- Dashboards displaying journey and dependency health.
- Logs and traces linking transaction steps.
- Runbooks with clear remediation steps and escalation criteria.
- On-call engineers able to execute failovers, rollbacks, or restores under granted permissions.
- Drills confirming cross-team coordination.

A system with redundancy that fails silently without alerting anyone may continue running in a vulnerable state.

## 4. Selecting Representative Failure Scenarios

### Listing by Component and Boundary

Do not test only server shutdowns. Incidents can stem from infrastructure, network, data, configuration, dependencies, or overload.

| Failure category | Scenario example | Properties to validate |
|---|---|---|
| Process or instance | Application or worker crashes unexpectedly | Fault tolerance, restart, in-flight work handling |
| Infrastructure or zone | Node, zone, or region unavailable | Failover, traffic distribution, zone recovery |
| Network | Connection loss, packet loss, high latency, DNS failure | Timeouts, retries, isolation, reconnection |
| Database | Primary failure, replica lag, exhausted connection pool | Failover, consistency, data recovery |
| Cache | Cache node failure, high eviction, stale data | Fallback, invalidation, load limiting |
| Queue or broker | Broker down, growing backlog, stopped consumers | Persistence, redelivery, retries, replay |
| External services | Auth, payment, or notification provider error | Degraded mode, reconciliation, retries |
| Configuration or release | Wrong secret, bad feature flag, faulty new version | Rollback, config recovery, detection |
| Data | Corrupted records, accidental deletion, faulty migration | Backup, restore, integrity checks |
| Processing capacity | Sudden traffic spike or resource exhaustion | Throttling, scaling, maintaining service targets |

### Selecting Failures by Likelihood and Consequence

Prioritize scenarios with one or more traits:

- Impacts high-value journeys.
- Likely to occur or seen in incident history.
- Could cause data loss or irreconcilable state.
- Hard to detect with current monitoring.
- Involves many dependencies or single points of failure.
- Could cascade via retries, backlogs, or resource exhaustion.
- Never rehearsed for recovery.

Do not ignore rare events with severe consequences. A rare regional failure may require testing the DR plan even if routine testing never encounters it.

### Distinguishing Single Failures from Combined Failures

Testing a single failed component establishes baseline behavior. Real incidents often combine conditions: database failover raises latency, worker retries inflate backlog, and cache misses add even more database load.

After testing single scenarios, select a few combinations grounded in architecture and incident history. You do not need every possible combination; focus on failure chains likely to amplify impact or disable redundancy.

## 5. Choosing Appropriate Testing Methods

### Failover Testing

Failover verifies that the system shifts to a standby component when the primary becomes unresponsive. Applies to application instances, databases, brokers, deployment zones, or network links.

Evidence to record:

- Conditions triggering failover.
- Detection time and switchover time.
- Requests failed or delayed.
- State of active sessions, connections, and in-flight transactions.
- Which data is preserved or needs synchronization.
- Behavior when the primary returns.
- Safeguards against split-brain or dual writes.

Automatic failover is not always the right choice. For some systems, controlled manual switchover prevents writing to unsafe nodes. Test according to the actual design and operational criteria.

### Backup Restore Testing

Backups only hold value when they can be restored and restored data meets requirements. A restore test should verify:

1. Backups are created on schedule and accessible.
2. Backups have verified integrity and clear provenance.
3. Restore procedures execute cleanly in an isolated environment.
4. Transaction logs or incremental data apply properly if needed.
5. Constraints, relationships, and business metrics pass validation after restore.
6. Recovery duration is measured from start until the system serves target journeys.
7. Access permissions, secrets, and configs are securely established post-restore.

Do not stop at verifying that a backup file exists or a backup job reports success. Perform an actual restore and read/reconcile real data.

### Restart and Work Resumption Testing

Stop or restart a process in a test environment to verify:

- In-flight requests resolve to clear states.
- Transactions commit or roll back per rules.
- Unacknowledged messages are redelivered.
- Jobs have checkpoints or can re-run safely.
- Old resources and connections are released.
- No duplicate side effects occur.
- Workers catch up on backlog after recovery.

Pick deliberate termination points—such as before commit, after commit but before ack, or after calling a provider but before recording the result. These moments frequently uncover critical recovery bugs.

### Load and Degradation Testing

Heavy load can slow or disable a service even without any component crashing completely. Test:

- Normal, peak, and spike traffic.
- Behavior when a dependency slows down.
- Backpressure and queue limits.
- Early rejection or rate-limiting mechanisms.
- Autoscaling and time until new capacity is ready.
- Impact of retries on overall load.
- Ability to preserve core features while auxiliary features degrade.

Connect results to user goals. High throughput means nothing if faulty transactions or timeouts rise beyond acceptable levels.

### Chaos Engineering and Fault Injection

Chaos engineering proactively introduces controlled faults to test hypotheses about system fault tolerance. Fault injection can simulate dropped connections, high latency, crashed processes, DNS errors, or resource limits.

An experiment should include:

- A clear hypothesis on expected behavior.
- Small, controlled blast radius.
- Baseline captured before fault injection.
- Observation signals and stop criteria.
- Assigned owners and communication channels.
- Recovery and post-test verification procedures.

Do not start with broad outages. Run experiments in suitable environments, enforce blast-radius limits, and coordinate through organizational operational procedures.

### Disaster Recovery Drills

DR (disaster recovery) drills test recovery from large-scale events such as zone loss, data center loss, data corruption, or extended provider outages.

Drills range from tabletop process walkthroughs and technical simulations to restoring in isolated environments or controlled region failovers. The closer a drill gets to a real incident, the more preparation, authority, rollback options, and clear stop criteria it requires.

## 6. Using SLI, SLO, and SLA to Define Availability Evidence

### Service Level Indicator (SLI)

An SLI measures a specific aspect of service behavior. Examples:

- Proportion of valid requests handled successfully.
- Proportion of completed login journeys.
- Latency of read or write operations.
- Proportion of async jobs completing within deadline.
- Proportion of transactions confirmed and reconciled accurately.

An SLI must define counted events, eligible request sets, time windows, and data sources. If each dashboard defines "success" differently, the team cannot make consistent decisions from metrics.

For example, a request SLI equals successful valid requests divided by total valid requests. Define clearly what makes a request valid and successful. Do not exclude failed or timed-out requests from the denominator merely because they worsen the metric.

### Service Level Objective (SLO)

An SLO is an internal target for an SLI over a defined window. For example, a team might set a target of 99.9% of valid requests in a journey succeeding over a 30-day window.

SLOs must balance user needs and cost. Higher targets may require costly redundancy, monitoring, and operations. Not every journey needs the same SLO.

### Service Level Agreement (SLA)

An SLA is a service commitment agreed upon with customers or stakeholders, typically specifying conditions, measurement, and consequences if missed. SLAs may differ from internal SLOs. Teams often set stricter internal SLOs to provide buffer time before breaching an SLA.

Do not use SLI, SLO, and SLA interchangeably. When selecting evidence, distinguish which metric is a measurement, which is an internal goal, and which is an external commitment.

### Calculating Error Budgets

An error budget is the allowed margin of failure within an SLO window. If an availability SLO is 99.9% over 30 days measured by time, the outage budget is 0.1% of that window.

Illustrative example for a 30-day window:

- Total time: 30 × 24 × 60 = 43,200 minutes.
- Corresponding 0.1% unavailability: 43.2 minutes.

This conversion only holds when the SLI is time-based. If the SLI is request-based, the error budget is calculated as a proportion of failed requests and cannot be converted directly into downtime minutes without additional assumptions.

Error budgets help balance release velocity against stability investment. When the budget nears exhaustion, the team can slow risky changes, prioritize reliability fixes, and increase verification.

## 7. Defining RTO and RPO for Recovery Plans

### Recovery Time Objective (RTO)

RTO is the target time window to restore a service or process after disruption. RTO must be measured by journey and usable functionality, not merely when a process starts up.

For example, a database may be running, yet users still cannot complete transactions because caches, queues, or authentication have not recovered. In that case, the service has not reached the operational state required by RTO.

### Recovery Point Objective (RPO)

RPO is the maximum acceptable data loss, typically expressed as the time span of data that may be lost during recovery. An RPO of zero means zero data loss within a defined scope; this requires specific architecture and cost, and cannot be assumed achievable in every design.

For example, an RPO of 15 minutes means that after an incident, the organization accepts losing at most the data generated in the 15 minutes prior to the disruption timestamp, per the agreed measurement definition.

### Distinguishing RTO, RPO, and Detection Time

These milestones are frequently confused:

- **Time to detect (MTTD):** from incident start until detection.
- **Recovery time:** actual duration to restore functionality.
- **RTO:** maximum target duration for recovery per agreed definition.
- **RPO:** maximum acceptable data loss limit.

If recovery begins only after human detection, user-impact duration can include both MTTD and recovery time. Define how the organization measures total disruption time to avoid reporting RTO as met while users endure a much longer outage.

### Setting Targets by Data Type and Process

An organization may have multiple RTO/RPO tiers:

| Service or data | Indicative RTO | Indicative RPO | Considerations |
|---|---|---|---|
| Core transaction capture | Short | Very low | Avoid disruption and loss of financial state |
| Login and authorization | Short | Low | Users need secure access |
| Analytical reporting | Longer | Can be higher | Can be regenerated from source data |
| Search index | As needed | Reproducible | Data can be rebuilt |
| Non-urgent notifications | Can be delayed | Depends on queue and retention | Can be sent after recovery |

Values in this table are directional only, not universal defaults. Business, technical, and operational owners must align targets with impact, obligations, and cost.

## 8. Measuring Availability from the User Perspective

### Defining a Successful Request

A request can return HTTP 200 and still fail the user's task—for example, a dashboard loads blank data or another tenant's data. A user-centric SLI must define meaningful success conditions.

Metrics can track:

- Ratio of users able to log in and reach required pages.
- Ratio of transactions created with accurate final states.
- Ratio of async jobs completing within deadlines.
- Ratio of queries returning accurate data within latency thresholds.
- Ratio of users completing a critical journey.

Do not measure only server uptime or passing health check counts.

### Combining Metrics and Synthetic Monitoring

Metrics aggregated from real traffic reflect live experience but vary with user distribution, peak hours, or low traffic periods. Synthetic monitoring proactively executes sample journeys on a schedule to catch issues even when few real users are active.

A sound strategy combines:

- Real-request metrics to gauge actual impact.
- Synthetic journeys to test representative task completion.
- Dashboards broken down by service, region, and dependency.
- Logs and traces to diagnose root causes.
- Incident reports to correlate metrics with real user impact.

Synthetic tests must use dedicated accounts and data, limit side effects, and clean up afterward. Never process live payments or send real customer notifications in routine monitoring without an appropriate sandbox.

### Measuring Latency and Percentiles

Averages can hide a subset of very slow requests. Inspect p50, p95, and p99 alongside timeout rates. For example, p95 is the threshold under which 95% of requests in the sample complete.

Measure critical steps separately: authentication, data queries, transaction writes, queue processing, and journey completion. End-to-end latency can exceed limits even when each individual service meets its own threshold due to cumulative time and async waits.

### Defining Measurement Windows and Exclusions

When calculating availability, specify:

- Time window: day, week, month, or contract cycle.
- Set of requests counted.
- Handling of scheduled maintenance.
- Handling of invalid user input errors.
- Handling of dependency and regional failures.
- Latency threshold required to count as success.
- Handling of periods when the monitoring system itself is down.

Do not exclude outages just because the cause lies with a vendor if users still cannot use the service. For user-facing SLIs, real impact usually matters more than technical ownership boundaries.

## 9. Testing Controlled Degradation and Fallback Features

### Identifying Which Features Can Degrade

When dependencies fail, the system may shed features to protect core functionality. Examples:

- Temporarily hide analytical reports while keeping transaction capture running.
- Queue notification requests to send later.
- Display recent cached data with a freshness timestamp, if business rules allow.
- Rate-limit requests or reject early to protect the database.
- Route certain operations to controlled manual processing.

Each degraded mode must specify which features remain active, which are restricted, how stale data may be, and conditions for returning to normal.

### Verifying Safe Fallbacks

Fallbacks must not weaken security or correctness. For example, do not rely on stale authorization caches when the permission service is down if doing so risks granting unauthorized access. Do not mark a payment successful simply because the provider is unreachable.

Verify:

- Fallbacks apply only to permitted data types and actions.
- Users see honest status messages.
- Deferred work is recorded for later processing.
- Once the dependency recovers, data is synchronized and reconciled.
- Fallbacks do not generate unmanageable load or backlog.

### Testing Mechanisms Against Cascading Failures

Common safeguards:

- **Timeouts:** bound wait times to release resources.
- **Retries with backoff:** retry transient failures within limits.
- **Circuit breakers:** temporarily halt calls to failing dependencies to prevent worsening outages.
- **Bulkheads:** isolate resources so one flow cannot starve others.
- **Rate limiting:** cap traffic per user or service.
- **Backpressure:** throttle work acceptance to match processing capacity.
- **Queue buffering:** hold work for processing after dependencies recover.

Testing must verify both the mechanism and business state. An open circuit breaker stops cascading errors, but it can also block valid requests for too long if recovery policies do not reset properly.

## 10. Designing Safe Fault-Tolerance Experiments

### Writing Hypotheses and Expected Outcomes

A solid experiment states:

> When [component or fault condition] occurs, we expect [fault-tolerance or recovery behavior] so that [critical journey and data] still meet [criteria]. We will observe [SLIs, logs, traces, and data state] over [time window].

Example: "When an application instance is stopped, new traffic is served by remaining instances within the agreed target; no committed transactions are lost or duplicated."

A hypothesis defines measurements and boundaries. Without observable criteria, testing turns into blind fault injection without producing useful evidence.

### Controlling Scope and Blast Radius

Before injecting faults, specify:

- Affected environment and resources.
- Number of users or transactions potentially impacted.
- Shared dependencies that could be affected.
- Test duration and stop conditions.
- Approvers and coordinators.
- Recovery steps if the experiment behaves unexpectedly.

Start in an isolated environment or a single instance serving no live traffic. Expand scope only once evidence and procedures are established. Production experiments must follow organizational operational policies, scope limits, and approvals.

### Defining Stop Conditions

Stop an experiment if safety boundaries are crossed, for example:

- Error rate or latency breaches stop thresholds.
- Data loss or irreconcilable state occurs.
- Impact spreads to out-of-scope tenants or services.
- Components fail to recover per procedure.
- Required alerts or communication channels go down.
- Actual blast radius differs from approved scope.

Stop conditions must be agreed on prior to execution. Do not push through a scenario just to finish it when signs of unintended harm appear.

### Recording Baseline, Events, and Results

Capture a baseline before the experiment: success rate, latency, traffic, backlog, resources, data state, and alerts. During the test, timestamp fault injection, detection, switchover, and recovery.

Afterward, compare against the baseline and inspect business state. Evidence must include enough context for others to reproduce or audit conclusions.

## 11. Example: Selecting Evidence for a SaaS Subscription Service

Suppose a SaaS product offers login, workspace management, subscription billing, and notifications. Components include multi-instance app servers, redundant databases, caches, queues, workers, and a payment provider.

### Identifying Journeys and Criticality

| Journey | Criticality | What to protect |
|---|---|---|
| Login and workspace access | High | Valid users can access the right tenant |
| Payment capture and subscription activation | Critical | No lost or duplicate transactions |
| Email notifications | Medium | May be delayed, must not misdeliver or duplicate outside rules |
| Usage reporting | Low to medium | May lag and regenerate from source data |

### Scenario and Evidence Matrix

| Scenario | Method | Evidence to collect |
|---|---|---|
| One app instance stops | Controlled failover | Success on remaining instances; affected request count; session and transaction state |
| Primary database switches | Failover drill | Switchover duration; transactions; committed data; connection errors |
| Cache unavailable | Fault injection in staging | Fallback behavior, database load, latency, and data accuracy |
| Queue broker interrupted | Stop broker or block connection in test env | Outbox/backlog state, republish capability, duplicate side effects |
| Worker stops mid-job | Restart at targeted point | Message redelivery; state and idempotency |
| Payment provider times out | Controlled sandbox or test double | Indeterminate states, reconciliation, no unintended new charges |
| Database recovery | Restore backup to isolated env | Actual RPO, actual RTO, integrity, and read/write journeys |
| Deployment zone outage | DR drill within approved scope | Zone switchover time, data, access, and failback conditions |

### Sample Evaluation Criteria

Before running, service owners might agree on criteria such as:

- Login journeys remain functional within defined disruption limits.
- Committed transactions are not lost after failover or restore.
- One event ID never triggers multiple subscription activations.
- Emails may be delayed within allowed limits and are never sent to wrong recipients.
- Backups restore cleanly and pass integrity checks.
- Measured RTO/RPO meet approved goals.
- Incident alerts and runbooks guide the team through response steps.

Sample criteria must be replaced with the organization's real goals. Do not treat this example as an SLA or default commitment.

## 12. Evaluating Results and Addressing Evidence Gaps

### Distinguishing Pass, Fail, and Insufficient Evidence

Test outcomes should be categorized as:

- **Pass:** scenario tested and evidence meets defined criteria.
- **Fail:** system violates criteria or produces unacceptable outcomes.
- **Insufficient evidence:** test did not cover required conditions, data was unreliable, or signals were inadequate to conclude.
- **Not applicable:** target does not apply to the specified component or journey, with justification.

Do not fold "insufficient evidence" into "pass." If a regional outage cannot be tested due to environment limits, record the limitation and define alternative verification.

### Assessing Residual Risk

After testing, review:

- Which scenarios were verified?
- Which scenarios remain untested or only simulated?
- Have impact or likelihood changed?
- Did fault-tolerance or recovery measures operate as designed?
- Were unexpected side effects or new risks discovered?
- Who holds authority to accept residual risk?
- When should re-testing occur?

A successful failover in one region does not automatically prove the entire system's DR plan. Restrict conclusions strictly to the tested scope.

### Turning Findings into Actions

Each finding should specify:

- Scenario description and affected journeys.
- Violated criteria or missing evidence.
- Impact on users, data, and service targets.
- Remediation owner.
- Action plan and due date.
- Post-fix verification method.
- Release or risk-acceptance decision.

Prioritize fixing root causes. For example, growing backlog after a worker restart may stem from concurrency, retry storms, or partition assignment; merely adding workers without diagnosing the cause can worsen race conditions.

## 13. Common Mistakes

- **Checking only server uptime:** overlooks whether users can complete journeys.
- **Treating health checks as sufficient evidence:** a healthy endpoint does not prove databases, permissions, or transactions work.
- **Killing only one process:** misses zone, network, data, and dependency failures.
- **Testing failover without checking data state:** service may recover while losing or duplicating transactions.
- **Assuming backups work:** creating backups without restore tests does not prove recoverability.
- **Confusing RTO with machine startup time:** users still cannot complete work after processes restart.
- **Setting business-disconnected RPO/RTO:** targets become either too loose or needlessly expensive.
- **Measuring only averages:** hides very high-latency requests.
- **Confusing SLI, SLO, and SLA:** leads to inconsistent measurement and reporting.
- **Injecting faults without stop conditions:** experiments can spill beyond intended boundaries.
- **Ignoring degraded mode:** fallbacks may serve stale data, grant wrong access, or leave ambiguous transactions.
- **Overlooking asynchronous side effects:** queues and workers may keep processing after UI reports failure.
- **Never rehearsing runbooks:** procedures exist on paper but teams cannot execute them under pressure.
- **Overclaiming beyond tested scope:** one passing scenario does not prove all failure modes are controlled.

## 14. Required Outputs Before Finalizing Fault Tolerance and Recovery Evidence

A sufficient test plan should include:

1. **Critical journey list:** actors, outcomes, impact tiers, and functions to preserve.
2. **Service targets:** relevant SLIs, SLOs, SLAs, measurement windows, and success criteria.
3. **Recovery targets:** RTO, RPO, data scope, and time measurement rules.
4. **Failure scenario catalog:** components, causes, combined failures, and priorities.
5. **Testing methods:** failover, restore, restart, load, fault injection, chaos, or DR drills.
6. **Hypotheses and pass criteria:** expected behavior, observed signals, and thresholds.
7. **Safety controls:** scope, blast radius, approvers, stop conditions, and recovery plan.
8. **Data plan:** authoritative sources, backups, test data, and integrity checks.
9. **Observability plan:** metrics, logs, traces, dashboards, alerts, and runbooks.
10. **Results report:** detection, switchover, and recovery times; lost or drifted data; user impact.
11. **Residual risks:** environment limits, untested scenarios, and risk acceptors.
12. **Re-verification triggers:** upon architecture, dependency, data, service target changes, or post-incident.

Before finalizing, review:

- Is evidence tied to user journeys and outcomes needing protection?
- Do failure scenarios represent critical points of failure and dependencies?
- Were both immediate fault tolerance and post-disruption recovery tested?
- Have backups been restored and data validated?
- Do RTO/RPO have clear definitions, scopes, and measurements?
- Is availability measured from meaningful journeys or requests?
- Are SLI, SLO, and SLA clearly distinguished and aligned?
- Do experiments have baselines, blast-radius limits, and stop conditions?
- Have alerts, runbooks, and operational ownership been verified?
- Do conclusions accurately state scope and what remains unproven?

Choosing the right evidence shows teams how a system behaves when components fail, how long recovery takes, and whether users can still complete their work. Revisit the plan whenever architecture, dependencies, load, data, or service targets change, and feed lessons from incidents and drills back into the validation strategy.
