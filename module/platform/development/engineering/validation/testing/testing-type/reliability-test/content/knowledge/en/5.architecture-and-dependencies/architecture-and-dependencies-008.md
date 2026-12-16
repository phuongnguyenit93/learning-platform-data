# Evaluating Independence Assumptions with Multiple Replicas

Deploying multiple *replicas* is commonly used to increase availability and fault tolerance. However, replica count matters only when replicas can keep operating if one replica or one failure domain fails. If replicas share a power source, network path, deployment zone, identity system, configuration, control plane, or data dependency, they can fail simultaneously. In that case, reliability calculations built on independent-replica assumptions will overestimate the protection provided by the architecture.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, soak testing, fault injection, failover, and incident recovery. Its goal is to help testers define what independence means, identify causes that can make multiple replicas fail together, verify assumptions with architectural and empirical evidence, and assess impact on availability, data consistency, and recoverability.

## 1. What Does Replica Independence Mean?

In a redundant architecture, **independence** is the degree to which a failure of one replica or one failure domain does not deprive remaining replicas of the ability to provide required functionality. It is an assumption about the relationship between failure events. That assumption must be evaluated within a specific scope, such as independence across power, network, storage, deployment zone, configuration, data, or administrative authority.

Two replicas do not need to be absolutely independent. They can share some components and still survive certain failure types. For example, two application instances can share a database cluster while remaining independent across servers and application processes. That design may survive a single-instance outage, yet might not survive a database cluster outage. Conclusions must therefore specify which failure types and layers independence holds against.

Questions to ask:

- When one instance stops, can another replica absorb requests?
- When losing a host, rack, zone, or region, do any replicas remain outside that failure domain?
- Do replicas share authentication, DNS, secret manager, KMS, registry, or control plane services?
- Can a misconfiguration, buggy release, or expired credential affect every replica?
- Can replicated data carry logic bugs, accidental deletions, or corrupt data to other replicas?
- Does failover orchestration still function when the primary component or control plane fails?

What must be proved is the ability to keep serving under defined scenarios—not simply proving multiple processes or servers are running.

## 2. Why Replica Count Alone Is Not Enough

Suppose a service runs three application instances. If all three sit on one physical host, a host outage can stop all three. If they sit on three hosts in the same rack, a rack power outage can still affect all three. If they span multiple zones yet rely on a single DNS resolver, a DNS outage can disconnect all of them from the database or payment service.

The example architecture below has three application replicas yet still has shared dependency points:

```mermaid
flowchart TD
    U[User] --> LB[Load balancer]
    LB --> A[Replica A - Zone 1]
    LB --> B[Replica B - Zone 2]
    LB --> C[Replica C - Zone 3]
    A --> DB[(Shared database)]
    B --> DB
    C --> DB
    A --> DNS[Shared DNS resolver]
    B --> DNS
    C --> DNS
    A --> IDP[Shared identity provider]
    B --> IDP
    C --> IDP
```

In this model, the three application replicas can tolerate an individual instance failure. However, the database, DNS, and identity provider remain shared dependencies. If any of them is mandatory and lacks a sufficiently independent backup path, service availability remains capped by that component.

Spreading replicas across servers or zones lowers certain risks, yet does not automatically prove independent failure domains. Look for shared resources along both the request-serving path and the startup, switchover, monitoring, and recovery paths.

## 3. Types of Dependencies That Break Independence

### 3.1. Physical and Infrastructure Dependencies

Replicas can be affected together by:

- Power feeds, UPS, generators, or cooling systems in the same server room.
- Same rack, switch, router, firewall, network link, or carrier.
- Same storage array, SAN, object storage account, or storage cluster.
- Same zone, data center, region, or infrastructure account.

For example, two database nodes on separate servers that share a storage volume. If the volume fails or disconnects, both nodes may stop serving. Two physical network paths are also not necessarily independent if both traverse one router or one last-mile carrier.

### 3.2. Platform Service Dependencies

Foundational services are frequently shared to simplify operations:

- DNS, service discovery, and load balancers.
- Identity providers, token services, and authorization services.
- Secret managers, KMS, certificates, and key management systems.
- Container registries, artifact repositories, and config distribution systems.
- Orchestrators, control planes, schedulers, and monitoring systems.

A system may keep running during a temporary identity provider outage thanks to still-valid tokens, yet fail to issue new tokens or block operators from recovery tooling. Likewise, running applications may already hold secrets in memory while new instances fail to boot because the secret manager is down. Therefore, test the active serving path and the recovery path separately.

### 3.3. Software, Configuration, and Deployment Dependencies

Multiple replicas often run the exact same version, configuration, or deployment policy. A software bug, incompatible data migration, bad config, or expired certificate can strike all replicas at once.

Examples:

- A new release contains a bug crashing every instance upon receiving a certain request.
- A timeout config updated simultaneously causes all instances to retry too aggressively and create cascading load.
- A schema migration prevents older replicas from reading data.
- A shared credential revoked or rotated improperly strips dependency access from every instance.
- A deployment automation bug pushes bad config to both primary and standby.

Rolling deployments, canaries, staged rollouts, and rollback capability can shrink blast radius, yet require checking version compatibility, data state, and rollback paths.

### 3.4. Data Dependencies and Synchronization Behavior

Replication keeps data nearly identical across copies, yet can also propagate errors. If an application writes bad data, an accidental delete occurs, or malware alters data that gets replicated, all replicas may end up holding corrupt state. Replication does not automatically create a clean historical copy for recovery.

Issues to evaluate:

- Replica lag and data not yet transmitted to standby replicas.
- Whether write acknowledgements actually guarantee durability on the required number of replicas.
- In what order data syncs, and whether stale reads can happen after a successful write.
- Whether logic bugs, accidental deletions, or encrypted corruption replicate across copies.
- Whether immutable backups, point-in-time recovery, or copies isolated from the failure domain exist.
- During failover, whether an old node can rejoin with stale data and overwrite newer state.

### 3.5. Operational and Human Dependencies

Independence also involves human ability to execute recovery. If only one admin account has access, only one person knows the runbook, or only one management tool can trigger failover, redundancy can still fail if that person or tool is unavailable.

Verify emergency access permissions, approval mechanisms, runbooks, backup personnel, contact info, response times, and the ability to act while the primary system is broken. Recovery paths must be tested from an environment independent of the simulated failure domain.

## 4. Distinguishing Fault Independence and Data Independence

Replicas can be infrastructure-independent yet not data-independent. For instance, two database replicas in two regions can survive losing one region, yet an accidental deletion replicates to both. Conversely, an isolated backup can hold clean historical data yet take a long time to restore, so it does not speed up immediate failover.

| Dimension | Assessment question | Example evidence |
|---|---|---|
| Infrastructure | Can one physical incident disable all replicas? | Zone/rack/network/storage diagrams, single-domain loss results |
| Platform services | Do replicas share DNS, identity, KMS, or control plane? | Dependency map, dependency fault tests, new instance startup results |
| Software/configuration | Can one bad release or config reach all replicas? | Rollout history, canary, rollback tests, version analysis |
| Data | Are errors or bad operations replicated to every copy? | Transaction markers, checksums, immutable backups, restore and reconciliation |
| Operations | Can recovery happen when primary control tools or operators are unavailable? | Runbooks, break-glass access, independent drills, operation logs |

When stating conclusions, do not collapse these dimensions into a single "replicas are independent" label. You might conclude that replicas are independent against instance failures yet share a DNS failure domain; data replicates synchronously yet backups lack isolation; or failover is automated while emergency admin paths remain unverified.

## 5. Probabilistic Models and Limits of Independence Assumptions

Suppose each replica has failure probability `q` in an observation window, all replicas share the same failure probability, and their failure events are independent. If the service needs at least one of `n` replicas working, the probability that all replicas fail together is:

\[
P(\text{service fails}) = q^n
\]

Thus, the probability the service remains available in this simple model is:

\[
A = 1 - q^n
\]

For example, if each replica has a 0.02 failure probability over the observation window and there are three independent replicas, the modeled probability of all failing together is:

\[
0.02^3 = 0.000008
\]

This tiny figure is often why designers add replicas. However, the math holds only when failure events are defined consistently, replicas can substitute for one another, capacity remains sufficient for the load, and failures are genuinely independent within the considered scope.

If a common cause with probability `c` disables all replicas together, a simple illustrative model can be written as:

\[
P(\text{service fails}) = c + (1-c)q^n
\]

In this model, `c` represents the probability of a common failure; absent a common failure, the remainder is assumed independent. If `q = 0.02`, `n = 3`, yet `c = 0.005`, the service failure probability is roughly 0.005008—far larger than 0.000008 when considering independent failures alone. This example illustrates how even a small common risk can dominate the reliability of a multi-replica system.

This is only a simplified model illustrating common-failure impact, not a complete estimation method for every architecture. Real systems may have multiple correlated failure groups, probabilities shifting with load and time, or non-identical failure probabilities across replicas. Never turn assumed values into SLO commitments without supporting data and appropriate modeling.

### 5.1. When Quorum or Multiple Replicas Must Participate

Not every system works with just one replica. Some systems require a quorum—for example, at least `k` of `n` nodes active to elect a leader or confirm writes. If nodes are independent with equal active probability `p`, the probability of meeting quorum under a binomial model is:

\[
P(\text{quorum met}) = \sum_{i=k}^{n} \binom{n}{i} p^i (1-p)^{n-i}
\]

For example, a 3-node cluster needs at least 2 nodes active. This formula can estimate quorum probability if individual node active probabilities are equal and independent. However, a network partition can prevent nodes from seeing each other even while all keep running. In that state, "node alive" does not mean "quorum can communicate and decide safely."

Therefore, when testing quorum, fault both nodes and inter-node connectivity, observing leader election, fencing, split-brain, write authority, and recovery after the network heals. Clearly define whether the system prioritizes consistency or availability under each partition scenario.

## 6. Checking Independence Assumptions from Architecture

Before injecting faults, map factors that can impact replicas together. Do not check only server locations; inspect services, configurations, and processes that replicas rely on.

### 6.1. Identifying Failure Domains

Record where replicas run and which resources can affect multiple replicas simultaneously:

- Processes/containers, hosts, racks, zones, regions, and providers.
- Power, networks, DNS, gateways, load balancers, and storage.
- Databases, brokers, caches, identity providers, KMS, and secret managers.
- Control planes, orchestrators, registries, configs, and deployment systems.
- Admin accounts, access permissions, runbooks, and recovery tools.

For each failure domain, identify representative incidents and affected replicas. If diagrams omit where network links, storage, or management dependencies sit, log that as an information gap to verify with owners.

### 6.2. Checking Data Plane and Control Plane

The *data plane* handles user requests and data. The *control plane* deploys, configures, monitors, or orchestrates components. A system may keep serving while the control plane is down temporarily, yet fail to spin up new replicas, alter routing, or execute certain failover actions.

Verify:

- Do active replicas keep handling requests when the control plane is unavailable?
- Does automated failover sit in the data plane or require the control plane?
- Can monitoring and logs be accessed when the primary system or management network fails?
- Can instances be provisioned or recovered in another failure domain?
- Are required secrets, encryption keys, images, and configs available outside the failure domain?

### 6.3. Checking Load Takeover Capacity

A replica may stay alive yet lack capacity to absorb all traffic when other replicas fail. When evaluating independence, verify CPU, RAM, connection pools, throughput, IOPS, networking, quotas, and limits of shared dependencies.

If three replicas each handle one-third of the traffic, one surviving replica might fail to handle full traffic when the other two drop. Define the load to sustain in each scenario, including background load, retries, and backlogs triggered during switchover. Also test post-failover traffic spikes caused by users retrying requests or queues replaying.

### 6.4. Checking Compatibility and Rollback Capability

Replicas may run mixed versions during rolling deployments. Verify schemas, message formats, API contracts, cache keys, sessions, and configs stay compatible across transitions. If a release introduces a bug, verify that rollback loses no data and does not leave older versions unable to read state written by the newer version.

## 7. Designing Tests to Uncover Correlated Failures

Testing should begin with a falsifiable hypothesis. Example: "When one zone is lost, replicas in remaining zones continue processing the order creation flow within SLO, lose no confirmed transactions, and require no access to the lost zone's control plane."

For each scenario, specify:

1. The independence assumption under test.
2. Targeted component or failure domain.
3. Business flow and SLIs/SLOs to protect.
4. Expected reaction of surviving replicas.
5. Metrics, logs, traces, and reconciliation data to collect.
6. Stop conditions, blast radius bounds, and rollback plan.
7. Recovery criteria, including RTO/RPO if recovery is part of the test.

### 7.1. Testing Individual Failures

Stop one instance, host, or node at a time to verify other replicas absorb traffic. Measure detection time, traffic shift, error rate, latency, rejected requests, and data state. If one replica fails while others keep serving, that supports independence at the tested component level.

Do not declare full independence from this single test. It has not tested rack, zone, DNS, KMS, shared config, or replicated corrupt data failures.

### 7.2. Testing Infrastructure Domain Failures

Test network disconnects, zone losses, or unavailable storage endpoints in an appropriate environment. Verify replicas outside the failure domain can communicate with users and needed dependencies. Measure impact on requests, replication lag, switchover duration, quorum, and data.

If replicas across multiple zones lose service together, investigate common causes such as DNS, network routes, identity, or load balancers. Document the exact boundary of the simulated fault to avoid extrapolating to region or provider outages.

### 7.3. Testing Software and Configuration Common Failures

Verify the impact of shared releases, configurations, certificates, or credentials. Use canary/staged rollouts to verify faults stay contained within a subset of replicas. Test rollbacks and verify data compatibility. For centrally distributed configs, test halting rollouts, reverting to prior versions, and preventing automated re-application of the bad config.

### 7.4. Testing Data and Replication

Write transaction markers with unique IDs and store an expected list in an independent verification source. After injecting a fault or failover, compare confirmed records, in-flight records, and message states. Check for missing, duplicate, out-of-order, stale reads, and half-finished state across services.

Separately test logic bugs or accidental deletions in a test environment to verify backups and point-in-time recovery can restore pre-error state. Never treat replication as sole proof of data recoverability.

### 7.5. Controlled Concurrent Testing

After understanding responses to individual faults, combine faults grounded in risk—such as losing a zone while the DNS resolver slows down, or database failover during rising broker backlog. The goal is testing interacting assumptions, not throwing random faults together.

Before running, define stop conditions and recovery steps. Log which fault triggered first, which emerged later, and verifiable causality. If ordering or blast radius cannot be separated, results will be hard to use for root-cause analysis.

## 8. Scenario and Evidence Matrix

| Assumption to test | Scenario | Key evidence |
|---|---|---|
| App replicas independent at instance level | Stop one instance | Load balancer shifts traffic, SLI, latency, error rate, completed requests |
| Replicas independent at host/rack level | Take down one host or rack domain in test env | Replica placement, surviving state, impact on business flow |
| Replicas independent at zone level | Simulate disconnect or loss of one zone | Traffic shift, dependency reachability, capacity, quorum, RTO |
| DNS is not an unbacked shared dependency | Make resolver slow or unresponsive | DNS latency/errors, cache/TTL, fallback resolver, connection errors |
| Identity/KMS do not block recovery path | Make platform service unavailable per scenario | Token/secret/key access, ability to boot instances and restore backups |
| Bad config does not spread to all replicas | Roll out controlled bad config to canary group | Rollout scope, halt capability, rollback, SLI of remaining group |
| Replication does not mask data loss | Trigger failover with active writes | Transaction markers, commit acks, replica lag, missing/duplicate records |
| Backups independent of replicated data errors | Induce logic bug or delete data in test env, then restore | Clean backup, recovery point, checksums, reconciliation, and actual RPO |
| Remaining replicas hold enough capacity | Stop one or more replicas and raise load within limits | CPU, memory, pools, throughput, latency, queue depth, rejections |
| Quorum stays safe during network partition | Partition connectivity between node groups per scenario | Leader election, quorum, fencing, split-brain, and write authority |

## 9. Metrics and Observable Signals

Evaluating independence requires combining metrics across service, replica, failure domain, and data layers.

| Group | Metric or evidence | Meaning |
|---|---|---|
| Service SLI | Request success, error rate, p95/p99 latency, availability | Can users still complete critical features? |
| Replica health | Health, restarts, CPU, memory, connection pools, readiness | Are surviving replicas genuinely ready to take load? |
| Shared dependencies | DNS errors, dependency timeouts, KMS/identity failures, packet loss | Are multiple replicas affected by the same dependency? |
| Replication | Replica lag, commit latency, quorum, log position | Is data transferred and confirmed at the committed level? |
| Integrity | Missing/duplicate records, checksums, transaction markers, stale reads | Is post-failover data complete and consistent? |
| Resources | CPU, RAM, IOPS, bandwidth, quotas, queue depth | Do surviving replicas have capacity when traffic shifts? |
| Recovery | Detection time, failover time, RTO/RPO, restore outcome | Does the system return to a compliant state? |

Break down metrics by instance, zone, region, tenant, and dependency where appropriate. Looking solely at cluster-wide averages can hide a failed zone or an impacted tenant. Pair metrics with logs and traces to correlate failed requests with specific dependencies or replicas.

## 10. Example: Evaluating Three Replicas for an Ordering Service

Suppose an ordering service has three application replicas across three zones. Each replica shares the same database cluster, DNS resolver, identity provider, and KMS. The database has a primary and two data replicas; backups reside in object storage. The service owner requires the order creation flow to stay within defined SLOs upon losing a zone and recover data within business RPO/RTO bounds.

The team does not assume the three application replicas are independent just because they span three zones. They build a dependency map and find:

- Zones have separate network routes for most paths yet share a single DNS resolver deployed in zone 1.
- The database has nodes across zones, yet promotion authority relies on one control plane and one quorum mechanism.
- KMS has a shared endpoint; running instances can use loaded keys, yet new instances and restores require KMS access.
- Backups sit in object storage separate from the database, yet decrypting backups still depends on KMS.

The team designs tests in sequence:

**Test A — lose one application replica:** stop the replica in zone 1. The remaining two replicas must take the load, and request success and latency must stay within SLO. Reconcile transaction markers to confirm no lost or retry-duplicated transactions.

**Test B — lose shared DNS resolver:** make the resolver unresponsive in a test environment. Observe cache and TTL behavior, verifying whether replicas in other zones can use an alternative resolver. If all three lose dependency lookup once caches expire, cross-zone independence is not proved.

**Test C — database failover:** disconnect the primary and observe quorum, promotion, fencing, and write authority. Verify the old node cannot keep accepting writes once the new node is promoted. Compare transactions confirmed before and during switchover, measuring replica lag, RTO, and RPO.

**Test D — KMS unavailable:** test the running service, launching a new replica, and restoring a backup under each condition. If the running app keeps working yet cannot boot new replicas or decrypt backups, this is a shared recovery-path dependency needing remediation.

**Test E — bad configuration rollout:** deploy a faulty test config to a canary group. Verify rollout halts before reaching remaining zones, rollback works, and data stays compatible across versions.

After testing, report by independence category: instance independence passed in scenario A; DNS, KMS, control plane, and rollout processes still carry risks to address per results B, C, D, and E. Without evidence from zone-loss or region-loss tests, do not overclaim that the architecture survives all zone incidents.

## 11. Process for Evaluating Independence Assumptions

1. **Define service requirements:** select business flows, SLIs/SLOs, accepted degradation levels, and RTO/RPO targets if any.
2. **Inventory replicas:** list counts, roles, locations, versions, data, and how replicas receive traffic.
3. **Map dependencies:** trace infrastructure, networks, storage, DNS, identity, KMS, control plane, configs, and operational processes.
4. **Group failure domains:** identify which components can be affected together by a physical, logical, or operational event.
5. **State independence assumptions:** specify which failure types replicas are assumed independent against and which conditions remain unverified.
6. **Design scenarios:** choose single faults first, then risk-based correlated faults; define baselines, metrics, verification data, and stop conditions.
7. **Execute under control:** log timestamps, configs, load, fault scope, and behavior of surviving replicas.
8. **Reconcile and recover:** verify requests, data, failover/failback, RTO/RPO, and post-test steady state.
9. **Conclude by scope:** document which assumptions are supported, which are refuted, missing evidence, and remediation actions with owners.

Overall flow:

```mermaid
flowchart TD
    A[Select business flow and SLI/SLO] --> B[List replicas and dependencies]
    B --> C[Group failure domains]
    C --> D[State independence assumptions to verify]
    D --> E[Design single and correlated faults]
    E --> F[Fault injection and behavior measurement]
    F --> G[Reconcile data, failover, and recovery]
    G --> H[Scope-bounded conclusion and follow-up fixes]
```

## 12. Common Mistakes

- **Equating multiple replicas with independence:** multiple instances may share a failure domain or mandatory dependency.
- **Testing only single-machine outages:** shared faults in DNS, network, identity, KMS, configs, or control plane can strike simultaneously.
- **Treating multiple zones as absolute independence:** check network paths, platform services, accounts, providers, and shared operations.
- **Treating replication as backup:** logic bugs and accidental deletions replicate; maintain isolated historical copies and test restores.
- **Ignoring standby replica capacity:** surviving yet overloaded replicas still fail to protect SLOs.
- **Skipping quorum and split-brain checks:** live nodes do not guarantee communication or exclusive write authority.
- **Looking only at health checks:** green health checks do not prove transactions complete accurately or data is consistent.
- **Lumping different failure results together:** an instance-loss test does not prove resilience against zone, data, or control-plane failures.
- **Overgeneralizing from one drill:** results hold only for the tested conditions, configs, load, duration, and failure domain.

## 13. Completion Criteria and Reporting

An independence assumption assessment should conclude only when:

1. Replicas, roles, and failure domains are explicitly documented.
2. Shared dependencies along serving, control, and recovery paths are identified.
3. Independence assumptions are specified by exact failure type and scope.
4. Appropriate single-fault and correlated-fault scenarios have run under control.
5. SLIs/SLOs, capacity, failover, quorum, and data consistency are verified with evidence.
6. RTO/RPO are measured if in scope; backup/restore is tested separately from replication.
7. Limitations, remaining risks, missing evidence, and remediation actions with owners are recorded.

In reports, avoid vague statements like "three independent replicas." State specifically, for example: "Three application replicas are placed across three zones, and an instance-loss test showed the two remaining replicas continue meeting SLO. However, all three still share a DNS resolver and KMS; these common-failure scenarios failed or remain untested. Backup restore capability while KMS is unavailable requires a dedicated test." This phrasing helps readers understand existing evidence and the boundaries of conclusions.

Evaluating independence is the process of verifying relationships among replicas, not counting deployment numbers. By tracing dependencies, analyzing failure domains, considering correlated faults, and testing both serving and recovery paths, teams can determine which incidents redundant architectures protect against, what shared dependencies remain, and what evidence must be added to trust SLI/SLO and RTO/RPO targets.
