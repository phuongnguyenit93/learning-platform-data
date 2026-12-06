# Building Group Selection Criteria to Avoid Testing Only on Low-Risk Targets

## 1. Why Ring Selection Determines Release Quality

**Ring Deployment** is a way of expanding a release progressively across groups of users, tenants, devices, regions, or workloads. Each ring receives the new version after the previous ring has been observed and passed safety criteria. If an error occurs, the operations team can stop at the current scope, fix the issue, or revert the affected ring to the stable version.

A common mistake is choosing all participants in the first ring from groups that are easy to support, generate few transactions, use few features, or have simple configurations. This group is useful for testing basic operations, but does not represent production systems. A version may work well for small tenants and simple requests yet fail when encountering large tenants, complex historical data, custom integrations, high load, or uncommon business flows.

Therefore, ring selection criteria must balance two goals:

1. **Impact containment:** start with a scope small enough that errors can be detected and addressed before spreading widely.
2. **Representativeness:** each ring must deliberately cover key segments, workloads, and real-world scenarios rather than testing only on the easiest group.

The first ring does not need to represent every variant, but the overall plan must show which ring will validate each important segment, with what guardrails, and who is accountable.

## 2. What Is a Ring and How Does It Differ from Canary or A/B Testing?

A ring is a **deployment group with clear boundaries**. Members are selected based on criteria such as tenant, user, region, device, workload type, or a combination of attributes. When the current ring meets conditions, the operations team expands to the next ring.

| Approach | How Scope Is Defined | Primary Goal |
| --- | --- | --- |
| Ring Deployment | Groups with specific membership criteria: internal, pilot tenants, representative segments, regions, then broad | Expand a release in a controlled manner across predefined groups |
| Percentage Canary | A portion of requests/users routed to the new version, e.g., 5% | Evaluate version safety under real traffic |
| Blue-Green | Two environments kept ready; switch routing between Blue and Green | Verify the new environment then shift traffic |
| A/B testing | Users are assigned to variants based on experiment design | Measure impact of variants on product KPIs |
| Feature flag rollout | Enable new behavior by user, tenant, or condition | Control when and to whom a feature is exposed |

A ring may use Canary routing or feature flags for execution, but selecting ring members is a separate layer. A ring might consist of only 20 purposefully chosen tenants, regardless of whether those tenants represent 2% or 40% of traffic. Traffic percentage alone does not indicate group representativeness.

### 2.1. Combining Rings with Deployment Strategies

Rings determine **who or which workloads** enter a release stage; Recreate, Rolling Update, Blue-Green, and Canary determine **how versions are replaced or traffic is shifted** within that scope.

| Strategy | How Applied per Ring | What to Check |
| --- | --- | --- |
| **Recreate** | Perform stop-and-start sequentially on isolated environment/tenant groups | Each ring experiences a downtime window; no old Pods serve while new Pods start |
| **Rolling Update** | Update a ring's workloads in batches | Old/new Pods coexist; check schema, API, and config compatibility |
| **Blue-Green** | Provision Green for the target ring then switch that ring's routing | Green must have enough capacity and isolated routing; Blue retains rollback capability |
| **Canary** | Direct the selected ring cohort to candidate via weighted routing or stable assignment | Measure actual traffic, per-cohort guardrails, and ability to revert only that ring to Stable |

Do not treat rings and Canary as two names for the same thing. Canary usually describes limiting traffic to the candidate; rings describe partitioning the population into rollout groups with explicit criteria and order. A ring can be deployed via Canary, Blue-Green, or Rolling Update depending on architecture and downtime requirements.

## 3. Defining the Population and Segments to Represent

### 3.1. Define the Population Before Sampling

Before creating rings, clearly define the population that the release will affect:

- All users, tenants, accounts, devices, or workloads that can use the service.
- Supported environments, regions, zones, and connection types.
- API/client versions still permitted to operate.
- Business flows that may traverse the changed code.
- Groups excluded from the rollout due to legal, contractual, configuration, or safety requirements.

Do not sample solely from a list of recently active users if the release also impacts infrequently active users, long-archived data, or background jobs. The analysis scope must match the change's impact scope.

### 3.2. Mapping Segments

Commonly useful stratification dimensions:

| Segment Dimension | Example Groups to Consider | Risk If Missed |
| --- | --- | --- |
| Tenant size | Small, medium, large, very large | Query performance, batch jobs, quotas, and large data volumes |
| Usage level | Low, medium, high, spiky | Only light load gets tested |
| Data complexity | New accounts, long history, many states/relationships | Migration, parser, or conversion logic bugs |
| Feature usage | Basic flows only, multi-module, advanced features | Rarely executed code branches go untested |
| Integrations | None, standard, custom, or legacy systems | API contract, credential, timeout, and retry failures |
| Geography and network | Region/zone, high latency, unstable connectivity | Region-dependent or network-path failures |
| Client/runtime | Web, mobile, API clients, old/new versions | Protocol or device incompatibility |
| Criticality | Sandbox, internal, standard business, mission-critical | Severe impact if bugs hit critical flows |
| Activity timing | Business hours, off-hours, end-of-day, batch windows | Bugs triggered only by schedule or load patterns |
| Permissions and policies | Basic roles, admins, custom permissions, special policies | Incorrect authorization or broken tenant isolation |

Not every dimension is needed for every release. Select dimensions directly relevant to the code, data, dependencies, and traffic paths being modified. Document why a segment is excluded as irrelevant or tested by other means.

### 3.3. Finding Groups Likely to Expose Subtle Bugs

Test audiences should include cases capable of exposing the limits of a change:

- Tenants with large datasets and long histories.
- Tenants using multiple integrations or custom configurations.
- Requests with large payloads, long batches, or high concurrency.
- Users with varied roles and workflows.
- Legacy clients still under support.
- High-latency regions or unstable connections.
- Mission-critical business flows such as payments, order creation, synchronization, or refunds.

Not every high-risk case must go into the very first ring. Synthetic tests, data clones, sandboxes, or an approved tenant can be used for initial validation. However, the ring plan must specify when and under what conditions validation occurs on suitable production representatives; never conclude system-wide safety solely from the easiest group.

## 4. Scoring Risk and Representativeness

### 4.1. Assessing Change Risk

Before selecting rings, characterize the change:

- Which code paths/APIs/workers are impacted?
- Are schemas, message formats, cache keys, or contracts changing?
- Does it write data, emit events, charge money, or call external services?
- Does it change authorization, tenant isolation, or personal data handling?
- Can code/flags/routes be rolled back independently?
- Which metrics will detect failures and how long will they take to appear?

An internal scoring scale for likelihood, impact, and detection difficulty can be used. For example:

\[
RiskScore = Likelihood \times Impact \times DetectionDifficulty
\]

This is a relative ranking aid to support discussion, not a universal formula for every organization. Document the rationale and owner for each score; do not let a numeric score obscure a severe risk such as data loss or duplicate transactions.

### 4.2. Evaluating Ring Representativeness

Representativeness is not just member count. A ring with 100 small tenants can still miss every large tenant or custom integration. Check:

- Does the ring cover segments relevant to the change?
- Are there enough requests/transactions to produce signal within the observation window?
- Does it include primary workflows and important edge cases?
- Is it appropriately distributed across regions, clients, and load levels?
- Does it prevent a single large tenant from dominating traffic while other tenants go untested?
- Is there a way to identify members and keep cohorts stable across requests?

You can create a coverage matrix:

| Segment | Relevant to Change? | Verification Ring | Evidence to Collect |
| --- | --- | --- | --- |
| Small tenants, standard flows | Yes | Ring 1 | Data create/read, error rate |
| Large tenants, heavy data | Yes | Ring 2 | p95/p99, queries, batch, and data integrity |
| Tenants with custom integrations | Yes | Ring 2 or dedicated ring | API contracts, timeouts, retries |
| Older client versions | Yes | Rings 1 and 2 | Contract compatibility |
| High-latency regions | Yes | Ring 2 | Network errors, latency, and timeouts |
| Critical payment workflows | Yes | Ring with dedicated approval and controls | Payment success, duplicates, and reconciliation |

Each row needs an owner, entry criteria, and testing method. If a segment is not yet placed in a production ring, note the reason and alternative evidence.

## 5. Selecting Ring Members Without Biasing Toward Low-Risk Groups

### 5.1. Use Stratification Instead of Convenience Sampling

Simple random sampling across the whole population can miss small yet critical segments. Selecting by volunteer sign-up can bias toward technical, enthusiastic users whose behavior differs from average.

A useful approach is **stratified sampling**:

1. Partition the population into strata based on relevant attributes.
2. Determine the count or proportion of members needed from each stratum.
3. Randomly select within each stratum where appropriate.
4. Add targeted special cases requiring intentional verification.
5. Record the actual distribution and compare it against the population.

For example, if a change affects large-data processing, do not let the first ring contain only small tenants. Allocate part of the ring to approved large-data tenants with dedicated load caps and guardrails.

### 5.2. Distinguishing Representative vs. Risk-Focused Cohorts

Two groups serve distinct purposes:

- **Representative cohort:** reflects the common distribution and behavior of the population.
- **Risk-focused cohort:** selected because it can expose a specific risk, such as large tenants, legacy integrations, or sensitive workflows.

A well-designed ring often combines both. Do not pick only an average representative group, because rare cases can cause major damage. Nor should you pick only high-risk groups, because results may not reflect normal experience.

### 5.3. Use Time-Bound Exclusions

A tenant or workflow can be temporarily excluded from a ring if:

- It is in a financial close period, processing critical transactions, or inside another maintenance window.
- Data lacks appropriate backup/recovery capability.
- Its integrations lack a safe testing environment.
- Contractual constraints or pending approvals apply.

Every exclusion must have a rationale, approver, review date, and alternative validation plan. Avoid excluding complex groups indefinitely, as doing so creates blind spots in release evaluation.

### 5.4. Keeping Cohorts Stable

If ring membership changes randomly per request, a single user might traverse multiple versions or behaviors. This confuses users and pollutes metrics.

Use stable assignment by tenant/user/session as appropriate:

~~~text
bucket = stable_hash(release_id, tenant_id) mod 100

if tenant_id is approved_for_ring_1:
    ring = ring_1
else if bucket < ring_1_percentage:
    ring = ring_1
else:
    ring = stable
~~~

This is illustrative pseudocode. For multi-tenant services, grouping by tenant generally prevents users within one tenant from running on different versions; however, if a tenant is very large, apply load limits and consider splitting by workload/region where architecture allows. Do not rely on unauthenticated client-supplied IDs.

## 6. Designing the Rollout Rings

A reference sequence:

~~~mermaid
flowchart TD
    R0[Ring 0: Lab and internal] --> G0{Health, config, and smoke tests pass?}
    G0 -- No --> STOP[Stop, fix, and retest]
    G0 -- Yes --> R1[Ring 1: Limited representative pilot]
    R1 --> G1{Coverage and guardrails met?}
    G1 -- No --> STOP
    G1 -- Yes --> R2[Ring 2: Multiple segments, regions, and workloads]
    R2 --> G2{SLOs and business metrics pass?}
    G2 -- No --> STOP
    G2 -- Yes --> R3[Ring 3: Expand to majority of population]
    R3 --> G3{No critical regressions?}
    G3 -- No --> STOP
    G3 -- Yes --> R4[Ring 4: Complete rollout]
~~~

Ring names and counts depend on the organization. The key is that each ring expands scope or diversity according to plan, not just raw count.

| Ring | Goal | Suggested Composition | Gate Before Expanding |
| --- | --- | --- | --- |
| Ring 0 – Lab/internal | Verify artifact, config, health, and basic flows | Synthetic data, technical staff, sandbox | Startup/readiness, smoke tests, permissions, and config |
| Ring 1 – Representative pilot | Limited production validation | Subset of tenants/users with varying sizes and behaviors | Errors/latency, data integrity, support signals |
| Ring 2 – Expanded diversity | Test complex segments and diverse regions | Large tenants, integrations, relevant clients/regions/workflows | Per-segment SLOs, capacity, dependencies |
| Ring 3 – Majority of population | Confirm operational capability at broad load | Majority of eligible tenants | No critical regressions, rollback remains viable |
| Ring 4 – Completion | Deliver release to full approved scope | Remaining population | Stable health, reconciliation, and owner confirmation |

Five rings are not always required. Minor changes may merge rings; database, security, or payment changes may require dedicated rings. Never skip a ring solely due to release schedule pressure.

## 7. Defining PASS, HOLD, and ROLLBACK Gates per Ring

### 7.1. Technical Guardrails

Track at minimum:

- HTTP 5xx, timeout, and exception rates by release/ring.
- p50/p95/p99 latency by route and segment.
- CPU, memory, throttling, restarts, and Ready replica count.
- Database connections, locks, slow queries, and replication lag.
- Queue lag, retries, dead-letter queues, and dependency errors.
- Network errors, TLS/auth failures, and route distribution.

### 7.2. Business and Data Guardrails

Set criteria tailored to affected flows:

- Order creation/checkout/payment success rate.
- Duplicate transactions, invalid data states, and reconciliation discrepancies.
- Abnormal refund/cancel rates or support ticket volume.
- Emitted event counts and consumer processing counts.
- Consistency across databases, queues, and external systems.

A single severe data error must trigger an immediate halt, even if aggregate error rates remain within thresholds.

### 7.3. Sample Size and Observation Window

A small ring may not generate enough requests or transactions to draw conclusions. Before expanding, define:

- Minimum requests/transactions to observe.
- Time window covering critical workflows.
- Periodic jobs to wait for, such as end-of-day batch or sync.
- Whether load levels and request distribution are sufficiently representative.
- Whether metrics are missing, stale, or accidentally aggregated across rings.

If samples are insufficient, the status must be HOLD. Never interpret "no errors seen" as "proven error-free."

### 7.4. Decision Matrix

| Status | Condition | Action |
| --- | --- | --- |
| **PASS** | Sufficient samples, coverage met, technical/business guardrails pass, data consistent | Approve the next ring |
| **HOLD** | Insufficient samples, incomplete telemetry, slow propagation, or untested segments | Hold current ring, extend observation, or fix instrumentation |
| **ROLLBACK** | Severe errors, SLO breaches, corrupted data, or uncontrolled side effects | Halt expansion, revert cohort to stable/flag OFF per runbook |
| **REMEDIATE** | Narrowly scoped fixable issue not yet requiring full rollback | Isolate segment, patch, retest, and request approval |

Decisions must have an accountable owner, timestamp, release ID, ring, evidence, and rationale. Do not let pipelines auto-advance rings when telemetry data is missing.

## 8. Example: Ring Selection for an Orders Service

Suppose the orders service is releasing v2, which changes shipping fee calculation and adds a carrier API. The population includes small/medium/large tenants across multiple regions, including tenants with custom integrations.

### 8.1. Stratifying Before Selection

| Stratum | Characteristics | Risks to Verify |
| --- | --- | --- |
| A | Small tenants, few orders, standard flows | Basic logic and responses |
| B | Medium tenants, multiple order types and shipping methods | Business branching and fee calculation |
| C | Large tenants, high order and batch volume | Throughput, DB load, queue lag |
| D | Tenants using custom carrier integrations | API contract, auth, timeouts, and retries |
| E | Tenants in high-latency regions | Network, TLS, and timeouts |
| F | Refund/order-adjustment workflows | Data consistency and side effects |

### 8.2. Building Diverse Rings

An illustrative plan:

- **Ring 0:** synthetic tenants and internal staff; verify basic flows, permissions, and configuration.
- **Ring 1:** randomly selected small/medium tenants from each stratum, plus one approved tenant using non-standard shipping workflows.
- **Ring 2:** add large tenants, tenants with custom carriers, and high-latency regions; cap orders/hour or enable per tenant to limit blast radius.
- **Ring 3:** expand by region/segment after measuring performance and reconciling data.
- **Ring 4:** open to the remaining population; keep dashboards and rollback window active.

This plan avoids testing solely on low-risk small tenants. Complex segments are introduced in controlled rings with appropriate guardrails and approvals after basic evidence is gathered from earlier rings.

### 8.3. Illustrative Guardrails

| Indicator | Example Continue Condition |
| --- | --- |
| HTTP 5xx/timeouts | Does not exceed agreed SLO margin compared to stable |
| p95/p99 | Within API latency budget |
| Carrier API | No increase in timeouts/4xx due to contract mismatch; bounded retries |
| Shipping fee | Calculated fees match test suite and sample reconciliation |
| Duplicate orders | Zero duplicate transactions caused by retries |
| Queue/DB | Lag, locks, and connections remain within limits |
| Coverage | Evidence collected for large tenants, custom integrations, and relevant regions before broad expansion |

Specific thresholds must come from real SLOs and baselines; the table only illustrates gate structure.

## 9. Implementing Rings on Kubernetes and Cloud

### 9.1. Separating Workloads by Ring

A dedicated Deployment with labels can be used for the candidate ring:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-ring-1
  namespace: prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
      ring: ring-1
  template:
    metadata:
      labels:
        app: orders
        ring: ring-1
        app-version: v2.4.0
      annotations:
        release-id: orders-2.4.0
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
~~~

The digest is a placeholder; replace it with the approved digest. In production, the manifest also needs a service account, security context, limits, startup/liveness probes, ConfigMap/Secret revisions, autoscaling, and graceful shutdown.

### 9.2. Routing by Ring Attribute

One approach is having the gateway or service mesh determine the ring from verified tenant assignments and route to the corresponding backend. Illustrative Istio VirtualService routing requests carrying a ring header set by a trusted gateway:

~~~yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders
  namespace: prod
spec:
  hosts:
    - orders
  http:
    - match:
        - headers:
            x-deployment-ring:
              exact: ring-1
      route:
        - destination:
            host: orders
            subset: ring-1
          weight: 100
    - route:
        - destination:
            host: orders
            subset: stable
          weight: 100
~~~

This example requires a DestinationRule declaring stable/ring-1 subsets, a Service, and matching Pod labels. The ring header must be generated by the gateway after authenticating tenant assignment; strip client-supplied values to prevent users from assigning themselves to a ring. If headers are used for routing, inspect internal paths as well so rings cannot be spoofed.

In multi-tenant systems, assignments can be stored in a feature flag/rollout service or an audited configuration table. The gateway only consumes decisions from a trusted source. Do not route based on unverified email addresses, tenant IDs, or headers.

### 9.3. Observation Commands

~~~bash
kubectl -n prod rollout status deployment/orders-ring-1 --timeout=5m
kubectl -n prod get pods -l app=orders,ring=ring-1 -o wide
kubectl -n prod get endpointslice
kubectl -n prod describe deployment orders-ring-1
kubectl -n prod get events --sort-by=.lastTimestamp
~~~

Also monitor metrics by ring, release ID, tenant segment, and region. Do not put high-cardinality tenant IDs into Prometheus labels; use logs/traces or controlled analytics systems for per-tenant tracing.

### 9.4. On the Cloud

Rings can be implemented via:

- Separate target groups/backend pools per ring.
- Gateway rules or traffic managers based on tenant/claims.
- Feature flag/rollout services managing tenant lists.
- Separate deployment slots or environments in application platforms.
- Region/cluster rings when rolling out infrastructure or runtimes.

Verify that the routing mechanism keeps cohorts stable, provides visibility into actual traffic, and supports rollback at the right scope. Exact service names and capabilities depend on the cloud provider.

## 10. Data Protection, Privacy, and Fairness

### 10.1. Do Not Select Rings Using Arbitrary Sensitive Data

Use only attributes necessary for grouping. When segmenting by region, tenant size, or workflow type, prefer approved business metadata. Do not use race, religion, health, political opinion, or other sensitive data as rollout criteria unless there is a legal basis, valid purpose, and separate approval.

Avoid exporting detailed user/tenant lists to uncontrolled files or dashboards. Use internal IDs, role-based access control, appropriate retention, and auditing.

### 10.2. Prevent Rings from Creating Unfair Experience or Unapproved Risk

If a customer group is always placed in the first ring simply because they are considered less important or more tolerant of bugs, the organization shifts undue risk onto that group. Transparent criteria, owner approval, and impact caps are required. Pilot rings should have diverse representation and appropriate support/opt-out mechanisms.

For critical workflows, test via synthetics or sandboxes first before opening a supervised production scope. Never use "pilot user consent" as an excuse to bypass data safety or contractual requirements.

## 11. Ring-Based Rollback

### 11.1. Roll Back Small Scope First

If an error affects only ring-1:

1. Halt promotion to the next ring.
2. Revert ring-1's assignment to stable or turn off the corresponding feature flag.
3. Confirm new requests no longer reach the candidate.
4. Check in-flight requests, queues, and background jobs.
5. Reconcile data and side effects that occurred.
6. Retain telemetry and release records for investigation.

If the defect resides in a shared schema or dependency, multiple rings or the entire release may need to be halted. Never assume a bug is automatically isolated to the routed group.

### 11.2. Code Rollback Does Not Roll Back Data

Switching a tenant back to stable only changes routing. Data created by the candidate remains. Verify whether the old version can read that data, especially if new states, enums, events, or schema changes were introduced.

Use Expand–Migrate–Contract:

- Expand schemas compatibly before opening any ring.
- Migrate data in batches and verify invariants.
- Contract only after all rings are complete and the rollback window has closed.

If data is incompatible, a roll-forward or RPO-assessed recovery may be needed rather than just changing routes.

### 11.3. Keep Stable Capacity Sufficient

When a ring rolls back, its traffic returns to stable. Stable must have enough capacity to absorb the sudden load return. If stable was scaled down or connection-limited, rollback can widen the outage. Include stable capacity in promotion criteria and autoscaling plans.

## 12. Common Mistakes When Selecting Rings

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking only small, low-transaction tenants | Misses large-data or high-load bugs | Stratify by size and place large tenants in controlled rings |
| Picking only technical staff | Does not represent real clients, workflows, and behaviors | Combine internal, representative, and risk-focused cohorts |
| Unstratified volunteer selection | Bias toward active/easy-to-support groups | Define clear eligibility and sampling criteria |
| Increasing user count without increasing diversity | Still misses regions, integrations, or older clients | Track a coverage matrix, not just counts |
| Putting all high-risk groups in the first ring | Large blast radius | Partition, use sandbox/synthetics first, and cap side effects |
| Cohort changes per request | Inconsistent behavior, noisy metrics | Stable assignment by tenant/user/session |
| Exclusions without expiration dates | Difficult segments are never validated | Record owner, expiry, and alternative tests |
| Using traffic % as sole representativeness metric | Large tenants or heavy workloads can be missed | Measure traffic, workload mix, and per-segment coverage |
| Auto-promoting when metrics are missing | Expanding without evidence | Missing/stale telemetry must result in HOLD |
| Rolling back routing without reconciling data | Errors persist after returning to stable | Verify schemas, records, events, and side effects |

## 13. Practice Lab: Designing Rings for the Orders Service

**Context:** The orders service serves tenants of varying sizes and integrations. Release v2 updates shipping fee calculation, adds a carrier API, and improves batch processing. Learners must design rings so testing is not limited to small, low-risk tenants.

### Part A – Build Population and Segments

1. Identify all tenants/users/workflows potentially impacted.
2. Partition by data size, load, region, client version, integration, and business flow.
3. Identify critical segments and rare high-impact cases.
4. Document temporarily excluded groups, reasons, owners, and review dates.

**Deliverable:** population definition and coverage matrix.

### Part B – Select Rings

1. Create Ring 0 for lab/internal.
2. Select Ring 1 using stratified sampling across multiple segments, not just small tenants.
3. Select Ring 2 to add large tenants, custom integrations, high-latency regions, and critical workflows.
4. Define counts, traffic percentages, and observation durations for each ring.
5. Document stable assignment rules and trusted membership data sources.

**Deliverable:** ring roster with criteria, counts/coverage, and selection rationale.

### Part C – Set Guardrails and Decisions

1. Define error rate, p95/p99, CPU/DB/queue, and business KPIs.
2. Specify minimum sample sizes and time windows.
3. Define PASS/HOLD/ROLLBACK per ring.
4. Identify approvers and rollback on-call owners.
5. Verify stable retains capacity to receive returned traffic.

**Deliverable:** rollout gates and runbooks.

### Part D – Rehearse

1. Route ring-1 to the candidate in a lab environment.
2. Verify requests truly reach the intended ring and telemetry carries matching labels.
3. Simulate a failure occurring only for large tenants or the carrier API.
4. Halt promotion and revert the affected ring to stable.
5. Inspect data, events, and side effects post-rollback.
6. Update the coverage matrix if an uncovered segment is discovered.

**Completion criteria:** learners can explain how to define a population, choose representative and risk-focused rings, prove cohort stability, configure per-segment guardrails, and roll back within the appropriate scope.

## 14. Group Selection and Ring Expansion Checklist

### Population and Coverage

- [ ] Population and release impact scope are defined.
- [ ] Stratified by data size, load, data complexity, features, integrations, regions, and clients.
- [ ] First ring does not consist solely of low-risk groups or internal staff.
- [ ] Appropriate representative and risk-focused cohorts exist.
- [ ] Each critical segment has a verification ring or alternative evidence.
- [ ] Exclusions have rationale, owner, and review date.

### Assignment and Member Protection

- [ ] Cohorts are determined from trusted identity/metadata.
- [ ] Assignment is stable by appropriate unit, such as tenant or account.
- [ ] Routing headers/claims cannot be spoofed by clients.
- [ ] Grouping data is minimized with access control and retention policies.
- [ ] Impact on pilot groups is bounded with appropriate support and approval.

### Gates and Recovery

- [ ] Each ring has goals, owner, sample size, and observation window.
- [ ] Technical, data, and business guardrails are predefined.
- [ ] Missing telemetry or insufficient samples result in HOLD.
- [ ] Explicit PASS/REMEDIATE/ROLLBACK conditions and runbooks exist.
- [ ] Stable retains capacity to absorb returned traffic.
- [ ] Data compatibility and post-rollback side effects have been tested.

**Key takeaway:** the first ring must be small enough to limit impact yet diverse enough to catch defects that simple groups cannot reveal. Select members by stratification and change risk, track coverage across rings, keep cohorts stable, and expand only with both technical and business evidence.
