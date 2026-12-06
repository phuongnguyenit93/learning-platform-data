# Displaying Estimates and Limits Before Users Request Resources

A developer opens the Internal Developer Platform (IDP), picks a template for a new service, and clicks to create a staging environment. The form only asks for service name and region. Minutes later, a large database, two load balancers, storage, and a node pool are provisioned. The developer has no idea how much the environment is expected to cost per hour, how much team quota remains, whether the region has enough capacity, or how long the resources will live. At month-end, the team is hit with an unexpectedly high bill. Meanwhile, the platform team finds one group spinning up so many previews that the shared cluster runs out of capacity, impacting other teams.

This is the **pre-provisioning cost and capacity transparency** problem. An IDP must let users know what their choices mean in terms of cost, quota, capacity, lifetime, and policy limits before they submit a request. Clear estimates help developers select the right profile; explicit limits help the platform protect shared capacity, budgets, and reliability.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is designed as **an internal product** helping developers self-create services, provision resources, and deploy via golden paths. The service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience measurement must work together so every request can be evaluated upfront: **which resources will be created, what is the estimated cost, which limits apply, is capacity available, and what approvals are needed?**

Core principle:

> **Surface estimates, quotas, and capacity before the user confirms. Explain assumptions, data sources, freshness, and limit conditions; accept a request only after the backend revalidates policy and observed capacity.**

## 1. Why Display Estimates and Limits Before Provisioning?

If users learn costs only after resources are running, they struggle to pick right-sized profiles and take accountability for consumption decisions.

A strong pre-request view helps users:

- Pick appropriate CPU, memory, database tier, storage, and retention.
- Compare costs across profiles and environment classes.
- See remaining team quota/budget and current usage.
- Know whether the shared pool/region has available capacity.
- Understand which limits or approvals a request triggers.
- Understand TTL, expiry, autoscaling, and the cost of keeping resources longer.
- Reduce misconfigured requests, manual tickets, and failed provisioning.
- Support platform capacity planning and prevent noisy neighbors.

This is integral to developer experience. A user should be able to answer "If I choose this profile and keep it for seven days, what am I committing to?" before confirming.

## 2. Distinguishing Estimate, Actual, Forecast, Quota, and Capacity

These concepts must be named clearly in UIs and APIs:

| Concept | Meaning | Question Answered |
| --- | --- | --- |
| **Estimate** | Projected cost for a configuration and assumed duration. | If created with this configuration, how much might it cost? |
| **Actual** | Cost recorded by billing/usage sources. | How much has been incurred so far? |
| **Forecast** | Projected future cost based on usage and assumptions. | How much might it cost by period end? |
| **Quota** | Allowance granted to a scope/user/team/service. | What is the maximum this scope may request? |
| **Budget** | Financial spending plan for a period. | What is the planned/approved spend? |
| **Capacity** | Available technical capacity of a pool/region/provider. | Can the system provision the resources right now? |
| **Reservation** | Quota or capacity held for a request/consumer. | What portion has already been committed to whom? |
| **Limit** | Maximum constraint or blocking condition. | When is a request rejected or routed for approval? |

Available quota does not guarantee available capacity. Remaining budget does not guarantee a provider has GPUs in that region. Available capacity does not mean the user is authorized to consume it. The UI must surface each state independently.

## 3. Pre-Request Experience Model

A reference flow:

~~~mermaid
flowchart TD
    START["Developer selects service / template"]
    PROFILE["Choose environment and resource profile"]
    EST["Calculate cost estimate and assumptions"]
    LIMIT["Check quota, budget, policy and capacity"]
    VIEW["Show estimate, limits, availability and TTL"]
    DECIDE{"User decision"}
    EDIT["Change profile, region, size or lifetime"]
    APPROVE["Request approval / exception"]
    SUBMIT["Submit request"]
    RECHECK["Backend revalidates current state"]
    CREATE["Provision resources"]
    RESULT["Publish actual usage and status"]
    START --> PROFILE --> EST --> LIMIT --> VIEW --> DECIDE
    DECIDE -->|"Adjust"| EDIT --> EST
    DECIDE -->|"Needs approval"| APPROVE --> SUBMIT
    DECIDE -->|"Confirm"| SUBMIT
    SUBMIT --> RECHECK --> CREATE --> RESULT
~~~

Estimates and pre-checks run while the user configures the request. The backend must still recompute everything at submit time because pricing, quotas, capacity, memberships, and policies can change in between.

## 4. Dimensions to Display Before Submitting

A helpful screen groups information around the decision:

1. **Configuration:** profile, resource sizes, region, replicas, storage, retention, autoscaling.
2. **Estimated cost:** hourly/daily/monthly or lifetime estimate.
3. **Quota:** current usage, pending reservations, remaining quota, and limit.
4. **Budget:** actual/forecast against budget, if the user is authorized to view it.
5. **Capacity:** pool/region availability, headroom, and reservation status.
6. **Policy:** approvals, TTL, data classification, network/security restrictions.
7. **Uncertainty:** price freshness, capacity freshness, assumptions, and excluded items.

Do not cram every internal metric into the form. Highlight information that directly informs the decision and provide drill-down links to detailed breakdowns.

## 5. Cost Estimation Starts with Resource Profiles

Templates or the service catalog can offer platform-standardized profiles:

| Profile | Example Configuration | Use Case |
| --- | --- | --- |
| **XS** | 0.25 vCPU, 512 MiB, minimal storage | Demo, smoke test, small preview |
| **Small** | 0.5 vCPU, 1 GiB, basic storage | Development, light integration |
| **Medium** | 1 vCPU, 2 GiB, standard storage | Shared QA, typical staging |
| **Large** | 2 vCPU, 4 GiB, higher IOPS | Load test, migration validation |
| **Custom** | Per request and policy | Specialized workloads with an owner |

These are example profiles, not a universal baseline. Profiles should describe workload suitability, limits, autoscaling, data profiles, and TTL—not just CPU and memory.

### Profiles Must Be Products with Owners

Every profile needs:

- Profile ID/version and owner team.
- Resource requests/limits and maximum scale.
- Database/storage/network defaults.
- TTL/maximum lifetime.
- Data classification/secret/network constraints.
- Pricing assumptions and supported regions.
- SLO/capacity class if applicable.
- Review date and deprecation policy.

When a profile changes, estimate history must preserve the version so past approvals can be traced to the exact configuration.

## 6. Cost Estimate: Basic Calculation Model

An estimate can aggregate resource costs:

\[
\text{Estimated cost}
=\sum_{r=1}^{n}
\left(\text{estimated usage}_r
\times\text{unit price}_r\right)
+\text{allocated shared costs}
\]

For example, a preview running for 72 hours has:

- Compute: 0.08 USD/hour.
- Database: 0.05 USD/hour.
- Storage: 0.01 USD/hour.
- Shared gateway/observability allocation: 0.02 USD/hour.

\[
\text{Estimate}=72\times(0.08+0.05+0.01+0.02)
=11.52\text{ USD}
\]

This is an illustrative calculation. In practice, factor in egress, backups, snapshots, requests, minimum billing increments, discounts, taxes, and provider-specific pricing when in scope.

### Displaying the Breakdown

| Component | Assumed Unit Price | 72 Hours |
| --- | ---: | ---: |
| Compute | 0.08 USD/hour | 5.76 USD |
| Database | 0.05 USD/hour | 3.60 USD |
| Storage | 0.01 USD/hour | 0.72 USD |
| Shared allocation | 0.02 USD/hour | 1.44 USD |
| **Total estimate** | **0.16 USD/hour** | **11.52 USD** |

Breakdowns show developers which choices drive costs. Never present a single unexplained total figure.

## 7. Estimating Across Duration and Lifecycle

Temporary environments have TTLs; staging may live longer; database snapshots can keep incurring charges after workloads stop.

Estimates should distinguish:

- **Provisioned runtime:** compute/database/volumes while the environment runs.
- **Scale-to-zero/sleep:** residual cost when workloads are stopped.
- **Storage retention:** disks, object storage, snapshots, backups.
- **Network:** public IPs, NAT, load balancers, and egress.
- **Cleanup/retention tail:** costs continuing after the environment terminates.
- **Shared baseline:** centrally funded or policy-allocated share.

### Lifecycle Estimate Example

A preview is expected to run 24 hours and retain test reports for another 7 days. The estimate can include:

1. 24 hours of compute/database.
2. 24 hours of estimated gateway/traffic.
3. 7 days of object storage for reports.
4. Snapshots if required by policy.

Counting only runtime hides the ongoing cost of holding data after the preview is deleted.

## 8. Estimates Must State Their Cost Basis

Provider pricing and finance reports can differ:

- On-demand/list price.
- Net price after discounts/credits.
- Amortized cost after distributing commitments.
- Reserved capacity price.
- Currency conversion and taxes.

The UI must explicitly state which cost basis the estimate uses. Never compare a profile priced at list price against another priced at amortized cost.

### Potentially Excluded Items

- Taxes, support plans, or account-level fees.
- Unknown egress, cross-region transfer, and request charges.
- Unapplied discounts/credits/commitment benefits.
- Shared costs lacking an allocation driver.
- Retained backups or provider minimum charges.

If an item cannot yet be estimated, mark it "not included" or show a range; never default it to zero.

## 9. An Estimate Is a Range with Assumptions, Not a Promise

Some usage is unknown upfront:

- Traffic and request volumes.
- Autoscaling replicas.
- Database I/O and storage growth.
- Log/trace ingestion.
- Egress and cross-zone traffic.
- Backup frequency and retention.

You can display:

- **Base estimate:** expected usage per profile.
- **Expected range:** low/high bounds under stated assumptions.
- **Maximum exposure:** cost if hitting configured maximums across the lifetime.

Example:

~~~text
Estimated cost for 72 hours
Base estimate:                    14 USD
Expected range:                   12-18 USD
Maximum configured exposure:      26 USD
Pricing snapshot:                 refreshed 20 minutes ago
~~~

Ranges must follow a documented calculation method and must not be labeled a guaranteed cap unless the platform enforces a hard spend limit.

## 10. Estimate Confidence and Freshness

An estimate might rely on stale pricing snapshots or historical usage that fails to represent the current workload.

Accompanying metadata should include:

- Pricing source and last updated timestamp.
- Billing currency and cost basis.
- Profile version and assumptions.
- Historical usage window.
- Capacity snapshot timestamp.
- Allocation rule version.
- Confidence level or known exclusions.

### Data States

| Status | Meaning | Display Behavior |
| --- | --- | --- |
| **Fresh** | Source updated within the freshness window. | Normal estimate/capacity view. |
| **Stale** | Data older than threshold. | Warning with last updated timestamp. |
| **Estimated** | Based on models/historical usage. | Show assumptions/range. |
| **Unavailable** | Unable to retrieve data. | Clearly identify unchecked parts. |
| **Unknown** | Sources conflict or lack mapping. | Never assume zero or available. |

For high-cost resources or scarce capacity, overly stale data may require a refresh or approval before submission.

## 11. Quotas: Consumption Limits by Scope

A quota is the maximum allowed consumption within a scope. It can apply:

- Per user.
- Per team.
- Per service.
- Per environment.
- Per namespace/project.
- Per account/region.
- Per resource class.
- Per billing period or rolling window.

Examples:

| Scope | Quota | Unit |
| --- | ---: | --- |
| Team checkout | 120 | vCPU requests |
| Team checkout | 256 | GiB memory requests |
| orders-api previews | 10 | Concurrent environments |
| Team checkout | 5,000 | USD monthly budget guardrail |
| One preview | 8 | vCPU maximum |
| One preview | 7 | Days maximum lifetime |

Values are illustrative. Quotas must tie to a policy version, owner, and effective period.

## 12. Quotas Differ from Budgets and Capacity

| Scenario | Quota | Budget | Capacity | Outcome |
| --- | --- | --- | --- | --- |
| Team has quota, provider out of GPUs | Available | Available | Unavailable | Wait or select another region/profile. |
| Team out of quota, cluster has nodes | Exhausted | Available | Available | Request is limited or needs an exception. |
| Budget over threshold, quota remains | Available | Warning/exceeded | Available | Alert/approval per policy. |
| Capacity and quota exist, user lacks role | Available | Available | Available | Authorization denied. |
| Shared pool has headroom, env hits max TTL | Available | Available | Available | Renewal/exception per lifecycle policy. |

Quota is a policy allowance; capacity is technical availability; budget is a financial constraint. A request succeeds only when all required conditions are satisfied.

## 13. Hard Limits, Soft Limits, and Warning Thresholds

Not all thresholds behave identically:

- **Hard limit:** crossing it causes the backend to reject the request or scaling action.
- **Soft limit:** can be exceeded after approval/exception or policy override.
- **Warning threshold:** notifies before hitting a limit.
- **Target:** desired operational level, not an enforced limit.
- **Safety reserve:** capacity held for failover/burst; never treated as available.

### Example Quota Thresholds

| Utilization Level | Behavior |
| --- | --- |
| Below 70% | Display normal usage. |
| 70–85% | Warn and suggest cleanup/rightsizing. |
| 85–100% | Prominent warning; check pending reservations. |
| Over 100% | Block new requests or require exception per policy. |

Thresholds are illustrative. Never use warning colors as a substitute for explicit reason codes and clear next steps.

## 14. Hierarchical Quotas and Inheritance

~~~mermaid
flowchart TB
    ORG["Organization quota"]
    DOMAIN["Domain quota"]
    TEAM["Team quota"]
    SERVICE["Service quota"]
    ENV["Environment quota"]
    ORG --> DOMAIN --> TEAM --> SERVICE --> ENV
~~~

A request must validate every relevant scope. If team quota has 20 vCPU remaining but organization quota has only 8 vCPU left, a 12 vCPU request cannot be granted.

### Rules to Define

- Can parent quotas be subdivided into child reservations?
- Can child quotas exceed parent quotas?
- Can unused team quota be reallocated?
- If a team transfers, who owns existing reservations?
- Which scope accounts for shared resources?
- Do pending requests temporarily hold quota?

Do not sum child scope quotas to infer parent capacity if they overlap or are not independent allocations.

## 15. Quota Reservations and Concurrent Requests

If two users simultaneously see 10 vCPU remaining and each submits 8 vCPU, the system could grant 16 vCPU total despite a limit of 10.

Solution:

1. Create an atomic reservation upon submission.
2. Account for both committed usage and pending reservations.
3. Bind reservations to request ID, owner, TTL, and scope.
4. Convert the reservation into committed usage once provisioning succeeds.
5. Release the reservation if the request fails/cancels/expires.
6. Reconcile against actual provider resources.

### Available Quota

\[
\text{Available quota}
=\text{Limit}
-\text{Committed usage}
-\text{Pending reservations}
\]

If a quota spans multiple dimensions (CPU, memory, storage, count), evaluate all of them in the same transaction or compensate if any step fails.

## 16. Capacity: Available Does Not Mean Allocatable

Capacity must deduct:

- Already provisioned/allocated resources.
- Committed reservations.
- System workloads and control plane overhead.
- Safety headroom for failures/rolling upgrades.
- Node fragmentation or scheduling constraints.
- Region/zone/instance availability.
- Provider service quotas.
- Storage IOPS/network bandwidth constraints.

### Capacity Model

\[
\text{Allocatable capacity}
=\text{Physical/provisioned capacity}
-\text{System reserve}
-\text{Safety headroom}
-\text{Committed allocations}
\]

A cluster may have 100 vCPU total yet only 65 vCPU allocatable for workloads. The UI should display allocatable or requestable capacity per policy, not raw node totals that mislead users.

## 17. Constraint-Aware Capacity Checks

A request can still fail even when total CPU/memory appear sufficient:

- Required GPU model is unavailable.
- Instance type is unavailable in the region/zone.
- Storage class lacks sufficient IOPS.
- Node affinity/taints do not match.
- Provider quota is exhausted.
- IP/subnet address pool is depleted.
- Network bandwidth or load balancer quota hits its limit.
- Data residency/policy forbids the region.

Therefore, capacity checks must evaluate **resource class, region, zone, and constraints**, not just a single aggregate number.

### Availability States

| Status | Meaning |
| --- | --- |
| Available | Current capacity and constraints permit provisioning. |
| Limited | Provisionable, but only in certain profiles/zones. |
| Waitlisted | No immediate capacity; eligible to queue per policy. |
| Unavailable | Cannot be provisioned in the chosen scope. |
| Unknown | Unable to fetch sufficiently fresh state. |

Never turn Unknown into Available.

## 18. Fairness and Noisy-Neighbor Protection

Quotas prevent a single team from consuming the entire shared pool:

- Per-team concurrent environment limits.
- Per-service CPU/memory/GPU quotas.
- Per-user creation rate limits.
- Per-team build minutes or runner concurrency.
- Storage/retention limits.
- Priority classes and reservation tiers.
- Time-bounded burst allowances.

Fairness does not necessarily mean dividing everything equally. Production-critical services may hold higher reserved capacity; preview workloads can run on lower priority or preemptible capacity. Policies must state criteria transparently rather than granting arbitrary personal privileges.

## 19. Pre-Request Budget Checks

Budget checks can evaluate:

- Actual spend in the period.
- Open reservations and approved commitments.
- Forecast through period end.
- Budget thresholds and owners.
- Estimated cost of the new request.
- Cost center and service allocation.

A simple calculation:

\[
\text{Projected spend after request}
=\text{Actual to date}
+\text{Committed forecast}
+\text{New request estimate}
\]

Compare against budgets and thresholds per policy. This serves as a guardrail/forecast, not a final invoice; actual billing can lag or receive corrections.

### Budget Outcomes

- Within budget: allowed subject to other policies.
- Near threshold: warn or require owner confirmation.
- Over threshold: require approval, downsize profile, or block per policy.
- Budget unavailable/stale: handle by risk tier; never assume funds remain.

## 20. Approval and Exception Workflows

Valid requests sometimes exceed default limits:

- Short-term load tests needing extra replicas.
- Migrations needing a larger DB tier for a few hours.
- GPU experiments needing scarce capacity.
- Staging retained longer for release certification.
- Critical services needing reserved headroom.

An exception record should capture:

- Requester and team/service.
- Resource scope and amount.
- Purpose/ticket/experiment.
- Estimated incremental cost.
- Duration/expiry.
- Capacity impact and SLO risk.
- Budget/cost owner.
- Approver and policy reference.
- Cleanup/rollback plan.

Approval should not override every guardrail. Security, data residency, and provider hard limits must remain enforced.

## 21. Displaying Reasons for Limits

A blocked request should return a reason code and remediation guidance:

| Reason Code | Meaning | Remediation |
| --- | --- | --- |
| QUOTA_TEAM_CPU_EXCEEDED | Insufficient team CPU quota. | Downsize profile or request quota review. |
| BUDGET_THRESHOLD_REACHED | Forecast exceeds threshold. | Review cost breakdown and request approval. |
| CAPACITY_REGION_UNAVAILABLE | Region lacks capacity. | Choose an allowed region/profile or join waitlist. |
| GPU_CLASS_UNAVAILABLE | Requested GPU type unavailable. | Choose another GPU type or schedule a slot. |
| TTL_MAX_EXCEEDED | Requested lifetime exceeds policy. | Renew/request exception with owner approval. |
| MISSING_COST_OWNER | Missing cost center/owner mapping. | Update ownership in the service catalog. |
| PRICE_DATA_STALE | Pricing snapshot too old. | Refresh estimate or route for review. |
| CAPACITY_STATE_UNKNOWN | Unable to verify capacity. | Retry/review based on resource risk. |

Never return just "Request failed." Reason codes should carry a correlation ID, policy reference, and safe details so users know their next step.

## 22. Profile Comparison in the Catalog

The catalog can present a comparison table:

| Attribute | Preview XS | Preview Small | Preview Medium |
| --- | ---: | ---: | ---: |
| CPU request | 0.25 vCPU | 0.5 vCPU | 1 vCPU |
| Memory request | 512 MiB | 1 GiB | 2 GiB |
| Max replicas | 1 | 2 | 3 |
| Default TTL | 24 hours | 48 hours | 72 hours |
| Storage | 2 GiB | 5 GiB | 10 GiB |
| Estimate/hour | 0.04 USD | 0.07 USD | 0.13 USD |
| Team quota units | 1 | 2 | 4 |

Illustrative figures. Comparisons must use consistent currency, pricing basis, region, assumptions, and shared allocation treatment.

### Do Not Rank Profiles by Price Alone

Highlight workload fit, performance expectations, data profiles, supported integrations, and constraints. A cheaper profile lacking sufficient memory can trigger retries, slow builds/tests, and yield higher total cost.

## 23. UI Pattern: Inspectable Estimates and Limits

A request review card might look like this:

~~~text
PREVIEW ENVIRONMENT
Profile: Medium | Region: A | TTL: 72 hours

Estimated cost:                 0.13 USD/hour
Estimated lifetime cost:         9.36 USD
Team CPU quota:                  18 / 32 vCPU
After this request:              19 / 32 vCPU
Region capacity:                 Available
Budget forecast:                 82% of monthly budget

Includes compute, database, storage and estimated shared gateway.
Excludes unknown egress and taxes.
Pricing refreshed 20 minutes ago.
~~~

This is a sample layout with hypothetical numbers. Production UIs must bind to live data and corresponding permissions; never expose team budgets or cost centers to unauthorized users.

## 24. API Contracts for Estimates and Preflight

Separate estimation/preflight endpoints from request creation endpoints:

- **POST** `/resource-estimates`: compute cost range for a configuration.
- **POST** `/capacity-checks`: check constraints/capacity snapshot.
- **GET** `/quotas`: read quotas for scopes the actor is permitted to view.
- **POST** `/provisioning-requests`: submit and revalidate a request.
- **GET** `/provisioning-requests/{id}`: check status.

### Example Estimate Request

~~~json
{
  "serviceId": "orders-api",
  "environmentClass": "preview",
  "profileId": "preview-medium",
  "profileVersion": 4,
  "region": "region-a",
  "requestedLifetimeHours": 72,
  "replicas": 2,
  "storageGiB": 10
}
~~~

### Example Response

~~~json
{
  "estimateId": "est-217",
  "currency": "USD",
  "costBasis": "amortized-estimate",
  "hourlyRange": {"low": 0.11, "expected": 0.13, "high": 0.18},
  "lifetimeExpected": 9.36,
  "included": ["compute", "database", "storage", "shared-gateway"],
  "excluded": ["unknown-egress", "tax"],
  "pricingSnapshotAt": "2026-12-01T09:00:00Z",
  "profileVersion": 4,
  "expiresAt": "2026-12-01T09:15:00Z"
}
~~~

Illustrative response. Estimates carry an expiry; submission must recalculate if the snapshot expires or policy/resource state changes.

## 25. Backend Admission Checks

The frontend has no authority to approve provisioning. The backend must verify:

1. Actor authentication and team membership.
2. Service ownership and environment scope.
3. Active status of profile/version.
4. Resource limits and region policies.
5. Quotas across all hierarchy levels.
6. Budget thresholds and exceptions.
7. Current capacity and provider quotas.
8. Pending reservations and concurrent requests.
9. TTL/retention/data/security constraints.
10. Approval state and idempotency.

Then create an atomic reservation and launch the provisioning workflow. If any step fails, release reservations or run compensation.

## 26. Estimates and Capacity Can Change Between Preview and Submit

A user checks an estimate at 09:00; by 09:05, another team reserves the last GPU. A pricing update can also change unit prices.

Solution:

- Estimates carry `expiresAt` and source timestamps.
- Capacity checks carry a snapshot/version and may be advisory only.
- Submission rechecks current quotas, budgets, capacity, and policies.
- Reservations are created atomically upon acceptance.
- If the estimate shifts beyond a threshold, ask the user to re-confirm.
- If capacity becomes unavailable, return a reason code and alternatives.

Never promise capacity merely by displaying Available. Guarantees require a real reservation with TTL and ownership.

## 27. Reservations, Waitlists, and Scheduled Provisioning

For scarce capacity, the IDP can support:

- **Immediate allocation:** provision immediately when capacity and quota suffice.
- **Reservation:** hold capacity for a defined window.
- **Waitlist:** queue when capacity is not yet available.
- **Scheduled start:** reserve start times for load tests/experiments.
- **Preemptible tier:** use reclaimable capacity per policy.

A reservation requires:

- Owner/request ID.
- Resource class, region/zone, and quantity.
- Start/end times.
- TTL and cancellation behavior.
- Quota/budget reservation.
- Priority and policy.

Reservations must not be held indefinitely. If the user misses their window, the controller releases capacity and quota.

## 28. TTL, Autoscaling, and Maximum Exposure

Costs depend on duration and scale:

- Default TTL and maximum lifetime.
- Idle timeout.
- Min/max replicas.
- Scale-to-zero behavior.
- Persistent storage retention.
- Backup/snapshot lifecycle.
- Renewal policy.

### Maximum Configured Exposure

\[
\text{Configured exposure}
=\text{Max hourly resource cost}
\times\text{Maximum lifetime}
+\text{Known retained costs}
\]

This bounds cost only if every cost driver stays within configured limits. Usage-based egress, provider fees, or unknown charges can fall outside. The UI must clearly state which limits are enforced and which items remain uncapped.

## 29. When Is Approval Required?

Approvals can be triggered by:

- Requests exceeding per-team quota.
- Cost estimates exceeding thresholds.
- GPUs, large DBs, or expensive profiles.
- Region or data residency exceptions.
- TTLs exceeding default maximums.
- Long retention or backup requirements.
- Capacity reservations impacting other consumers.
- Production-like staging or load tests.

Do not require approval for every small request; that defeats self-service. Approvals should follow risk/cost/capacity tiers with clear approvers and SLAs.

## 30. Budget and Quota Exceptions

Exceptions are valid when justified:

- Deadline-driven release windows.
- Parallel migrations.
- Incident mitigation needing temporary capacity.
- Booked load tests.
- Data restores or recovery exercises.

Records require purpose, scope, amount, duration, incremental estimate, approver, cost center, capacity impact, and cleanup plan. Exceptions expire automatically and must not auto-renew without review.

## 31. Security and Privacy of Cost/Capacity Views

Cost data can also be sensitive:

- Team budgets and cost centers.
- Spend of unannounced services or projects.
- Capacity and reserved resources.
- Internal pricing/discount terms.
- Workload metadata and usage patterns.

UIs/APIs must enforce RBAC/ABAC:

- Developers view estimates for their own requests.
- Team members view team quotas/usage per policy.
- Service owners view service breakdowns.
- Finance views cost center/invoice details.
- Platform operators view shared pools/capacity.

Never allow clients to query another team merely by swapping `teamId`. The backend must derive scope from identity and the registry.

## 32. Capacity and Cost Observability

The platform should track:

- Quota utilization and pending reservations.
- Allocatable capacity by pool/region/resource class.
- Headroom, fragmentation, and scheduling failures.
- Pricing snapshot freshness.
- Estimate-to-actual variance.
- Approval queues and provisioning rejection reasons.
- Waitlist age and reservation utilization.
- TTL expiry and cleanup status.

### Estimate-to-Actual Variance

\[
\text{Estimate variance \%}
=\frac{\text{Actual}-\text{Estimate}}{\text{Estimate}}\times100\%
\]

Categorize variance by cause: higher-than-expected usage, profile mismatch, price changes, shared allocation updates, billing corrections, or missing cost components. Do not track only mean error; review percentiles and breakdowns by profile/service.

## 33. Effectiveness and DX Metrics

| Group | Metric | Meaning |
| --- | --- | --- |
| **Estimate coverage** | Share of profiles with valid estimates/breakdowns. | Cost transparency coverage. |
| **Estimate accuracy** | Estimate deviation from actuals by profile/period. | Model quality. |
| **Price freshness** | Age of pricing snapshot at submission. | Pricing currency. |
| **Quota visibility** | Share of requests with clear quota state. | User understanding of limits. |
| **Capacity check accuracy** | Share of preflight results matching admission outcomes. | Capacity signal quality. |
| **Admission rejection rate** | Share of requests denied by reason code. | Identifies policy/capacity bottlenecks. |
| **Reservation utilization** | Share of reservations actually consumed. | Prevents idle capacity hoarding. |
| **Waitlist time** | Time spent waiting for capacity. | Experience on scarce pools. |
| **Approval latency** | Time from request to decision. | Measures friction. |
| **Budget variance** | Actual/forecast vs. budget. | Financial control. |
| **DX decision success** | Share of developers choosing a suitable profile on the first try. | Catalog guidance quality. |
| **Provisioning task success** | Share of requests completed without a ticket. | Self-service effectiveness. |

### Do Not Optimize by Making Quotas Infinite

A low rejection rate can be a healthy sign, or it can mean limits are too loose. Evaluate utilization, saturation, incidents, cost variance, and fairness together.

## 34. Practical Scenario: Selecting a Staging Profile and Requesting GPU Capacity

An organization has 10 application teams sharing two Kubernetes regions and one GPU pool. The IDP offers preview, integration, staging, and performance-test profiles. This month:

- Team checkout has a 40 vCPU quota, with 30 used and 4 vCPU in pending reservations.
- Shared region A has 100 vCPU allocatable, but 12 vCPU safety headroom cannot be allocated.
- A developer requests a 12 vCPU, 24 GiB memory staging profile for 7 days.
- The estimate uses a pricing snapshot updated 3 days ago.
- Team budget has 900 USD remaining, but current forecast has already reached 88%.
- A performance test needs 2 GPUs of the same model for a 4-hour window; the GPU pool has only 1 free.
- Two requests are submitted concurrently from the same team.
- The staging profile includes 14-day database snapshot retention.
- The developer does not see storage/retention in the cost preview.

### Tasks

1. Calculate available team CPU quota and determine whether the 12 vCPU request passes quota.
2. Separate allocatable capacity from physical capacity and safety headroom.
3. Determine at what threshold the stale 3-day pricing snapshot needs refresh or re-confirmation.
4. Evaluate the budget threshold and lifetime estimate, including the 14-day snapshot.
5. Design atomic reservations for the two concurrent requests.
6. Handle the GPU request when only one GPU remains in the pool.
7. Choose appropriate waitlist/scheduling/alternative profiles.
8. Update the UI to display storage/retention costs and assumptions.
9. Identify required approvals/exceptions and approvers under cost/capacity policy.
10. Select metrics for estimate accuracy, admission accuracy, waitlists, and DX.

### Reference Solution Approach

The team has 6 vCPU quota left after subtracting 30 vCPU committed and 4 vCPU pending from the 40 limit; the 12 vCPU request exceeds quota by 6 vCPU and requires downsizing the profile or an exception. Region A's 100 vCPU allocatable already excludes the 12 vCPU headroom; never count headroom as available. The 3-day pricing snapshot must be checked against freshness policy and refreshed before submit if past threshold. Having 900 USD left with an 88% forecast requires checking thresholds and the refreshed estimate—do not assume the request is automatically blocked. The two requests must reserve quota atomically so both cannot consume the same allowance. The GPU request needs a waitlist/schedule or alternate profile; never show Available when only one GPU remains. The cost preview must combine runtime plus 14 days of snapshots and state assumptions. The backend rechecks all conditions and returns reason codes.

## 35. Implementation Roadmap

### Phase 1 — Standardize Profiles and Pricing Inputs

- Versioned service/environment profiles with owners.
- Resource inventory and pricing catalog.
- Cost basis, currency, TTL, and assumptions.
- Estimate breakdowns for common resource classes.

### Phase 2 — Quota and Budget Visibility

- Hierarchical quotas.
- Actuals, pending reservations, and remaining quota.
- Budget/forecast thresholds.
- Reason codes and user/team scopes.

### Phase 3 — Capacity Preflight

- Allocatable capacity by region/zone/resource class.
- Safety headroom, provider quotas, and constraints.
- Freshness timestamps and unknown states.
- Waitlists/reservations where needed.

### Phase 4 — Backend Admission and Atomic Reservations

- Recheck identity, policy, budget, quota, and capacity.
- Atomic reservations and idempotency.
- Approval/exception workflows.
- Compensation/release on provisioning failure.

### Phase 5 — Developer UX and Continuous Improvement

- Pre-request estimates/limits.
- Profile comparisons and cost breakdowns.
- Estimate-to-actual feedback.
- Metrics on accuracy, fairness, provisioning success, and DX.

~~~mermaid
flowchart LR
    PROFILE["Versioned profiles"]
    PRICE["Pricing + usage assumptions"]
    LIMIT["Quota + budget policy"]
    CAP["Capacity inventory + headroom"]
    UX["Pre-request estimate and comparison"]
    ADMIT["Backend admission + reservation"]
    PROV["Provision + publish actual"]
    LEARN["Variance, DX and policy feedback"]
    PROFILE --> PRICE --> UX
    LIMIT --> UX
    CAP --> UX
    UX --> ADMIT --> PROV --> LEARN
    LEARN -. "tune profiles and models" .-> PROFILE
~~~

## 36. Common Pitfalls

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Showing prices only after provisioning.** | Developers cannot make informed choices. | Pre-request estimates. |
| **Conflating estimates with actuals.** | Users treat estimates as guaranteed bills. | Separate estimate/actual/forecast and freshness. |
| **Omitting assumptions/exclusions.** | Actual costs diverge widely from projections. | Explicit breakdowns and ranges. |
| **Quota = capacity.** | Valid requests fail or overcommit. | Display both states independently. |
| **Budget = quota.** | Using budget to infer resource entitlement. | Independent policy checks. |
| **Physical capacity = allocatable capacity.** | Overcommit and scheduling failures. | Deduct system reserve/headroom/commitments. |
| **Ignoring pending reservations.** | Concurrent requests breach quotas. | Atomic reservations. |
| **Checking capacity by CPU alone.** | Misses GPU, IOPS, IPs, or network limits. | Multi-dimensional preflight. |
| **Treating unknown capacity as available.** | Risky requests when provider state is unclear. | Unknown state and risk-based rechecks. |
| **Omitting TTL/storage tails from estimates.** | Snapshots/retention continue generating charges. | Lifecycle-based estimates. |
| **Requiring approval for every request.** | Self-service degrades into a ticket queue. | Risk/cost-tiered approvals. |
| **Budget alerts auto-stopping production.** | Downtime and SLO breaches. | Context-aware guardrails. |
| **No reason codes.** | Developers do not know how to fix requests. | Reason codes + remediation paths. |
| **Not measuring estimate variance.** | Pricing model inaccuracies persist. | Reconcile estimate-to-actual. |

## 37. Operational Checklist

### Estimates and Profiles

- [ ] Profiles have versions, owners, resource sizes, TTLs, and supported regions.
- [ ] Estimates display currency, cost basis, range, and assumptions.
- [ ] Breakdowns cover compute/database/storage/network/shared costs.
- [ ] Storage, backups, snapshots, and retention tails are included.
- [ ] Pricing/allocation data includes source and freshness timestamps.

### Quotas, Budgets, and Capacity

- [ ] Quotas carry scope, unit, limit, and effective period.
- [ ] Hierarchical quotas and pending reservations are computed accurately.
- [ ] Budgets/forecasts are separated from quotas.
- [ ] Capacity displays allocatable/headroom by region/resource class.
- [ ] Provider quotas, constraints, and unknown states are handled.
- [ ] Fairness, concurrency, and reservation expiry are verified.

### Admission and Developer Experience

- [ ] Backend rechecks policy, identity, quota, budget, and capacity at submission.
- [ ] Atomic reservations/idempotency prevent over-allocation.
- [ ] Approvals/exceptions carry owner, reason, scope, and expiry.
- [ ] UI provides reason codes and remediation steps.
- [ ] Estimates, actuals, forecasts, and variance are tracked.
- [ ] Portal does not leak unauthorized budget/capacity metadata.

## 38. Key Takeaways

- **Displaying cost estimates and limits before provisioning** enables informed profile selection and cuts misconfigured requests.
- **Estimate, actual, forecast, quota, budget, capacity, and reservation are distinct concepts.** Never collapse them into a single Available state.
- **Estimates must state breakdowns, assumptions, exclusions, cost basis, currency, and freshness.** A range is more honest than false precision.
- **Lifecycle estimates must cover runtime, scaling behavior, storage, backups, snapshots, and retention tails.**
- **Quotas have scopes and hierarchy; available quota must deduct committed usage and pending reservations.**
- **Capacity means allocatable capacity after system reserves, safety headroom, commitments, and provider constraints.**
- **Concurrent requests require atomic reservations, idempotency, and release on failure/cancellation.**
- **The backend must revalidate policy, budget, quota, and capacity upon submission.** Frontend estimates are strictly decision aids.
- **Risk/cost/capacity-tiered approvals** keep normal self-service fast.
- **Reason codes, waitlists, alternatives, and exception paths** make limits understandable and actionable.
- **Estimate-to-actual variance, allocation quality, capacity accuracy, and DX** must be measured to refine profiles and pricing models.
- **The IDP is an internal product:** cost and limit transparency belong inside the golden path, not bolted on after resources are provisioned.

**Self-review question:** A developer selects a staging profile requesting a database and compute for seven days; team quota is low, budget is near threshold, region capacity lacks GPUs, the pricing snapshot is stale, and snapshot retention continues accruing charges after the environment ends. Design the **pre-request experience, estimate breakdown/range, quota/budget/capacity checks, pending reservations, approvals, waitlists/alternatives, backend admission, and estimate-to-actual metrics**. What must the user see before confirming, and what must the system revalidate at submission time?
