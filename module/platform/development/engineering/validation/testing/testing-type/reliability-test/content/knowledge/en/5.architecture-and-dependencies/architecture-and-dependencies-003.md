# Single Points of Failure and Shared Resources

A system with multiple servers or multiple instances does not necessarily have strong fault tolerance. If all instances depend on a single DNS resolver, a single secret store, a single database cluster, a single network path, or a shared bounded resource, an incident at that point can still bring down the entire service. Such components and resources must be identified during reliability testing because they can create a **Single Point of Failure (SPOF)** or a **common-cause failure**.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, soak testing, fault injection, failover, and disaster recovery. Its goal is to help testers read architectures along dependency paths, find shared resources that amplify blast radius, design controlled fault scenarios, and gather evidence showing that the system still meets requirements when a critical component or resource fails.

## 1. What Is a Single Point of Failure (SPOF)?

A **Single Point of Failure** is a component, resource, or mechanism whose breakdown, unavailability, or inaccessibility prevents a critical system feature from continuing to operate as required. A failure point can be hardware, software, a network link, a platform service, a configuration, access permissions, or a manual step in an operational procedure.

Examples:

- A service running on only one server. If the server breaks, the service stops.
- Multiple redundant application instances all writing to a single database with no replica capable of taking over. If the database fails, writes halt.
- Nodes distributed across multiple zones that all use a single DNS resolver. If the resolver fails, applications cannot resolve service names.
- Two data regions exist, but the required encryption key resides only in a key management service without a backup access path. Data remains intact, yet the application cannot decrypt it to serve requests.
- A failover procedure requires one specific person with access rights or manual actions through a control plane residing inside the failing zone.

A SPOF is defined by **feature and service requirements**. A component might be a single point of failure for the payment flow yet have no impact on product catalog browsing. Therefore, when evaluating, specify which business flows are affected and what level of degradation is acceptable.

A shared component is not automatically a SPOF. If that component is deployed redundantly, with replicas in independent failure domains, sufficient capacity to absorb load, and a verified switchover mechanism, it may no longer be a single point of failure. Conversely, two replicas sharing a power source, network path, or common misconfiguration can still fail simultaneously.

## 2. Shared Resources and Common Dependency Risks

A **shared resource** is a component, service, or capacity limit used concurrently by multiple instances, services, tenants, or business flows. Sharing resources reduces cost and simplifies operations, but also creates a wide blast radius if that resource fails, runs out of capacity, or is overconsumed by one party.

Resource groups commonly requiring inspection include:

| Group | Examples | Risk on failure or overload |
|---|---|---|
| Network and name resolution | DNS, load balancer, gateway, NAT, network path, firewall | Cannot reach dependencies, mass timeouts, or loss of backup access path |
| Identity and security | Identity provider, token service, secret manager, KMS, certificates | Unable to log in, fetch secrets, decrypt, or start new instances |
| Storage and data | Database cluster, storage volume, object storage, backup system | Loss of read/write capability, disk exhaustion, replica lag, or inability to restore data |
| Asynchronous processing | Message broker, queue, stream platform, scheduler | Queue buildup, delayed messages, unprocessed tasks, or repeated redelivery |
| Compute resources | CPU, RAM, thread pool, connection pool, file descriptors | Resource exhaustion, rising latency, request rejections, or cascading failures |
| Control plane | Orchestrator, control plane, central configuration, registry | Unable to deploy new instances, update configs, or execute failover |
| Operations and people | Admin accounts, runbooks, approvers, on-call tooling | Delayed detection, inability to decide, or lack of permissions to recover |

A resource can be a single point of failure in two ways. First, it is a mandatory component with only a single copy. Second, it has multiple copies, but those copies are affected together by a common cause—such as simultaneous bad config rollouts, simultaneous certificate expiration, or lost connectivity to a shared identity system.

Beyond total outages, observe **partial degradation**. Slow DNS responses, a broker accepting messages but failing to consume them fast enough, a database still readable yet unable to accept writes, or a rate-limited KMS can all push the system past its SLO before the component is considered "down."

## 3. Reading Architecture Along Dependency Paths

To find SPOFs, do not just look at server diagrams. Trace the path of a transaction from the user across services, resources, and operational actions until completion.

For example, an order creation request might pass through:

1. DNS resolving the API name and the load balancer routing the request.
2. API gateway validating the token via the identity provider.
3. Order service fetching configuration and secrets from the secret management system.
4. Service writing the order to the database and publishing a message to the broker.
5. Consumer processing inventory and calling the payment service.
6. Logs, metrics, and traces being sent to the observability platform to detect errors.

At each step, determine which components are mandatory, which can be temporarily skipped, how timeouts/retries work, and what state the transaction enters if a dependency stops responding. Also inspect the recovery path: where new instances are created, where they pull configs from, which accounts authenticate them, and how backups and encryption keys are accessed.

The diagram below illustrates a service with multiple instances that still depends on shared resources. Shared dependency paths must be treated as failure domains capable of affecting multiple instances at once.

```mermaid
flowchart TD
    U[User] --> LB[Load balancer]
    LB --> A1[Application instance A]
    LB --> A2[Application instance B]
    A1 --> DB[(Shared database)]
    A2 --> DB
    A1 --> DNS[Shared DNS resolver]
    A2 --> DNS
    A1 --> IDP[Shared identity provider]
    A2 --> IDP
    A1 --> KMS[Shared key management]
    A2 --> KMS
```

In the diagram, there are two application instances, yet the database, DNS, identity provider, and KMS are all shared dependencies. If the database lacks a takeover mechanism, write functionality can stop. If DNS fails, all instances can simultaneously lose the ability to locate dependencies. If KMS becomes unreachable, services may fail to decrypt secrets or data. Application instance count alone cannot eliminate these risks.

### 3.1. Building a Dependency Map

A useful dependency map should contain:

- Component/resource name and responsible owner.
- Business flows using it and criticality level.
- Deployment location, failure zone, and shared physical/logical resources.
- Capacity limits, quotas, connections, throughput, and rate limit policies.
- Redundancy, failover, retry, timeout, cache, or fallback mechanisms.
- Monitoring, alerting, and recovery procedures.
- Dependencies of the backup path itself and operational tooling.

Map in both forward and reverse directions. Forward mapping answers what a request needs to complete. Reverse mapping answers which flows, tenants, and zones are affected if a component breaks. The map must be updated when architecture, configuration, or providers change.

## 4. Distinguishing SPOF, Bottleneck, and Common-Cause Failure

These three concepts are related but not synonymous.

- **SPOF:** a single failure point that can cause a critical feature to lose its ability to serve as required.
- **Bottleneck:** a component or resource limiting the throughput or latency of the entire flow. It may not have failed yet, but prevents the system from meeting its SLO as load rises.
- **Common-cause failure:** multiple supposedly redundant components failing together due to one cause or a shared failure domain.

For example, a single database can be both a SPOF and a bottleneck. A database cluster with multiple nodes all placed in the same zone might not be a SPOF when one node fails, yet remain vulnerable to a common-cause failure during a zone outage. A DNS resolver with two replicas that both share a single network route can still lose connectivity simultaneously.

| Signal | Question to ask | Evidence to look for |
|---|---|---|
| Single component | If this component stops, which features stop with it? | Dependency map, redundancy state, component shutdown test results |
| Resource hitting limits | Under rising load, which resource hits its threshold first? | CPU, memory, pool usage, queue depth, throughput, latency, and rejections |
| Multiple copies failing together | Do copies share power, network, configuration, identity, or control plane? | Failure domain diagram, incident history, fault injection, and failover results |

Do not label SPOFs merely by technology stack lists. A service may use multiple databases yet still share a single schema, credential, storage account, or key management system. Risks often lie in the relationships between components.

## 5. Failure Domains and Redundancy Independence

A **failure domain** is the scope of components that can be affected simultaneously by a single event. Domains can exist at multiple levels:

- A process or container.
- A host or rack.
- A zone or data center.
- A region or wide-area network.
- A cloud account, control plane, or provider.
- A configuration, credential, certificate, or release applied simultaneously.

Placing two instances on two different servers is insufficient if both sit in a rack that loses power. Placing database replicas in two zones increases zone fault tolerance, yet both can still be affected together by a revoked credential, a replicated accidental deletion, or an application bug writing corrupt data.

When assessing redundancy independence, verify these questions:

1. Are replicas separated across power, network, storage, and zone domains?
2. Do they share DNS, identity provider, secret manager, KMS, registry, or control plane?
3. Are configs and releases deployed simultaneously in a way that spreads errors to all replicas?
4. Do standby systems have enough CPU, RAM, connections, and throughput to absorb all required load?
5. When the primary fails, do failover detection and orchestration depend on the failing component itself?
6. Are there mechanisms to prevent split-brain and designate a single node with write authority?

A redundant architecture has value only when the backup path is sufficiently independent from the primary path, has takeover capacity, and has been rehearsed under appropriate conditions.

## 6. How Shared Resources Degrade Reliability

### 6.1. Connection Pool and Thread Pool Exhaustion

Multiple instances share a single database or external service. Each instance has its own pool, yet the total number of connections can exceed the dependency's limit. When one instance retries continuously or requests hang, pools are exhausted; new requests wait, timeouts climb, and failures spread.

Testing must measure active connections, waiting connections, pool wait times, timeouts, retries, and completed requests. Test increasing load, slowing dependencies, and stopping a consumer to verify that timeouts, pool limits, backpressure, and circuit breakers behave as designed.

### 6.2. Storage Space or Inode Exhaustion

Logs, temporary files, queue data, or snapshots may share a volume. When disk space or inodes run out, applications may fail to write data, create temp files, or start up. A noisy logging service can cause other components to fail if they write synchronously to the same volume.

Monitor capacity, growth rates, alert thresholds, behavior when hitting quotas, and cleanup procedures. Check both cases where capacity recovers but applications fail to resume automatically, and cases where deleting logs destroys diagnostic evidence.

### 6.3. Broker and Queue Overload

A shared broker serves multiple producers and consumers. One group of producers can hog resources, increase latency, or starve consumers of critical flows. When consumers stop draining, queues grow and can exert backpressure onto databases or storage.

Measure queue depth, oldest message age, consumer lag, publish/consume rates, retries, dead-letter queues, and disk space. Test with one tenant or flow generating heavy load to see whether quotas, partitions, priorities, and backpressure protect other flows.

### 6.4. DNS, Identity, and Key Management Services

These foundational services are often less visible in business diagrams yet have a massive blast radius. DNS failures or expired caches can prevent applications from locating dependencies. Identity provider outages can stop new requests from authenticating or block operators from accessing recovery tools. Unavailable KMS/secret managers can stop new instances from starting, data from decrypting, or backups from restoring.

Check caching and TTLs, fallback resolvers, issued tokens, credential lifetimes, emergency access permissions, backup decryption capability, and control plane dependencies. Never assume existing sessions will stay safe or work indefinitely when the identity service stops.

### 6.5. Noisy Neighbors and Resource Contention

A tenant, background job, or service can overconsume shared CPU, I/O, bandwidth, connections, or quotas. Other flows slow down even with no direct bug in their own code. This is a reliability risk because a service can breach SLOs while every individual component reports healthy status.

Test with skewed load: increase load on one tenant, run background jobs, or generate heavy I/O within test limits. Observe latency and error rates of other tenants while verifying quotas, rate limits, scheduling, bulkheads, and resource prioritization.

## 7. Reducing Risks from SPOFs and Shared Resources

Not every shared resource needs to be eliminated. Risks can be mitigated by designing redundancy, isolating blast radius, and ensuring recovery paths do not rely on the same failure point.

### 7.1. Eliminating or Mitigating Single Points of Failure

- Deploy multiple instances across distinct failure domains.
- Use database replication or clusters with clear leader election and write-authority transfer.
- Add redundancy for DNS, network, gateway, identity, and critical platform services according to system capability.
- Keep backups isolated from the primary environment and test restores regularly.
- Prepare emergency access permissions, backup credentials, and runbooks executable by multiple people.

### 7.2. Resource Isolation and Blast Radius Limits

Bulkheads, quotas, dedicated pools, rate limits, data partitioning, separate queues, or prioritization by business flow prevent one tenant or dependency from consuming everyone's resources. Choose appropriate limits to avoid over-fragmenting resources, which raises cost or causes load imbalance.

Timeouts, retries with backoff and jitter, circuit breakers, bounded queues, and backpressure help the system respond in a controlled manner when dependencies slow down. Retries must be bounded and account for operation idempotency; retrying an unsafe payment command can create duplicate transactions.

### 7.3. Designing Degradation Modes and Fallbacks

If a dependency is optional for the core flow, the system can temporarily skip secondary features, use freshness-bounded caches, or queue work for later processing. Explicitly state which data may be stale, for how long, who can use the fallback, and how synchronization occurs when the dependency returns.

A fallback is inappropriate if it breaks integrity, security, or business obligations. For example, a cache can briefly display product info, but stale inventory counts should not automatically be treated as guaranteed sellable stock.

### 7.4. Verifying Backup Paths and Takeover Capacity

Failover is not merely shifting traffic addresses. Verify that replicas are synchronized to an acceptable degree, the new node holds proper write permissions, certificates and secrets are valid, DNS/routes can update, and capacity suffices for the load. Also ensure a mechanism exists to return to normal state without split-brain or overwriting newer data.

## 8. Designing Tests for SPOFs and Shared Resources

A good scenario states the hypothesis, target component, business flow to protect, expected reaction, observed metrics, stop conditions, and rollback steps. Experiments should begin in an appropriate test environment; if tested in production, approved blast-radius boundaries and safety controls are required.

### 8.1. Building a Priority List

Prioritize dependencies meeting one or more conditions:

- Used concurrently by multiple services or critical flows.
- Lacks standby replicas or alternative access paths.
- Has low quotas, little headroom, or frequently runs near saturation.
- Controls authorization, identity, keys, or configs relied upon by many components.
- Has a history of shared incidents or resides in a single failure domain.
- Lies on the startup, failover, backup, or restore path.

Rank by business impact, blast radius, detectability, recovery time, and data recovery difficulty. Do not prioritize solely on high failure frequency; a point that rarely fails yet can halt all critical flows for hours must also be tested.

### 8.2. Test Scenario Matrix

| Scenario | Objective | Signals and evidence |
|---|---|---|
| Stop an application instance | Verify load balancer and remaining instances absorb load | Request success, latency, detection/traffic-shift time, error rate |
| Take down database primary | Verify failover and data correctness | Replica lag, promotion time, write authority, lost/duplicate transactions, SLI |
| Make DNS unresponsive or slow | Uncover name-resolution and cache dependencies | DNS error/latency, cache hits, connection errors, impact per dependency |
| Make identity provider or KMS unavailable | Test access permissions and continuity/recovery capability | Token failures, secret/key access, new instance startup and backup restore behavior |
| Constrain connection pool or quota | Find saturation thresholds and check backpressure | Pool wait, rejected requests, timeouts, retries, queue depth, saturation |
| Surge load from one tenant | Check noisy neighbor effects and isolation | Per-tenant latency/error rate, CPU/I/O/network, quotas and fairness |
| Stop broker consumer | Check queues and reprocessing capability | Consumer lag, oldest message age, dead-letter, lost/duplicate messages after recovery |
| Lose a zone or network path | Check failure domain independence and failover | Traffic shift, dependency reachability, backup zone capacity, SLI and RTO |
| Exhaust volume space in test env | Check behavior when storage runs out | Disk/inode usage, write errors, alerts, cleanup and resumption capability |

Do not inject multiple faults simultaneously from the start before understanding reactions to single faults. Start with one event, verify results, and only then combine faults logically to uncover interactions and common-cause failures.

### 8.3. Soak Testing

Shared resources can degrade gradually before failing. In a soak test, maintain steady or varying load long enough to observe connection leaks, continuously growing queues, file descriptor exhaustion, filling logs, bloating caches, or rising memory. Monitor both individual instances and aggregate usage of shared dependencies.

Record baselines, trends over time, and threshold breaches. Looking only at cluster-wide averages can hide a single starved instance or tenant. Break down metrics by instance, tenant, endpoint, and dependency whenever data allows.

### 8.4. Fault Injection and Overload Testing

Fault injection can slow down a dependency, refuse connections, drop network packets, or stop responses. Overload tests can increase requests, messages, or I/O to pinpoint saturation thresholds. For each experiment, observe whether timeouts, retries, circuit breakers, backpressure, and resource limits behave as expected.

Evaluate both fault onset and fault end. Once a dependency recovers, does the system flush retries simultaneously, spike queues, or generate recovery traffic exceeding capacity? A healthy dependency alone does not guarantee the entire service has stabilized.

### 8.5. Failover and Recovery Testing

When stopping a component or losing a failure domain, record timestamps for detection, decision, switchover, and when the business flow meets SLIs again. Reconcile transactions confirmed before and during failover to detect lost, duplicate, or out-of-order data.

Continue testing the recovery path: does a returning old node synchronize before taking traffic; can backups restore during KMS/identity or control plane incidents; can operators access runbooks and emergency credentials? Calculate RTO/RPO from actual results and agreed criteria.

## 9. Observable Metrics

No single metric proves that a system has eliminated SPOFs. Combine metrics across user, service, dependency, and resource levels.

| Measurement group | Example signals | Question to answer |
|---|---|---|
| Service SLI | Request success, error rate, p95/p99 latency, availability | Can users continue completing critical features? |
| Dependency | Availability, timeouts, errors, connection success, DNS latency | Is a shared component causing multiple flows to fail together? |
| Saturation | CPU, memory, disk, inodes, network, pool utilization, quotas | Are resources near limits or monopolized by one party? |
| Queues | Queue depth, consumer lag, oldest message age, retries, dead-letter | Is work piling up and able to recover after faults? |
| Failover | Detection time, promotion time, traffic shift, failback | Does the backup path activate within committed time? |
| Data | Replica lag, transaction markers, checksums, duplicate/missing records | Is data complete and consistent after switchover or restore? |
| Recovery | Actual RTO, actual RPO, restore and reconciliation time | Do service and data return within accepted limits? |

Metrics need appropriate labels or breakdown dimensions to pinpoint affected tenants, zones, instances, and dependencies. Avoid excessive cardinality or unnecessary collection of sensitive data. Combine metrics with logs and traces to correlate failed requests with the root-cause dependency.

## 10. Example: Finding SPOFs in an Ordering Service

Suppose an ordering platform has three API instances across two zones, a database cluster, a broker, and shared platform services. Mapping reveals:

- APIs are distributed, yet all three instances share a DNS resolver in one zone.
- The database has a primary and replica, yet backups are encrypted with a key accessible only via one KMS endpoint.
- The broker is shared across orders, emails, and reports; a failing report consumer can hog partitions and drive up lag.
- The database failover procedure requires operators to log in via a single identity provider.

These findings alone are not enough to declare all of them SPOFs. The team must verify actual redundancy and runtime behavior.

**Scenario A — DNS resolver failure:** make the resolver unresponsive in a test environment. Observe whether the API continues calling dependencies via cache, when caches expire, DNS retries, and impact across instances. If all three instances lose connectivity once caches expire, DNS is a shared dependency with a wide blast radius. Verify whether a backup resolver sits in another failure domain and is actually used.

**Scenario B — database primary outage:** verify replica promotion, exclusive transfer of write authority to the new node, that the API does not create duplicate orders on retry, and that confirmed transactions remain intact. Measure SLI recovery time, replica lag, and actual RPO. Then bring back the old node and verify it synchronizes safely before rejoining the cluster.

**Scenario C — KMS unreachable:** test reading active data, starting a new instance, and restoring a backup under KMS disruption. A system might keep serving using cached keys yet fail to launch instances or restore. This result shows that the active serving path and incident recovery path must be evaluated separately.

**Scenario D — report consumer hogging broker resources:** apply controlled reporting load and observe order-processing consumers. If the order queue is delayed, check partitions, quotas, consumer limits, and resource prioritization. The goal is isolating the reporting flow so its incident does not slow core business operations.

After each scenario, document the hypothesis, injected event, blast radius, SLIs/SLOs, switchover duration, data reconciliation, and environmental limitations. If a single point of failure is uncovered, create a remediation item with an owner and re-verify using the same failed scenario.

## 11. Assessment and Reporting Process

1. **Select business flow:** identify critical features, minimum service levels, and relevant SLIs/SLOs.
2. **Map dependencies:** trace requests, data, configuration, identity, network, and recovery paths.
3. **Identify shared points:** mark SPOFs, bottlenecks, shared failure domains, quotas, and low-headroom resources.
4. **Rank risks:** evaluate business impact, blast radius, detectability, and recovery duration.
5. **Formulate hypothesis:** choose a fault or overload scenario; describe expected response, metrics, and stop conditions.
6. **Establish baseline and run test:** record versions, configs, load, data, timestamps, and baseline metrics.
7. **Inject fault and observe:** measure impact on core flows, other tenants, dependencies, queues, and resources.
8. **Recover and reconcile:** verify failover/failback, data, RTO/RPO, and post-test steady state.
9. **Report and track fixes:** document evidence, limitations, owners, due dates, and retest results.

Overall flow:

```mermaid
flowchart TD
    A[Select business flow and SLI/SLO] --> B[Map dependencies and shared resources]
    B --> C[Mark SPOFs, bottlenecks, and failure domains]
    C --> D[Rank risks and select scenarios]
    D --> E[Measure baseline and inject controlled faults]
    E --> F[Measure impact, failover, and data]
    F --> G[Recover, reconcile, calculate RTO/RPO]
    G --> H[Report evidence and remediation actions]
```

An auditable report needs:

- Business flow, SLIs/SLOs, and accepted degradation criteria.
- Dependency diagram, shared resources, and relevant failure domains.
- Identified SPOFs/bottlenecks along with impact paths to features.
- Scenarios, hypotheses, injected events, test scope, and stop conditions.
- Metrics, logs, traces, timelines, reconciled data, and failover results.
- Actual RTO/RPO if recovery was tested; deviations from targets.
- Environment limits, assumptions, remaining risks, owners, and next actions.

## 12. Common Mistakes

- **Counting instances and concluding there is no SPOF:** instances may still rely on a shared resource or single failure domain.
- **Assuming two replicas are independent:** verify power, network, zone, credentials, config, and shared control plane.
- **Testing only completely down components:** near-saturated resources or slow-responding dependencies can also breach SLOs.
- **Checking only health checks:** a process can look healthy while business requests time out or data is wrong.
- **Assuming automatic failover always succeeds:** verify write authority, replica lag, capacity, routing, DNS, and failback capability.
- **Using caches/fallbacks without freshness bounds:** stale data can corrupt business decisions or create invalid transactions.
- **Skipping recovery path tests:** backups may exist yet fail to restore when identity, KMS, or control planes fail.
- **Ignoring cross-tenant impact:** shared resources can allow one workload to degrade another.
- **Injecting multiple faults together without a hypothesis:** makes root cause hard to isolate and makes it hard to determine which evidence confirms the hypothesis.

## 13. Completion Criteria

A SPOF and shared-resource testing cycle should close only when:

1. The dependency map shows mandatory components, shared resources, and relevant failure domains.
2. Critical single points of failure and bottlenecks are ranked by business impact.
3. Scenarios have verified behavior when components fail, slow down, or overload; blast radius is measured against SLIs/SLOs.
4. Backup paths have sufficient capacity, activate properly, and do not cause split-brain or data errors.
5. Queues, retries, pools, and resources return to steady state after dependency recovery.
6. Data is reconciled; RTO/RPO meet targets if within test scope.
7. Evidence, limitations, remaining risks, and remediation actions with owners are documented.

Testing single points of failure and shared resources exposes risks hiding between components, where multi-instance deployment diagrams can give a false sense of redundancy without guaranteeing independence. By tracing dependencies, analyzing failure domains, and running controlled tests, teams can identify which points widen blast radius, which resources saturate easily, and whether failover/recovery mechanisms truly protect business features.
