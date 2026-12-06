# Testing Behavior When a Process, Server, or Failure Domain Is Lost

A production service cannot be considered ready simply because it runs well when every component is healthy. In reality, processes get killed, servers lose connectivity, nodes get replaced, availability zones go down, or shared dependencies fail. Fault tolerance demonstrates that a service keeps delivering functionality at agreed levels—or degrades gracefully—when one or more components fail.

During Operational Readiness Review (ORR), teams must prove that behavior through controlled testing and drills. They must know how the system detects failures, shifts traffic, preserves data consistency, what users experience, which alerts page on-call, and how the service returns to normal. Having multiple replicas or servers only proves redundancy was deployed; it does not prove redundancy works when a real failure domain disappears.

This lesson focuses on three common outage levels: losing a process, losing a server or node, and losing a failure domain such as a zone or site. The same approach applies to dependencies like databases, caches, message brokers, DNS, load balancers, and external services. The objective is turning fault-tolerance assumptions into testable scenarios with explicit success criteria and release-decision evidence.

## 1. Foundational Concepts of Fault Tolerance

### 1.1. Failure, Fault, and Error

These three terms are closely related:

- **Fault:** a root cause or defect that can lead to incorrect behavior—such as a software bug, failed disk, misconfiguration, or lost network link.
- **Error:** an incorrect internal state produced by a fault—such as corrupted in-memory state or an out-of-sync replica.
- **Failure:** inability of the service to deliver behavior expected by users or dependent systems—such as timed-out requests, lost transactions, or wrong results.

A fault does not always trigger an immediate failure. Replicas, bounded retries, or backup mechanisms can mask component faults. However, if faults go undetected or mishandled, they can propagate and eventually impact users.

### 1.2. Fault Tolerance and High Availability

High availability (HA) generally focuses on maintaining service accessibility over time using redundancy, health checks, and failover. Fault tolerance emphasizes sustaining correct behavior when components fail, ideally without noticeable disruption.

The two concepts overlap but are not identical. Active-passive failover may tolerate a fault yet still incur brief disruption during role transition. An active-active setup may keep accepting traffic after losing a node, yet if two nodes write conflicting data, the service is still not genuinely fault-tolerant.

### 1.3. Failure Domains

A failure domain is the scope of resources that can be knocked out together by a single failure event. Common tiers include:

| Level | Examples | Risks to Verify |
|---|---|---|
| Process | JVM, worker, sidecar, or container process stops | Restarts, lost in-flight requests, in-memory state, and duplicate processing |
| Container/pod | Container crashes, pod is evicted or deleted | Rescheduling, readiness, volumes, termination, and service endpoints |
| Host/node | VM, bare-metal server, or Kubernetes node is lost | Workload migration, remaining capacity, storage attachment, and networking |
| Rack/cluster | Switch, rack, or orchestration cluster fails | Shared dependencies, quorum, and blast radius scope |
| Availability zone/site | A zone or datacenter becomes unreachable | Traffic distribution, replication, quotas, and capacity elsewhere |
| Region | A cloud region or geographic area goes down | DR, DNS/routing, data, identity, keys, and cross-region dependencies |
| External dependency | DNS, identity provider, payment API, or SaaS outage | Timeouts, fallbacks, queues, degraded mode, and vendor escalation |

Never assume two replicas are independent merely because they run on two separate machines. If both share one switch, storage array, DNS, identity provider, or zone, one fault can take both down. Architecture inventories must pinpoint real failure domains and single points of concentration.

### 1.4. Distinguishing Redundancy from Proven Fault Tolerance

Redundancy means having extra components or alternative paths. Fault tolerance additionally requires detection, failover decisions, state synchronization, sufficient remaining capacity, traffic rerouting, and post-failover verification.

For example, running two instances helps nothing if the load balancer fails to remove an unhealthy instance from rotation. Having two database replicas means nothing if a lagging replica is promoted improperly and drops transactions. Having compute across two zones fails if the backup zone lacks quota to scale. ORR evaluates the entire chain, not just component counts.

## 2. Defining Failure Scenarios and Success Criteria

### 2.1. Starting with Critical Business Flows

Select the user journeys or transactions to protect, then trace every participating component. For example, order creation may traverse DNS, load balancer, API, database, message broker, and payment service. Each component exhibits distinct failure and recovery modes.

For each flow, define:

- Which capabilities must keep operating when a component fails.
- What degradation level is acceptable and for how long.
- Data guarantees: zero loss, replayable, or requires reconciliation.
- Load capacity required after losing a component or failure domain.
- Relevant RTO/RPO or SLOs.
- Who or what detects, coordinates, and verifies recovery.

### 2.2. Building a Failure Scenario Matrix

A matrix keeps teams from testing only easy cases. Example:

| Scenario | Assumed Impact | Expected Behavior to Verify |
|---|---|---|
| Single process killed | In-flight requests may fail | Instance restarts or is replaced; new requests route to healthy replicas; transactions are not duplicated |
| Container/pod crashes | Endpoint temporarily unavailable | Readiness removes pod from traffic; scheduler spins up replacement; service recovers |
| Node loses connectivity | Multiple pods on the node drop together | Health checks detect loss, workloads reschedule, remaining capacity handles load |
| Availability zone lost | Multiple nodes and in-zone dependencies unreachable | Traffic shifts to remaining zones; data and quotas suffice; service targets hold |
| Database primary fails | Writes are interrupted | Suitable replica promotes; applications reconnect; data stays consistent without split-brain |
| Broker or consumer fails | Message backlog builds up | Messages survive per retention; consumers recover; backlog drains without overload |
| Cache lost | Cache misses spike | Database handles load or throttling protects it; authoritative data is unharmed |
| DNS/resolver fails | Clients fail to resolve endpoints | Backup resolvers or paths work; caching/TTLs do not prolong outage unexpectedly |
| External API times out | Dependent transactions slow down | Timeouts, retry budgets, circuit breakers, and fallbacks shield the core flow |

Each scenario requires defined scope, preconditions, assumptions, observable signals, abort criteria, and a recovery procedure. Avoid combining multiple independent faults in one experiment before understanding each fault's individual impact.

### 2.3. Setting Measurable Criteria

Before testing, agree on concrete pass/fail metrics such as:

- Request success rate and p95/p99 latency stay within agreed bounds.
- Time to detect and pull failed components out of rotation.
- Time to spin up replacement replicas or switch roles.
- Count or rate of requests allowed to fail during the failover window.
- Zero committed transactions lost beyond RPO.
- Zero duplicate records or payments outside designed semantics.
- Queue backlogs remain bounded and drain within acceptable time.
- Alerts reach the right on-call engineers and runbooks work end-to-end.

Criteria must reflect business experience. A pod recreating in 30 seconds does not prove service recovery in 30 seconds if users wait 5 minutes for database connections and backlog catch-up.

## 3. Detecting Failures and Determining Component Health

### 3.1. Purpose-Built Health Checks

Different health check types serve distinct purposes:

- **Liveness:** verifies the process is alive and making progress rather than deadlocked needing a restart. Avoid depending on external services here, or one dependency outage can restart every instance simultaneously and worsen the incident.
- **Readiness:** determines whether an instance can accept traffic. It may inspect initialization, essential connections, or ability to serve specific capabilities.
- **Startup probe:** gives slow-starting apps time to initialize before liveness/readiness probes apply.
- **Synthetic check:** runs representative client/user flows to validate end-to-end service health.

Health checks must neither report healthy when unable to serve nor throw false negatives that evict healthy instances. For critical dependencies, assess blast radius carefully: should a secondary feature failure fail readiness for the whole app, or simply put that feature in degraded mode?

### 3.2. Timeouts and Failure Detectors

Distributed systems cannot instantly tell a dead process apart from one merely running slowly due to network congestion or CPU saturation. Timeouts, heartbeats, and probes make decisions from thresholds and observation windows; they always risk false positives or delayed detection.

Overly tight thresholds evict slow healthy instances, causing churn and capacity loss. Overly loose thresholds keep routing traffic to dead instances. Tune thresholds around normal latency, runtime pauses (such as GC), network conditions, and detection goals.

### 3.3. Observing Failures Across Multiple Signals

Combine:

- Metrics: request rate, error rate, latency, restart counts, node conditions, queue lag, replication lag.
- Logs: process exits, exceptions, timeouts, leader changes, connection resets, correlation IDs.
- Traces: which requests hit failed components, where time stalled, and retry counts.
- Events: scheduler evictions, node not-ready states, pod reschedules, failover events, cloud provider events.
- Synthetic transactions: whether users can actually complete business journeys.

Every critical alert needs an owner, severity, runbook, and escalation path. Never rely on one isolated signal like high CPU to conclude a node is dead or trigger failover.

## 4. Testing Loss of a Single Process

### 4.1. What Can Be Lost When a Process Stops

When a process terminates abruptly, the system can lose:

- In-flight requests and uncommitted in-memory state.
- Received messages not yet acknowledged or committed.
- In-memory locks, leases, or leadership state.
- Open connections to databases, caches, brokers, and external APIs.
- Unshared local caches or session state.
- Active background jobs and unsaved checkpoints.

Tests must clarify whether in-flight requests fail, get retried, or resume on another worker. For operations with side effects, retries must be safe with duplicate protection.

### 4.2. Restart Policies and Process Replacement

Verify that process managers, container runtimes, or orchestrators restart processes per policy. Confirm crash-loop backoff, restart limits, post-startup readiness, and crash-loop alerts.

Continuous restarting is not always recovery. If a bad config or broken dependency makes a process crash immediately on boot, a restart loop wastes capacity and obscures the root cause. Require logs, alerts, and safeguards against runaway restarts.

### 4.3. Handling In-Flight Requests

During controlled deployments or shutdowns, graceful shutdown should stop accepting new requests, finish or safely cancel active ones, pause message consumption, and release resources. When a process is killed abruptly, shutdown hooks cannot protect every operation.

For retryable requests, use idempotency keys or deduplication. For message consumers, ack only after results commit under chosen semantics. For long jobs, save checkpoints or design operations to resume from safe states.

### 4.4. Process Failure Test Scenario

1. Record baseline: request rate, error rate, latency, process count, and queue state.
2. Target a designated test instance or worker—never randomly pick a critical shared process.
3. Inject controlled failure, such as killing the process or deleting one test pod.
4. Watch health checks, routing updates, restarts/rescheduling, and alerts.
5. Send representative traffic during transition; check errors, retries, duplicates, and data integrity.
6. Confirm the replacement process is healthy, taking traffic, and backlogs are normal.
7. Document timeline, outcomes, findings, and restore test state.

In Kubernetes, delete a pod in an authorized test namespace after verifying target workload and permissions. Never run broad deletions or unverified selectors.

## 5. Testing Loss of a Server or Node

### 5.1. Impact of Node Failure

A single node may host multiple pods or processes. Losing a node knocks out everything on it simultaneously; attached volumes, local caches, network paths, and endpoints can all shift. Rescheduling succeeds only if the cluster has remaining CPU, memory, IPs, storage, and quotas.

Inspect topology spread constraints, anti-affinity, PodDisruptionBudgets, or equivalents. If all replicas land on one node, losing that node kills the whole service regardless of replica count.

### 5.2. Capacity After Node Loss

Compute remaining capacity after removing a failed node. Check not only CPU/memory, but database connections, network bandwidth, storage IOPS, load balancers, and quotas. If provisioning a replacement node takes several minutes, remaining nodes must absorb the load throughout that gap.

For stateful workloads, verify volume detach/attach behavior, old-node fencing latency, consistency, and startup on new nodes. Never let two nodes write to the same volume simultaneously unless the storage system explicitly supports it.

### 5.3. Node Failure Test Scenario

1. Select an eligible test cluster and node; inventory workloads and dependencies on that node.
2. Verify cluster capacity suffices to reschedule affected workloads.
3. Capture baseline metrics, pod placement, volume state, and traffic.
4. Cordon/drain or simulate abrupt node loss per the approved test plan.
5. Observe node not-ready detection, eviction, rescheduling, and storage reattachment.
6. Verify requests, queues, data integrity, and recovery duration.
7. Confirm the node returns or is replaced, workloads rebalance, and alerts clear.

Controlled draining differs from sudden node loss. Test both according to risk, because graceful eviction may hide issues with timeouts, lost in-memory state, or volume fencing.

### 5.4. Node Failures in Kubernetes

In Kubernetes, inspect:

- Node conditions and delay before controllers mark a node NotReady.
- Pod eviction timing and scheduler pod recreation speed.
- Whether PodDisruptionBudgets block unintended drains or stall rollouts.
- Whether topology spread / anti-affinity distributes replicas across nodes and zones.
- Whether PersistentVolumes detach/attach and recover cleanly.
- Whether Cluster Autoscaler has quota and node pool capacity to replace nodes.
- Whether readiness probes and endpoint controllers remove dead pods from traffic on time.

Do not assume a PDB protects against all node failures; PDBs govern voluntary disruptions. Abrupt node loss can still drop available pods below the PDB floor.

## 6. Testing Loss of a Failure Domain

### 6.1. Identifying Real Failure Domains

A zone or site houses compute, storage, networking, load balancers, DNS resolvers, KMS endpoints, or platform services. Inspect topology and dependency graphs to identify single events capable of taking out multiple components together.

If two zones share one primary database located in Zone A, that database is a single point of failure. If two regions rely on a single external identity provider, an identity outage can prevent either region from booting new workloads.

### 6.2. Active-Active vs. Active-Passive

| Model | Behavior During Fault | What to Verify |
|---|---|---|
| Active-active | Multiple sites serve simultaneously; traffic shifts away from failed site | Data consistency, write conflicts, post-loss capacity, routing, and health checks |
| Active-passive / warm standby | Primary serves; standby promotes or scales up | Replication lag, promote permissions, quotas, warm-up time, and split-brain |
| Backup and restore | Rebuild service from backups | Provisioning/restore duration, RTO/RPO, and backup accessibility |
| Pilot light | Core foundation stays running | Components needing scale-up, dependencies, and time to restore remaining tiers |

Each model carries specific costs and limits. ORR must verify the actual deployed implementation and runtime behavior—not just labels on an architecture diagram.

### 6.3. Failover and Failback

Failover shifts roles or traffic to surviving locations. Define triggers, decision authority, manual/automated steps, sequencing, and data verification. Prevent two sites from accepting concurrent writes unless safe multi-writer support exists.

Failback returns the service to the primary region or normal topology after recovery. Treat failback as a separate, often riskier change because data generated on the standby must sync back, replication must be verified, and traffic must shift carefully. Never fail back automatically the instant the primary flickers back online.

### 6.4. Capacity and Dependencies in Backup Locations

Backup sites must hold adequate quotas and resources for post-failover demand. Check compute, databases, storage, networking, IPs, DNS, KMS, secrets, observability, container registries, and IAM permissions. A DR region with only a handful of nodes cannot serve full production load.

If multiple services fail over to the same DR region, sum aggregate demand and define priorities. Never let individual service owners assume the entire DR capacity belongs solely to them.

## 7. Protecting Data and Consistency During Failures

### 7.1. Replicas and Replication Lag

Replication can be synchronous or asynchronous. Synchronous replication lowers the risk of losing committed data at the cost of higher latency and inter-replica connectivity dependence. Asynchronous replication lowers latency but can lose recent un-replicated writes if the primary dies.

Monitor replication lag, replica health, commit positions, and promotion conditions. Never promote a replica simply because it is online; check how current its data is and potential data loss relative to RPO.

### 7.2. Quorum and Split-Brain

Many distributed systems rely on quorum to elect leaders or commit writes. When a network partition splits nodes, neither side knows if the other is alive. If both sides declare themselves primary, split-brain produces conflicting writes and data corruption.

Verify quorum, fencing, leases, epochs, or consensus protocols. During network-partition drills, confirm only one side accepts writes as designed while the other rejects writes or enters safe mode.

### 7.3. Idempotency and Duplicate Transactions

When a process or link drops after a side effect occurred but before the caller got the response, the caller may retry. Use idempotency keys, deduplication, or transaction state machines to prevent duplicate orders, double charges, or duplicate events.

Test failures around commit boundaries: before write, after write before response, after publish before ack, and upon client retry. Inspect database and downstream state directly, not just HTTP status codes.

### 7.4. Message Delivery and Backlogs

For queues or streams, clarify whether technology and application semantics provide at-most-once, at-least-once, or exactly-once. Exactly-once at a single layer does not automatically guarantee once-only side effects across multiple external systems.

Test unacknowledged messages, consumer restarts, redeliveries, poison messages, dead-letter queues, and ordering guarantees. When consumers recover, ensure backlogs drain without overloading downstream systems or violating business ordering.

### 7.5. Backups and Data Recovery

Replication does not replace backups. Bugs, accidental deletions, or ransomware replicate straight to standbys. Maintain isolated backups with separated access rights and run regular restore tests. After failover or restore, verify integrity, reconcile data, and measure against approved RPO/RTO.

## 8. Application-Level Fault-Tolerance Controls

### 8.1. Timeouts and Bounded Retries

Every dependency call needs a timeout aligned with the request's latency budget. Retry only transient errors on repeat-safe operations, using exponential backoff and jitter to avoid synchronized storms.

Unbounded retries amplify incidents: slow dependencies build queues, retries add load, and recovery stalls. Use retry budgets, overall deadlines, and separate retryable errors from business errors.

### 8.2. Circuit Breakers

Circuit breakers halt calls to a dependency when error rates or timeouts breach thresholds, giving it room to heal and shielding caller resources. After a cooldown, breakers enter half-open to test recovery with bounded probes before closing.

Check thresholds, open durations, half-open probes, metrics, and fallbacks. Too sensitive, and healthy features break unnecessarily; too sluggish, and callers exhaust threads and connections.

### 8.3. Bulkheads and Concurrency Limits

Bulkheads isolate resource pools across features or dependencies so one failure cannot consume every thread, connection, or worker in the application. Concurrency and queue bounds enable controlled overload rejection.

Verify dedicated pools for critical dependencies, max concurrent call caps, queue bounds, and full-pool rejection behavior. Avoid spawning excessive tiny pools that fragment resources and complicate capacity math.

### 8.4. Graceful Degradation

When a component fails, maintain core functionality by disabling or downgrading non-critical capabilities. For instance, hide personalized recommendations when the recommendation engine fails; keep accepting orders while queueing notification emails.

Define degraded modes jointly with business stakeholders: which features turn off, which data can wait, what messaging users see, and who authorizes toggles. Avoid fallbacks that serve stale data or fake success where wrong decisions or data loss could result.

### 8.5. Load Shedding and Backpressure

Load shedding drops or deprioritizes non-essential traffic near saturation to safeguard core journeys. Backpressure signals producers to slow down when consumers fall behind. Both need clear thresholds, behavior, and error responses.

When shedding requests, return clear status codes and retry guidance without provoking instant retries. For queues, bound backlog depth, message age, and storage size to avoid disk exhaustion or retention breaches.

## 9. Controlled Fault-Tolerance Testing

### 9.1. Test Design Principles

Good experiments define a clear hypothesis, narrow blast radius, success criteria, abort conditions, and rollback plan. Start in representative test or staging environments; for production experiments, obtain proper approvals, strictly bound impact, and monitor live.

Before injecting faults, verify:

- Baselines and monitoring dashboards are ready.
- On-call, coordinators, and dependency owners know the test schedule.
- You can halt the test and restore state immediately.
- Real production data outside allowed scope is protected.
- Reserve quotas/capacity exist to absorb shifted load.
- Supporting services like DNS, IAM, KMS, and observability are healthy.

### 9.2. Chaos Engineering and Fault Injection

Chaos engineering uses hypothesis-driven experiments to observe system behavior under real or simulated faults. Fault injection includes killing processes, stopping containers, blocking networks, adding latency, saturating limits, or simulating zone loss.

Never inject random unbounded chaos and treat survival as proof. Start with one fault domain and increase complexity only after understanding prior results. An experiment succeeds when the system upholds defined behavior and operators detect/respond properly—even when it uncovers a gap to fix.

### 9.3. Game Days and Tabletop Exercises

A game day is a live hands-on drill across engineering and operations teams. A tabletop exercise walks through decisions, communication, and role handoffs without necessarily injecting live faults. The two complement each other: tabletops uncover process gaps; game days test actual system behavior.

Drills should assign an incident commander, technical operators, observers, a timeline scribe, and a communications lead. Observers log time to detect, time to decide, actions taken, outcomes, and improvement items.

### 9.4. Abort Conditions

Tests must halt immediately if predefined abort conditions occur, such as:

- Error rate or latency crosses safety limits.
- SLO burn rate spikes or a core business journey stalls.
- Reserve capacity nears exhaustion or faults spill into unrelated services.
- Real data faces risk of loss, corruption, or out-of-scope duplication.
- Rollback fails or operators lose communication.

Configure clear abort triggers and empower specific roles to pull the plug. Never wait until the end of a test window to evaluate blast radius.

## 10. Step-by-Step Drill for Process, Node, or Zone Loss

### Step 1: Select One Flow and Failure Domain

Pick a critical business flow, target component, and specific failure domain. Explicitly document out-of-scope components so results are not misinterpreted.

### Step 2: Define Hypothesis and Criteria

Example: "When one API pod is killed, the load balancer removes its endpoint within target time; new requests succeed via surviving replicas; committed transactions are not duplicated; on-call receives an alert if recovery exceeds threshold."

### Step 3: Verify Safety Preconditions

Check on-call availability, dashboards, runbooks, quotas, backups, test data, and abort criteria. Confirm fast rollback and strict blast-radius containment.

### Step 4: Capture Baseline

Record throughput, latency, error rate, saturation, replica counts, queue lag, replication lag, and business metrics. Record synchronized timestamps to build an accurate timeline.

### Step 5: Inject Controlled Fault

Execute the exact approved action: stop the process, make the node unavailable, or simulate zone loss. Change only one variable in initial runs so causality remains clear.

### Step 6: Observe Detection and Failover

Log exact timestamps for fault injection, health check failure, alert firing, on-call acknowledgment, traffic shift, replacement readiness, and business flow recovery.

### Step 7: Verify Data and User Experience

Execute representative transactions, reconcile database and downstream state, check for duplicates, dropped messages, backlogs, and consistency. Confirm users see expected behavior or designed degraded messaging.

### Step 8: Restore and Close Experiment

Return the system to desired topology, verify old nodes/zones cannot accept conflicting writes, drain backlogs, and confirm alerts clear. Log findings, owners, and due dates.

## 11. Illustrative Example: Order API Loses a Node

Suppose the Order API runs three replicas on Kubernetes spread across three nodes and publishes events to a message broker after writing orders to the database. The objective is continuing to accept orders when one node drops, within agreed latency and error bounds.

**Before the test:** the team confirms topology spread separates replicas, cluster capacity suffices to reschedule, and neither the database nor broker shares a failure domain with the target node. Dashboards show request rate, error rate, latency, pod readiness, node conditions, DB connections, and consumer lag. On-call knows the runbook and abort criteria.

**Fault injection:** the team simulates network loss on the test node. Kubernetes marks the node NotReady; traffic stops hitting the pod on the failed node once endpoints update. The scheduler spins up a replacement pod on another node.

**Observation:** during transition, a few in-flight requests fail. Clients retry with idempotency keys; the API checks keys and avoids duplicate orders. The database retains committed orders. Once the replacement process initializes, the outbox publisher resumes emitting events.

**Verification:** the team compares request counts, committed orders, and processed events. They verify zero unintended duplicates, zero lost committed transactions, and queue backlogs returning to normal. They record node-detection, rescheduling, readiness, and SLI recovery times.

**Assumption uncovered:** if the replacement pod fails to schedule because the node pool hit quota, the service drops to two replicas with insufficient reserve for peak traffic. ORR must record the capacity/quota gap and assign an owner. If the node-loss alert reaches on-call properly yet the runbook lacks steps to check volume attachments, update the runbook and re-test.

This example shows success is more than "a new pod started." You must prove the order flow stays accurate, data stays consistent, capacity holds, and operators can manage the incident.

## 12. Evidence for Operational Readiness Review

| Item | Evidence to Prepare | How to Verify |
|---|---|---|
| Failure domains | Topology map, placement rules, and shared dependencies | Pick any component and trace its blast radius |
| Redundancy | Replicas, quorum, zone spread, and capacity | Verify replicas physically reside in independent failure domains |
| Detection | Health checks, timeouts, alerts, and synthetic checks | Inject fault and measure detection/eviction time |
| Process failure | Restart policies, graceful shutdown, idempotency | Kill one process and verify in-flight requests/messages |
| Node failure | Scheduler, PDBs, topology spread, storage attachment | Simulate node unavailability and measure reschedule/recovery |
| Zone failure | Failover plan, quotas, routing, and replication | Rehearse shifting load and verify surviving-zone capacity |
| Data integrity | Replication lag, transaction logs, deduplication, reconciliation | Reconcile transactions before and after test |
| Degraded mode | Feature flags, load shedding, fallbacks, and policies | Fail dependency and verify core capabilities continue |
| Operations | Runbooks, on-call, escalation, and incident roles | Have on-call execute scenarios strictly using runbooks |
| Recovery | Timeline, RTO/RPO outcomes, backlog drain, failback | Compare actual measurements against approved targets |

Tie evidence to specific artifacts, configuration versions, environments, failure domains, timestamps, and operators. Reports saying only "test passed" without timelines, metrics, and criteria are insufficient to verify repeatability.

### 12.1. Evaluating Outcomes

Drill outcomes can be classified as:

- **Pass:** the system meets all agreed functional, data, timing, and operational criteria.
- **Conditional pass:** bounded gaps remain, active mitigations exist, and owners, due dates, and tracking are assigned.
- **Fail:** impact exceeds thresholds, data loss breaches RPO, capacity falls short, failover malfunctions, or required responders are unavailable.
- **Inconclusive:** test lacked preconditions, telemetry, or representative scope; redesign and re-run.

Never mark an inconclusive test as a pass. If a fault cannot be simulated due to environment constraints, document why and provide alternative evidence or a plan for testing in a suitable environment.

## 13. Runbooks and Incident Roles

Fault-tolerance runbooks should cover:

1. Symptoms and activation conditions.
2. Dashboards, logs, traces, and events to check.
3. How to identify the failure domain and blast radius.
4. Automatic failover triggers or manual failover commands.
5. Required permissions and approval authorities.
6. How to verify data, quorum, replicas, and endpoints.
7. Criteria to enter degraded mode or shed load.
8. Recovery, failback, and backlog-drain steps.
9. Communication channels, escalation, and incident closure checks.

During major incidents, the incident commander coordinates, domain engineers execute actions, a scribe maintains the timeline, and communications leads post status updates. Clear role division stops multiple responders from running conflicting failovers or config edits simultaneously.

## 14. Common Mistakes

**Counting replicas only.** Multiple replicas can share a node or zone. Verify actual placement and failure domains.

**Testing only graceful drains.** Drains rarely expose bugs from abrupt node or process crashes. Test both graceful shutdowns and sudden terminations as risk warrants.

**Restarting every instance on dependency failures.** Health checks overly coupled to external dependencies can reboot the entire fleet. Separate liveness from readiness.

**Unbounded retries.** Retry storms worsen dependency overload. Enforce timeouts, retry budgets, backoff, jitter, and circuit breakers.

**Failing over without checking data.** Replicas may lag or split-brain writes may occur. Verify replication, quorum, fencing, and reconciliation.

**Backup regions lacking quota.** DR configurations exist on paper but cannot provision compute, IPs, or storage when needed. Audit quotas and rehearse regional failover.

**Skipping failback tests.** Failing over cleanly does not prove failing back safely. Plan data synchronization and test failback separately.

**Omitting test abort criteria.** Fault injection can spill into sibling services. Define blast radius, guardrails, coordinators, and abort triggers upfront.

**Watching only infrastructure metrics.** CPU and pod counts can look green while transactions corrupt or messages drop. Validate business flows and data integrity.

## 15. Pre-Production Fault Tolerance Checklist

### Design and Failure Domains

- [ ] Process, node, zone, region, and dependency failure domains are mapped.
- [ ] Replicas are distributed across independent failure domains as required.
- [ ] Single points of failure and shared dependencies are documented.
- [ ] Remaining capacity after losing a component or failure domain meets service targets.

### Detection and Failover

- [ ] Liveness, readiness, startup probes, and synthetic checks have clear purposes.
- [ ] Timeouts and failure detectors are tuned to real system behavior.
- [ ] Traffic removes failed components and shifts cleanly to healthy ones.
- [ ] Restarts, rescheduling, failover, and failback have runbooks and owners.

### Data and Application Behavior

- [ ] In-flight requests/messages have safe retry or recovery behavior.
- [ ] Side-effect operations enforce idempotency/deduplication.
- [ ] Replication lag, quorum, fencing, and split-brain controls are verified.
- [ ] Queue backlogs, dead-letter queues, and message ordering are tested.
- [ ] Backup/restore, RPO/RTO, and data reconciliation have evidence.
- [ ] Graceful degradation, load shedding, and backpressure are defined.

### Drills and Operations

- [ ] Test scenarios exist for process, node, and relevant failure domains.
- [ ] Experiments specify hypotheses, baselines, pass criteria, and abort conditions.
- [ ] On-call receives accurate alerts and can execute runbooks successfully.
- [ ] Detection, failover, and recovery timelines are recorded.
- [ ] Findings have owners, priorities, due dates, and mitigations.
- [ ] Plans exist to re-test and review whenever architecture or load changes.

## 16. Sustaining Fault Tolerance Across the Service Lifecycle

Fault tolerance shifts whenever replicas are added, node pools change, databases migrate, brokers upgrade, DNS changes, traffic grows, or providers swap. Service owners and technical owners must revisit failure domains whenever changes alter topology or dependencies. Repeat drills based on service criticality and after major architectural changes.

After every incident or game day, analyze what worked well, what lagged, which behaviors caused cascading effects, and which assumptions proved false. Turn findings into tracked actions with owners and deadlines; update architecture, alerts, runbooks, capacity plans, and ORR criteria as needed.

A service earns a fault-tolerant assessment when its team can map failure domains, predict component-loss behavior, observe transitions, protect data integrity, and sustain business flows within approved bounds. Test evidence across processes, nodes, and zones confirms redundancy truly works and operations teams can respond effectively when production fails.
