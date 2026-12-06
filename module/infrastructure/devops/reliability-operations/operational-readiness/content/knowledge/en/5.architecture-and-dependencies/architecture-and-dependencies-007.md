# Assessing Shared Components That Can Impact Multiple Services

A service can pass isolated testing and still trigger a widespread outage in production because it relies on a shared component. An identity provider outage can lock users out of multiple applications simultaneously. An overloaded database cluster can cause multiple APIs to time out together. A DNS change, platform library update, or secrets system change can affect dozens of teams even when their own service code did not change.

When assessing Operational Readiness, teams must look beyond a single application's boundary to understand what it shares with other services. A **shared component** is infrastructure, a platform, data, a technical service, or an operational capability used concurrently by multiple workloads. Such components bring cost and governance efficiencies, yet can also become common points of failure, capacity bottlenecks, or incident propagation paths.

This lesson helps teams identify direct and indirect dependencies, evaluate blast radius when a shared component fails, select controls to limit impact, and prepare evidence for an Operational Readiness Review (ORR).

## 1. Shared Components and Cross-Service Risk

A component is shared when multiple services depend on the same resource, control plane, endpoint, deployment cluster, configuration, account, pipeline, or operations team. The component may live inside the organization or be managed by an external provider.

Common categories:

| Component Group | Examples | Cross-Service Propagation Risk |
|---|---|---|
| Identity and access | Identity provider, SSO, LDAP, IAM, token service | Users or workloads cannot authenticate; tokens cannot refresh |
| Data | Database cluster, cache, object storage, data warehouse | Multiple apps see read/write failures, slowness, or lost data access |
| Messaging | Message broker, event bus, API gateway, service mesh | Message backlogs, blocked requests, or routing errors |
| Networking and naming | DNS, load balancers, firewalls, NAT, private networks | Multiple services fail name resolution or dependency connectivity |
| Application runtime platform | Kubernetes cluster, node pools, runtime, container registry | Multiple workloads cannot schedule, start, or pull images |
| Config and secrets | Configuration service, secrets manager, certificate authority | Services fail to fetch required config, tokens, or certificates |
| Observability and alerting | Logging pipeline, metrics backend, tracing collector, paging | Teams lose visibility, diagnostics, or alert delivery |
| Build and release | CI/CD platform, artifact repository, package registry | Multiple teams cannot build, deploy, or roll back via standard flows |
| Operational capacity | Shared platform on-call, approval workflows, ticketing systems | Multiple services stall waiting for support |

Not all shared components carry equal risk. An internal documentation wiki carries lower impact than a production identity provider handling transactions. Assess risk based on dependent functions, number of consuming services, business criticality, substitutability, and recovery time.

## 2. Distinguishing Direct, Indirect, and Shared Dependencies

A **direct dependency** is a component a service calls or uses directly. For instance, Order API calls Payment API and queries Order Database.

An **indirect dependency** sits behind a direct dependency. For example, Order API calls Payment API; Payment API relies on an identity provider, message broker, and external payment processor. Order API does not call those components directly yet still feels the impact when they prevent Payment API from completing transactions.

A **shared dependency** is a component used by multiple services or business flows. It can be a direct dependency of many apps or sit behind an intermediate platform.

Dependency diagrams must show both call relationships and operational relationships. Drawing only API arrows misses the fact that multiple services share a cluster, network zone, cloud account, control plane, or deployment pipeline.

Example:

~~~mermaid
flowchart TD
    U[Users] --> W[Web Store]
    U --> M[Mobile App]
    W --> O[Order API]
    M --> O
    O --> P[Payment API]
    O --> D[(Order Database)]
    P --> I[Shared Identity Provider]
    P --> B[Shared Message Broker]
    C[Customer Portal] --> I
    A[Admin Console] --> I
    R[Reporting Service] --> B
    N[Notification Service] --> B
~~~

In this diagram, Identity Provider is used directly or indirectly by several flows. Message Broker is shared across Payment API, Reporting Service, and Notification Service. An outage in either component can impact multiple services with distinct symptoms.

When diagramming, clearly note:

- Whether services call the dependency synchronously or enqueue work asynchronously.
- Protocols, endpoints, or resource types used.
- Whether the dependency is mandatory to complete the primary flow or supports secondary features.
- How many services, tenants, regions, or environments share it.
- Who owns the component and who coordinates cross-team incidents.
- Data sources and last verified date of the diagram.

Diagrams must reflect the deployed architecture. An outdated diagram creates false confidence if new consumers, endpoints, or data paths were added without documentation.

## 3. Determining Blast Radius

**Blast radius** is the scope of services, users, data, or functions that can be impacted when a component fails. Assessing blast radius shows how far a local fault can escalate into a cross-service outage.

Do not simply count applications connected to a component. A dependency called by just one service may sit on the path of multiple critical journeys. Conversely, a component used by many services might support only secondary features with strong fallbacks.

To estimate blast radius, consider:

1. **Consumer count:** How many services, workloads, tenants, or user groups depend on it?
2. **Criticality:** Does the dependency serve core transactions, authentication, authoritative data, or auxiliary features?
3. **Dependency depth:** How many intermediary layers sit between the component and user journeys?
4. **Degree of sharing:** Which clusters, nodes, databases, quotas, credentials, network segments, or control planes do consumers share?
5. **Degradation capability:** When the dependency fails, do services halt completely, merely slow down, or continue in a restricted mode?
6. **Endurance window:** How long can queues, caches, issued tokens, or local data sustain operations?
7. **Detection and recovery:** How fast are faults noticed, who can restore the component, and how long does recovery take?

Propagation can be modeled in layers:

~~~mermaid
flowchart LR
    S[Shared Component Failure] --> D[Direct Consumers]
    D --> I[Indirect Dependencies]
    I --> F[User-facing Functions]
    F --> B[Business Impact]
~~~

For instance, a Shared Identity Provider outage can break new logins across Web Store, Mobile App, and Admin Console. Existing sessions holding valid tokens may continue some actions, yet functions needing token refresh degrade once tokens expire. If Payment API also needs service-to-service auth per transaction, impact spreads to payment and order creation.

When mapping blast radius, distinguish:

- **Direct impact:** Consumers cannot call or use the component.
- **Cascading impact:** Failing consumers overload other dependencies or build backlogs.
- **Latent impact:** Services keep running temporarily on caches, tokens, or queues, then fail once reserves run out.
- **Operational impact:** The system continues serving users, yet teams lose telemetry, access, or deployment capability to intervene.

## 4. Finding Common Points of Failure and Failure Domains

Two services deployed on separate clusters are not automatically independent. They can share a DNS resolver, cloud region, IAM account, control plane, secrets manager, or network path. If any of those fail, both services can go down together.

A **failure domain** is the scope of resources that can fail together from one fault. Common failure domains include:

- Process or container.
- Node or host server.
- Rack, availability zone, or region.
- Cluster, network segment, or control plane.
- Cloud account, subscription, or tenant.
- External provider.
- Identity system, DNS, certificate authority, or secrets manager.
- Shared operations team, on-call rotation, or approval process.

When assessing redundancy, verify copies are truly independent. Two instances on two nodes in the same zone can lose connectivity together during a zone outage. Two clusters in different regions sharing a control plane or credentials may both fail to recover.

Useful questions:

- Are replicas placed in separate failure domains?
- Are there shared dependencies outside the redundant cluster?
- Are network paths, DNS, IAM, and certificate issuance independent?
- Does a control-plane outage stop the data plane from serving?
- Does recovery depend on the very component that failed?
- Can operations still access management systems if the primary identity provider goes down?

Pay special attention to **recovery dependencies**: components that must work to restore other components. If a database cluster breaks while emergency access relies on the failing identity provider, recovery can stall.

## 5. Evaluating How a Dependency Can Fail

Do not evaluate dependencies solely as "up/down". A component can keep responding while degrading in multiple ways.

| Failure Mode | Consumer Symptoms | Propagation Risk |
|---|---|---|
| Complete connectivity loss | Connection refused, timeouts, failed requests | Retries surge load and multiple services fail together |
| Latency spike | Hanging requests, threads or connections held longer | Exhausted thread/connection pools and cascading latency |
| Partial failure | Subset of partitions, tenants, or zones failing | Specific user groups affected; masked by aggregate metrics |
| Overload or quota exhaustion | Rate limits, throttling, rejected requests | Consumer retries or resource contention |
| Corrupt or inconsistent data | Stale, missing, or duplicate results | Business errors propagate downstream |
| Authentication failure | New tokens fail to issue; service accounts rejected | Multiple services lose access to dependencies |
| Breaking compatibility change | Incompatible API/schema/config update | One release breaks multiple consumers simultaneously |
| Expired certificate or secret | TLS handshake or auth failures | Many workloads disconnect at the same moment |
| Control-plane failure | Cannot scale, deploy, or modify config | Services keep running but cannot be steered or recovered |
| Telemetry disruption | Blank dashboards, unfired alerts | Incidents drag on undetected or undiagnosed |

For every critical dependency, document at minimum:

- Symptoms observable by consumers.
- Error codes, timeouts, or measurable signals.
- Impact on user flows.
- Consumer behavior upon failure.
- Recovery criteria and how to confirm stability.
- Owner, contact channel, and relevant runbooks.

## 6. Assessing Dependency Criticality

Not every dependency requires the same level of redundancy and support. Classify by role in each journey:

| Level | Meaning | Examples | Failure Expectations |
|---|---|---|---|
| Critical | Core business flows cannot complete if dependency is down | Transactional database, identity for authenticated transactions | Needs fast detection, recovery plan, clear escalation |
| Important | Partial degradation occurs, yet core flow continues in limited form | Search index, recommendations, reporting | Can use fallbacks, caches, or reduced features |
| Optional | Auxiliary feature can turn off without halting core business | Secondary analytics, non-mandatory enrichment | Should fail open or skip within safe bounds |

Classification must be per business flow, not a blanket label on a component. A message broker may be critical for asynchronous payments yet only important for analytics pipelines. An identity provider may be critical for new logins while not blocking every action of already authenticated sessions.

When a dependency is critical, provide evidence of availability, capacity bounds, recovery mechanisms, on-call coverage, and contingencies if recovery misses target time. For important or optional dependencies, explicitly define which features may degrade and which data may be delayed.

## 7. Analyzing Risk by Likelihood and Impact

To prioritize mitigations, evaluate each failure mode across several dimensions:

- **Likelihood:** Probability of occurrence or historical frequency.
- **Impact:** Severity of harm to users, data, revenue, safety, or operational duties.
- **Scope:** Number of services, tenants, regions, or flows affected.
- **Detectability:** How early telemetry and alerts catch the fault.
- **Recoverability:** Ease of recovery, required time, and reliance on other systems.

A likelihood-impact matrix helps group priorities:

| Likelihood / Impact | Low | Medium | High |
|---|---|---|---|
| Low | Monitor | Prepare contingencies | Assess redundancy and run drills |
| Medium | Monitor trends | Plan mitigations | Prioritize fixes and verify recovery |
| High | Fix by impact | Prioritize risk reduction | Address urgently; evaluate launch gates |

This is qualitative triage, not a formula replacing engineering judgment. A low-likelihood failure mode affecting multiple critical services simultaneously may still outrank a frequent glitch in a secondary feature.

When logging risks, note assumptions, evidence, and uncertainty. Without historical data, estimate using architecture, test outputs, and vendor info, marking it clearly as a preliminary assessment.

## 8. Spotting Incident Propagation Patterns

### Retry Storms and Cascading Timeouts

When a dependency slows down, consumers may retry concurrently. Retries add load to an already struggling dependency, driving latency higher and causing more timeouts. If every layer in a chain retries, a single user action spawns excessive internal requests.

Controls:

- Align timeouts with the full journey's time budget instead of letting dependencies wait indefinitely.
- Cap retry counts and apply exponential backoff with jitter.
- Retry only transient errors and safe or idempotent operations.
- Use circuit breakers to pause calls to failing dependencies.
- Avoid multi-layer retries without calculating total combined attempts.

### Noisy Neighbors and Resource Contention

Multiple services sharing a cluster, database, or broker compete for CPU, memory, I/O, connections, and quotas. A burst in one consumer can slow unrelated consumers even when they made no changes.

Controls:

- Configure quotas, resource requests/limits, or connection caps appropriately.
- Separate workloads by tier, tenant, or pool when criticality differs.
- Monitor saturation and usage per consumer, not only cluster totals.
- Enforce rate limits, admission control, and load shedding.
- Test noisy-neighbor load scenarios where one consumer monopolizes resources.

### Queue Backlogs and Recovery Surge

When brokers or workers slow down, messages pile up. Upon recovery, consumers draining the backlog simultaneously can hammer downstream databases or APIs.

Controls:

- Cap consumer concurrency and drain rates.
- Maintain dead-letter queues and rules for repeatedly failing messages.
- Track queue depth, oldest message age, and drain speed.
- Apply backpressure to throttle producers.
- Define processing priorities and backlog drain deadlines.

### Shared Configuration or Release Defects

A bad configuration, incompatible schema, expired certificate, or buggy shared library can roll out to multiple services at once.

Controls:

- Enforce versioning and backward compatibility for APIs, event schemas, and configs.
- Roll out gradually by consumer cohort or canary.
- Run pre-rollout validation with halt and rollback capability.
- Track which version each consumer currently runs.
- Avoid breaking contract changes without deprecation windows.

## 9. Designing Blast-Radius Containment and Controlled Degradation

The goal is not eliminating all dependencies. The goal is ensuring a failing dependency causes no wider impact than necessary and services fail safely when full execution is impossible.

### Isolation and Bulkheads

Bulkheads partition resources into independent pools so one consumer or request group cannot starve others. Use dedicated connection pools, thread pools, queues, per-tenant quotas, or isolated clusters for critical workloads.

Isolation adds cost and complexity, so prioritize high-criticality flows or workloads with distinct load profiles. Where resources remain shared, enforce caps and monitor per consumer.

### Timeouts, Circuit Breakers, and Rate Limiting

Timeouts bound how long an operation waits. Circuit breakers pause calls when error or timeout rates exceed thresholds. Rate limiting controls request rates to shield shared components.

Tune these controls to real behavior. Timeouts that are too short cause false failures; timeouts that are too long hold resources and prolong incidents. Circuit breakers need half-open and recovery logic to prevent flapping. Rate limits need clear responses back to consumers.

### Fallbacks and Graceful Degradation

Fallbacks let services return alternative outcomes when dependencies are unavailable. Graceful degradation preserves core functions while temporarily disabling or reducing secondary features.

Examples:

- Product pages keep showing basic details when the recommendation engine fails.
- Reports display the most recent snapshot with its update timestamp when fresh pipelines lag.
- Order systems enqueue requests if business rules permit, provided status confirmation is explicit.
- Services keep active sessions valid within token lifetimes while the identity provider temporarily fails to mint new tokens, if security policy permits.

Not every flow should fail open. Authentication, payments, authorization checks, and data-loss-prone writes usually must fail closed or move to approved fallback workflows. Fallbacks must never leak data, skip security controls, or create duplicate transactions.

### Redundancy and Failover

Replicas or standby regions reduce reliance on a single instance or failure domain. Yet redundancy helps only when standbys have capacity, consistent data, and tested failover procedures.

Verify:

- Replicas sit in independent failure domains.
- Data sync meets agreed RPO.
- Whether failover is automatic or requires human decision.
- Required DNS, routing, credentials, and control planes stay operational during failover.
- Split-brain and uncontrolled concurrent writes are prevented.
- Failback has safe procedures and preconditions.

## 10. Evaluating Capacity of Shared Components

A shared component must be sized for the aggregate load of all consumers plus growth, not just a single onboarding service.

Collect:

- List of current and planned consumers.
- Average, peak, burst load, and seasonal growth.
- CPU, memory, I/O, network, connection, partition, queue, and quota utilization.
- System, vendor, or contractual limits.
- Headroom needed to survive node loss, zone loss, or consumer load spikes.
- Overhead from backups, batch jobs, reindexing, migrations, and maintenance.
- Capacity forecasting process when new services onboard or workloads shift.

For instance, a database may pass isolated load tests for each service, yet the sum of connection pools across ten consumers exceeds the connection limit. Likewise, a message broker may handle average throughput yet lack partitions or disk when multiple producers burst together.

Also test abnormal consumer behavior. Total capacity may look sufficient at steady load, yet one misbehaving service sending error loops or duplicate messages can starve everyone as a noisy neighbor.

## 11. Managing Dependency Contracts and Changes

Shared components typically evolve on independent release schedules from consumers. Manage technical contracts and change processes so upgrades do not break multiple services.

For APIs and event schemas:

- Maintain versioning and backward-compatibility rules.
- Announce changes, migration windows, and end-of-support dates.
- Track which consumers still call older versions.
- Run contract tests with representative or all critical consumers.
- Establish deprecation and rollback procedures.

For platforms, clusters, and infrastructure:

- Communicate maintenance scope, windows, and impact.
- Identify affected consumers and their owners.
- Validate changes on representative test environments or workload cohorts.
- Roll out via canaries or staged cohorts.
- Define stop criteria if consumer SLIs degrade.

For configs, secrets, and certificates:

- Track expiration dates and rotation schedules.
- Test zero-downtime updates.
- Never push untested configuration changes to all consumers simultaneously.
- Maintain audit trails and visibility into which configuration version workloads received.

Platform teams should never modify critical dependencies without consumer inventories and notification channels. Conversely, consumer teams must monitor change announcements, verify compatibility, and upgrade before deprecation deadlines.

## 12. Observing Dependencies and Testing Recoverability

Every critical dependency needs enough telemetry to spot faults and identify impacted consumers. Monitor:

- Request rate, success/error rates, latency, and timeouts.
- Saturation: CPU, memory, disk, connections, threads, queues, and quotas.
- Connected consumer count and per-consumer usage.
- Queue depth, age, retries, dead letters, and drain rates.
- Replica health, replication lag, failover, and backups.
- Token issuance, certificate expiry, secret rotation, and auth failures.
- SLIs of impacted downstream services.

Shared component dashboards need both aggregate views and per-consumer or per-tenant breakdowns. Watching only global averages lets healthy traffic from other consumers mask one failing consumer.

Recovery testing must go beyond killing a single process. Based on risk, test:

- Losing connectivity to an instance or node.
- Injecting controlled latency or errors from the dependency.
- Losing a zone or network link in an appropriate drill environment.
- Exhausting quotas or connection limits in test environments.
- Rotating certificates or secrets.
- Pausing consumers, building a backlog, then recovering.
- Losing telemetry or paging to verify backup monitoring.

Every test needs scope, stop conditions, a coordinator, rollback steps, and success criteria. Never inject broad production failures without authorization and blast-radius safeguards.

## 13. Example: Shared Identity Provider Outage

Suppose an organization runs Web Store, Mobile App, Admin Console, and Payment API all depending on a Shared Identity Provider. Each service passed isolated tests with green health checks. When the Identity Provider stops minting new tokens, new users cannot log in, existing sessions continue briefly, and Payment API begins seeing service-to-service auth failures when credentials need refresh.

Looking at each service individually shows differing symptoms:

- Web Store reports login failures.
- Mobile App works for active sessions yet fails on session refresh.
- Admin Console loses permission grants and administrative operations.
- Payment API errors on a portion of transactions once tokens expire.
- Support receives tickets across multiple channels that initially look unrelated.

A pre-production dependency review should establish beforehand:

1. Complete list of consumers and business flows relying on the Identity Provider.
2. How long existing tokens stay valid and how refresh failures behave.
3. Whether service-to-service auth has safe fallbacks or credential rotation buffers.
4. Whether caching or session continuation is allowed under security policy.
5. Whether dashboards correlate auth errors across services back to the shared dependency.
6. Who owns the Identity Provider, who is on call, who coordinates cross-team incidents, and who communicates to users.
7. Recovery steps, verification that token issuance resumed, and tracking consumer recovery.

Without a response plan, one Identity Provider fault hits multiple critical flows simultaneously. ORR must document this scope and require evidence of testing, alerting, ownership, and recovery before accepting the risk.

## 14. Example: Shared Database Causing Resource Contention

A database cluster serves Order API, Inventory API, and Reporting Service. Each service passed isolated load tests. Running concurrently, morning summary reports execute heavy read queries that saturate I/O and connections. Order API latency climbs, and Inventory API times out updating stock.

If dashboards show only average database CPU, the team may miss which consumer holds connections or drives I/O. Observe by workload, query class, pool, tenant, and query duration.

Mitigations can include:

- Offloading reporting workloads to read replicas or an analytics store where suitable.
- Enforcing concurrency caps and timeouts on long queries.
- Allocating dedicated quotas or connection pools per consumer.
- Caching read data consistent with freshness requirements.
- Load testing concurrently with competing workloads.
- Defining priority tiers and safe load-shedding rules under overload.

If isolation remains insufficient, consider splitting databases or partitioning resources for services with different criticality levels, weighing cost, complexity, and operational overhead.

## 15. Feeding Shared Dependency Assessment into the Operational Readiness Review

ORR must treat shared dependencies as part of the service being handed over. Reviewers should examine architecture, owners, failure modes, and operational evidence.

| Review Domain | Question to Answer | Appropriate Evidence |
|---|---|---|
| Inventory | Are direct, indirect, and shared dependencies identified? | Architecture diagrams, dependency catalog, consumer list |
| Ownership | Who owns shared components and coordinates cross-service outages? | Service profile, on-call rotation, escalation policy |
| Blast radius | Are impacted services, tenants, and flows known? | Dependency graph, impact assessment, failure scenarios |
| Failure domains | Are replicas and standby zones independent? | Deployment topology, network/control-plane map |
| Failure modes | Are timeouts, partial failures, overloads, and data errors evaluated? | FMEA or failure-mode table, test results |
| Capacity | Are aggregate consumer load and headroom sufficient? | Capacity model, concurrent load tests, quotas |
| Isolation | Are noisy neighbors and cascading faults bounded? | Quotas, bulkheads, rate limits, circuit breaker configs |
| Recovery | Can dependencies and consumers recover within targets? | Restore/failover tests, RTO/RPO, runbooks |
| Change management | How are consumers notified and compatibility-tested? | Versioning policy, contract tests, rollout plans |
| Observability | Can faults be spotted per consumer and alerted? | Dashboards, alert rules, notification tests |

Before the review, the Technical Owner should prepare dependency diagrams, a shared component list, blast radius assessments, failure modes, and test results. Platform owners must confirm support tiers, capacity caps, maintenance schedules, and escalation paths.

For unresolved risks, record:

- Component and failure mode involved.
- Potentially affected services or business flows.
- Severity and basis of assessment.
- Interim mitigations.
- Responsible owner and due date.
- Authorized risk approver.
- Closure criteria.

ORR outcomes can be Go, Conditional Go, or No-Go based on risk severity and evidence. A critical shared dependency lacking an owner, alerting, or recovery plan can warrant a No-Go. An optional dependency with a tested fallback may be accepted conditionally with appropriate monitoring.

## 16. Shared Component Assessment Checklist

Before launching a service to production or expanding use of a shared component, verify:

1. Direct, indirect, and shared dependencies are inventoried.
2. Diagrams include consumers, data flows, protocols, deployment zones, and owners.
3. Blast radius is mapped across services, tenants, users, and functions.
4. Failure domains and common failure causes among redundant copies are identified.
5. Failure modes are documented: connectivity loss, latency, partial failure, overload, bad data, and control-plane errors.
6. Critical/important/optional tiers are assigned per business flow.
7. Capacity accounts for aggregate consumers, bursts, growth, and headroom.
8. Appropriate timeouts, bounded retries, backoff, rate limits, bulkheads, or circuit breakers are configured.
9. Fallbacks and graceful degradation never skip security checks or corrupt data.
10. Failover, backup/restore, and recovery dependencies have been tested.
11. Dashboards and alerts cover both shared components and individual consumers.
12. Owners, on-call schedules, escalation paths, and cross-service coordination exist.
13. API, schema, config, secret, and platform changes use versioning, notifications, and safe rollouts.
14. Test results, open risks, and ORR decisions are archived with evidence.

An architecture is truly ready only when the team knows what its service depends on, how far incidents can spread, and that impact containment has been verified. Assessing shared components exposes common points of failure before production, clarifies cross-team coordination, and grounds handoff decisions in defensible risk analysis.
