# Discount abuse monitoring

Discount abuse monitoring is the process of collecting evidence, reconciling promotion entitlements, and detecting promotional usage that violates business rules. The goal is not merely to spot customers "using many codes", but to determine whether the system properly rejected, allowed, or recorded a benefit.

Within application business logic security, monitoring must tie to business invariants, order states, object-level authorization, transactions, and idempotency. A spike chart is only an investigative signal; a transaction that deducted more discount than permitted is evidence of a discrepancy requiring remediation. Prevention must still live server-side at transaction confirmation time.

## 1. Questions a monitoring system must answer

A useful monitoring program answers four groups of questions:

- **Intent:** Is someone enumerating codes, trying to use promotions out of eligibility, or retrying a request in multiple ways?
- **Decision:** Which conditions did the server check, which policy version did it use, and why did it approve or reject?
- **Outcome:** Was the benefit reserved, consumed, released, or adjusted after a refund? How much benefit did the customer actually receive?
- **Impact:** How many orders and principals are affected, how much budget was consumed, and how many legitimate customers were inconvenienced by controls?

These four groups require different data sources. Access logs show request volume yet do not prove how many promotion uses were consumed. Promotion usage ledgers prove impact yet typically lack details on failed enumeration attempts.

### Illustrative policy used throughout

Suppose a hypothetical campaign `WELCOME20` has the rules:

| Rule | Meaning to protect |
| --- | --- |
| First successful purchase only | Check relies on server-managed transaction history |
| One use per account in the campaign | Extra entitlements cannot be created by switching orders or idempotency keys |
| 20% off eligible items, capped at 100,000 VND | Server determines calculation basis and final amount |
| Pre-discount eligible item value at least 500,000 VND | Do not rely on client-declared cart totals |
| Not stackable with other codes | Two individually valid codes can still form an invalid combination |
| Time-limited reservation | Expirations or cancellations must release exactly once |
| Refunds do not restore consumed entitlements | Avoid cancelling or refunding to re-enjoy the promotion, per the example policy |

These rules are learning assumptions, not defaults for every product. For instance, a business may permit restoring entitlements after certain order cancellations; monitoring must then distinguish valid restorations from bugs.

## 2. Turning business rules into observable conditions

Do not start with a list of IP addresses to block. Start with the conditions the system must uphold, then identify the evidence needed to verify them.

| Invariant | Evidence needed | Discrepancy to detect |
| --- | --- | --- |
| Caller is authorized on the order | Authenticated principal, server-side order owner, authorization decision | A principal acts on an order outside permitted scope |
| Discount does not exceed granted entitlement | Eligible line items, limits, rounding rules, policy version | Final discount exceeds what the server permits |
| Entitlement consumed only once | Entitlement ledger, redemption ID, consumed state | Two successful consumptions for the same entitlement |
| No off-policy stacking | Applied promotion set, exclusion groups, calculation order | Forbidden promotion combination confirmed |
| Retries create no new benefit | Scoped idempotency key, payload fingerprint, original result | One valid request produces multiple redemptions |
| Holds and releases follow valid states | Reservation ID, before/after states, record version | Double release or using an expired entitlement |
| Budget not exceeded outside policy | Allocated budget, held amount, consumed amount | Total obligation exceeds policy-permitted limit |

Also define whether "first successful purchase" means paid, delivered, or another milestone. If policy uses delivery yet checks rely only on payment history, monitoring may draw wrong conclusions even when its math is right.

A policy version update does not automatically regenerate entitlements. Clarify whether entitlements belong to the campaign, issuance batch, or version to avoid fragmenting data and hiding violations.

### Distinguishing synchronous controls from asynchronous detection

Checks on pricing, authorization, usage counts, and state must occur synchronously inside the business processing path. For contending operations, an appropriate atomicity mechanism is required: unique constraints, conditional updates, locks, or an isolation level satisfying the invariant.

Asynchronous monitoring detects bugs, assesses impact, and triggers response. It does not replace transactions: if two transactions already consumed the same single-use entitlement, a subsequent alert does not undo the discrepancy that happened.

Idempotency and entitlement limits also differ. Idempotency handles re-submitting the exact same operation; entitlement limits must still hold when a user creates distinct operations with different keys.

## 3. Modeling the promotion lifecycle before counting

A simple lifecycle can be represented as:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: hold with expiration
    RESERVED --> REDEEMED: confirm consumption
    RESERVED --> RELEASED: cancel before consumption
    RESERVED --> EXPIRED: expired
    REDEEMED --> REFUNDED: refund recorded
```

This is an illustrative model. Systems may separate payment, promotion hold, and refund states. Crucially, do not treat every lifecycle event as a new discount use.

Under the example policy:

- `RESERVED` is a held entitlement, not yet a consumed benefit.
- `REDEEMED` is a consumed entitlement and must count toward the one-use limit.
- `RELEASED` and `EXPIRED` release only held entitlements; never release an already-consumed entitlement.
- `REFUNDED` records a financial adjustment. The prior-consumption marker stays because policy does not restore entitlements.

A single order may generate many HTTP requests, payment events, and message deliveries. Request count, event count, and redemption count are three distinct quantities.

### Logic bugs commonly revealed through the lifecycle

1. Two orders both reserve and both confirm successfully for one account.
2. Redelivered payment notifications deduct campaign budget a second time.
3. A late-running expiration job releases an already-consumed entitlement.
4. A partial refund restores the full quota.
5. Cart edits occur after holding a promotion without re-evaluating eligibility.
6. Client reuses an expired quote or one belonging to another principal.

Monitoring should reconcile state transitions against authoritative data rather than merely adding and subtracting in notification arrival order.

## 4. Designing investigable observability data

### 4.1. Separating request, decision, and outcome layers

**Request layer** measures traffic, detects code enumeration, and identifies retries. One request ID represents one transmission attempt.

**Decision layer** records server evaluation outcomes. One decision ID represents one clearly identified business decision; replaying events of that decision must not create new decisions.

**Outcome layer** draws from promotion ledgers and transaction states. One redemption ID represents one promotion use, which may undergo multiple status updates.

If logs say only "apply coupon: success", one cannot tell whether it succeeded at validation, reservation, or actual entitlement consumption.

### 4.2. Minimum event contract

The following is a hypothetical event emitted by the server after the promotion-consumption transaction commits:

```json
{
  "schema_version": 1,
  "event_id": "evt_482",
  "event_type": "discount.redemption_committed",
  "occurred_at": "2026-11-22T03:15:10Z",
  "recorded_at": "2026-11-22T03:15:11Z",
  "decision_id": "dec_731",
  "subject_id": "sub_193",
  "tenant_id": "tenant_a",
  "campaign_id": "WELCOME20",
  "rule_version": "v3",
  "order_id": "ord_816",
  "order_version": 7,
  "reservation_id": "res_640",
  "redemption_id": "red_902",
  "idempotency_key_fingerprint": "ik_opaque_027",
  "eligible_subtotal_minor": 600000,
  "discount_minor": 100000,
  "currency": "VND",
  "outcome": "COMMITTED",
  "reason_code": "ELIGIBLE",
  "entitlement_consumed": true,
  "trace_id": "trace_458"
}
```

Monetary amounts use integer smallest currency units. In the VND example, `600000` equals 600,000 VND. Never assume every currency has two decimal places.

Fields must have consistent semantics:

| Field group | Usage |
| --- | --- |
| `event_id`, `schema_version` | Deduplication and controlling data contract evolution |
| `occurred_at`, `recorded_at` | Distinguish when business event occurred vs. when recorded |
| `subject_id`, `tenant_id` | Identify principal and data scope from authenticated context |
| `campaign_id`, `rule_version` | Trace policy applied at decision time |
| `order_id`, `order_version` | Join with corresponding order state and pricing snapshot |
| `reservation_id`, `redemption_id` | Track lifecycle and count consumed entitlements |
| `decision_id`, idempotency fingerprint | Distinguish new decisions, retries, and replayed results |
| Amounts and currency | Reconcile financial impact within the same scope |
| `outcome`, `reason_code` | Analyze rejection conditions using stable codes |
| `trace_id` | Investigate execution path across services |

Not every field appears in every event type. A request rejected before order creation may lack an order ID; never populate fake IDs just to make data look complete.

Values such as item prices, order owner, and entitlements must come from the server. If client-declared inputs are logged for comparison, place them in separate fields explicitly marked untrusted.

### 4.3. Structured reason codes

Use codes such as `NOT_FIRST_PURCHASE`, `ALREADY_CONSUMED`, `MINIMUM_NOT_MET`, `STACKING_NOT_ALLOWED`, `OWNER_MISMATCH`, and `IDEMPOTENCY_PAYLOAD_MISMATCH`.

Customer-facing API responses may need less detail than internal logs, especially if details help enumerate resources or infer another user's state. Internal logs still need sufficient evidence and must enforce access control.

## 5. Ensuring monitoring data reflects committed transactions

A common architecture persists business mutations and outbox records in the same transaction:

```mermaid
flowchart LR
    A[Authenticated request] --> B[Check policy and authorization]
    B --> C[Transaction: entitlement, order, outbox]
    C --> D[Publisher emits event]
    D --> E[Deduplicating consumer]
    E --> F[Event and metric tables]
    F --> G[Detect and handle alerts]
    C --> H[Authoritative business ledger]
    H --> I[Periodic reconciliation]
    F --> I
```

An outbox avoids scenarios where data commits yet the app crashes before emitting an event. Transport mechanisms can still redeliver; never assume delivery guarantees exactly-once across all layers.

Key operational requirements:

- Consumers use unique keys such as `(consumer_name, event_id)` to identify processed messages.
- Recording processed events and updating aggregates must be atomic or safely re-runnable.
- Detection findings also need stable keys so replayed events do not spawn dozens of incidents.
- Events for the same redemption may arrive out of order. Use business versions or state-transition rules rather than treating "last message received" as latest state.
- Maintain dead-letter handling, backlog alerts, and replay mechanisms after consumer fixes.
- Run periodic reconciliation against business ledgers to catch missing events, duplicate effects, or mismatched states.

For rejected requests, there is no order transaction to anchor to. Decision events can be emitted over a dedicated telemetry channel, while measuring drop rates and never using that source as a financial spend ledger.

Never use browser or mobile app events as sole evidence that a promotion was enjoyed. Event emitters, channel write permissions, and monitoring data modification permissions are all within the security boundary.

## 6. Building detection signals by strength of evidence

### 6.1. Direct violations vs. behavioral anomalies

**Direct violations** are observations breaking a defined invariant: two successful consumptions for an account eligible only once, or a discount exceeding the limit computed from a valid policy snapshot.

**Behavioral anomalies** are patterns worth investigating that may still be legitimate: many failed code entries, high promotion usage rates, or many accounts appearing on the same network.

This distinction affects response. A direct violation may stem from an implementation or configuration bug rather than user malice. An anomaly may be a successful marketing campaign rather than a policy breach.

| Signal | Aggregation scope | Interpretation and initial response |
| --- | --- | --- |
| Many invalid codes in short period | Account, session, campaign | Suspected code enumeration; inspect rejection rate and baseline traffic |
| Repeated attempts on consumed entitlement | Account, entitlement | Distinguish automated retries from new attempts after rejection |
| Two successful redemptions for single-use right | Entitlement, campaign | Prioritize reconciling transactions, constraints, and damage scope |
| Final discount exceeds permitted cap | Order, policy snapshot | Check pricing math, cart edits, currency units, and rounding |
| Same idempotency key with different payloads | Principal, operation, scoped key | Reject payload mismatch; also investigate client bugs |
| Frequent touches on out-of-scope orders | Principal and requested resource | Check object-level authorization and control coverage |
| Repeated cycle of discount use then refund | Account, related transactions | Inspect refund reasons, item categories, and restoration policy |
| Many linked accounts enjoying promotions together | Account cluster via permitted signals | Supporting signal only; requires independent evidence |

Shared IP addresses, corporate networks, dormitories, or households create natural correlations. Never bulk-ban solely for sharing an IP. Device fingerprints are also not an infallible identity proof.

### 6.2. Rates must accompany denominators and volume

Define key quantities clearly:

```text
Rejection rate =
  rejected decisions / evaluated decisions

Successful redemption rate =
  consumed redemptions / eligible decisions

Budget burn rate =
  total policy-calculated promotion obligation / allocated budget

Refund rate among promoted orders =
  refunded promoted orders / promoted orders with sufficient observation maturity
```

Every rate must specify its time window, scope, and deduplication criteria. Refund rates require cohorts of comparable maturity; comparing orders placed today against orders delivered a month ago skews results.

Never directly add amounts across different currencies. If conversion is needed for unified reporting, store original currency, timestamp, and conversion rules; invariant checks should stay in the transaction's unit and currency.

### 6.3. Choosing contextual thresholds

An illustrative experimental rule is: within 15 minutes, an account has at least 30 decisions with at least 90% rejected. These are purely sample numbers requiring calibration against real data.

Segment baselines by campaign, channel, launch timing, and comparable customer cohorts. A livestream event can trigger traffic surges without abuse.

For proven invariant violations, a single occurrence may warrant an incident. For statistical signals, combine sample size, baseline deviation, impact, and independent signals.

## 7. Query examples on normalized data

The examples below use PostgreSQL syntax to illustrate data reasoning. They assume normalized tables built from events; do not query raw message delivery rows directly.

### 7.1. Detecting bursts of rejected decisions

Suppose `discount_decision_fact` has one row per `decision_id`, with columns `occurred_at`, `tenant_id`, `campaign_id`, `subject_id`, `outcome`, and `reason_code`. In this example, `outcome` takes only `APPROVED` or `REJECTED`.

```sql
SELECT
    tenant_id,
    campaign_id,
    subject_id,
    COUNT(*) AS total_decisions,
    COUNT(*) FILTER (
        WHERE outcome = 'REJECTED'
    ) AS rejected_decisions,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'REJECTED'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS rejection_percent
FROM discount_decision_fact
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '20 minutes'
  AND occurred_at <  CURRENT_TIMESTAMP - INTERVAL '5 minutes'
GROUP BY tenant_id, campaign_id, subject_id
HAVING COUNT(*) >= 30
   AND COUNT(*) FILTER (
       WHERE outcome = 'REJECTED'
   ) >= 0.90 * COUNT(*);
```

A 15-minute window ending 5 minutes before now illustrates a lag allowance for late-arriving data. Five minutes is not a universal constant; base it on measured latency. A faster alerting stream can run in parallel with provisional results.

Deduplicating the table by decision ID protects against replayed events. Requests returning the exact same idempotent result should be explicitly tagged as replays; track them in request metrics without turning them into new decisions in this table.

Query outputs only generate a review list. Next, analyze reason codes, client versions, successful redemption counts, and campaign status.

### 7.2. Finding multiple consumptions of a single-use entitlement

Suppose `discount_redemption` has one row per redemption, including `redemption_id`, `tenant_id`, `campaign_id`, `subject_id`, `order_id`, and `benefit_consumed_at`.

Under the `WELCOME20` policy that does not restore entitlements after refunds, `benefit_consumed_at` is retained when financial status transitions to refunded.

```sql
SELECT
    tenant_id,
    campaign_id,
    subject_id,
    COUNT(DISTINCT redemption_id) AS consumed_redemptions,
    COUNT(DISTINCT order_id) AS affected_orders,
    MIN(benefit_consumed_at) AS first_consumed_at,
    MAX(benefit_consumed_at) AS last_consumed_at
FROM discount_redemption
WHERE campaign_id = 'WELCOME20'
  AND benefit_consumed_at IS NOT NULL
GROUP BY tenant_id, campaign_id, subject_id
HAVING COUNT(DISTINCT redemption_id) > 1;
```

Do not group by policy version in this example: the entitlement spans the entire campaign. Grouping by version could hide two redemptions occurring across two versions.

This is a reconciliation query, not a substitute for synchronous constraints. At scale, process recently changed subjects incrementally alongside scheduled full reconciliations; when evaluating a subject, include full history within the entitlement scope rather than looking only at recent data.

If policy permits re-granting entitlements, model each grant event and restoration reason. Never reuse this query as-is and conclude every second redemption is invalid.

## 8. Reconciling money and budgets meaningfully

A dashboard may simultaneously display:

- **Held:** obligations from active reservations.
- **Used:** promotion spend confirmed per business rules.
- **Post-use adjustments:** refunds or reversals referencing original transactions.
- **Available budget:** value computed under the campaign's specific policy.

Never assume "used minus refunds" always equals consumed budget. Policy might not replenish budget after refunds, or replenish only partially. Financial models and entitlement models must be defined separately.

To investigate an anomalous discount amount, one must be able to reconstruct:

1. Price and line-item snapshot at the confirmed order version.
2. Applied promotion set, eligibility conditions, and rule version at that moment.
3. Calculation basis, caps, stacking order, and rounding rules.
4. How discounts were allocated across line items for partial refund handling.
5. Reservations, redemptions, and all related adjustments.

Reconciling against current policy can misjudge historical transactions. Likewise, changing product prices today and recalculating yesterday's order does not produce reliable evidence.

One need not copy entire order payloads into every log. Store an immutable business snapshot and reference it, provided it remains accessible throughout the investigation retention period.

## 9. Turning detections into actionable alerts

An alert needs enough information for on-call responders to know what to check:

| Component | Recommended contents |
| --- | --- |
| Rule identity | Rule ID, version, and trigger timestamp |
| Scope | Affected tenant, campaign, principals, or order set |
| Evidence | Decision IDs, redemptions, reconciliation records, and trace IDs |
| Trigger condition | Observed value, threshold, window, and denominator |
| Impact | Number of orders and confirmed monetary amounts per currency |
| Data confidence | Latency, reconciled scope, missing sources |
| Suggested action | Investigate, rate-limit, step up verification, or pause a promotion branch |
| Owner | Responsible team and response SLA by severity |

Clearly distinguish impact severity from conclusion confidence. A high-value account cluster may warrant priority while fraud evidence remains weak.

### Avoiding alert storms

Use grouping keys such as `(rule_id, tenant_id, campaign_id, subject_id, window)`, appending new evidence to an open incident with appropriate cooldowns. When a single deployment bug causes widespread violations, raise one campaign-level incident with the affected list.

Grouping thresholds must aid investigation without obscuring counts or total impact. Successfully delivering an alert also does not guarantee someone has acknowledged and handled it.

## 10. Choosing responses proportionate to evidence

A response ladder may include:

1. **Log only:** used when launching new rules or when signals are weak.
2. **Scoped rate limiting:** curb code enumeration while allowing legitimate purchases.
3. **Require step-up verification:** used when justified with customer-support fallback.
4. **Reject invariant-violating operations:** enforced synchronously on the server.
5. **Pause a campaign or buggy application path:** used when confirmed the system continues incurring loss.
6. **Investigate accounts or transactions:** handled per evidence, procedures, and proper permissions.

Rate limiting should key off the authenticated principal from the session; never let senders supply a victim's ID to trigger throttling on that victim's account. For unauthenticated requests, choose appropriate keys while recognizing risks to users sharing networks.

If automated pausing exists, define scope, expiration, who holds restore permissions, and how valid existing holds are treated. Configuration changes must never silently strip entitlements from already-paid orders.

### Example response to two successful redemptions

Upon detecting two redemptions for the same entitlement:

1. Reconcile against authoritative data to rule out duplicate messages or broken aggregation models.
2. Identify timing, application version, policy version, and involved transactions.
3. Stop further invalid benefit creation via synchronous controls or pausing the buggy branch.
4. Preserve evidence and calculate impact scope across orders, principals, and currencies.
5. Fix the concurrency or state-transition bug; handle affected transactions per business procedures.
6. Replay monitoring data if needed and verify no new discrepancies arise.

Never automatically claw back money or alter completed transactions based solely on a risk score. That is a separate business action requiring clear justification and authorization.

## 11. Testing logic attack scenarios and data anomalies

Monitoring tests must verify both business outcomes and observability outputs. Having logs is insufficient if the logs misrepresent the outcome.

| Scenario | Business expectation | Monitoring expectation |
| --- | --- | --- |
| Retry same request with same valid key | Returns prior result, consumes no extra entitlement | Request count increases; original redemption and decision are not double-counted |
| Reuse same key with different payload | Rejects payload mismatch | Reason code logged and linked to original operation |
| Two concurrent orders claiming single-use right | At most one transaction consumes the entitlement | Both outcomes recorded; valid consumption count equals one |
| Intentionally simulated bug creating two redemptions | Invariant check detects discrepancy | Reconciliation raises alert with evidence of both redemptions |
| Hold benefit then edit cart below threshold | Confirmation must re-evaluate eligibility | Shows order version and rejection reason |
| Two individually valid codes forbidden to stack | Invalid combination is not confirmed | Emits stacking-violation signal |
| Duplicate payment or refund notifications | Single effect for the same operation | Budget is not added or subtracted repeatedly |
| Redemption event arrives before reservation event | Final aggregated state remains accurate | Does not regress state based on arrival order |
| Event arrives past initial window | Original transaction unchanged | Reconciliation or late-window backfill catches missing record |
| Multiple legitimate customers sharing IP | Each user's entitlements processed normally | Does not conclude abuse solely from shared IP |
| Partial refund of promoted order | Refunds per allocation and policy | Does not assume full entitlement or money is restored |
| Campaign configuration updated | Exact version used at decision time | Enables analyzing behavioral shifts due to new version |

Simulate discrepancy-inducing behavior only in controlled test environments. Test data must be tagged and isolated from financial reporting, yet tags must never become a way for external requests to bypass controls.

In addition to the cases above, test connection drops after commit, publisher event redelivery, and mid-processing consumer crashes. The objective is proving recovery without creating duplicate effects or duplicate alerts.

## 12. Measuring both detection and operational quality

Metrics should be organized by purpose:

| Group | Representative metrics |
| --- | --- |
| Business integrity | Confirmed invariant violations, affected transactions, and monetary impact |
| Detection effectiveness | Time to detect, time to mitigate, alert confirmation rate |
| Customer impact | Step-up challenge rate, checkout failure rate, complaints, false-positive rate in sampled reviews |
| Data health | Event latency, outbox backlog, dead-letter messages, reconciliation discrepancy |
| Coverage | Fraction of execution paths emitting linkable decisions and outcomes |

False-negative rates cannot be inferred from existing alerts alone. Estimating misses requires independent ground truth such as sampled transaction reviews, known-outcome test scenarios, or incidents surfaced by reconciliation.

Nor conclude "zero fraud" when event counts suddenly drop to zero. Check actual transaction volume, publisher/consumer health, and data completeness.

Dashboards should display layers separately: application requests, approved decisions, active holds, consumed redemptions, and post-use adjustments. These layers must be linkable without forcing their counts to be equal.

## 13. Protecting monitoring data

Investigative data can reveal shopping behavior and account relationships. Collect only what serves an explicit purpose.

- Use internal IDs or appropriately processed identifiers; exclude emails, access tokens, or full payment details from logs.
- Avoid logging plaintext secret promo codes or raw idempotency keys when IDs and fingerprints suffice for correlation.
- If correlating across sensitive values is required, consider HMAC with managed keys; unkeyed hashes of guessable inputs fail to conceal those values.
- Enforce role-based access control and audit logs for viewing, exporting, editing, or changing monitoring configs.
- Set retention periods per reconciliation and investigation needs; purge expired data reliably.
- Keep high-cardinality identifiers like subject ID and order ID out of metric labels. Use access-controlled logs or analytical stores for detailed lookups.

Never assume renamed or hashed data is automatically anonymous. Linkability and re-identification risks must still be evaluated.

## 14. Phased rollout and preserving explainability

Monitoring can be operationalized sequentially:

1. Lock down entitlement definitions, consumption milestones, refund rules, and invariants per campaign type.
2. Add server-side events, correlation IDs, version metadata, and ledger reconciliations.
3. Run rules in shadow/observe mode; measure data quality and review sampled alerts.
4. Calibrate thresholds against valid traffic, analyze new campaigns, and account for shared-infrastructure cohorts.
5. Enable automated responses in narrow scopes, track checkout impact, and maintain rollback paths.
6. Continuously test duplicate, late-arriving, concurrent events, and policy changes on release.

At every step, responders must be able to explain a finding with an evidence chain: **which policy → which entitlement → which decision → which transaction → which recorded benefit**.

Discount monitoring is valuable when that chain aligns with business records. It both uncovers abuse and pinpoints where the system must be fixed so out-of-policy requests can no longer generate benefits.
