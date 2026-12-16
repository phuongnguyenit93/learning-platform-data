# Selecting Permitted Local, Integration, Staging, or Exercise Environments

*Chapter: Environment and Data*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing must verify that a service maintains quality when load changes, processes or hosts fail, dependencies degrade, the network is disrupted, and data must be recovered. Results are valid only when the test environment fits the question to be answered, has representative data, is observable, and stays within the permitted scope.

Not every test needs to run in a production-like environment. Error-handling logic checks can start on a local machine; inter-service interaction checks require an integration environment; evaluating topology, autoscaling, and failover typically requires staging configured close to production; and high-impact exercises must be executed within an approved scope with operators and clear stop conditions. Choosing the wrong environment can produce flattering but unrepresentative results, or cause unintended impact.

This lesson explains how to select an environment based on the test objective, evaluate representativeness and isolation, prepare data, manage dependencies, determine execution permissions, and preserve evidence so results are reproducible.

## 1. Start from the Test Question

Select the environment after defining what must be proved. Environment names such as local, integration, or staging do not automatically indicate suitability for every test. You must clearly describe the fault, service behavior, data scope, and evidence to collect.

For example, if the goal is to verify that a retry handler does not create duplicate transactions when a dependency returns a timeout, a local or integration environment may be sufficient. If the goal is to measure traffic shifting time between two regions, the environment must have the corresponding topology and orchestration mechanism. If the goal is to verify that restoring from backup meets RTO/RPO, the expected backup, storage, logs, and recovery procedure along the intended path must be present.

Before choosing an environment, answer these questions:

- Which fault must be injected or observed: process crash, host loss, database failover, network partition, quota exhaustion, or data corruption?
- Which behavior must be verified: timeout, retry, circuit breaker, backpressure, failover, data recovery, or consistency?
- Is it necessary to simulate a single component or a multi-node, multi-zone, or multi-region topology?
- What load level, data size, and observation duration must be achieved?
- Which dependencies must be real, and which can be simulated?
- Is the data sensitive or does it have business impact?
- Where could the test cause disruption or data changes?
- Who has the authority to approve, operate, stop, and confirm recovery?
- What type of evidence is needed to conclude: metrics, logs, traces, transaction inventory, snapshots, or reconciliation?

A well-formed test question can be written as follows:

> In a staging environment with two application replicas and a primary/standby database, when one application replica is stopped while load is at 80 requests/second, does the system continue serving the order-creation flow within SLO thresholds, avoid creating duplicate orders, and return to normal capacity within the set deadline?

This question specifies the environment, topology, fault, load, business flow, and outcome to verify. Writing only "test failover" leaves the team unclear on which environment to prepare or what evidence is sufficient.

## 2. Environment Tiers and Suitable Scope

### 2.1. Local Environment

Local is an environment running on an engineer's machine or a personal sandbox, commonly used for development and testing individual components.

Suitable for:

- Checking error-handling logic, timeouts, retries, and idempotency at the library or single-service level.
- Creating controlled faults such as exceptions, process termination, invalid input data, or mocked dependencies.
- Testing parsers, validators, state machines, recovery logic, and duplicate message handling.
- Developing test data generation scripts and reconciliation tools.
- Quickly validating a hypothesis before moving to a multi-component environment.

Common limitations:

- Does not fully reflect production topology, network paths, storage, or schedulers.
- Personal machine resources may differ greatly from actual deployment hosts.
- A single database process does not represent replication, quorum, or failover.
- High load may be constrained by the generator machine's CPU, memory, and network.
- Mocked dependencies may not reflect real service quotas, latency, protocol errors, or consistency behavior.

Local is very useful for verifying mechanisms and logic, but local results should not be used to claim that multi-region failover or system-wide RTO/RPO has been verified.

### 2.2. Integration Environment

Integration connects multiple services and dependencies to verify communication contracts, data flows, and interactions between components.

Suitable for:

- Testing APIs across services, databases, caches, and message brokers.
- Verifying timeouts, retries, circuit breakers, fallbacks, and handling of unknown states.
- Testing message redelivery, idempotency, ordering, and dead-letter flows.
- Injecting latency or errors at one dependency while observing its caller service.
- Reconciling data across services and verifying event flows.
- Testing schema or contract changes that affect multiple components.

Common limitations:

- Node count or topology may be smaller than production.
- Some dependencies may still be stubs or provider sandboxes.
- Data and traffic are usually small, poorly reflecting cardinality and hot keys.
- You do not always have permission to simulate host loss, zone failure, or real quotas.
- Shared services may be modified by other teams in the same environment.

Integration is suitable for testing faults at communication boundaries and correctness of cross-service flows. When the environment is shared, a dedicated namespace, tenant, queue, database schema, or run identifier is needed to avoid collisions.

### 2.3. Staging Environment

Staging is a pre-production environment configured close to how the system will actually be deployed. The degree of similarity varies across organizations; differences must be measured and documented rather than relying on the name alone.

Suitable for:

- Testing multi-replica topologies, load balancers, autoscaling, and rolling deployments.
- Testing failover across nodes, availability zones, or regions if staging has the corresponding failure domains.
- Running load, stress, and soak tests at representative load levels.
- Testing backup/restore, replication lag, and post-recovery data reconciliation.
- Verifying monitoring, alerting, runbooks, and orchestration procedures.
- Evaluating application behavior with production-like configuration, resource limits, and dependencies.

Differences to check:

- Machine type, CPU/memory limits, storage performance, and network paths.
- Replica count, placement, and autoscaling policies.
- Database engine, version, replication configuration, and connection limits.
- Caches, brokers, quotas, and retry policies.
- Data volume, distribution, and age.
- Schedulers, backups, cleanups, and background jobs.
- Monitoring, sampling, alert routing, and operational permissions.

Staging is only a good representation when properties relevant to the hypothesis are kept sufficiently close to production. If staging has a single database while production has primary/standby across two zones, a database failover test on staging cannot prove production failover.

### 2.4. Permitted Exercise Environment

A permitted exercise is a testing activity with an approved scope, owner, schedule, target objects, and recovery plan. An exercise may take place in staging or a controlled area of production depending on organizational policy. The key point is that permissions and impact boundaries are defined upfront.

Suitable for:

- Rehearsing incident response procedures and cross-team coordination.
- Testing runbooks for failover, region switching, restore, or traffic shifting.
- Verifying alerts, paging, access permissions, and decision-making order.
- Testing recovery mechanisms that depend on human actions.
- Verifying service continuity when a failure domain is taken out of service.
- Evaluating post-incident reconciliation and communication procedures.

An exercise with real impact must specify:

- Permitted scope of services, tenants, regions, nodes, dependencies, and data.
- Start/end times and responsible owner.
- Allowed fault type, maximum intensity, and maximum duration.
- Traffic level and maximum acceptable impact.
- Automatic stop conditions and who has authority to stop immediately.
- How to remove faults, restore configuration, and verify data.
- Contacts and procedures when impact exceeds expectations.

Having access to an environment must not be inferred as having permission to inject faults. Read access, deployment access, data modification access, and fault injection permission are separate permissions. Perform only the exact authorized actions within the confirmed scope.

## 3. Environment Selection Matrix by Objective

| Test Objective | Local | Integration | Staging | Permitted Exercise |
|---|---|---|---|---|
| Retry and idempotency logic | Very suitable | Suitable | Can confirm end-to-end | Not needed if no operational question yet |
| Timeout between service and dependency | Quick simulation | Very suitable | Verify with production-like config | May be needed if relying on external side |
| Message redelivery and ordering | Logic simulation | Very suitable | Verify with real broker and topology | Can be used for operational rehearsal |
| Process crash/restart | Very suitable | Suitable | Verify orchestration and traffic | Used when testing real runbooks |
| Host/node failure | Limited | Limited | Suitable if multi-node | Requires permitted scope |
| Zone/region failover | Not representative | Usually insufficient | Suitable if topology matches | Usually requires coordinated exercise |
| Load/stress/soak | Only for small trials | Limited | Usually most suitable | Only when scope and load are permitted |
| Backup/restore | Tool or logic checks | Integration checks | Production-like procedure checks | May require periodic exercises |
| End-to-end RTO/RPO | Insufficient evidence | Partial checks possible | Measurable in suitable topology | Required to verify real operational procedures |
| Data corruption/reconciliation | Synthetic data | Suitable for integration flows | Suitable with safe data copies | Needs tight control if affecting real systems |

This matrix is only an initial guide. Select the environment based on the failure mode and required evidence, not merely convenience. If an environment lacks the needed topology or data, explicitly document the limitations of the conclusion.

## 4. Assessing Environment Representativeness

### 4.1. Comparing Attributes That Affect Outcomes

An environment may match production in application version yet differ greatly in database, data, or network. Create a comparison table for attributes relevant to the test.

| Attribute | Evaluation Question | Impact If Different |
|---|---|---|
| Build/runtime | Are the commit, runtime, and libraries the same? | Different error or performance behavior |
| Topology | Are replica counts, zones, regions, and routes equivalent? | Cannot test real failover |
| Resource limits | Are CPU, memory, file descriptors, and connection pools close? | Different saturation points |
| Storage | Are volume type, IOPS, latency, and durability equivalent? | Write/restore results unrepresentative |
| Network | Are RTT, bandwidth, packet loss, and DNS paths close? | Does not reflect real timeouts or partitions |
| Dependency | Are versions, quotas, limits, and configs equivalent? | May miss dependency failures |
| Data profile | Are volume, cardinality, hot keys, and data age representative? | Queries, caches, and replication behave differently |
| Traffic | Are request mix, concurrency, and bursts representative? | SLIs and throughput cannot be compared |
| Operations | Are alerts, schedulers, backups, and runbooks similar? | Cannot verify recovery procedures |

Not every attribute has to match production. Select those causally linked to the hypothesis. For example, when testing client retry logic, full multi-region simulation is unnecessary. When testing region failover, a multi-region topology is essential.

### 4.2. Rating Representativeness

Each attribute can be rated across three levels:

- **Equivalent:** the relevant attribute is kept at the same value or behavior for the test objective.
- **Limited representation:** differences are known, explainable, and do not invalidate the question.
- **Not representative:** essential components or conditions are missing to verify the hypothesis.

Example:

| Attribute | Rating | Notes |
|---|---|---|
| Application build | Equivalent | Same commit and runtime |
| Replica count | Limited representation | Staging has 2 replicas, production has 6 |
| Database failover | Not representative | Staging has only one instance |
| Request mix | Equivalent | Uses the same read/write ratio |
| Data volume | Limited representation | Only 30% of production scale |
| Monitoring | Equivalent | Same metrics and alert rules |

With the environment in this example, you can draw conclusions about retries and two-replica behavior under the tested load, but not about database failover. Conclusions must be tied to what was actually verified.

### 4.3. Do Not Generalize from Non-Equivalent Results

If staging lacks the same zone count, lacks real quotas, or has much smaller data, the report must state this clearly. Do not turn a "pass" result into a claim that the entire system meets production SLOs without evidence covering critical failure domains.

When a full environment cannot be built, the hypothesis can be split into parts:

- Test logic and error handling locally.
- Test contracts and data flows in integration.
- Test topology and capacity in staging.
- Rehearse failover or restore within a permitted scope.
- Combine evidence from the parts while keeping each part's limitations explicit.

This split allows testing progress without conflating different tiers of evidence.

## 5. Environment Isolation and Impact Boundaries

### 5.1. Resource Isolation

The environment must be sufficiently isolated so one test does not affect out-of-scope workloads. Measures may include:

- Dedicated cluster, namespace, or project.
- Dedicated test tenant and accounts.
- Dedicated database/schema, bucket, topic, and queue.
- Network policies or security groups restricting connectivity.
- Quotas for CPU, memory, storage, requests, and connections.
- Resource names tagged with run ID for easy identification and cleanup.
- Restricted deployment zones and allowlist of permitted endpoints.

Isolation is not just creating a namespace. If two namespaces still share a database, broker, node, or quota, fault injection can cause cross-scope impact. Identify shared dependencies and how load or access to them is restricted.

### 5.2. Data Isolation

Test data should have clear identifiers, be reproducible, and have a cleanup method. Use synthetic data or data processed in compliance with security policy. Do not copy sensitive data to less-controlled environments just to make a dataset look like production.

A test dataset should record:

- Data source and responsible owner.
- Schema and version.
- Volume, record count, and distribution.
- Anonymization or synthesis rules.
- Snapshot, seed, or generation version identifier.
- Read/write permissions and retention period.
- How to reset, delete, or destroy data after the test.

If using anonymized data, verify that relational fields, distributions, and business constraints remain sufficient for testing. Over-anonymized data can break key relationships, uniqueness, or hot-key distributions needed for the test.

### 5.3. Blast Radius Limits

Blast radius is the scope of systems, users, or data that could be affected if a fault spreads. Before running, define:

- Components permitted for fault injection.
- Shared components that could be indirectly affected.
- Maximum requests, tenants, or nodes that may be impacted.
- Maximum load rate and maximum duration.
- Stop trigger thresholds.
- How to roll back or remove the injector.
- Who has stop authority and the communication channel.

Reliability tests should limit faults along one dimension at a time if the goal is root-cause understanding. Once individual faults are verified, the team can design justified combined scenarios and evaluate blast radius beforehand.

## 6. Choosing Data Fit for the Environment

Data determines many performance and reliability behaviors: query plans, cache hit rates, replication lag, queue backlogs, transaction duration, and reconciliation capability.

### 6.1. Data Options

| Data Type | Characteristics | When Suitable | Limitations |
|---|---|---|---|
| Synthetic data | Generated from rules or generators | Testing schemas, load, volume, and edge cases | May lack realistic distributions |
| Anonymized data | Based on real data structure with sensitive fields removed or transformed | Testing queries, cardinality, and business flows | Must verify re-identification risk and data relationships |
| Staging snapshot | Data state created for the test environment | Reproducing runs and restores | May differ from production data |
| Small fixture | Minimal, purposeful set of records | Testing logic, boundary errors, and invariants | Does not represent high load or large scale |
| Synthetic workload data | Generated according to simulated distributions and behaviors | Load, stress, soak, and fault injection | Quality depends on the generation model |

Choose data according to the hypothesis. Testing idempotency requires unique IDs and duplicate cases. Testing replication lag requires an update sequence whose ordering can be determined. Testing data corruption requires checksums or invariants to detect discrepancies. Testing capacity requires sufficient representative volume and distribution.

### 6.2. Maintaining Representative Data Distribution

Do not merely copy total row counts. Examine:

- Key cardinality and hot-key ratio.
- Record distribution by tenant, region, or time.
- Read/write ratio and payload sizes.
- Ratio of new/old records and update frequency.
- Relationship depth across tables or objects.
- Index sizes and cache hit rates.
- Message counts, partitions, and key distribution.
- Rare but critical data cases.

A test table with one million uniformly distributed rows may behave very differently from a production table with the same row count where a few tenants account for most traffic. Data must represent access shapes and relationships, not just total size.

### 6.3. Normalizing State Before Each Run

To compare control and treatment, restore the same snapshot or run the same seeding procedure. Normalize:

- Warm/cold cache state.
- Queue depth and consumer offsets.
- Initial replica lag.
- Connection pools and process state.
- Schedulers and background tasks.
- Database statistics or index state where relevant.
- Pending transactions.
- Reconciliation datasets and initial sequence markers.

If state cannot be reset, document differences and evaluate whether they affect the hypothesis. Never silently ignore pre-run queue backlogs or cache states.

## 7. Managing Real Dependencies, Sandboxes, and Stubs

A test environment may combine real dependencies, provider sandboxes, emulators, or stubs. Each option provides a different level of evidence.

### 7.1. When to Use Real Dependencies?

Use real dependencies in the test environment when the question requires verifying actual behaviors such as:

- Replication, failover, or consistency.
- Connection limits and quotas.
- Transaction commit, durability, and lock behavior.
- Broker acknowledgement, redelivery, and ordering.
- Dependency latency, throughput, or resource limits.

Ensure the real dependency is a permitted test instance or tenant with dedicated data and load limits. A production API or shared database does not automatically qualify as a valid test dependency.

### 7.2. When to Use Sandboxes or Emulators?

Sandboxes fit when a provider offers a test environment with a similar contract but isolated data and impact. Emulators can simulate protocols, states, or certain limits to enable repeatable conditions.

Before using, check:

- Are API behavior and schemas compatible?
- Are error codes and retry semantics the same?
- Are quotas, latency, and connection limits representative?
- Are authentication, TLS, and token expiry simulated?
- Does the sandbox support the required failure states or failovers?

Sandboxes generally do not prove production provider capacity, durability, or SLAs. Reports must state which parts were simulated.

### 7.3. When to Use Stubs?

Stubs or fake dependencies are useful for testing the caller service's logic, such as returning timeouts, 5xx errors, malformed responses, or scripted latency. They help produce reproducible faults and enable fast checks.

However, stubs typically do not fully simulate:

- Real connection pools and socket behavior.
- DNS, TLS, routing, and network partitions.
- Ambiguous transaction commit states.
- Replication lag or consistency.
- Quotas, throttling, and capacity.
- Internal dependency failure modes.

Therefore, stubs suit reaction-logic testing, while integration/staging must verify real interactions when the hypothesis depends on protocols or infrastructure.

### 7.4. Dependency Selection Table

| Dependency | Stub/Fake | Sandbox/Emulator | Real Instance in Test Environment |
|---|---|---|---|
| Database | Caller error and response checks | Partial protocol checks | Transactions, replication, failover, and restore |
| Cache | Miss, timeout, stale responses | Some cache behaviors | Eviction, capacity, and persistence if applicable |
| Message broker | Publish/consume error logic | Protocol and partial redelivery | Ordering, partitions, acknowledgement, and backlog |
| External API | Timeouts, 429, 5xx, schemas | Sandbox contracts and quotas | Real behavior only when permitted and necessary |
| DNS/network | Insufficient for network path simulation | Simulates some faults | Testing routing, partitions, and TLS in real topology |

## 8. Selecting Environments by Reliability Test Objective

### 8.1. Process Crash and Restart Testing

Local suits verifying how the application handles shutdown, restart, and in-flight requests. Integration suits testing message redelivery or requests through a gateway. Staging suits verifying readiness, load balancers, schedulers, and rolling restarts.

Required evidence:

- Time the process stopped and the new process became ready.
- Whether in-flight requests/messages were lost or duplicated.
- Proper changes in health and readiness.
- Traffic shifted away from the failed instance.
- Business flows resuming and data correctness.

### 8.2. Dependency Failure Testing

Integration is usually the first choice because the service and dependency must communicate over real protocols or a sandbox. Staging fits when evaluating pools, quotas, autoscaling, and circuit breakers close to production.

Required evidence:

- Dependency latency/errors and retry counts.
- Pool wait, queuing, and saturation in the caller service.
- Proper circuit breaker, fallback, or backpressure activation.
- No lost or duplicate transactions.
- Independent flows unaffected beyond thresholds.

### 8.3. Network Fault Testing

Local can check client timeout logic. Integration can inject latency or packet loss in a test network segment. Staging suits testing routing, DNS, TLS, multiple nodes, and partitions.

Required evidence:

- RTT, packet loss, retransmissions, and DNS/TLS errors.
- Deadline and retry behavior.
- Quorum, leader state, and split-brain prevention if applicable.
- Business outcomes during the partition.
- Synchronization and recovery time after connectivity returns.

### 8.4. Load, Stress, and Soak Testing

Staging is usually more suitable because resource limits, topology, and dependencies must be close to production. Local only fits quick checks or micro-benchmarks; results do not represent whole-service capacity.

Required evidence:

- Expected and actual load profiles.
- Requests sent/received/completed.
- p50/p95/p99, error rates, and throughput.
- CPU, memory, I/O, connection pools, and queues.
- Resource trends across multiple soak windows.
- Backlog and resource state after load decreases.

### 8.5. Failover and Data Recovery

Staging needs standby topology, backups, and logs suitable for testing the procedure. A permitted exercise may be necessary when verifying operational coordination or real region failover capability.

Required evidence:

- Timeline of fault, detection, decision, failover/restore, and service restored.
- Replica state, transaction sequence, or log position.
- Observed RTO/RPO.
- Confirmed transactions lost, duplicated, or pending.
- Invariants, checksums, and post-recovery reconciliation.
- Backlog clearance and fully recovered state.

## 9. Execution Permissions and Approval Process

Higher impact requires stricter scope and coordination. Before running, determine permissions for each action type.

| Action | Permission Question to Confirm |
|---|---|
| Read metrics/logs/traces | Does the executor have permission to view that data and scope? |
| Generate test data | Are the dataset, tenant, and volume permitted? |
| Increase load | Are request limits, duration, and resources approved? |
| Stop process/node | Is there permission to affect the exact instance or failure domain? |
| Inject network fault | Are the network scope, routes, and endpoints permitted? |
| Modify dependency | Which instances/quotas may be changed and who is responsible? |
| Restore/rollback | Are backups, runbooks, verifiers, and a recovery plan in place? |
| Exercise with real impact | Are approval, time window, notifications, and stop authority in place? |

Approvals should specify targets, actions, timing, limits, and responsible persons. A broad permission like "may use staging" does not imply permission to stop every node or exhaust every dependency in staging.

If a production exercise or shared system exercise is needed, organizational approval processes must be followed. Execute only once scope, coordinator, stop conditions, and recovery plan are confirmed. If any essential condition is missing, move the scenario to a safer environment or narrow the test objective.

## 10. Stop Conditions and Recovery Plan

Every test needs stop conditions before injecting faults or increasing load. Conditions must be observable and tied to specific actions.

Examples:

- Error rate exceeds the agreed safety threshold.
- Critical flow latency exceeds limits within a defined window.
- Resources approach limits that could affect other workloads.
- Queues or backlogs grow beyond thresholds without stabilizing.
- Test data exhibits loss, duplication, or discrepancies outside expected bounds.
- Telemetry drops, leaving operators unable to observe impact.
- Fault spreads to out-of-scope dependencies or tenants.
- The injector or orchestrator can no longer stop cleanly under control.

A recovery plan must specify:

1. How to disable or remove the fault injector.
2. How to restore configuration and routes to initial state.
3. How to restart or fail back components if permitted.
4. How to inspect queues, replicas, and connection pools.
5. How to reconcile data and handle pending transactions.
6. How to confirm service restored and fully recovered.
7. Who confirms completion and how the timeline is recorded.

Do not start a test without knowing how to stop it or having evidence that initial state can be restored within the permitted scope.

## 11. Environment Profile and Evidence to Preserve

Each run should have a record describing enough context for others to understand the conditions under which results were produced.

### 11.1. Environment Metadata

- Environment ID and run ID.
- Build, commit, runtime, and schema version.
- Application configuration, feature flags, and resource limits.
- Topology, replica count, zones/regions, and dependencies.
- Dataset, snapshot/seed, volume, and distribution.
- Load profile, request mix, and run duration.
- Load generator, injector tools, and versions.
- Operator, approver, and permitted scope.
- Start/end timestamps, stop conditions, and unexpected events.

### 11.2. Technical Evidence

| Evidence | Contents |
|---|---|
| Metrics | SLIs, latency percentiles, error rates, throughput, resource utilization |
| Logs | Process events, dependency errors, restarts, failovers, and operator actions |
| Traces | Request paths across services and dependencies |
| Infrastructure events | Node conditions, scheduling, networking, storage, and autoscaling |
| Data evidence | Transaction IDs, checksums, invariants, replication positions, and reconciliation |
| Experiment artifacts | Run ID, load profile, fault parameters, config snapshot, and results |

Store raw data or reproducible queries alongside dashboard screenshots. A single dashboard screenshot is usually insufficient to recalculate percentiles, verify denominators, or reconcile transactions.

## 12. Environment Selection Decision Template

The following template helps document why an environment was chosen and the limits of its conclusions:

~~~yaml
experiment:
  id: "<experiment-id>"
  service: "<service-name>"
  objective: "<reliability question>"
  failure_scenario: "<fault or recovery scenario>"

environment_decision:
  selected_type: "local | integration | staging | permitted_exercise"
  environment_id: "<environment-id>"
  rationale: "<why this environment is suitable>"
  approval_reference: "<approval or policy reference>"
  owner: "<responsible team/person>"
  allowed_scope:
    services: ["<service>"]
    nodes_or_zones: ["<node or zone>"]
    tenants_or_datasets: ["<test tenant or dataset>"]
  prohibited_scope: ["<shared or out-of-scope resource>"]

representativeness:
  build_runtime: "<equivalent or difference>"
  topology: "<equivalent or difference>"
  resource_limits: "<equivalent or difference>"
  dependencies: "<real, sandbox, emulator or stub>"
  data_profile: "<snapshot, synthetic profile or fixture>"
  workload: "<rate, concurrency and request mix>"
  known_gaps: ["<gap and effect on conclusion>"]

data_controls:
  source: "<synthetic, anonymized or approved snapshot>"
  schema_version: "<version>"
  seed_or_snapshot: "<identifier>"
  initial_state: "<cache, queue, replica and pending work>"
  cleanup_method: "<approved cleanup procedure>"

safety:
  max_load: "<limit>"
  max_fault_duration: "<limit>"
  stop_conditions: ["<observable condition>"]
  stop_authority: "<person or role>"
  recovery_runbook: "<reference>"
  data_reconciliation: "<method>"

evidence:
  run_id: "<unique-run-id>"
  metrics: ["<metric references>"]
  logs_traces: ["<log or trace references>"]
  infrastructure_events: ["<event references>"]
  result_limitations: ["<what this environment cannot prove>"]
~~~

All placeholders must be replaced with actual details. If approval or permission to act is absent, do not record assumptions that the action was authorized.

## 13. Example: Choosing Environments for a Scenario

Suppose the team wants to verify that the order service handles database latency without creating duplicate orders and without impacting the product read flow.

The work can be split across test runs:

| Stage | Environment | Question | Evidence |
|---|---|---|---|
| Initial logic | Local | Are retries bounded and does idempotency work? | Unit/integration tests, transaction states |
| Dependency interaction | Integration | Do timeouts, pool wait, and circuit breakers react properly? | Traces, dependency metrics, duplicate checks |
| Load and capacity | Staging | Under representative load, does latency spill over to the read flow? | p95/p99, throughput, pools, resources |
| Recovery exercise | Staging or permitted exercise | During database failover, are RTO/RPO and reconciliation met? | Timeline, LSN, probes, transaction reconciliation |

In this example, local catches logic bugs quickly; integration verifies real contracts; staging verifies load and topology; exercises verify runbooks and recovery. Do not use local results to claim database failover meets RTO/RPO.

## 14. Common Mistakes

- **Choosing environments by name:** assuming staging always mirrors production. Compare topology, resources, dependencies, and relevant data.
- **Using local to conclude multi-region failover:** local lacks the required failure domains. Move the test to an environment with matching topology.
- **Using dependency stubs to prove durability:** stubs only test reaction logic. Use real dependencies in a test environment when testing commits, replication, or restores.
- **Using small, simple data for load tests:** ignores hot keys, cardinality, and data relationships. Build profiles close to real behavior.
- **Moving sensitive data to less-controlled environments:** increases data exposure risk. Use synthetic or policy-compliant processed data.
- **Treating access as fault-injection permission:** read or deploy access does not grant permission to stop nodes, alter routes, or generate heavy load. Confirm specific permissions for each action.
- **Failing to isolate shared dependencies:** test faults can impact other teams. Define blast radius and resource limits.
- **Not normalizing initial state:** differing cache, queue, or replica lag skews results. Record and reproduce snapshots/states.
- **Lacking stop and recovery paths:** faults continue after operators lose control. Verify injectors and runbooks before running.
- **Extrapolating results beyond evidence:** a passing staging test does not prove all of production. Document environment conditions and gaps.
- **Not saving metadata and run ID:** results cannot be reproduced. Save configs, datasets, load, faults, and artifacts with the run.

## 15. Pre-Start Checklist

- [ ] Test question, fault, and failure to verify have been described.
- [ ] Selected environment has topology and dependencies matching the hypothesis.
- [ ] Differences from production have been documented and their impact assessed.
- [ ] Permitted scope, tenants, nodes, dependencies, and data are defined.
- [ ] Read, write, deploy, and fault-injection permissions are confirmed separately.
- [ ] Synthetic, anonymized, or snapshot data has clear source and version.
- [ ] Cache, queues, replicas, and initial state are reproducible.
- [ ] Load profile and load generator capacity have been verified.
- [ ] Metrics, logs, traces, and time synchronization are ready.
- [ ] Blast radius, stop thresholds, and stop authority are defined.
- [ ] Fault-removal, rollback, and recovery runbooks have been checked.
- [ ] A post-test data reconciliation method is in place.
- [ ] Run ID and metadata are stored with the evidence.
- [ ] Conclusion limitations by environment are clearly documented.

Selecting the right environment enables reliability testing to produce trustworthy evidence without exceeding permitted scope. Local fits logic verification, integration fits interaction checks, staging fits evaluating production-like topology and load, and permitted exercises verify operational procedures with real impact. Combining environment selection with representative data, isolation, execution permissions, stop conditions, and post-recovery reconciliation allows the team to draw clear conclusions about what has been verified and what still requires testing.
