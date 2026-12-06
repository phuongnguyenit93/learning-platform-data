# Identifying Failure Domains and Single Points of Failure in Architecture

A service can run multiple application replicas behind a load balancer and use standby servers yet still go down when a shared component fails. For example, two application instances in different availability zones can both lose the ability to process requests if they depend on a single database, a misconfigured DNS zone, or an unreachable encryption key provisioning service.

To assess fault tolerance, architecture and operations teams must understand **failure domains** and **single points of failure (SPOFs)**. A failure domain is a group of components that can be affected together by a single cause or failure event. A SPOF is a component, service, or condition whose failure breaks a critical function because no independent alternative exists. Analyzing these two concepts helps estimate blast radius, uncover shared dependencies, and identify where to isolate faults or add resilience.

In the DevOps Reliability Operations module, a failure domain map and SPOF list are key inputs to an Operational Readiness Review (ORR). They help determine whether the architecture can continue delivering essential functions when a component, deployment zone, or dependency fails, while also clarifying what evidence is needed for failover, rollback, backup/restore, and incident response.

## 1. Failure Domains, Single Points of Failure, and Blast Radius

### What Is a Failure Domain?

A failure domain is a set of resources that can lose availability together due to a common cause. That cause may be power loss, a network fault, a deployment zone outage, a configuration error, a bug in shared software, a vendor outage, or an incorrect operational action.

Failure domains do not necessarily match physical boundaries or the boundaries drawn on architecture diagrams. Two different servers can still share a failure domain if they use the same network switch, power feed, storage backend, or a faulty configuration pushed simultaneously. Conversely, a platform may provide isolation between workloads even when they run on the same physical cluster.

Examples of common failure domains:

| Failure Domain | Possible Causes | Potentially Affected Components |
|---|---|---|
| Node / host | Hardware failure, kernel panic, resource exhaustion, or hypervisor bug | Containers, VMs, and workloads on the node |
| Rack / power | PDU, UPS, or power circuit failure | Multiple hosts in the same rack or server room |
| Zone / Availability Zone | Power, network, or infrastructure outage in an availability zone | Workloads and dependent services in that zone |
| Region | Widespread outage, network failure, or regional platform service issue | Multiple zones and services in the region |
| Network | Router, firewall, route, DNS, load balancer, or cross-zone link failure | Communication flows traversing that component |
| Storage / data | Database, storage backend, replication, or control metadata failure | Data reads, writes, and consistency |
| Identity / security | Identity provider, KMS, secrets manager, or expired certificate | Authentication, authorization, and data decryption |
| Control plane | Management API, scheduler, controller, or deployment system unavailability | Creating, modifying, scaling, or orchestrating resources |
| Shared service | Shared message broker, cache, service discovery, logging, or config failure | Multiple services consuming that component |
| External provider | Outage at payment, email, CDN, or third-party API provider | Functions relying on that provider |
| Deployment / configuration | Faulty release, policy, or shared configuration | Multiple instances or environments affected simultaneously |
| People and processes | Concentrated access rights, operator error, or lack of authorized personnel | Deployment, recovery, or incident response activities |

Failure domains can be nested or overlapping. A node sits inside a rack, a rack belongs to a zone, and a zone sits inside a region. A service running on multiple nodes can survive a node failure yet still fail if the entire rack or zone loses connectivity. Analysis must therefore examine multiple levels rather than merely noting "multiple replicas exist".

### What Is a Single Point of Failure (SPOF)?

A SPOF is a component or condition whose failure leaves a critical service function without an independent alternative path to keep operating or recover within required limits.

A SPOF can be:

- A primary database without a promotable replica or an appropriate recovery procedure.
- A single load balancer through which all requests must pass.
- A single DNS resolver or DNS configuration without redundancy.
- A single KMS or secrets service that the application must reach to start up or process requests.
- An external provider without a fallback for an essential function.
- A single credential, certificate, or administrative account without a replacement process.
- A single person holding the approval authority or knowledge required to restore the service.

Not every single component is a SPOF. A single node may not be a SPOF if workloads are distributed and self-heal on other nodes. Conversely, a system with dozens of replicas still has a SPOF if all of them depend on one shared component. Evaluate the function, request path, and behavior when a component fails—do not just count servers.

### What Is Blast Radius?

**Blast radius** is the scope of services, data, users, or processes impacted when a failure occurs. This scope can be as small as a single instance or as large as an entire shared platform.

When assessing blast radius, identify:

- Which workloads and business flows are directly affected.
- Which downstream services will fail or degrade in turn.
- The scope of users, tenants, regions, or transactions impacted.
- Whether impact expands over time due to retries, queue backlogs, or resource exhaustion.
- Whether the faulty component can be isolated while maintaining other functions.
- Expected detection, failover, and recovery times.

Failure domains describe groups of components that can fail together; SPOFs describe dependencies lacking an adequate alternative path; blast radius describes the scope of consequences. The three concepts complement one another in reliability analysis.

## 2. Mapping the Architecture and Shared Dependencies

To find SPOFs, you must first know which components requests and data pass through. Architecture diagrams should show critical components, call flows, data flows, deployment zones, and shared services. A diagram showing only system names without dependency directions is difficult to reason about during an incident.

### Distinguishing Mandatory Paths from Optional Dependencies

For each dependency, answer:

- Can the request complete if the dependency is unavailable?
- Can the service switch to cache, stale data, a queue, or a degraded mode?
- If the dependency is slow, does the caller hold connections or threads too long?
- Are retries bounded, or could they increase load on a failing dependency?
- Is the failure isolated to one function, or does it spread across the entire service?
- Who owns the dependency, and who receives alerts when it degrades?

Synchronous dependencies usually sit directly on the request processing path. If they fail to respond, requests can block or fail. Asynchronous dependencies may let the caller continue after writing an event to a queue, yet the queue, storage, and consumers can still become backlog or data-loss points if not properly designed and operated.

An optional dependency can be handled on a best-effort basis. For example, an ordering service can continue accepting orders when an email service fails, provided the notification event is durably stored and can be resent. However, if the identity service fails and every request requires authentication, it can block the entire traffic flow.

### Identifying Shared Dependencies

Shared components often create a large blast radius because many services depend on them:

- DNS, service discovery, and certificate authorities.
- Identity providers, KMS, secrets managers, and authorization systems.
- API gateways, ingress controllers, load balancers, and shared networks.
- Database platforms, storage backends, message brokers, and cache clusters.
- CI/CD, artifact registries, configuration services, and infrastructure management systems.
- Logging, monitoring, alert routing, and incident communication.

Distinguish between the **control plane** and the **data plane** during analysis. The control plane manages configuration, deployment, or orchestration; the data plane handles live traffic and actual work. An unavailable control plane may block scaling or deploying changes, without necessarily stopping running workloads immediately. The impact depends on whether workloads require the control plane on the live request path, how long the outage lasts, and how self-sustaining the data plane is.

### Example: Two Instances Yet Still a SPOF

Suppose an API runs two instances across two zones, but both share a single primary database and a centralized credential service:

~~~mermaid
flowchart TD
    U["User"] --> LB["Load balancer"]
    LB --> A["API instance A - Zone A"]
    LB --> B["API instance B - Zone B"]
    A --> DB["Single primary database"]
    B --> DB
    A --> SEC["Shared credential / KMS service"]
    B --> SEC
~~~

If instance A fails, instance B can keep serving. However, if the primary database fails without verified failover, neither instance can perform functions requiring data reads/writes. If KMS or the credential service becomes unreachable and the application needs it for every request, both instances can still be impacted together.

Running multiple instances only mitigates instance-level failures. It does not prove that the database, security, network, DNS, or shared dependencies have matching availability.

## 3. Finding SPOFs Across Architectural Layers

Analysis should trace from the user through the entire processing path, then extend to management and recovery systems. Below are practical questions for each layer.

### Access and Routing Layer

- Is there a single load balancer, ingress, or gateway?
- Does DNS rely on a single resolver, zone, or administrative account?
- Are TLS certificates renewed automatically, with alerts before expiration?
- Can traffic be shifted away from an unhealthy zone or region?
- Could a faulty route configuration cause a widespread connectivity loss?

Examine both the data plane and configuration. A load balancer with multiple nodes that all depend on one control plane or a faulty route pushed everywhere simultaneously can still cause a broad outage.

### Application and Runtime Layer

- Are replicas genuinely distributed across multiple nodes and failure domains?
- Could the scheduler place all replicas in the same zone due to capacity shortages or affinity settings?
- Is there a single process, leader, or worker handling essential work?
- Could a memory leak, deadlock, or faulty release affect all replicas simultaneously?
- Are appropriate readiness/liveness probes, resource limits, and graceful shutdown mechanisms in place?

Multiple replicas running the same binary do not protect a service against shared logic defects. A faulty release can break all replicas at once. Therefore, combine infrastructure distribution with rollout strategies, canaries, rollbacks, and blast-radius controls.

### Data and Storage Layer

- What replicas, quorum, or failover mechanisms does the database have?
- Do replicas reside in independent failure domains?
- Are storage backends, metadata services, or network paths shared?
- Does replication propagate accidental deletions or corrupted data?
- Are backups independent from production, and are restores tested?
- Are there mechanisms to handle split-brain, replication lag, and write conflicts?

Replicas improve availability but do not replace backups. If data is accidentally deleted or miswritten, the bad changes may replicate to standby copies. Backups require separate retention policies, access controls, and restore testing.

### Network and Platform Layer

- To what extent do zones have independent network paths and networking gear?
- Do firewalls, NAT gateways, route tables, or private endpoints have centralization points?
- Does the Kubernetes cluster rely on a single control plane, storage class, or CNI?
- Could quota or capacity limits prevent failover from launching additional workloads?
- Could network issues trigger partitions, timeouts, or retry storms?

Do not assume "multi-zone" means every component is multi-zone. An application spread across multiple zones whose NAT gateway, storage, or critical endpoint exists in only one zone can still harbor a SPOF.

### Security and Identity Layer

- Does the application depend on a single identity provider or token issuer?
- Are KMS, HSM, or secrets managers available across separate failure domains?
- Do certificates, signing keys, and credentials have renewal, rotation, and recovery processes?
- If the identity system fails, can running workloads continue using valid credentials within safe limits?
- Is break-glass access controlled and tested?

Do not solve SPOFs by creating uncontrolled shared accounts or storing broad static credentials. Fallback mechanisms must preserve least privilege, auditing, and revocation procedures.

### Operations and People Layer

Some SPOFs lie outside software architecture:

- Only one person knows how to restore the database or holds critical access rights.
- Only one personal account has permissions to modify production configuration.
- There is no backup on-call engineer or after-hours escalation path.
- Runbooks depend on a management tool running on the very system that failed.
- Alert routing and incident communication channels depend on the same provider.

Verify that work can still proceed when key individuals are unavailable, management systems are unreachable, and primary communication channels are disrupted. Break-glass procedures must have controls, approvers, logging, and periodic testing.

## 4. Identifying Correlated Failures and Common-Cause Risks

A design with multiple copies provides redundancy only if those copies are not affected together by a single fault cause. **Correlated failure** occurs when multiple components fail or degrade simultaneously because they share a common cause.

Common examples:

- Multiple replicas in different zones all receive a faulty configuration pushed simultaneously.
- Two database replicas in two zones share a common storage backend or network control plane.
- Multiple services use the same identity provider; a provider outage disrupts the entire system.
- Two regions receive a release containing the same logic bug.
- Systems have multiple network links that pass through the same carrier or physical interconnect.
- Backups are stored in the same account or administrative domain as production, allowing a single security incident to compromise both.

### Questions to Test Independence

For each pair of components considered redundant, ask:

1. Do they share power, racks, zones, regions, network paths, or storage?
2. Do they share a control plane, identity, KMS, DNS, credentials, or administrative accounts?
3. Could a single configuration change or release affect both simultaneously?
4. Are there quotas, capacity limits, or provider caps preventing the surviving side from taking full load when one side fails?
5. Does failover require a single service or a single person?
6. Did the most recent failover test prove independence and recovery capability?

Absolute independence is not always necessary. Complete independence can make an architecture complex, costly, and hard to operate. The goal is to understand common failure causes that could produce unacceptable consequences and choose controls commensurate with the service's criticality.

## 5. Strategies to Reduce SPOFs and Limit Blast Radius

No single architectural pattern fits every service. Choices should be guided by business impact, SLOs, RTO/RPO, cost, complexity, and operational capability.

| Strategy | Benefit | What to Verify |
|---|---|---|
| Redundancy / N+1 | Replacement capacity when one component fails | Are replicas independent and sized to take the load? |
| Multi-zone deployment | Reduces impact of a single-zone failure | Are databases, storage, network, and control dependencies multi-zone? |
| Multi-region | Reduces regional outage risk and supports geographic recovery | Are replication, routing, consistency, quotas, and failover tested? |
| Active-passive | Shifts load to standby system when primary fails | Is standby fresh enough, sized adequately, and promotable? |
| Active-active | Multiple systems handle traffic concurrently | How are data conflicts, routing, health, and correlated failures handled? |
| Bulkhead | Partitions resources so faults in one group do not exhaust the whole system | Are thread, connection pool, queue, and quota limits reasonable? |
| Circuit breaker | Temporarily stops calling a failing dependency to protect callers | Are fallbacks, recovery thresholds, and telemetry appropriate? |
| Bounded timeouts and retries | Prevents infinite waits and limits repeated load | Are exponential backoff, jitter, retry budgets, and idempotency in place? |
| Graceful degradation | Preserves essential functions when auxiliary functions fail | Is the degraded mode safe for data and users? |
| Queue / asynchronous processing | Decouples processing time between producers and consumers | Is the queue durable, with backlog limits, dead-letter handling, and replay? |
| Canary / staged rollout | Limits blast radius of faulty changes | Can rollouts be halted and rolled back quickly? |
| Backup and restore | Recovers data upon loss or corruption | Are backups independent, protected, and periodically restore-tested? |

### Redundancy Must Include Independence

Two copies in the same rack or on the same power feed can fail together. Two database replicas receiving bad writes do not protect against logic errors. Two regions updated with the same broken configuration can both stop working.

When designing redundancy, specify the exact fault types you intend to tolerate. For example, deploying two instances in one zone protects against process or host failure, not a zone outage. Multi-zone protects against a zone failure yet remains exposed to regional outages or shared global services.

### Active-Passive and Active-Active Involve Different Trade-Offs

Active-passive is usually simpler for writes because one primary system handles load while the standby waits to take over. However, the standby may lack sufficient capacity, suffer from replication lag, or have an untested promotion procedure.

Active-active can improve continuity and shorten failover time, but requires more complex routing, consistency, conflict resolution, and operations. If two regions accept writes, define how conflicts are resolved and how consistent business behavior is ensured.

Do not choose active-active simply because it sounds higher-availability. A thoroughly tested active-passive setup may be better than an active-active setup with uncontrolled data consistency.

### Application-Level Fault Isolation

Techniques such as bulkheads, timeouts, circuit breakers, rate limits, and graceful degradation prevent a dependency fault from spreading across the entire service.

For example, if an email service fails, the application can persist notification events to a queue and still complete orders. If a product recommendation service fails, the storefront can display default content. However, if authentication or payment authorization fails, skipping the dependency can introduce security risks or business errors. Fallbacks must reflect functional semantics—not every failure can be ignored.

## 6. Assessing Blast Radius Using Failure Scenarios

Architecture diagrams show only how components relate. To understand consequences, construct concrete failure scenarios and trace propagation paths.

A failure analysis table can use the following fields:

| Component / Failure Domain | Scenario | Affected Functions | Scope / Blast Radius | Detection Mechanism | Backup / Recovery Option |
|---|---|---|---|---|---|
| API instance | Process crash | Some requests | One instance or in-flight requests | Health check, error rate | Restart or route to other replicas |
| Zone A | Zone network loss | Workloads in Zone A | All services dependent on Zone A | Synthetic checks, network telemetry | Shift traffic to healthy zone |
| Database primary | Primary unavailable | Data reads/writes | All functions needing the database | DB health, connection errors | Promote replica or restore per runbook |
| Identity provider | Token issuance unavailable | Login or issuing new tokens | Apps requiring fresh tokens | Auth error rate, provider status | Approved fallback or restricted mode |
| KMS | Cannot decrypt data | Reading encrypted data or starting workloads | Components needing keys | KMS latency/error alerts | Restore key access path via secure procedure |
| Configuration rollout | Bad values pushed simultaneously | Many instances misbehaving | Potentially entire service or multiple services | Config validation, canary telemetry | Roll back config, halt rollout |

For each scenario, estimate:

- Likelihood or ease of triggering.
- Severity of impact.
- Scope of components and users.
- Detection time and time to switch to the backup option.
- Potential for data loss, duplication, or corruption.
- Ability to meet RTO/RPO and SLOs.
- Mitigations and residual risk.

Do not evaluate only "can the component break completely?". Evaluate degraded states too: rising latency, queue backlogs, partial authentication failures, replication lag, or connection pool exhaustion. These states can be more dangerous than a clean crash because they linger, are harder to detect, and trigger cascading effects.

### Example: Slow Database Causing Cascading Failure

An API has two replicas and uses a primary database. When the database slows down, requests hold connections longer. The connection pool gradually fills, worker threads stay blocked, and request timeouts climb. Clients automatically retry, driving up request volume and making it even harder for the overloaded database to recover.

The propagation chain can be represented as:

~~~mermaid
flowchart TD
    DB["Slow database"] --> CONN["Connection pool saturated"]
    CONN --> THREAD["Processing threads blocked"]
    THREAD --> TIMEOUT["Request timeouts rise"]
    TIMEOUT --> RETRY["Clients retry concurrently"]
    RETRY --> LOAD["Database load increases"]
    LOAD --> DB
~~~

Simply adding another application replica can worsen the problem by increasing total connections to the database. You need connection limits, timeouts, retry budgets, backoff with jitter, circuit breakers, and load control. If the database is a SPOF, add appropriate HA or recovery options; yet HA itself must be verified for replication, failover, and consistency.

## 7. Process for Finding and Recording SPOFs

This can be done in eight steps:

1. **Identify essential functions.** Based on the service profile, SLIs/SLOs, and business processes, determine which functions must stay up or recover within what timeframes.
2. **Map request and data paths.** Document components, synchronous/asynchronous dependencies, data flows, zone/region boundaries, and shared services.
3. **Assign failure domains.** For each component, record the relevant node, rack, zone, region, network, storage, control plane, identity, provider, and operational domains.
4. **Find mandatory dependency paths.** Determine which components lie on the essential processing path, which have fallbacks, and which serve only optional functions.
5. **Check redundancy and common failure causes.** Verify that copies are independent, have enough capacity, and do not share another SPOF.
6. **Build failure scenarios and blast radius.** Analyze single failures, domain outages, correlated failures, configuration errors, and operator errors.
7. **Define controls and test.** Choose isolation, redundancy, failover, graceful degradation, or recovery; test within safe environments and scopes.
8. **Assign owners and feed into ORR.** Record SPOFs, residual risks, decisions, test evidence, owners, and due dates.

Analysis flow:

~~~mermaid
flowchart TD
    A["Select essential functions"] --> B["Draw dependency map"]
    B --> C["Assign failure domains to components"]
    C --> D["Identify mandatory dependencies"]
    D --> E["Check redundancy and shared fate"]
    E --> F["Build failure scenarios"]
    F --> G["Estimate blast radius"]
    G --> H["Select controls and test"]
    H --> I["Record SPOF register and feed into ORR"]
~~~

### Sample SPOF Register

| ID | Component | Failure Domain | Dependent Functions | SPOF / Risk Level | Controls | Owner |
|---|---|---|---|---|---|---|
| SPOF-01 | Database primary | Data / region | Transaction recording | High without verified failover | Replica, failover test, backup/restore | Data platform |
| SPOF-02 | Identity provider | Shared service | Login and token issuance | Shared dependency | Define fallback mode, verify token/cache and escalation | Identity team |
| SPOF-03 | Config service | Control plane | Runtime configuration | Broad misconfiguration risk | Versioning, validation, staged rollout, rollback | Platform team |
| SPOF-04 | Single approver | Operational / people | Emergency changes | Process blocked when absent | Delegation, backup approver, audited break-glass | Service owner |

This table is illustrative. Risk levels must be determined by impact, likelihood, detectability, and verified controls. A component listed in the table is not automatically a blocker; what matters is which functions are affected and whether the risk sits within acceptable limits.

## 8. Validating Failure Domains and Failover Capability

Diagrams or architecture docs alone do not prove a system actually tolerates faults. Verify through controlled testing, telemetry observation, and recovery confirmation.

### Useful Test Types

- **Component failure:** Stop an instance, process, or node to confirm workloads restart or requests reroute.
- **Zone failure simulation:** Isolate or degrade reachability to a zone in an appropriate environment to confirm traffic and data fail over.
- **Network partition / latency:** Simulate packet loss, increased latency, or network splits to verify timeouts, retries, and consistency behavior.
- **Dependency failure:** Make a dependent service slow or unresponsive to test circuit breakers, fallbacks, and queues.
- **Database failover:** Switch the primary or interrupt connectivity in a controlled manner to verify recovery time, data integrity, and continued writes.
- **Credential / certificate scenario:** Test renewal, rotation, or access loss under controlled conditions.
- **Configuration rollback:** Intentionally release a test configuration within a safe scope, confirming canaries detect it and rollback works.
- **Restore test:** Restore data from independent backups to confirm actual RPO/RTO.

### Guardrails for Testing

Failure testing can cause unintended impact. Establish scope, environment, approvers, stop conditions, and a recovery plan. Before running tests in production, define the expected blast radius, monitoring, and who has authority to halt the test. Do not simulate regional loss or delete production data without proper procedures and approvals.

### Evidence to Retain

A test result should record:

- Objective and hypothesis being verified.
- Component, failure domain, and test scope.
- Start/end timestamps and baseline conditions.
- Observed impact on SLIs/SLOs and test users.
- Time to detect, fail over, recover, and affected data.
- Pass/fail result against RTO/RPO or defined criteria.
- Unexpected incidents, rollback actions, and open issues.
- Executor, reviewer, and links to telemetry or reports.

One successful failover proves only the tested scenario under those specific conditions. It does not guarantee every correlated failure or region-wide scenario is covered. Clearly note evidence limitations and retest schedules.

## 9. Feeding Analysis Results into the Operational Readiness Review

ORR should review failure domains and SPOFs alongside criticality, SLIs/SLOs, capacity, security, alerting, runbooks, and incident response.

Questions to answer in ORR:

- Are essential functions and mandatory dependencies mapped?
- Are there any SPOFs that could take down all critical functionality?
- Are replicas in independent failure domains with enough capacity upon traffic shift?
- Have shared dependencies such as DNS, identity, KMS, network, and control plane been examined?
- Can blast radius be bounded using bulkheads, rate limits, staged rollouts, or graceful degradation?
- Have failover, rollback, and backup/restore been tested with reviewable results?
- Do runbooks state trigger conditions, owners, and post-failover verification steps?
- Do residual risks have owners and sign-off from authorized approvers?

Three ORR outcomes can reflect status:

| Outcome | Interpretation |
|---|---|
| **Ready** | Critical SPOFs are eliminated, controlled, or proven to have alternatives meeting requirements; evidence and owners are clear |
| **Ready with actions** | Remaining risks are within acceptable bounds, with compensating controls, approver, owner, and due dates |
| **Not ready** | SPOFs or correlated failures exist with unacceptable consequences, missing recovery paths, or lacking sign-off authority |

A SPOF does not automatically prevent a service from launching. For example, a reporting service may tolerate a single component if jobs can be rerun within the business window without losing data. Conversely, a SPOF on the payment or authentication path may be a blocker if no alternative exists and consequences exceed allowed thresholds.

When accepting a SPOF, document affected functions, tolerable downtime, manual or degraded workarounds, approver, remediation owner, and re-evaluation conditions. Do not label a component as "redundant" without evidence that it can take over when the primary fails.

## 10. Comprehensive Example: Assessing a Payment API Architecture

Suppose a payment API runs on Kubernetes across two zones, with three application replicas, a multi-zone managed database, and integration with an external payment provider. The initial deployment diagram shows multiple replicas, yet detailed analysis uncovers:

- Application replicas can be scheduled into the same zone if affinity and capacity are not configured properly.
- The database supports multi-zone failover, but the team has not tested it in a production-equivalent environment.
- Both zones share the same identity provider and KMS.
- The payment provider is a mandatory dependency to confirm transactions.
- Application configuration is pushed simultaneously via one pipeline; there is no canary or automated rollout halt.

Assessment table:

| Component / Domain | Scenario | Blast Radius | Questions or Controls to Verify |
|---|---|---|---|
| Zone A | Zone outage | Replicas in Zone A lost | Does Zone B have enough capacity, and does traffic route properly? |
| Database | Primary or data zone failure | All transaction read/write functions | Does failover meet RTO? Does data meet RPO? |
| Identity provider | Token issuance fails | Requests needing new tokens | Is there a safe cache/fallback? How does token TTL affect impact? |
| KMS | Key unreachable | Workloads needing decryption or startup | Does the key path have redundancy and a break-glass procedure? |
| Payment provider | Timeout or widespread errors | Transactions unknown or failing | Are status inquiry, idempotency, and reconciliation implemented? |
| Config rollout | Bad config pushed at once | Can affect both zones | Are canary, validation, staged rollout, and rollback present? |

The architectural conclusion should not merely state "three replicas and a multi-zone database". You must prove each failure domain, inspect shared dependencies, and verify how the system handles transaction states when the provider does not respond.

The team can sequence tests: stop one replica, simulate losing a zone in an appropriate environment, test database failover, simulate provider timeouts, and test configuration rollback. Each test needs explicit pass criteria, such as request success rate, failover duration, zero duplicate transactions recorded, and staying within approved RTO/RPO.

## 11. Common Mistakes

**Counting replicas and concluding there is no SPOF.** Replicas may share a database, DNS, KMS, or network. Trace the dependency graph down to foundational components.

**Treating multi-zone as complete independence.** Some management, storage, network, or identity services may still be shared. Inspect each component and the scope of provider guarantees.

**Assuming replicas equal backups.** Replicas can replicate accidental deletions or corrupted data. Independent backups and restore tests remain necessary.

**Ignoring configuration and release errors.** A single bad change can impact all replicas simultaneously. Use staged rollouts, validation, canaries, and rollbacks.

**Overlooking capacity during failover.** A surviving zone without sufficient resources to absorb total load can still cause an outage. Load-test in a degraded state with one domain down.

**Testing only single failures.** A system may survive a node failure yet fail when a node fails alongside network degradation or provider timeouts. Select correlated scenarios based on risk and test at safe levels.

**Omitting operational dependencies.** Lack of on-call personnel, access permissions, or communication channels can prolong an incident even when technical architecture has redundancy.

**Failing to update maps after changes.** A new service, shared endpoint, or infrastructure change can introduce a new SPOF. Update maps after architectural changes and incidents.

## Conclusion

Identifying failure domains and single points of failure requires the team to understand which components share failure causes, which functions depend on each component, and how far consequences can spread. A dependency map must encompass infrastructure, data, networking, security, shared services, the control plane, and operational responsibilities.

Redundancy has value only when copies are sufficiently independent, have capacity, and are verified through actual failover or recovery tests. When SPOFs are discovered, document the blast radius, mitigations, evidence, owners, and residual risks so the ORR can make launch decisions grounded in service criticality.
