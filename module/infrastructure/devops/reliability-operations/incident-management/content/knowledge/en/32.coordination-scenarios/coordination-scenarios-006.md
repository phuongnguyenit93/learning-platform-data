# Provider Reports Recovery While Users Remain Impacted

A provider sends a "service restored" notice and their dashboard has turned green. However, your customers still encounter timeouts, some transactions remain pending, queues keep growing, and business completion rates have not returned to normal. Support still receives new tickets. If the response team closes the incident immediately based on the vendor's notice, users may continue experiencing impact and side effects remain unresolved. If the team simply repeats "vendor please check again" without supplying concrete evidence, coordination drags on and no one takes accountability for the end-to-end journey.

**Provider reports recovery while users remain impacted** is a coordination scenario where an external component has recovered according to the provider's confirmation, yet the organization's service journey remains degraded. Coordinators must retain incident ownership on their own side, verify impact from the user's perspective, pinpoint which segment of the path is still failing, collaborate with the vendor using actionable evidence, and declare recovery only when end-to-end recovery criteria are met.

A recovery notice from a vendor is an important signal, yet it only reflects the scope the vendor measures and owns. It does not by itself prove your customers' requests successfully traversed DNS, network, gateway, adapter, provider, callbacks, queues, ledgers, and downstream systems. The provider may have fixed the root fault while older requests remain pending; a region or tenant may still hit a stale endpoint; webhooks may be delayed; or data may require reconciliation. The Incident Commander's job is to coordinate verifying these layers, keep messaging consistent, and prevent assumptions from replacing evidence.

This lesson belongs to the **Coordination Scenarios** chapter of the DEVOPS_INCIDENT_MANAGEMENT module. The module builds service incident management capability from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification; it also develops emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on coordination across internal teams, vendors, and stakeholders when recovery declarations do not match actual user experience.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish provider component recovery from end-to-end service recovery.
2. Retain incident ownership and Incident Command when an external dependency declares recovery.
3. Identify remaining user impact, affected journeys, regions, tenants, and failing operations.
4. Collect evidence with timestamps, correlation IDs, request outcomes, and impact scope.
5. Analyze layers that can remain broken after a provider recovers.
6. Coordinate with a vendor through a single liaison with clear technical asks and an escalation path.
7. Safely manage request timeouts, retries, unknown outcomes, callbacks, queues, and reconciliation.
8. Communicate accurately internally and to customers when status is unconfirmed.
9. Establish recovery gates, a stable observation window, and incident closure criteria.
10. Maintain a decision log, owners, next update times, and residual risks.

## 1. Properly Interpreting "Provider Has Recovered" Notices

Vendor notices are typically built from the provider's own telemetry, service boundaries, and operational criteria. Consuming organizations must understand what the provider actually confirmed.

### 1.1. States Commonly Bundled as "Recovered"

| Provider Statement | What It May Mean | What It Does Not Prove |
|---|---|---|
| Incident mitigated | Measures reduced impact within provider scope | All customer requests succeeded |
| Core service healthy | Primary component passes health checks | Callbacks, data paths, and downstream recovered |
| Error rate returned to baseline | Provider aggregate metric is normal | Specific regions/tenants/operations are error-free |
| New requests succeed | New requests are being processed | Older timed-out/pending requests have final outcomes |
| Incident resolved | Provider closed incident per their process | Consumers reconciled and confirmed business outcomes |
| Monitoring green | Provider dashboard has no firing alerts | Client-side telemetry has no blind spots |

Do not interpret a statement more broadly than the evidence the vendor provides. Ask which metrics, scope, time window, regions, APIs/operations, and criteria were used to confirm.

### 1.2. Provider Health and Customer Outcome Are Different Layers

A provider can report healthy control plane while:

- Your clients still use stale DNS records or endpoints.
- A network path or peering route remains degraded.
- Connection pools hold broken sockets.
- Circuit breakers have not half-opened/reset.
- Retry queues are replaying stale requests.
- Webhook/callback delivery backlogs have not drained.
- Consumers have not processed new events.
- Payment/order states remain pending or unknown.
- Caches hold stale error responses or old configurations.
- Only one region, tenant, account tier, or API version still fails.

Therefore, provider status is one piece of evidence. Service owners must still measure their own journeys.

### 1.3. The Incident Commander's First Questions

Do not merely ask "did the vendor say it's fixed?" Ask:

- Which users are still affected?
- Which journeys are incomplete?
- During which time window did errors start and persist?
- Do new requests behave differently from older ones?
- Do any regions/tenants/API versions differ?
- What signals indicate the provider recovered?
- What signals indicate our service has not yet recovered?
- Are any operations in unknown final outcomes or with unreconciled side effects?

## 2. Retaining End-to-End Ownership

Vendors are accountable for their service and commitments. Your team is accountable for coordinating incidents affecting your service and users. These two responsibilities complement each other.

### 2.1. An Incident Does Not Auto-Close When the Vendor Closes Their Case

Keep the internal incident in investigating/mitigating until:

- Customer impact is measured.
- Critical user journeys meet recovery criteria.
- Residual operations are reconciled.
- Downstream and callback paths are stable.
- Monitoring coverage is adequate.
- Service owner/IC confirms.

A vendor case may transition to Resolved while your internal incident remains open. Link the two records, but never sync statuses mechanically.

### 2.2. Role of the Incident Commander

The IC is responsible for:

- Maintaining incident objectives and priority levels.
- Assigning technical leads, vendor liaison, communications, and scribe.
- Maintaining one authoritative incident timeline/status source.
- Requiring evidence instead of assumption-based debate.
- Managing mitigation decisions and approvals.
- Defining recovery gates and escalation criteria.
- Ensuring teams do not make conflicting changes.
- Declaring resolved per authority and evidence.

The IC does not need to personally investigate every technical detail. The IC coordinates owners so every question has an accountable person and update deadline.

### 2.3. Role of the Vendor Liaison

Appoint a single point of contact with the provider when an incident requires sustained coordination. The Liaison:

- Opens/maintains the vendor support case per procedure.
- Sends authorized, shareable evidence.
- Requests provider confirmation of scope, timestamps, and affected components.
- Tracks vendor actions, owners, and ETAs.
- Brings vendor responses into the incident record.
- Escalates when responses stall or fail to resolve impact.

The Liaison does not replace the IC in deciding incident status and does not promise customer ETAs based on vendor guesses.

## 3. Identifying Remaining User Impact

Once a vendor announces recovery, the team must verify impact using its own signals.

### 3.1. Map the Journey

For example, a payment journey:

1. Client submits payment request.
2. Checkout/API gateway receives request.
3. Payment adapter calls provider.
4. Provider returns synchronous result or processes asynchronously.
5. Provider sends callback/webhook.
6. Consumer updates payment state.
7. Order service/ledger records outcome.
8. Customer receives final status.

The provider can recover at steps 3–4 while callbacks, consumers, or ledgers remain out of sync. A transaction is complete only when the final business state satisfies its definition.

### 3.2. Measure by Logical Operation

Do not equate HTTP attempt counts with business transaction counts. One logical operation can generate many attempts via retries. Track:

- Logical operation ID.
- Idempotency key/reference.
- Attempt count and retry reason.
- Provider request/reference ID.
- Final state: success, declined, failed, pending, unknown.
- Callback state and delivery attempts.
- Ledger/order reconciliation result.

Do not paste raw card data, tokens, or PII into incident channels. Use approved IDs and secure channels.

### 3.3. Segment Impact

Evaluate by:

- Region/availability zone.
- Tenant/customer cohort.
- API endpoint/version.
- Operation type.
- Provider account/merchant profile.
- Network route/egress path.
- Synchronous vs. asynchronous processing.
- New requests vs. requests initiated before mitigation.

Aggregate metrics can look green while a small yet critical cohort still fails. Always check segments that carry business meaning and service commitments.

### 3.4. Distinguish Persistent Symptoms

| Symptom | What to Verify |
|---|---|
| Timeouts remain high | Client-side timeouts, network, pool wait, provider latency |
| New requests succeed while old orders stay pending | Unknown outcomes, callbacks, and reconciliation |
| API succeeds yet orders stay incomplete | Async consumers, event delivery, ledger |
| One region still fails | DNS, routing, egress, endpoint affinity |
| Only one tenant fails | Provider account/config/rate limit/credential scope |
| Errors drop while queue age rises | Backlog and consumer progress |
| Dashboard green while support still logs errors | Telemetry coverage, delayed reports, cohort gaps |

## 4. Collecting Actionable Evidence

Saying "still failing" is too vague for a vendor to investigate. Evidence must show which request, where, when, what outcome, and what impact.

### 4.1. Minimum Evidence Packet

Prepare:

- Internal incident ID and vendor case ID.
- UTC timestamps and time window.
- Service, environment, region, and API version.
- Approved shareable logical operation/request correlation IDs.
- Provider reference IDs if available.
- Error codes/categories and sanitized responses.
- Attempt/retry counts.
- Latency/timeout distributions.
- Distinction between new and existing requests.
- Callback/webhook delivery status.
- Customer/business impact summary by cohort.
- Access-appropriate dashboard/query or log/trace evidence.
- Mitigations already attempted and their results.

### 4.2. Evidence Quality

For each piece of evidence, record:

- Data source.
- Event time and observation time.
- Timezone.
- Confidence (confirmed/estimated/unknown).
- Query/filter.
- Scope.
- Collector.

Do not send screenshots without time windows or log excerpts lacking correlation context when better evidence is available.

### 4.3. Do Not Over-Share Sensitive Data

Before sending to a provider:

- Strip secrets, access tokens, and private keys.
- Mask PII per policy.
- Do not send raw payment credentials.
- Use approved secure support channels.
- Share the minimum data needed to investigate.
- Log the content/ID of evidence sent and the timestamp.

If a vendor requests sensitive data, route through Security/Privacy/Data owners to determine approved channels and scope.

## 5. Analyzing Layers That Can Still Fail After Provider Recovery

Do not assume the provider is the sole cause simply because the incident started at that dependency. Test the full path via hypotheses.

### 5.1. DNS and Endpoint Discovery

Possibilities:

- Resolver caches still hold stale IPs.
- TTL has not expired on some clients.
- One region uses a different private endpoint.
- Service discovery caches have not refreshed.
- Failover endpoints have not propagated.

Evidence:

- DNS answers by region/host.
- Resolver/cache TTLs.
- Connection destinations from the client side.
- Configured endpoint vs. effective endpoint.

### 5.2. Network and Connection Lifecycle

Possibilities:

- Egress routes/peering remain degraded.
- Firewalls/security groups are out of sync.
- TLS handshakes or certificate paths fail.
- Connection pools hold stale sockets.
- NAT/connection tracking exhausted.
- Proxies/service meshes still enforce fault policies.

Evidence:

- Connect/handshake/TTFB/response latencies separated.
- TCP resets, retransmissions, packet loss.
- Pool acquisition wait and active connections.
- Destination IP/region.
- Error distribution by network path.

### 5.3. Client Retries and Circuit Breakers

Possibilities:

- Retry storms persist after provider recovery.
- Overly long backoffs delay older requests.
- Circuit breakers have not half-opened or reset.
- Retry budgets are exhausted.
- Idempotency keys are not preserved consistently.
- Client-side timeouts are lower than the provider's new latency.

Evidence:

- Attempts per logical operation ratio.
- Retry reasons and delays.
- Circuit breaker states.
- Request age and deadlines.
- Idempotency/replay behavior.

Do not raise timeouts or retries indefinitely to "force" a response. Policy changes must respect owners, budgets, and risks.

### 5.4. Callbacks/Webhooks and Asynchronous Delivery

Possibilities:

- Provider sends callbacks, but internal endpoint rejects them.
- Webhook subscriptions still point to an old URL.
- Signature verification or certificates fail.
- Callback delivery backlog exists.
- Consumers are paused or heavily lagged.
- DLQs still hold events needing processing.

Evidence:

- Provider callback delivery logs.
- Internal ingress logs.
- Signature verification results.
- Consumer lag/oldest event age.
- Retry/DLQ counts.
- Event correlation IDs and final states.

### 5.5. Caching and State Propagation

Possibilities:

- Caches retain error or pending states.
- Configuration/feature flags have not propagated.
- Read replicas or projections update slowly.
- Session affinity pins users to a broken endpoint.
- Local negative caches have not reached TTL expiration.

Evidence:

- Cache hit/miss and age.
- Runtime config versions.
- Read/write paths.
- Projection freshness.
- Cohort-specific outcomes.

Do not flush caches broadly or reset state arbitrarily; verify keys/scope, side effects, and owners first.

### 5.6. Provider Accounts, Quotas, and Tenant-Specific Config

Possibilities:

- Provider restored core APIs, yet one merchant/account remains held.
- Rate limits or quotas have not reset.
- Credentials/API versions differ.
- One product/operation type stays degraded.
- Regional account routing has not reverted.

Evidence:

- Masked account/merchant references.
- Endpoints and API versions.
- Quota/rate-limit response headers.
- Operation types.
- Provider case confirmation by account/scope.

### 5.7. Data Reconciliation and Unknown Outcomes

Timeouts can happen after the provider committed a side effect. When the provider recovers, new requests may succeed while older ones retain unknown results.

Required:

- Separate logical operations from attempts.
- Reconcile provider references against ledgers/orders.
- Determine authoritative final states.
- Do not blind-retry operations with unknown outcomes.
- Handle duplicate/missing side effects per owner.
- Track residual scope until reconciliation completes.

## 6. Building a Hypothesis Tree

A hypothesis tree keeps investigations systematic and enables owner assignment.

| Track | Hypothesis | Required Evidence | Suggested Owner |
|---|---|---|---|
| Provider | One API/region/account remains degraded | Provider status, case replies, request refs | Vendor liaison |
| DNS/endpoint | Clients still reach old endpoints | DNS answers, effective destinations | Network/platform |
| Network | Egress/TLS/connection path still fails | Traces, handshakes, resets, packet loss | Network |
| Client | Retries/circuit breakers/pools have not recovered | Attempt ratios, breaker states, pool metrics | Service owner |
| Callback | Webhook delivery or signatures fail | Provider/internal delivery logs | Integration owner |
| Queue | Consumer lag/DLQ | Oldest age, lag, DLQ, processing rate | Messaging owner |
| Data | Unknown/pending operations unreconciled | Provider refs, ledgers, invariants | Data/payment owner |
| Cohort | One tenant/region/API version still fails | Segmented SLIs and configs | Product/service owner |
| Observability | Dashboards lack coverage or are stale | Last sample, ingestion lag, query scope | Observability owner |

Do not treat hypotheses as conclusions. Track states: untested, supported, rejected, or confirmed, along with evidence and accountable owners.

## 7. Structured Vendor Coordination

Vendor support operates via queues, severities, and escalation policies. Structured requests speed up resolution and prevent circular exchanges.

### 7.1. One Point of Contact, One Case, One Timeline

- Designate a Vendor Liaison.
- Use one primary vendor case or link child cases.
- Log all updates in the internal incident record.
- Add vendor replies to the timeline with timestamps.
- Separate vendor-confirmed facts from internal hypotheses.
- Track next update times and escalation triggers.

Avoid multiple teams submitting fragmented requests with mismatched correlation IDs and descriptions.

### 7.2. Specific Questions to Send

1. Which components/APIs/regions are confirmed recovered?
2. Which metrics and time windows were used to confirm?
3. Are any accounts, tenants, merchants, or operation types still degraded?
4. Are new requests succeeding steadily? Since what timestamp?
5. Do older timed-out/pending requests require replay or reconciliation?
6. Has the callback/webhook backlog drained?
7. Do any quotas, rate limits, caches, DNS, or routing states need refreshing?
8. Are there any open known issues or residual degradations?
9. Can the provider confirm statuses for specific request references?
10. Who is the escalation owner and when is the next update?

### 7.3. Do Not Ask Only for an ETA

An ETA does not replace evidence. If the vendor has no ETA yet, ask for their next diagnostic action, owner, and update time. If the vendor says "monitoring green," ask which metrics, which scope, and whether they cover your request class/region/account.

### 7.4. Escalation Path

Escalate based on:

- Business impact/severity.
- SLA/support tier.
- Time elapsed without an update.
- Evidence showing ongoing impact.
- Data/security/financial risk.
- Provider case owner unable to address the specific scope.

Escalating from support queues to incident managers, service owners, account escalation, or executive escalation may be required per contract and policy. Do not threaten or make legal commitments outside your authority.

## 8. Internal and External Coordination Role Assignment

| Role | Responsibilities in This Scenario |
|---|---|
| Incident Commander | Retains ownership, priorities, decisions, and recovery gates |
| Technical Lead | Coordinates hypothesis tree and investigation tracks |
| Vendor Liaison | Single point of contact with the provider |
| Service Owner | Confirms end-to-end service behavior and mitigation |
| Network/Platform Owner | Checks DNS, routes, connections, and runtime |
| Integration Owner | Checks adapters, callbacks, webhooks, and retries |
| Data/Payment Owner | Verifies logical operations, ledgers, and reconciliation |
| Communications Lead | Drafts internal/customer/stakeholder updates |
| Scribe | Logs timeline, evidence, decisions, and owners |
| Support Lead | Aggregates customer reports and cohort impact |

### 8.1. Illustrative RACI

| Activity | IC | Technical Lead | Vendor Liaison | Domain Owner | Comms |
|---|---|---|---|---|---|
| Define incident scope | A | R | C | R | I |
| Open/escalate vendor case | A | C | R | C | I |
| Send technical evidence | A | R | R | C | I |
| Choose internal mitigation | A | R | C | R | I |
| Confirm business recovery | A | C | I | R | I |
| Publish status updates | A | C | C | C | R |
| Declare resolved | A/R | C | I | R | I |

Adjust RACI to match your actual incident policy. A vendor never replaces the internal IC.

## 9. Decision Log and Managing Simultaneous Changes

When multiple teams investigate concurrently, changes can collide. A decision log keeps everyone aligned on state and rationale.

Each decision should capture:

- UTC timestamp.
- Decision ID.
- Question to decide.
- Evidence/assumptions.
- Options considered.
- Authorized role.
- Decision and rationale.
- Executing owner.
- Expected outcome.
- Rollback/stop conditions.
- Verification result.

Example: "Do not increase retry concurrency until unknown payment outcomes and queue age are determined; Payment Owner owns reconciliation; IC to review in 10 minutes."

### 9.1. Change Control

Before executing a mitigation:

- Check other active changes.
- Define scope/region/tenant.
- Record current state.
- Assess blast radius.
- Confirm approval.
- Prepare rollback/stop conditions.
- Notify affected workstreams.

Do not let the vendor alter endpoints or quotas while internal teams simultaneously change DNS/traffic without logging and coordinating.

## 10. Mitigation While the Vendor Is Recovering

Internal mitigations must reduce impact without compounding complexity.

Options to consider depending on architecture and authority:

- Shift traffic to a verified endpoint/region.
- Lower concurrency or rate to avoid retry amplification.
- Pause retries for operations with unknown outcomes.
- Use bounded queues/buffers if business flows permit.
- Circuit-break the dependency and offer degraded mode.
- Temporarily hide or restrict an operation type.
- Isolate affected cohorts/tenants.
- Use a fallback provider only when idempotency, reconciliation, and approvals are in place.

### 10.1. Evaluating Trade-Offs

| Mitigation | Benefit | Risks to Control |
|---|---|---|
| Traffic shift | Avoids broken endpoint/region | Target region lacks capacity or hits other dependencies |
| Reduce retry/concurrency | Lowers load and amplification | Requests take longer to complete |
| Pause retries | Prevents duplicate side effects | Backlog/pending states grow |
| Circuit breaker | Protects callers and dependencies | May reject valid requests |
| Queue/buffer | Holds pending work | Freshness breaches and backlog |
| Fallback provider | Preserves partial journey | Double charges, inconsistent state, complex reconciliation |
| Disable operation | Halts cascading errors | Reduced business capability |

### 10.2. No Blind Retries

When a timeout occurs after sending a request, it is unknown whether the provider committed. Retries must rely on idempotency contracts, final-state lookups, or reconciliation. If outcome cannot be determined, keep state unknown and assign an owner to handle.

### 10.3. Mitigations Must Have Measurable Effects

Track command-applied time and effective state separately. Monitor:

- Business success/latency.
- Provider errors/latency.
- Attempts per logical operation.
- Pending/unknown counts.
- Callback delivery.
- Queue oldest age/lag.
- Data reconciliation.

## 11. Information Management and Communication

When a vendor declares recovery while impact persists, wording must clearly distinguish the two status sources.

### 11.1. Internal Updates

A status update should include:

- Incident severity and timestamp.
- Confirmed user/business impact.
- Vendor statement and the scope the vendor confirmed.
- Internal signals still anomalous.
- Hypotheses under test.
- Active mitigations and results.
- Residual risks/unknowns.
- Owner of each workstream.
- Next update time.

### 11.2. Customer-Facing Updates

Communicate only confirmed information:

- Some functionality may still be affected.
- The team is coordinating with the provider and verifying end-to-end.
- Specific known impacts.
- Verified workarounds (if any).
- Next update time.

Do not say "fully recovered" simply because the provider closed their incident. Do not disclose internal details, sensitive data, or unverified cause speculation.

### 11.3. When Stakeholders Ask for an ETA

When no reliable ETA exists:

> "The provider has reported their component recovered. Our end-to-end checks still observe a subset of incomplete transactions. The team is reconciling request references, callbacks, and data states; we will update again at [time]. There is no confirmed ETA for full recovery yet."

Do not invent a fake ETA just to answer the question.

### 11.4. Maintain One Authoritative Status Source

The Comms Lead pulls status from the incident record/IC. The Vendor Liaison does not unilaterally publish status to customers. Support uses approved wording and avoids translating "vendor fixed" into "customer service restored."

## 12. Recovery Gates and End-to-End Verification

Before declaring restored/resolved, pass gates suited to the journey.

### 12.1. Gate 1 — Provider Evidence

- Provider confirms component/API/region/account scope.
- Includes timestamps and metrics/time window.
- Known residual degradations are stated.
- The organization's request classes are covered.

### 12.2. Gate 2 — Internal Path

- DNS/endpoints are accurate.
- Network/TLS/connectivity is stable.
- Connection pools/circuit breakers/configs have recovered.
- Client retries show no amplification.
- New request path succeeds.

### 12.3. Gate 3 — Asynchronous Path

- Callbacks/webhooks are delivered.
- Consumers are running and making progress.
- Queue age/lag returned to target.
- DLQs/retries handled.
- Downstream states updated.

### 12.4. Gate 4 — Business/Data Outcome

- Logical operations have final states.
- Pending/unknown reconciled.
- No duplicate/missing side effects beyond thresholds.
- Ledger/order/customer states consistent.
- Customer journeys complete.

### 12.5. Gate 5 — Stability and Monitoring

- SLIs meet targets over an appropriate stable window.
- Affected regions/tenants/cohorts verified.
- Alerts and synthetic checks functioning.
- Telemetry fresh with complete coverage.
- No recurrence or returning backlog growth.

Not every incident needs identical gates. The IC and domain owners must define gates before declaring recovery, based on data type and business risk.

## 13. Example Coordination Timeline

Fictional scenario: provider sends a recovered notice at 10:00 UTC, yet checkout still sees 8% timeouts and 120 pending logical operations.

| Time | Event | Action/Meaning |
|---|---|---|
| 09:20 | Provider incident begins | Internal service begins seeing timeouts |
| 09:24 | Internal alerts fire | On-call verifies checkout impact |
| 09:30 | Incident declared | IC, Scribe, Integration Lead assigned |
| 09:36 | Vendor case opened | Liaison sends evidence and request references |
| 10:00 | Provider reports core API recovered | Internal incident kept open |
| 10:04 | New request tests improve, old operations stay pending | Separate new traffic from in-flight operations |
| 10:10 | DNS/connection paths pass checks | Rules out several hypotheses |
| 10:15 | Callback delivery backlog discovered | Messaging/Integration owner handles |
| 10:25 | Callback flow stabilizes, queue still lagged | Monitor oldest age and DLQ |
| 10:40 | Reconciliation confirms 116/120 | 4 operations remain unknown; keep incident active |
| 10:55 | Provider confirms final 4 references | Payment Owner reconciles ledger |
| 11:10 | Business SLI stable, all operations have final state | Recovery gates met |
| 11:20 | IC declares resolved | Transition to post-incident follow-up |

This illustrative timeline shows that provider recovery is only one milestone in the chain. Internal teams must continue handling callbacks, queues, and final business state.

## 14. Coordination Flowchart

```mermaid
flowchart TD
    A["Vendor reports component recovered"] --> B["IC keeps incident active and verifies customer impact"]
    B --> C["Segment by journey, region, tenant, and operation"]
    C --> D["Collect internal telemetry and request evidence"]
    D --> E["Vendor Liaison sends evidence, requests scope and residual status"]
    D --> F["Technical workstreams check DNS, network, client, callbacks, queues, and data"]
    E --> G["Synthesize confirmed facts and hypotheses"]
    F --> G
    G --> H{"End-to-end recovery gates met?"}
    H -->|Not yet| I["Mitigate, reconcile, escalate, and update stakeholders"]
    I --> D
    H -->|Met| J["Stable observation window and owner verification"]
    J --> K{"No residual impact remaining?"}
    K -->|Not yet| I
    K -->|Yes| L["IC declares resolved and saves evidence"]
```

## 15. Vendor Escalation Message Template

Use this template in approved support channels. Replace placeholders with reviewed data.

```text
Subject: Customer impact persists after provider recovery notice - [case/reference]

Your recovery notice at [UTC timestamp] indicates that [component/API/region]
has returned to service. Our end-to-end checks still show customer impact:

- Service/journey: [name]
- Affected region/cohort: [scope]
- Time window: [UTC start - end]
- Current symptom: [timeout/error/pending/callback delay]
- Impact metric: [value, baseline and threshold]
- New requests vs in-flight requests: [observed difference]
- Sanitized request/provider references: [approved IDs]
- Mitigations already applied: [actions and effective timestamps]

Please confirm:
1. Exact component, region, account and API scope covered by the recovery notice.
2. Metrics and observation window used to declare recovery.
3. Whether any residual degradation, quota or callback backlog remains.
4. Status of the supplied request references, where supported.
5. Whether in-flight requests require reconciliation or replay.
6. Named escalation owner and next update time.

Our incident remains active while end-to-end recovery is being verified.
Next internal update: [UTC timestamp].
```

Send only shareable references and telemetry. Never attach secrets, raw payment data, or PII.

## 16. Internal Incident Update Template

```text
INCIDENT UPDATE - [UTC timestamp]

Status: Investigating / Mitigating / Monitoring
Severity: [per internal policy]

Customer impact:
- [journey, region/cohort and observed symptom]
- [confirmed magnitude and time window]

Provider status:
- Provider reported [component/scope] recovered at [UTC time].
- Provider evidence received: [metric/window/reference].

Internal verification:
- [signals that have recovered]
- [signals still outside target]
- [pending/unknown operations or residual backlog]

Actions:
- [workstream, owner, action and effective time]
- Vendor Liaison: [case status and next update]

Risks/unknowns:
- [specific unresolved question]

Next update: [UTC time]
```

## 17. Decision Log Template

```yaml
decision:
  id: "DEC-INC-004-07"
  incident_id: "INC-EXAMPLE-006"
  timestamp: "2026-12-01T10:15:00Z"
  question: "Can the incident be marked recovered after provider notice?"
  evidence:
    - "Provider core API recovery notice at 10:00Z"
    - "Checkout timeout ratio remains above objective"
    - "Callback queue oldest age exceeds freshness target"
    - "Four logical operations remain unknown"
  options:
    - "Close incident based on provider notice"
    - "Keep incident active and verify internal async/data path"
  decision: "Keep incident active"
  rationale: "End-to-end recovery gates are not met"
  authority: "Incident Commander"
  owners:
    - "Integration Lead: callback delivery"
    - "Messaging Owner: queue recovery"
    - "Payment Owner: reconcile unknown operations"
    - "Vendor Liaison: provider request status"
  review_at: "2026-12-01T10:30:00Z"
```

## 18. Recovery Checklist Template

```yaml
recovery_gates:
  incident_id: "INC-EXAMPLE-006"
  provider:
    component_scope_confirmed: true
    recovery_window_documented: true
    residual_degradation_known: true
  internal_request_path:
    dns_endpoint_verified: true
    network_tls_verified: true
    new_request_success_within_target: true
    retry_rate_within_budget: true
  asynchronous_path:
    callback_delivery_healthy: false
    consumer_progress_healthy: false
    queue_oldest_age_within_target: false
    dlq_review_complete: false
  business_data:
    pending_unknown_operations: 4
    reconciliation_complete: false
    duplicate_side_effect_check: "pending"
    customer_journey_verified: false
  stability:
    stable_window_started: false
    monitoring_coverage_confirmed: true
  decision:
    recovery_status: "not_recovered"
    incident_may_be_resolved: false
    owner: "Incident Commander"
```

Boolean values and counts in this example are illustrative; a real checklist must use observed evidence and owner sign-off.

## 19. Common Mistakes in Vendor Coordination Scenarios

| Mistake | Consequence | Better Practice |
|---|---|---|
| Closing incident based on vendor status | Misses internal user impact | Keep ownership until end-to-end gates pass |
| Only asking vendor "is it fixed?" | No concrete evidence | Ask scope, metrics, time window, and residual issues |
| Failing to distinguish new vs. in-flight requests | Misses unknown outcomes | Track logical operations and final states |
| Multiple teams filing fragmented cases | Conflicting information | One Vendor Liaison and one canonical timeline |
| Blind retries after recovery notice | Duplicate side effects | Verify idempotency and reconciliation |
| Checking only provider dashboards | Blind to callbacks/queues/data paths | Measure end-to-end journeys |
| Checking only aggregate SLIs | Misses small regions/tenants | Segment by cohort and operation |
| Trusting command/notice time | Premature recovery judgment | Verify effective runtime and business outcomes |
| Staying silent internally because vendor has no ETA | Stakeholders lack visibility | Share known facts, unknowns, and next update time |
| Omitting request references | Vendor cannot look up cases | Send sanitized correlation/provider IDs |
| Failing to manage simultaneous changes | Colliding changes | Decision log, owners, and change coordination |
| Declaring resolved before reconciliation | Residual financial/data risk | Recovery gates for logical operations |
| Not checking monitoring freshness | False green dashboard | Verify telemetry and no-data handling |
| Emotional escalation | Damaged coordination, ineffective | Use impact, SLAs, evidence, and update deadlines |
| Promising unverified ETAs | Loss of trust | Share ETAs only with owners and evidence |
| Failing to save vendor confirmations | Difficult postmortem/contract review | Save case IDs, timestamps, and statements |

## 20. Practice Scenarios

**Scenario A — Provider core API is green, one merchant still fails.** Overall error rate returned to baseline, yet one merchant account still receives quota errors.

*Task:* Segment by account/operation type, ask provider to confirm scope, and check local credential/quota configurations.

**Scenario B — New requests succeed, older requests stay pending.**

*Task:* Separate new vs. in-flight operations, verify provider references and reconciliation; do not blind-retry.

**Scenario C — Provider reports callback service healthy, internal queue keeps growing.**

*Task:* Compare provider delivery logs with ingress/consumer metrics; check signatures, endpoints, and DLQs.

**Scenario D — One region still uses an old endpoint.**

*Task:* Check DNS caches, service discovery, connection pools, and effective destinations by region.

**Scenario E — Vendor asks for raw request payloads containing PII.**

*Task:* Route through Security/Privacy owner, mask data, and use secure support channels.

**Scenario F — Vendor has no ETA while impact continues.**

*Task:* Request next diagnostic action, named owner, and update time; maintain internal mitigations.

**Scenario G — Provider recovered, retry storm continues.**

*Task:* Check attempts per logical operation, retry budgets, breaker states, and backlog before increasing traffic.

**Scenario H — A small tenant still fails while aggregate dashboard is green.**

*Task:* Segment by tenant/region/API version and assess criticality by business impact.

**Scenario I — Traffic shift to another region spikes latency at the target.**

*Task:* Evaluate capacity, dependency quotas, blast radius, and rollback criteria.

**Scenario J — Provider case closed without final transaction states.**

*Task:* Keep internal incident active, open/continue reconciliation, and request case reopen/escalation as needed.

**Scenario K — Internal dashboard shows no samples after vendor reports recovered.**

*Task:* Check telemetry freshness, exporters, and no-data handling before concluding healthy.

**Scenario L — Vendor and internal teams have mismatched timezones.**

*Task:* Standardize on UTC, separate event/observed time, and verify clock sources.

**Scenario M — Vendor suggests retrying all pending operations.**

*Task:* Verify idempotency contracts, final-state lookups, and Payment/Data Owner approval.

**Scenario N — Provider says errors remain only on an old API version.**

*Task:* Segment traffic by API version, evaluate migration/fallback, and notify owners.

**Scenario O — Business SLI recovered while queue reconciliation is incomplete.**

*Task:* Distinguish service restored from recovery verified; decide status per residual risk and policy.

**Scenario P — A new incident emerges while monitoring vendor recovery.**

*Task:* Assess whether it shares the same failure domain or is a separate incident; assign IC/workstreams and avoid losing track of the initial incident.

## 21. Coordination Checklist When a Vendor Reports Recovery

**Ownership and Scope**

- [ ] Internal incident still has an IC and owners.
- [ ] Vendor Liaison is assigned.
- [ ] Vendor case ID is linked to the incident record.
- [ ] User journey, region, tenant, and operation scope are defined.
- [ ] New requests and in-flight requests are separated.

**Evidence**

- [ ] Vendor recovery statement includes timestamp, scope, and metrics.
- [ ] Internal SLIs/telemetry checked by cohort.
- [ ] Correlation/provider references collected and sanitized.
- [ ] Callbacks, queues, retries, and data states checked.
- [ ] Event times, timezones, and evidence sources recorded.
- [ ] Hypotheses have owners and verification status.

**Coordination**

- [ ] One Vendor Liaison coordinates exchanges.
- [ ] Vendor asked about residual degradation, backlog, and request-specific status.
- [ ] Escalation path/next update time clear.
- [ ] Decision log records authority, evidence, and rollback criteria.
- [ ] Internal/customer updates distinguish provider status from customer outcomes.

**Recovery**

- [ ] Provider scope covers the organization's request classes.
- [ ] DNS/network/client paths operate properly.
- [ ] Retries/circuit breakers/connection pools are in proper states.
- [ ] Callbacks/webhooks and consumers make progress.
- [ ] Queues/DLQs/backlogs within thresholds.
- [ ] Pending/unknown operations reconciled.
- [ ] Business journeys and data invariants met.
- [ ] Stable window and monitoring coverage achieved.
- [ ] IC/domain owners confirm before marking resolved.

## Key Takeaways

**A vendor reporting recovery does not mean your users have recovered.** Retain end-to-end incident ownership, measure impact by journey/region/tenant/operation, ask the vendor for concrete scope and evidence, and verify DNS, network, client retries, callbacks, queues, caches, and data reconciliation.

A unified Vendor Liaison, a sourced timeline, clear decision logs, and status updates distinguishing confirmed facts from unknowns enable effective team coordination. Declare recovery only when provider paths, internal paths, asynchronous processing, business/data outcomes, and monitoring all meet defined recovery gates. If pending operations or residual impacts remain, assign clear owners and keep working them rather than closing the incident based on the provider's status.
