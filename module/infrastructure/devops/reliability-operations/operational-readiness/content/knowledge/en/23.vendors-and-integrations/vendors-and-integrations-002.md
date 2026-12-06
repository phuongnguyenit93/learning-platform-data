# Aligning Dependency Commitments with Service Objectives

A service designed for a 99.95% availability objective can still miss its target if a payment provider, identity provider, DNS, managed database, or external API commits to a lower level or has broad exclusions. Conversely, a provider may advertise a very high SLA while its measurement methodology, maintenance windows, quota limits, and support response times fail to match the business journey the service must protect.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness assessment covers ownership, SLI/SLO, system capacity, alerting, runbooks, and incident response. Aligning dependency commitments with service objectives helps teams understand the true reliability of their supply chain, identify risks the organization must manage internally, and prepare contingencies when a dependency falls short of expectations.

This lesson explains how to catalog dependencies and vendors, distinguish SLA/SLI/SLO/OLA, translate contractual commitments into verifiable technical assumptions, allocate availability and latency budgets, evaluate quotas/capacity, RTO/RPO, support and maintenance, define shared responsibilities, build independent monitoring and fallbacks, manage contractual evidence, and incorporate findings into the Operational Readiness Review (ORR).

## 1. Why align service objectives with dependency commitments?

A dependency can be an internal component, shared platform, SaaS vendor, cloud service, partner API, or deeper underlying system not directly managed by the team. Each dependency has a different control boundary, measurement method, and commitment level.

A service typically relies on multiple layers:

- Runtime and infrastructure platforms.
- DNS, networking, load balancers, and certificates.
- Identity providers and authorization services.
- Databases, caches, object storage, and message brokers.
- Partner or external vendor APIs.
- Payment, email, SMS, mapping, or identity verification services.
- Other internal systems owned by separate teams.
- Subcontractors of primary vendors (fourth-party dependencies).

If a critical dependency fails, upstream services may fail to complete business workflows even when the application itself stays running. An API with high availability that responds too slowly, rejects requests due to quota, or lacks timely incident support can still breach the service's SLO.

### Questions to answer

- What are our service objectives and where are they measured?
- Which dependencies lie on the business critical path?
- What levels of availability, latency, support, or recovery does the vendor commit to?
- Do commitments share the same definitions, measurement windows, and scope as internal SLOs?
- Which scenarios are excluded from the SLA?
- Are quotas and capacity sufficient for peak traffic and bursts?
- When a vendor experiences an incident, who detects it, who contacts them, and who decides on degraded mode?
- Are fallbacks, redundancy, or vendor exit options available?
- Which assumptions remain unproven by tests or contracts?

### Strong commitments do not automatically create reliable services

An SLA is part of a commercial and operational relationship. It may define service conditions, measurement, exclusions, and remedies such as service credits. It does not automatically guarantee user experience, data correctness, or end-to-end recovery time.

The service team must still design timeouts, retries, circuit breakers, capacity, observability, failover, and response procedures aligned with its risk profile.

## 2. Distinguishing SLA, SLO, SLI, and OLA

These terms are related but serve distinct purposes.

| Concept | Meaning | Example |
|---|---|---|
| SLI (Service Level Indicator) | Metric measuring service experience or behavior | Percentage of successful payment transactions |
| SLO (Service Level Objective) | Internal target for an SLI over a window | 99.9% of eligible transactions complete within 30 seconds |
| SLA (Service Level Agreement) | Commitment between parties, usually with conditions and remedies | Vendor commits to 99.9% monthly availability per contract definition |
| OLA (Operational Level Agreement) | Coordination commitment between internal teams | Platform responds to P1 incidents within 15 minutes |

SLOs can be stricter than SLAs to provide an internal buffer before breaching customer commitments or before dependencies cause impact. OLAs help internal teams coordinate but do not replace vendor contracts.

### Verify definitions before comparing

Do not compare two availability percentages if they use different definitions. Cross-check:

- Which components or endpoints are counted.
- How success and failure are defined.
- Measurement window: rolling window, calendar month, or another interval.
- Unit of measurement: requests, transactions, minutes, tenants, or regions.
- Traffic patterns and eligibility criteria.
- Whether planned maintenance is excluded.
- Whether client, network, quota, or configuration errors are excluded.
- How partial outages and degradation are handled.
- Which data source is used for validation.

For example, a vendor may measure control plane availability without counting failures on a specific API, or count only requests reaching endpoints they control. An internal service SLI may measure the entire user journey, including integration errors.

### Service credits are not a recovery plan

Service credits or financial rebates are commercial remedies under contract terms. They do not restore failed transactions, recover lost data, or deliver results to users on time. Do not use credit value as a substitute for business impact assessment or mitigation planning.

## 3. Cataloging dependencies and criticality

Aligning commitments is effective only when you know what the service depends on and where each dependency sits in business flows.

### Dependency inventory

For each dependency, record:

- Service/vendor name and specific product.
- Internal owner and operational contacts.
- Associated provider account, region, endpoint, or tenant.
- Dependency type: synchronous, asynchronous, data, control plane, or support.
- Services/operations consuming the dependency.
- Criticality level and blast radius.
- Associated internal SLIs/SLOs.
- SLA/contract reference and expiration date.
- Quotas, capacity, and technical limits.
- Failure modes, fallbacks, and recovery procedures.
- Fourth-party dependencies if known.

### Impact-based classification

| Tier | Characteristics | Example |
|---|---|---|
| Critical | Core business workflows cannot complete if unavailable and no adequate fallback exists | Payment authorization, primary database |
| High | Important capabilities are severely impacted or degraded | Identity provider, inventory service |
| Medium | Can be delayed, cached, or compensated within a limited time | Email notifications, reporting API |
| Low | Limited impact; can be paused without breaking core transactions | Non-critical analytics enrichment |

Tiers must be determined per business operation. The same vendor may be critical for payments but only medium for reporting.

### Dependency graph

The diagram should illustrate critical-path components, synchronous/asynchronous flows, data stores, trust boundaries, and fallbacks. For multi-tier dependencies, include known major sub-providers.

~~~mermaid
flowchart TD
    U[User] --> A[Order Service]
    A --> I[Identity Provider]
    A --> D[Order Database]
    A --> P[Payment Vendor]
    A --> Q[Message Broker]
    Q --> W[Notification Worker]
    W --> N[Email/SMS Vendor]
~~~

This diagram is an illustrative example. Owners must verify actual paths, which calls are synchronous, which can be deferred, and what happens when each dependency fails.

### Distinguishing runtime and management dependencies

A service may keep serving traffic when a vendor's control plane fails, yet be unable to scale, modify configuration, or provision new resources. Conversely, a runtime API may fail while the vendor's admin portal remains operational.

Explicitly document which dependencies affect:

- Data plane/runtime traffic.
- Control plane and ability to apply changes.
- Identity/admin access.
- Monitoring and support portals.
- Billing, quotas, and provisioning.

This prevents assuming that a "vendor operational" status means all integration capabilities are working.

## 4. Translating SLAs into verifiable technical requirements

Contracts typically use commercial language. Engineering teams must translate clauses into technical assumptions, metrics, limits, and operational actions.

### Commitment alignment table

| Vendor commitment | Technical questions | Required evidence |
|---|---|---|
| Availability | Which endpoints/regions are covered? Which errors are excluded? | Internal SLIs, vendor status, and synthetic probes |
| Latency/performance | Are percentiles or time limits specified? | Histograms, timeout budgets, and load tests |
| Capacity/quota | Request rate, concurrency, payload, and burst limits? | Quota records, usage metrics, and capacity tests |
| Durability | What data is protected, and what is the replication scope? | Contracts, data architecture, and restore/consistency tests |
| RTO/RPO | Which services do recovery times and data loss limits cover? | Recovery evidence, backup/replication design |
| Support | Channels, hours, response targets, and escalation? | Support plans, contact tests, and incident runbooks |
| Maintenance | Advance notice period, affected zones? | Maintenance policies, calendars, and communication paths |
| Security | Audits, encryption, access, notifications, and controls? | Security documentation, assessments, and contract terms |

Do not treat a single SLA line item as a complete requirement. Document scope, assumptions, exclusions, and verification methods.

### Gap matrix

For each service SLI/SLO, compare:

- Internal objective.
- Vendor-committed or published capability.
- Actual dependency depth on the critical path.
- Service buffers or resilience controls.
- Residual risk and risk acceptor.

For example, if a service requires 99.95% availability while a critical dependency commits only to 99.9%, the gap must be addressed via redundancy architecture, degraded modes, queueing, or an approved realistic SLO target. Never assume a vendor will always perform at its maximum level.

## 5. Allocating availability budgets for dependencies

End-to-end service availability depends on topology and how components combine.

### Series dependencies

If a request requires all dependencies in series to succeed, overall availability is typically lower than any single component's availability.

Assuming independence and that every component must work:

**A_total ≈ A₁ × A₂ × ... × Aₙ**

For example, a flow requiring two series dependencies with availabilities of 99.95% and 99.9% has an approximate combined availability of:

0.9995 × 0.999 = 0.9985005, or roughly 99.85005%.

This is a simplified model. It assumes independent failure events, compatible availability definitions, and no fallbacks. In reality, correlated failures, shared networks, shared regions, or shared control planes can yield lower availability.

### Parallel dependencies (redundancy)

If either of two independent dependencies suffices to serve a request, theoretical parallel availability is:

**A_parallel ≈ 1 − (1 − A₁) × (1 − A₂)**

Redundancy has value only when failover works, data is compatible, capacity is sufficient, and there is no shared failure domain. Two different endpoints in the same region, identity provider, or network path may still suffer common-mode failures.

### Allocating error budgets

From the service SLO, allocate risk budgets across dependencies and internal components. Consider:

- Criticality of each dependency.
- Historical outage frequency and duration.
- Degree of control held by the service team.
- Fallback or degraded mode capabilities.
- Degree of correlated failures.
- Detection and switchover times.

Do not divide error budgets equally across the number of dependencies. Critical dependencies hit on every transaction need stronger protection than deferrable integrations.

### Dependency error budgets do not add linearly

Do not sum SLA percentages or outage minutes mechanically. Model topology, measurement windows, partial failures, traffic mix, and fallback behavior. If a vendor SLA uses calendar months while the service SLO uses a rolling 30-day window, normalize windows during analysis.

## 6. Aligning latency budgets and timeouts

Availability is not the only objective. A dependency can return successful responses too slowly, causing end-to-end requests to breach SLOs.

### Latency decomposition

For synchronous requests:

**End-to-end latency = internal processing time + critical-path dependency time + transport overhead**

If dependencies run in parallel, the slowest branch often determines the critical path. If they run sequentially, latencies accumulate.

### Timeout budget

Each call needs a timeout less than or equal to the remaining request budget. For instance, an API with a 2-second deadline should not assign a 2-second timeout to each dependency and then retry multiple times.

Design requires:

- End-to-end deadlines.
- Connect timeouts and request/read timeouts.
- Retry counts and backoff.
- Total retry time not exceeding the deadline.
- Cancellation propagation when callers time out.
- Distinct timeouts per operation and dependency.

Do not set excessively long timeouts to mask slow dependencies. Overly short timeouts can also trigger false errors during normal latency variance. Select values from SLOs, observed percentiles, and failure tests.

### Vendor latency commitments

Check whether the vendor commits to latency or only availability. If committed, verify:

- Whether percentiles or maximums are used.
- Request classes and regions.
- Payload sizes or concurrency.
- How throttling and queueing are treated.
- Measurement periods and exclusions.

Without a latency commitment, the service team must rely on actual telemetry, capacity testing, and guardrails to protect user experience.

## 7. Evaluating quotas, throughput, and capacity

A vendor with high availability can still reject requests when the organization exceeds quotas or concurrency limits.

### Limits to verify

- Requests per second/minute.
- Concurrent requests or connections.
- Burst allowances and token bucket behavior.
- Daily/monthly transaction limits.
- Payload, batch size, and file size limits.
- Rate limits per account, tenant, API key, or region.
- Provisioned capacity and quota increase procedures.
- Turnaround time for quota increase requests.
- Behavior when limits are exceeded: 429, throttling, queueing, or hard rejection.

### Capacity model

Estimate demand based on:

- Average and peak traffic.
- Burst duration and arrival patterns.
- Number of dependency calls per business operation.
- Retry amplification.
- Batch/replay/reconciliation workloads.
- Growth forecasts and seasonal peaks.
- Headroom needed for failover when one provider/region loses capacity.

For example, 300 orders/second where each order makes two API calls and triggers a 5% retry rate can exceed 600 requests/second. Account for retries and background jobs instead of looking only at business transaction counts.

### Quota headroom

Track usage against quotas and alert before hitting thresholds. Assign an owner responsible for requesting quota increases and verifying that increases are applied. Do not rely on a confirmation email if the control plane does not yet reflect the new limit.

### Controlled capacity testing

Load tests must respect contractual limits and avoid generating unauthorized real transactions. Use sandboxes/test tenants or vendor-approved environments. Document test conditions and do not extrapolate sandbox results to production if the two environments have different capacities.

## 8. Aligning RTO, RPO, and recovery capability

RTO and RPO must be understood per data class and service. A vendor may commit to platform recovery without guaranteeing integration recovery time or organizational data consistency.

### RTO

Recovery Time Objective is the target duration to restore a service or function to an acceptable level after a disruption. When reviewing vendor commitments, verify:

- Which products, regions, and failure domains the RTO covers.
- When the RTO clock starts.
- Whether "recovered" means control plane operation or successful transactions.
- Whether it depends on customer actions or approvals.
- Whether RTO is a contractual commitment, target, or historical average.

### RPO

Recovery Point Objective is the maximum acceptable data loss measured by time or recovery point. Check:

- Which data is replicated/backed up.
- Whether replication is synchronous or asynchronous.
- Whether RPO varies by region or service tier.
- Whether acknowledged events/messages are protected.
- Whether restores can introduce duplicates or inconsistencies.

### Recovery chain

Even when a vendor recovers within its RTO, the service may still need to:

- Reconnect and refresh credentials.
- Check schema/version compatibility.
- Replay queues or reconcile transactions.
- Verify data and idempotency.
- Shift traffic/failback.
- Run synthetic transactions and confirm SLIs.

Measure the service's end-to-end RTO, not just the vendor's published RTO.

## 9. Aligning support, escalation, and communication

When a critical dependency fails, obtaining appropriate support directly affects recovery time.

### Items to verify

- Support tier and covered products/accounts.
- Case submission channels: portal, phone, API, or emergency channel.
- Support hours and timezones.
- Severity definitions and P1/critical qualification criteria.
- Response time targets and how they differ from resolution time.
- Escalation procedures when responses are delayed.
- Technical account manager or named support contacts if included.
- How the vendor communicates status updates and incident timelines.
- How logs, traces, diagnostic bundles, and sensitive data are shared.
- Security incident or data breach notification processes.

### Response time is not resolution time

A 30-minute response commitment may mean only that the vendor acknowledges receipt of the case. It does not mean the incident will be resolved in 30 minutes.

The service team must know:

- Who opens the case and supplies information.
- Who tracks updates.
- When to escalate.
- Who decides on fallback or degraded mode.
- When to notify stakeholders.
- How to record vendor case IDs in the incident record.

### Testing the support path

Before production, verify portal access, account details, support entitlements, contacts, and severity escalation procedures. Where possible, execute a non-disruptive test case or verify procedures with the account team. Do not wait for an incident to discover an expired subscription or outdated contact.

## 10. Maintenance windows, deprecations, and vendor changes

Vendors perform maintenance, upgrades, API changes, or product retirements. These changes affect release schedules, capacity, and service compatibility.

### Maintenance

Determine:

- Whether planned maintenance counts against the SLA.
- Advance notification lead time.
- Whether maintenance windows are selectable.
- Scope of affected regions/tenants/APIs.
- Whether degradation or connection resets occur during maintenance.
- How notifications and completion confirmations are received.

### Deprecation and API lifecycle

Record:

- Currently used API versions.
- Deprecation announcement dates and end-of-support dates.
- Migration timelines.
- Breaking changes and compatibility requirements.
- Sandbox/test environments.
- Upgrade owners and plans.

Do not wait until a vendor shuts down an API to begin migration. Incorporate deprecation notices into change/release workflows and service dependency reviews.

### Vendor change management

Vendor-side changes can include endpoints, certificates, IP ranges, authentication, schemas, quotas, regions, or policies. Maintain notification channels, impact reviewers, and pre-production testing mechanisms.

## 11. Shared responsibility and support boundaries

A vendor may manage infrastructure or platforms, but the organization remains responsible for configuring, using, and integrating the service. Clearly delineate vendor responsibilities, customer responsibilities, and joint activities.

### Responsibility matrix

| Area | Vendor | Service team / organization |
|---|---|---|
| Platform availability | Operate and report within contractual scope | Design resilience and monitor end-to-end experience |
| IAM/access | Secure product control plane and identity mechanisms | Manage accounts, roles, credentials, and least privilege |
| Data protection | Provide controls/features per product and contract | Configure settings, classify data, back up, and test restores |
| Monitoring | Provide supported status/telemetry | Build SLIs, alerts, synthetic checks, and incident detection |
| Capacity/quota | Publish limits and process quota requests | Forecast, track usage, and avoid exceeding limits |
| Incident response | Investigate and notify per support terms | Triage, mitigate, provide evidence, and communicate |
| Change/deprecation | Notify of changes per policy | Assess impact, migrate, and test |
| Compliance evidence | Provide reports/certificates within scope | Assess scope, govern usage, and retain evidence |

Tailor the matrix to each product and contract. Do not infer responsibilities merely from the word "managed"; read actual documentation and terms.

### Commonly overlooked areas

- Who rotates secrets and notifies on certificate expirations?
- Who controls encryption keys and recovery permissions?
- Who backs up data exported out of the vendor?
- Who verifies restores and consistency?
- Who handles failures on the network path between both parties?
- Who notifies regulators/customers during security incidents?
- Who retains audit logs and preserves evidence?

## 12. Independent monitoring and commitment verification

Do not rely solely on a vendor's status page to determine if internal services are healthy. Status pages may cover different scopes, update slowly, or miss account-specific or region-specific errors.

### Observation sources

- Vendor status pages and incident feeds.
- API health/status endpoints.
- Synthetic transactions from the organization's environments/regions.
- Internal request success rates and latencies.
- Dependency timeout, retry, and circuit breaker metrics.
- Quota usage, throttling, and rejected requests.
- Data consistency and business reconciliation.
- Support case statuses and communication timelines.

### Synthetic monitoring

Synthetic checks should simulate representative journeys without causing unintended side effects. For payments, use sandboxes or vendor-approved test transactions. For identity, test using dedicated test accounts. For email, verify delivery to a test mailbox.

Define:

- Execution frequency.
- Regions/network paths.
- Accounts/tenants and test data.
- Success criteria.
- Timeouts and retries.
- Owner when checks fail.
- Credential and data protection controls.

### Reconciling vendor and internal data

When a vendor reports 100% availability while internal SLIs degrade, check:

- Specific endpoints/operations.
- Accounts, regions, and network paths.
- Client-side timeouts or quotas.
- Authentication/authorization.
- Data validation and business rejections.
- Partial degradation excluded from the SLA.

Document definition differences before filing claims or escalating. Do not assume one side is measuring incorrectly when both systems measure different scopes.

## 13. Designing fallbacks, degraded modes, and resilience

When a dependency fails to respond, the service must know which business workflows can continue, which must be deferred, and which must fail safely.

### Common mechanisms

- Timeouts and cancellation.
- Bounded retries with exponential backoff and jitter.
- Circuit breakers.
- Bulkhead/concurrency isolation.
- Queueing and asynchronous completion.
- Caching with freshness/consistency policies.
- Secondary providers or alternate regions.
- Read-only/degraded modes.
- Feature flags to disable non-critical integrations.
- Manual reconciliation or compensation.

### Evaluating fallbacks

For each fallback, define:

- Activation conditions and decision-makers.
- Which data can be read/written in each mode.
- Acceptable degree of feature or freshness loss.
- How to fail back to the primary provider.
- How in-flight transactions are handled.
- Idempotency, duplicates, and reconciliation.
- Capacity when full traffic shifts to fallback.
- How recovery is verified.

### Fallbacks cannot be assumed infinite

A secondary vendor may have lower quotas or lack configuration for peak loads. Caches may serve stale data. Queues may accumulate backlogs beyond deadlines. Manual processes may lack staffing.

Failover drills must test switching over and failing back, data integrity, capacity, permissions, and monitoring.

## 14. Fourth-party risk and concentration risk

Primary vendors may rely on underlying cloud, DNS, identity, CDN, or data providers. Failures at this layer can impact multiple services simultaneously.

### Fourth-party dependencies

Gather appropriate information on:

- Underlying cloud/provider platforms and regions.
- Subprocessors handling data.
- Identity, network, storage, and messaging services.
- Data processing/storage locations.
- Notification processes for subprocessor changes or incidents.
- Portability or data migration options.

Vendors do not always disclose their full dependency graph. Document confirmed details and remaining gaps.

### Concentration risk

If multiple critical services rely on the same vendor, a single outage creates a large blast radius. Consider:

- Isolating failure domains.
- Alternate providers or regions.
- Reducing coupling and enabling degraded modes.
- Diversifying network/identity paths where feasible.
- Exit/migration plans.
- Rehearsing loss of a primary vendor or region.

Multi-vendor architectures do not automatically reduce risk. They can increase complexity, cost, data consistency challenges, and operational overhead. Weigh practical benefits against overhead.

## 15. Managing contracts, evidence, and exceptions

SLA and support details reside in contracts, service descriptions, order forms, support plans, security addenda, or portals. Maintain a canonical source and owner to know which terms are currently in effect.

### Records to retain

- Active contracts and service descriptions.
- SLA/Service Level Terms and amendments.
- Support plans, severity matrices, and contacts.
- Quota/limit records and increase approvals.
- Maintenance/deprecation policies.
- Permitted security/compliance reports.
- Data processing/subprocessor terms if applicable.
- Vendor incident notices and service reviews.
- Service credit/claim history if applicable.
- Internal capacity, synthetic, and recovery test results.

### Contract version control

Record:

- Vendor/product/plan.
- Contract/order reference.
- Effective date and expiration date.
- Covered regions/accounts/tenants.
- SLA version and amendments.
- Commercial owner and technical owner.
- Next review date.

Do not rely on public marketing pages when organizational contracts carry custom terms. When conflicts arise, identify the controlling document per the contract and route to legal/procurement review as needed.

### Exception management

If vendor commitments fall below service objectives or lack adequate coverage:

- Document the gap and impact scope.
- Assess likelihood, impact, and duration.
- Identify resilience controls or degraded modes.
- Assign an owner and risk mitigation plan.
- Obtain approval from an authorized risk acceptor.
- Set a review or expiration deadline.
- Record the gap in the ORR decision and service risk register.

Do not treat service credits, email threads, or verbal assurances as technical risk mitigations without evidence and proper authority.

## 16. Runbook for dependency/vendor degradation

Runbooks must help on-call distinguish vendor issues from integration errors, protect transactions, and know when to escalate.

### Step 1: Determine scope

- Which services, operations, endpoints, and regions are affected?
- Are all tenants/accounts affected or only a subset?
- Is availability, latency, quota, or data correctness degraded?
- Does vendor status show an incident or maintenance?
- To what extent are internal SLIs/SLOs impacted?

### Step 2: Check the integration

- Are credentials, certificates, and permissions still valid?
- Is the network/DNS/TLS path healthy?
- Have request formats, API versions, or schemas changed?
- Are quotas or rate limits being exceeded?
- Are timeouts, retries, and circuit breakers functioning properly?
- Were any releases or config changes deployed near the start time?

### Step 3: Protect business workflows

- Halt or bound retries causing amplification.
- Enable tested degraded modes or queueing.
- Pause non-critical operations per policy.
- Preserve idempotency keys and transaction states.
- Do not ACK or mark workflows complete when business outcomes are uncertain.
- Flag operations requiring reconciliation.

### Step 4: Open a vendor case and escalate

- Use verified account/support entitlements.
- Provide sanitized timestamps, regions, endpoints, and request/correlation IDs.
- Log the vendor case ID in the incident record.
- Track response targets and escalation paths.
- Request status updates and impact scope.
- Do not send secrets or personal data outside approved channels.

### Step 5: Recover and verify

- Monitor vendor recovery notices, but verify via synthetic checks and internal SLIs.
- Gradually ramp traffic back to primary if using a fallback.
- Drain queues and reconcile transactions in a safe order.
- Check for duplicates, missing transactions, and data consistency.
- Confirm latency, error rates, and business success return to targets.
- Record the timeline, impact, and follow-ups.

Do not shift all traffic back to a vendor immediately when its status page turns green. Verify specific endpoints, accounts, and business operations before exiting degraded mode.

## 17. Testing dependency readiness

Before production, verify commitments and actual behavior through authorized scoped tests.

### Test scenarios

- Synthetic success/failure for critical operations.
- Increasing latency and timeouts.
- Rate limit/quota exhaustion in sandboxes or test accounts.
- Credential/certificate expiration in test environments.
- Vendor API returning 5xx, 429, or invalid responses.
- DNS/network interruptions or connection resets.
- Primary provider unavailability and failover to secondary.
- Queue accumulation and replay after dependency recovery.
- Data consistency, idempotency, and reconciliation.
- Vendor support escalation/contact verification.
- Maintenance/deprecation notification workflows.
- Recovery/failback and end-to-end verification.

### Acceptance criteria

- Dependency inventory and owners are complete.
- Internal SLIs/SLOs have independent metrics.
- SLAs are reconciled on definitions, scope, windows, and exclusions.
- Latency/timeout budgets fit end-to-end deadlines.
- Quotas have headroom and limit increase procedures.
- RTO/RPO and data responsibilities are clearly understood.
- Support channels, severities, and escalations are verified.
- Fallbacks/degraded modes have adequate capacity and safe data handling.
- Alerts detect errors by relevant account/region/operation.
- Runbooks have owners, actions, and recovery criteria.
- Contract evidence and risk acceptances are traceable.

Do not run load tests or fault injection against production/vendor environments without explicit approval and agreed scope with the provider.

## 18. Example: aligning payment vendor commitments with Order Service SLO

Suppose Order Service targets 99.9% successful payment authorizations within 5 seconds. The payment vendor advertises 99.9% monthly availability for its primary API, a 30-minute P1 support response target, and a 600 requests/second quota on the current account.

The service team discovers:

- One order generates two vendor calls when retried once.
- Forecasted peak traffic is 280 orders/second, equating to 560 calls/second before retries.
- Retries during provider slowdowns can push total requests past the quota.
- The availability SLA excludes certain client quota errors and announced maintenance.
- The 30-minute response target is longer than the team is willing to stay in degraded mode before escalating internally.
- The vendor states a platform RTO but provides no p99 latency commitment for the specific account/region.

The team implements:

1. Explicit internal SLIs measuring end-to-end authorization, including client-side timeouts and business outcomes.
2. Load modeling for quota headroom and retry amplification.
3. Bounded retries, jitter, circuit breakers, and concurrency caps.
4. Alerts for 429s, latency, error rates, and quota utilization.
5. Queued/degraded flows for deferrable operations.
6. Verified idempotency and reconciliation before replay.
7. Verified support portal, P1 escalation, and vendor case workflows.
8. Sandbox rehearsals of provider slowdowns and failback.
9. Logging gaps on latency commitments and response targets in the risk register; owners evaluate alternate providers and business tolerance.

A 99.9% SLA alone does not prove Order Service's 99.9% SLO is met. The team must account for integration overhead, quotas, retries, networking, and business timing.

## 19. Evidence required in Operational Readiness Review

ORR must confirm that critical dependencies have owners, measurable objectives, aligned commitments, and plans when vendors fall short.

| Evidence | What to confirm |
|---|---|
| Dependency inventory/graph | Vendors, products, owners, critical paths, and fourth-party risks |
| SLI/SLO mapping | Service objectives and internal metrics per operation |
| SLA/contract review | Scope, definitions, windows, exclusions, remedies, and versions |
| Gap/risk assessment | Discrepancies between SLOs and dependency commitments/capabilities |
| Availability/latency model | Series/parallel topology, budgets, and timeout allocations |
| Capacity/quota evidence | Peaks, bursts, retry amplification, headroom, and quotas |
| Recovery assessment | RTO/RPO, backups/replication, and recovery chains |
| Support/escalation | Support plans, severities, response targets, contacts, and tests |
| Shared responsibility matrix | Vendor vs. organizational responsibilities |
| Monitoring | Synthetic checks, internal SLIs, vendor status, quotas, and dependency telemetry |
| Resilience tests | Timeouts, throttling, outages, fallbacks, queues, and failback |
| Contract/owner records | Contract references, effective dates, renewals, and owners |
| Runbook/risk acceptance | Actions, owners, escalations, and approved exceptions |

### ORR questions

- Does every dependency on the critical path have an owner and tier?
- Are internal SLOs measured independently of vendor SLAs?
- Are availability and latency definitions genuinely comparable across both sides?
- Do contractual exclusions create significant gaps?
- Are quotas sufficient for peaks, retries, replays, and failovers?
- Do vendor RTO/RPO align with end-to-end recovery objectives?
- Do support response and escalation meet incident needs?
- Are shared responsibilities clear across IAM, data, backups, monitoring, and incidents?
- Are synthetic checks and alerts scoped by account/region/operation?
- Have fallbacks been rehearsed with capacity and reconciliation?
- Are contracts, support entitlements, and contacts still active?
- Do gaps have owners, mitigations, risk acceptances, and review dates?

If a critical dependency commits below service objectives, ORR requires evidence of resilience controls or an authorized risk acceptance decision before concluding readiness.

## 20. Pre-handover checklist

Before confirming dependency/vendor readiness:

- [ ] Dependency inventory includes owners, services, operations, regions, and criticality.
- [ ] Dependency graph clearly indicates critical paths, failure domains, and fallbacks.
- [ ] Internal SLIs/SLOs are defined around business experience.
- [ ] SLAs/OLAs are distinguished with references to active terms.
- [ ] Definitions, measurement windows, scopes, and exclusions are reconciled.
- [ ] Availability and latency budgets are allocated by topology.
- [ ] Timeouts, retries, cancellations, and deadlines are verified end-to-end.
- [ ] Quotas, concurrency, bursts, and headroom are calculated.
- [ ] RTO/RPO and recovery chains are assessed.
- [ ] Support plans, contacts, severities, and escalations are verified.
- [ ] Maintenance, deprecation, and vendor change notifications have owners.
- [ ] Shared responsibilities for security, data, backups, and incidents are documented.
- [ ] Independent monitoring, synthetic checks, and quota alerts are operational.
- [ ] Fallbacks/degraded modes, idempotency, and reconciliation have been tested.
- [ ] Contract evidence, renewals, and support entitlements are active.
- [ ] Gaps have mitigations, owners, risk acceptances, and next review dates.
- [ ] Runbooks and evidence are included in ORR.

## Conclusion

Service objectives must be aligned against how dependencies actually behave and what vendors commit to within contractual boundaries. SLAs, SLOs, quotas, latency, RTO/RPO, and support responses measure different dimensions; a single availability percentage cannot represent the entire business experience.

When dependencies are cataloged, commitments are translated into technical requirements, gaps are measured, and fallbacks are rehearsed, operations teams gain clear visibility into residual risk. ORR must inspect evidence from contract reviews, telemetry, capacity/recovery tests, support escalations, and risk ownership to decide whether the service is ready for handover and production.
