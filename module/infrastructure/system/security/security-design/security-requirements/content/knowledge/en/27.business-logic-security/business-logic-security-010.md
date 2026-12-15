# Limit bypass

## 1. Limit Bypass in Business Logic Security

**Limit bypass** is a situation where a system enforces a policy limit, yet a user or processing flow can exceed that limit due to incomplete, inconsistent, or mis-scoped controls.

For example, each learner may activate a trial package only once per campaign, yet the mobile API and web API maintain two separate counters. A user executes once via each API and receives two entitlements, even though each API reports enforcing the limit.

In the **Business logic security** chapter, what must be protected is **the business meaning of the limit across the entire workflow**. Limiting HTTP request counts is only one supporting piece.

A single limit breach can skew entitlements, occupy others' spots, or incur costs, even when the system is not overloaded. OWASP API6:2023 describes risks when sensitive business flows are accessed excessively without appropriate restrictions. [Source: OWASP API6:2023](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

After this lesson, learners will be able to:

- Identify the exact subject, unit, and period of a limit.
- Recognize alternate paths, concurrent operations, and lifecycle flaws that enable exceeding limits.
- Specify reservations, consumption, refunds, and exceptions.
- Link requirements to architectural constraints, logging, and acceptable tests.

**Numbers below are examples for learning requirement specification, not default values for every product.**

## 2. Running Scenario: Trial Package and Session Booking

A multi-tenant training platform launches a trial campaign. A tenant is an organization using the platform; campaigns, learners, and sessions belong to the respective organization scope.

### 2.1. Two Independent Policy Groups

**Policy A — Trial Package Activation:**

- Each eligible learner profile may activate at most once per campaign.
- One campaign has at most 1,000 activations.
- Successful activation cannot be refunded merely by deleting an account or rotating an API key.

**Policy B — Practice Session Booking:**

- Each learner profile is allocated at most two bookings per day in the `Asia/Ho_Chi_Minh` time zone.
- Each session has at most 30 active held or confirmed spots.
- Each reservation expires 120 seconds before confirmation.
- Usage is attributed to the server day when the reservation was created. Confirming after midnight still counts toward the originally reserved day.
- Cancelling or expiring prior to confirmation can return the held quota. After confirmation, daily quota is not refunded, even if the physical seat returns per session cancellation rules.

The two policies govern different business resources. Activating a package does not mean unlimited bookings. Conversely, having a daily quota does not replace the once-per-campaign rule.

### 2.2. Outcomes to Prevent

Requirements must prevent outcomes such as:

- One learner receiving the package multiple times across multiple channels.
- Two requests both claiming the campaign's final slot.
- A batch containing multiple operations being counted as only one use.
- Repeated cancellations incrementing counters further or driving them negative.
- Worker succeeds in granting entitlement, yet quota service refunds quota due to a lost response.
- Switching time zones or policy versions unintentionally creates a fresh budget.
- Using client-declared tenant or learner IDs to pick a favorable counter.

These scenarios must be translated into invariants and test criteria rather than merely requiring "prevent limit bypass."

## 3. Distinguishing Limit Types

| Type | Controlled Quantity | Example |
| --- | --- | --- |
| Rate limit | Rate within a time window | Number of reservation-creation requests per minute |
| Cumulative quota | Total volume per period | Two bookings per allocation day |
| Concurrency limit | Active items simultaneously | Number of active held reservations |
| Once-only limit | Benefit granted at most once in scope | One trial package per learner per campaign |
| Aggregate business limit | Total distributable resource | 1,000 campaign activations |
| Technical resource limit | CPU, RAM, connections, bytes, or workers | Maximum memory per job |
| State rules | Which transitions remain permitted | Do not confirm expired reservations |

Rate limits can slow an abuse flow but do not prove quota enforcement. Someone can still send many small requests over a long time to exceed an aggregate limit.

A single request can also contain a batch of multiple operations. Thus, request count and entitlement unit count must never be assumed to be one.

CWE-799 describes improper restriction of interaction count or frequency. CWE-837 focuses on cases where an action must be unique but is not properly enforced. These are useful concepts for categorizing root causes, not generic labels for all limit flaws. [CWE-799](https://cwe.mitre.org/data/definitions/799.html), [CWE-837](https://cwe.mitre.org/data/definitions/837.html).

## 4. Specifying Limits with Clear Components

A requirement must answer all of the following questions:

| Component | Question |
| --- | --- |
| Subject | Account, learner profile, tenant, campaign, or real person? |
| Action | Activation, reservation creation, confirmation, or attendance? |
| Unit | Request, attempt, seat, credit, or capacity unit? |
| Scope | Single API, all channels, single node, or whole cluster? |
| Period | Calendar day, sliding window, whole campaign, or lifetime? |
| Posting time | At intake, reservation, confirmation, or completion? |
| Refund conditions | Which states return quota, and at most how much? |
| Exceptions | Who may grant extra quota, for how long, with what ceiling? |
| On failure | If counters are lost or outcomes unclear, what does the system do? |
| Evidence | Which metrics and states prove no limit was exceeded? |

### 4.1. Choosing the Right Subject

"Once per account" differs from "once per person." If a product verifies only accounts and allows one person to create multiple accounts, do not claim limits are enforced per real person.

In the example, policy applies to the **server-managed learner profile**. Multiple login methods or API keys linked to the same profile must share the same limit.

If business rules require per-real-person limits, the organization must define suitable identification mechanisms, error rates, privacy, and false-positive handling. Never assume IP addresses or devices uniquely identify a person.

### 4.2. Choosing the Right Unit

If a batch books three sessions, count three booking units per policy, not one request.

Quantities must be positive integers within permitted bounds; reject negative numbers, zero if meaningless, oversized numbers, and unsupported types. Additions or multiplications computing cost must check for overflow.

If business rules use points or fractional values, specify the smallest unit, exact numeric type, and where rounding occurs. Rounding individual parts may differ from rounding totals; splitting transactions must not push total benefits past policy.

### 4.3. Choosing the Right Period

Example daily limit uses the interval:

```text
[start_of_day, start_of_next_day)
Policy time zone: Asia/Ho_Chi_Minh
Time source: authoritative server
```

The exact start of the new day belongs to the new period. Clients must not shift periods via timestamps, device time zones, or arbitrary headers.

In Policy B, the period binds at reservation creation. This permits a prior-day reservation to be confirmed after midnight within its 120-second limit. On that same confirmation day, additional reservations belonging to the new period can occur without violating the stated policy.

If the true intent is "at most two confirmations in one day," design counting by confirmation day. The two definitions are not interchangeable.

## 5. Invariant Model for Quotas

For each limit key `k`, define:

```text
C_k = consumed units per policy
R_k = currently held units
L_k = base limit
A_k = approved, currently valid additional allocation

0 <= C_k
0 <= R_k
C_k + R_k <= L_k + A_k
```

A new operation costing `q` may reserve budget only when:

```text
q > 0
C_k + R_k + q <= L_k + A_k
```

Check all relevant keys. One reservation consumes both the learner's daily budget and one seat in the session. Having personal quota remaining does not mean the session still has seats.

### 5.1. Reserve, Consume, and Return

- Create reservation: increment held portion.
- Confirm: move held portion to consumed; do not count a second time.
- Expire before confirmation: return exact held portion if reservation created no effect.
- Cancel before confirmation: similarly, per permitted rules.
- Cancel after confirmation: in the example, does not decrement consumed daily quota; may release physical session seat per separate policy.

Never use the same counter to represent both "daily attempts used" and "seats currently occupied." The two resources have different refund rules.

### 5.2. Invariant for Once-Only Benefits

For the trial package:

```text
Effective activations
for (tenant, campaign, learner) <= 1
```

The campaign counter protects the 1,000 ceiling. The per-learner unique constraint protects once per learner. Both are required; either alone fails to prove the other policy.

Changing idempotency keys does not grant extra eligibility. Deleting login credentials also does not turn an already-claimed benefit back into unclaimed.

## 6. Paths That Can Bypass Limits

### 6.1. Validating Only in the UI

Disabled buttons or "limit reached" messages do not stop direct API calls. Limits must be enforced server-side before creating effects.

Clients must not send authoritative fields such as `remainingQuota`, `premiumTier`, or `bypassLimit` to decide benefit eligibility.

### 6.2. Multiple Channels and API Versions

Web, mobile, imports, webhooks, workers, and admin tools can execute the same action via multiple paths. If each path has separate logic, one unchecked path undermines the shared policy.

Map every entry point to the same business action and shared budget. Legacy API versions must not retain weaker counting mechanisms for the same entitlement.

### 6.3. Inconsistent Identities and Representations

A learner may log in via multiple methods yet remain the same profile. Conversely, two users sharing an IP must not be treated as the same identity merely for counter convenience.

Business IDs must be canonicalized per published rules prior to constructing counter keys. For case-insensitive promo codes, all processing points must normalize to the same campaign ID. For byte-sensitive tokens or keys, do not alter case.

Do not apply one email provider's dot-ignoring or plus-suffix rules to all emails. Over-normalization can falsely merge users; under-normalization can split one subject across multiple counters.

### 6.4. Concurrency and Check-Before-Write

Two requests can both read `remaining = 1`, both get accepted, and both decrement. Even if the final counter displays non-negative, two entitlements may have been created.

Protection must bind checking with reserving or consuming via transactions, conditional updates, or mechanisms with equivalent invariants. Incrementing a counter after creating the benefit is insufficient.

### 6.5. Batches and Multiple Sub-Operations

One HTTP request can carry multiple items or sub-calls. Compute total business cost after input validation.

Policy must specify whether a batch is all-or-nothing or returns partial results. If partial success is allowed, each item needs its own quota decision; never return success for more items than budget was reserved for.

### 6.6. Cancellations, Refunds, and State Reversals

If every cancellation adds one attempt back without checking whether the held item still exists, repeated cancellation requests can inflate quota.

If post-confirmation entitlement succeeded yet a callback error triggers quota refund, the user can keep the benefit while regaining quota to claim more.

Returning budget must bind to a specific reservation or consumption record and occur only on valid state transitions. Reconciliation must rely on actual occurred effects, not HTTP status alone.

### 6.7. Policies, Plans, and Exceptions

Do not include `policy_version` in budget keys in a way that every configuration update creates a fresh balance for the same period. Versions should aid decision traceability; resets occur only when policy truly permits.

Upgrading or downgrading plans needs rules for already-used portions, rather than resetting to zero. When limits drop below consumed amounts, the system can stop granting more per policy rather than losing track of prior usage.

A valid administrative exception differs from an unauthorized policy bypass. Exceptions need scope, value, expiration, and an accountable owner, rather than permanent infinite flags.

### 6.8. Failures, Failover, and Restore

If losing the quota store causes every API to fail open to "preserve experience," infrastructure outages become limit-bypass paths.

Restoring an old backup can erase consumed attempts while external benefits remain. Reconcile ledgers against actual effects before issuing anew.

Approximate counters used for analytics do not satisfy hard ceilings. If temporary overruns are allowed, publish the maximum overrun and acceptance basis rather than calling it an absolute limit.

## 7. Designing Shared Enforcement Points

### 7.1. Authoritative Keys and Data

Example business keys:

```text
Once-only activation:
(tenant_id, campaign_id, learner_id)

Campaign total:
(tenant_id, campaign_id, ACTIVATION_TOTAL)

Daily limit:
(tenant_id, learner_id, policy_day, TRIAL_BOOKING)

Session capacity:
(tenant_id, session_id, SESSION_CAPACITY)
```

Tenant and learner come from authenticated context or server-verified permission links. Campaigns and sessions must belong to the exact tenant; never pick counters solely from client-supplied IDs.

A new API key linked to the same learner still maps to the corresponding keys. Switching replicas or deployment regions creates no separate budget outside policy.

### 7.2. Transaction at Benefit-Creation Boundary

Conceptual logic for booking:

```text
authenticate_and_authorize()
validate_and_normalize_business_input()
determine_server_time_bucket()
resolve_idempotency_scope_and_business_cost()

begin_transaction()
    lock_budget_and_target_rows_in_defined_order()

    if matching_operation_already_exists():
        verify_same_business_fingerprint()
        return_existing_result_without_new_reservation()

    verify_eligibility_and_session_state()
    reserve_daily_budget_conditionally()
    reserve_session_capacity_conditionally()
    create_reservation_with_original_bucket_and_expiry()
    persist_operation_result()
commit_transaction()

return_reservation()
```

This states invariant requirements, not runnable code. Lock ordering, deadlock handling, rollbacks, and result lookup permissions are required.

If any step fails, never leave a reservation granting benefits without consuming quota, or an unrecoverable orphaned quota hold.

### 7.3. Holds Must Not Vanish Merely Because of TTL

TTL or the 120-second deadline is a business rule. Physical deletion may occur later. At confirmation, the server must verify the reservation is unexpired and in an allowed state.

Expiration cleanup workers and confirmation requests can race. Only one state transition may take effect:

```mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> CONFIRMED: Valid and unexpired confirmation
    RESERVED --> CANCELED: Cancel before confirmation
    RESERVED --> EXPIRED: Expired
    CONFIRMED --> ATTENDED: Seat used
    CONFIRMED --> CANCELED_AFTER_CONFIRM: Cancel per policy
    CANCELED --> [*]
    EXPIRED --> [*]
    ATTENDED --> [*]
    CANCELED_AFTER_CONFIRM --> [*]
```

If a reservation is already `CONFIRMED`, a late cleanup job must not refund daily quota as if unused. If already `EXPIRED`, a late confirmation request must not allocate the seat.

### 7.4. Across Multiple Services

When benefit issuance resides in another service, a recoverable reserve-and-consume protocol is needed. Outboxes can persist intent with local state, then forward using stable operation IDs.

Receivers must deduplicate effects or support lookup and reconciliation. Never refund budget merely on timeout if it is unknown whether the other service granted the benefit.

If pre-allocating budget across multiple regions, the sum of allocated portions must not exceed the ceiling and each portion must have one authoritative consumer at a time. Failover must not re-grant the same budget portion while the old site can still use it.

## 8. Sample Acceptable Requirements Set

### LB-001 — Limit Catalog and Scope

Every benefit-generating flow must have a policy ID, subject, action, unit, period, posting time, and refund rule. Policies apply cluster-wide across all channels executing the same business flow.

Product and engineering teams must maintain a list of related APIs, workers, imports, and admin tools. Adding a new entry point must not implicitly create a separate quota.

### LB-002 — Identity and Eligibility

Per-learner limits use server-managed learner IDs within the authenticated tenant. Changing login sessions, API keys, devices, or channels does not alter the counted learner.

The server checks eligibility and active plans from authoritative sources. Never trust client-sent tier or balance fields.

The system commits only per identified learner profile. If no mechanism exists to link multiple profiles of one real person, document that risk rather than claiming real-person limits are met.

### LB-003 — Once-Only Activation and Campaign Ceiling

Each `(tenant, campaign, learner)` tuple has at most one effective activation. Total campaign activations must not exceed 1,000.

Campaign ceiling check, per-learner unique constraint, and benefit creation must coordinate atomically or via an equivalent protocol. Changing idempotency keys or APIs must not allow extra activations.

Deleting accounts, rotating credentials, or clearing caches does not reset claimed status for the same learner. Profile merges or deletions need separate data and reconciliation rules.

### LB-004 — Daily Limits and Period Determination

Each learner has at most two held or consumed units per allocation day in `Asia/Ho_Chi_Minh`. The server determines the period at reservation creation and keeps it unchanged across confirmation, retries, or worker hops.

Days use half-open intervals: start of day inclusive, start of next day exclusive. Clients must not manipulate periods via timestamps or time zones.

On the same confirmation day, reservations from two different allocation days may exist within defined limits; test profiles must reflect these exact semantics.

### LB-005 — Quantities and Batches

Each item books one seat for one session and counts as one unit. Batches allow at most ten items after schema validation; total cost equals total operations actually created.

In this example, batches are all-or-nothing. If a learner has only one unit left and a batch requests two units, zero reservations are created and zero orphaned quota is held.

Reject duplicate `(learner, session)` items within the same batch or conflicting with active reservations per policy. Out-of-range quantities, overflows, or ambiguous data are rejected before granting benefits.

### LB-006 — Holding, Confirming, and Returning

Reservations are unexpired when server time at the decision point is strictly less than `expiresAt`. At or after `expiresAt`, confirmation is disallowed.

Hold daily budget and session seat upon creating reservation; confirmation transitions held to consumed without double-charging. Cancelling or expiring before confirmation returns at most the exact still-held portion.

After confirmation, daily quota is not refunded in the example policy. If validly cancelled prior to session start, the physical seat may be released once; never release `ATTENDED` seats. Session content access, if any, must be revoked or handled with the same cancellation decision.

Repeated cancel requests, late cleanup jobs, or duplicate callbacks must not inflate balances beyond permitted bounds.

### LB-007 — Concurrency and Idempotency

Check-and-allocate unit operations must preserve invariants under contention across all replicas.

When a campaign has one activation left, 100 concurrent valid requests across at least three replicas produce at most one new activation. When a learner has one daily unit left, 100 requests across different sessions hold at most one additional unit.

Same idempotency key and payload within defined scope must return the prior outcome without recounting. Same key with different payload returns a conflict error per contract. Result-viewing permissions are still checked.

New keys must not bypass business invariants. Actual effect counts, ledgers, and balances must be reconciled after tests.

### LB-008 — Outages and Recovery

When balances cannot be reliably verified, halt granting new benefits requiring that budget. Never treat read errors or timeout-induced misses as full balances.

Failures after commit before response must support result lookup or safe retries. Failures between benefit-granting and quota services must hold undetermined states for reconciliation rather than auto-refunding to allow further claims.

After restarts, failovers, and restores, once-only invariants and aggregate ceilings must hold. If state stores lag behind actual effects, reconcile or isolate new issuance paths before resuming.

### LB-009 — Exceptions and Policy Changes

Authority to grant extra limits must be separate from normal usage permissions. Each exception needs an approver, rationale, scope, value, expiration, and audit.

Changing configuration versions must not create a fresh period or erase used portions. On plan switches, apply published rules to consumed amounts and existing reservations.

An exception must not breach physical ceilings such as 30 seats without separately approved capacity changes. Exception expiration must define clear behavior for used and held amounts rather than creating negative balances or infinite grants.

### LB-010 — Responses and Observability

APIs use stable error codes for ineligibility, quota exhausted, session full, reservation expired, content conflict, and unavailable decision stores. HTTP mappings must be published; business errors must not be conflated with all technical overloads.

Return `remainingQuota` or reset times only when authorized to view and backed by reliable data. Never leak balances or identities of other tenants. If displayed balances are approximate, UIs must not treat them as final grant decisions.

Logs and audits record policy ID, version, operation ID, bucket, requested units, held/consumed portions, and decision reason per data policy. Never log tokens or full sensitive data.

## 9. Reference Architecture and Metrics

```mermaid
flowchart TD
    A[Web, mobile, import, worker] --> B[Authentication and authorization]
    B --> C[Normalize identity and business data]
    C --> D[Compute units and period from server source]
    D --> E[Shared decision point and authoritative state]
    E -->|No budget remaining| X[Reject with reason]
    E -->|Budget reserved| R[Durable reservation or benefit]
    R --> F[Atomic confirmation and consumption]
    R --> G[Conditional cancel or expire]
    F --> O[Outbox if forwarding]
    O --> H[Receiver deduplicates and reconciles]
    E -.-> M[Metrics and audit]
    F -.-> M
    G -.-> M
```

Gateways may apply rate limits to protect ingestion, yet business decision points must understand real subjects and units. Workers must not create benefits from messages lacking valid budget or state.

Metrics needed:

| Group | Information |
| --- | --- |
| Decisions | Accepts, rejects, and reasons per policy |
| Budgets | Used, held, extra grants, returns, and adjustments |
| Lifecycle | Expired, cancelled, confirmed, or unclear reservations |
| Consistency | Ledger, balance, and actual benefit discrepancies |
| Paths | Decisions by entry point type and API version |
| Incidents | Quota read failures, contention, reconciliation, and failover |
| Exceptions | Active exceptions, expired exceptions, and usage levels |

Never use arbitrary learner IDs or operation IDs as unbounded metric labels. Aggregate metrics across finite dimensions; investigation details belong in access-controlled logs with defined retention.

Rejection logs also need budgets so limit controls do not become resource exhaustion vectors. Total counts should still reflect load; mandatory audits must not silently drop due to diagnostic log sampling.

## 10. Limit Bypass Test Matrix

Testing must run on authorized systems and data. The goal is to prove invariants and boundary behaviors of requirements, not merely whether APIs return errors.

| ID | Requirement | Scenario | Outcome to Prove |
| --- | --- | --- | --- |
| T-01 | LB-003, LB-004 | Just below, at, and one unit above limit | Exact decisions; zero effects beyond ceiling |
| T-02 | LB-001, LB-003 | Same learner via web, mobile, legacy API, import, and worker | Shared budget and entitlement scope |
| T-03 | LB-002 | Rotate API key or switch login method for same profile | Receives no new budget |
| T-04 | LB-002 | Tenant ID or learner ID outside current permissions | Rejected prior to reading or using out-of-scope budget |
| T-05 | LB-005 | Two-item batch with only one unit left; duplicate items | No partial outcomes outside contract, no quota leaks |
| T-06 | LB-005 | Negative, zero, oversized numbers, wrong types, overflow-risk sums | Rejected before granting benefits |
| T-07 | LB-007 | 100 concurrent requests racing for final slot across replicas | At most one new effect; balances and ledger match |
| T-08 | LB-004 | Before and after midnight; spoof client timezone; confirm across day | Correct server period and allocation day rules |
| T-09 | LB-006 | Repeated cancel, repeated expiry cleanup, confirm racing expire | Only one transition; returns at most remaining held amount |
| T-10 | LB-006 | Confirm then cancel; benefit already used | No daily quota refund; seat and access handled per policy |
| T-11 | LB-007, LB-008 | Lost response after commit; retry same or different key | No duplicate grant; new key still obeys invariants |
| T-12 | LB-008 | Quota store outage, network partition, restart, and stale restore | Fails closed when balance unknown; reconciles before new grants |
| T-13 | LB-009 | Plan change, policy version change, and exception expiration | No unpermitted resets; physical ceilings respected |
| T-14 | LB-003 | Delete or re-link account while entitlement exists | Does not resurrect activation right for same learner |
| T-15 | LB-010 | High rejections, logs with arbitrary IDs or inputs | No data leaks; metrics and logs remain bounded |

Inspect where effects occur: benefit counts, reservations, confirmed seats, external commands, and remaining budgets. Two requests returning different messages yet both granting benefits is still a failure.

Evidence dossiers should include policy versions, topology, before/after state, concurrent load, timestamps, injected faults, ledger records, and reconciliation outputs. Never exclude timed-out requests from analysis merely because clients saw no success.

## 11. Specifications Prone to Misinterpretation

| Incomplete Statement | Problem | How to Clarify |
| --- | --- | --- |
| "Twice per person" | Unclear whether person, account, or profile; unclear period | Define subject, unit, and period |
| "Limit on frontend" | APIs and workers can bypass | Enforce on server and effect boundaries |
| "Each API has its own counter" | Same benefit claimed across paths | Shared business key across all entry points |
| "One request counts as one" | Batches contain multiple operations | Compute per-item and total business cost |
| "If quota remains, process then update" | Read-before-write contention | Atomic budget check and hold |
| "On error, refund quota" | Effect may have committed | Distinguish unoccurred, occurred, and unclear |
| "Cancel always adds one back" | Repeated cancels can mint balance | Conditional return tied to specific reservation |
| "Cache miss means unused" | Eviction or restarts reset limits | Durable source and reconciliation |
| "New policy version uses new key" | Unintentionally creates fresh budget | Separate audit version from period ID |
| "Blocking IP blocks one person" | NAT and multi-account skew scope | Appropriate ID and documented identification limits |

## 12. Integrating Requirements into the Development Lifecycle

During analysis, business owners define protected benefits, subject scopes, and refund rules. Security adds multi-channel scenarios, changing identities, splitting operations, concurrency, and mid-step failures.

During design, inventory entry points and effect graphs. Pick authoritative state stores, invariants, transaction or reconciliation rules, and disconnect behaviors. Separate hard quotas from approximate UI metrics.

During implementation, use versioned configs and appropriate edit permissions. Protect counters, ledgers, identity data, and exceptions. New APIs, workers, or retry mechanisms must go through the same policy.

During testing, connect each requirement to boundaries, races, period rollovers, and recovery. Test false positives on legitimate users too, especially when normalizing IDs or applying anti-abuse signals.

During operations, monitor discrepancies between balances and actual effects, long-lived exceptions, unclear reservations, and paths with anomalous rejection rates. Adjust limits via proper authority; never silently drop checks during incidents.

A complete anti-limit-bypass requirement connects **benefit and risk → subject → unit and period → all execution paths → atomic hold, consume, and return → controlled exceptions → invariant evidence after faults and recovery**. Thereby, limits are enforced according to business meaning across the entire system.
