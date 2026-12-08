# Anomaly investigation: Investigating anomalies in business logic

## 1. Objectives and scope

Within the **Anomaly Detection** chapter, detecting an anomaly produces a signal requiring inspection. **Anomaly investigation** is the process of turning that signal into an evidenced conclusion: what behavior occurred, which business rules were affected, what conditions allowed it, and which objects may have been impacted.

This lesson falls within `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`: protecting business rules from approval bypass, price tampering, unauthorized object access, or duplicate side effects. The focus of investigation is **business invariants, state machines, object-level authorization, transactions, and idempotency**. Statistical metrics only help pick a starting point; conclusions must rest on business semantics and verifiable data.

After this lesson, you should be able to:

- Turn an ambiguous alert into verifiable investigative questions.
- Reconstruct a timeline from requests, authorization decisions, state transitions, transactions, and external effects.
- Distinguish valid retries, duplicate delivery logs, operational bugs, and business violations.
- Assess scope, confidence level, and measures to stop ongoing impact.
- Convert investigation findings into fixes and reproducible abuse-case regression tests.

An anomaly does not by itself prove an attack. Conversely, a single occurrence can still be a severe violation if it breaks a mandatory rule—for example, a customer approving their own refund.

## 2. Moving from an alert to business questions

Suppose the system alerts: "One account submitted many refund requests in one minute." That statement does not answer whether money was refunded multiple times. Perhaps the user clicked repeatedly because the UI froze, the SDK retried automatically, a consumer redelivered the same event, or multiple independent refunds were all valid.

Rewrite the alert as verifiable questions:

1. How many distinct **transport requests**, **business commands**, **internal transactions**, and **external effects** occurred?
2. Do the requests target the same object, share the same canonical payload, and share the same idempotency scope?
3. Does the total recorded refund amount exceed the refundable amount?
4. Did the actor have authorization on that specific order, tenant, and timestamp?
5. Did the command pass through valid approval steps and state transitions?
6. If a violation occurred, did it happen on first execution, during a retry, or when concurrent transactions ran together?

### 2.1. Invariants are the anchor of conclusions

An invariant is a condition the system must always maintain at defined boundaries. Investigation must apply the exact version of the rule active when the event occurred.

| Group | Example rule to verify | Data to cross-check |
| --- | --- | --- |
| Money | Total successful refunds never exceed eligible refundable amount | Captured amount, currency, ledger entries, adjustment rules |
| Approval | Refunds above threshold must be approved before execution | Policy version, approval record, approved amount and object |
| State machine | Only permitted transitions to next state are allowed | Before/after state, version, commit outcome |
| Object authorization | Principal may only act on objects within granted scope | Tenant, ownership, delegation, authorization decision at processing time |
| Pricing | Final price is calculated by server from valid policy | Price list version, promotions, taxes/fees, stored order price |
| Idempotency | Retrying the same command within commitment scope creates no extra effect | Key, key scope, fingerprint, operation ID, saved result |

Never apply one illustrative formula to every product. Marketplaces, e-wallets, and retail storefronts may calculate refundable amounts differently. When reversals, chargebacks, or multiple currencies exist, clarify the accounting model before adding and subtracting.

### 2.2. Separating three tiers of statements

- **Observation:** Two successful refund transactions exist for the same order.
- **Inference:** The two transactions may have both read the balance before either updated it.
- **Confirmed conclusion:** Traces and transaction records show both read the old version and each posted a refund; testing with matching execution timing reproduces the violation.

Do not promote a hypothesis to fact merely because it conveniently explains an alert. Without evidence of the reads, you can confirm the invariant was broken while keeping the race condition root cause marked as unconfirmed.

## 3. An investigation process with clear outputs

```mermaid
flowchart TD
    A[Alert or anomaly report] --> B[Triage and impact assessment]
    B --> C[Preserve evidence and initial scoping]
    C --> D[Build timeline by object and operation]
    D --> E[Verify business hypotheses]
    E --> F{Sufficient evidence to conclude?}
    F -->|Not yet| G[Gather missing data]
    G --> D
    F -->|Yes| H[Determine scope and root cause]
    H --> I[Remediate and add regression tests]
    I --> J[Monitor effectiveness and close investigation]
    B -. Ongoing impact .-> K[Targeted containment]
    K --> C
```

Steps can run in parallel. If funds are actively being disbursed erroneously, do not wait for full root cause before halting the affected execution path. However, containment decisions require defined scope, an owner, and exit criteria so an alert does not turn into a broad outage.

### 3.1. Initial triage

Record at minimum:

- Case ID, alert source, detection timestamp, and investigation time window.
- Tenant, business object, action type, and known operations.
- Suspected violated rule, available evidence, and missing data.
- Confirmed impact; potential impact must be recorded separately.
- Whether impact is ongoing, blast radius potential, and owner.

Prioritize by impact and ongoing risk, not solely by request count. One unauthorized payout-account change may take priority over thousands of rejected retries.

### 3.2. Preserving evidence before state mutates

Save a minimal evidence bundle with access control, including relevant business records, audit events, authorization decisions, configuration, and code deployment versions. Record data provenance, extraction timestamp, query scope, and any transformations applied.

To check integrity of extracts, store checksums and keep originals read-only. Checksums detect post-extraction tampering; they do not prove original logs were accurate or complete.

Do not copy tokens, cookies, passwords, card details, or full personal payloads into investigation records. Keep only needed fields, masked values, or purposefully designed fingerprints. Evidence holding sensitive data must follow corresponding access and retention policies.

### 3.3. Scoping by object and mechanism

Move from narrow scope to anything sharing the same failure conditions:

1. Operations appearing in the alert.
2. Other operations on the same object in the relevant timeframe.
3. Other objects hitting the same code path, deployment version, or policy.
4. Other tenants or channels sharing the suspected mechanism.

Do not look only for accounts with similar submission rates. If the bug is a missing authorization check on an endpoint, a slow-moving account can exploit the exact same flaw.

## 4. Gathering data along the business decision chain

A typical access log line only shows the endpoint hit and response code. Investigating logic requires connecting **who requested -> which object -> which decision -> which state -> which effect**.

### 4.1. Identifiers to keep distinct

| Identifier | Role | Limitation |
| --- | --- | --- |
| `request_id` | Identifies one request receipt | Retries usually have different request IDs |
| `trace_id` | Links processing steps in a trace | Not every retry or consumer keeps the same trace |
| `operation_id` | Identifies a server-issued business command | Must know issuance and reuse rules |
| `event_id` | Identifies an event | One event can be delivered multiple times |
| `idempotency_key` | Links retries per API contract | Does not stop multiple commands with different keys |
| `provider_transaction_id` | Identifies effect at external provider | Must reconcile against provider semantics and state |
| `entity_id` + `tenant_id` | Links data by object and scope | Never omit tenant if IDs are not globally unique |

Never use IP or user agent as a command identifier. Many users can share one IP, and one user can change IPs between calls.

### 4.2. Useful audit contents

Illustrative event example; field names are not a mandatory standard:

```json
{
  "event_id": "evt-refund-021",
  "event_type": "refund.posted",
  "occurred_at": "2026-10-05T09:00:00.120Z",
  "observed_at": "2026-10-05T09:00:00.180Z",
  "tenant_id": "tenant-demo",
  "actor_id": "actor-31",
  "entity_type": "order",
  "entity_id": "order-781",
  "operation_id": "refund-op-a",
  "request_id": "request-a",
  "trace_id": "trace-a",
  "authorization_decision_id": "authz-a",
  "approval_id": "approval-a",
  "amount_minor": 700000,
  "currency": "VND",
  "entity_version_before": 12,
  "entity_version_after": 13,
  "transaction_reference": "ledger-tx-a",
  "policy_version": "refund-policy-8"
}
```

`amount_minor` is an integer in the smallest unit defined by the application's currency model; do not assume every currency has two decimal places. The event above records 700,000 VND under the example model.

Versions and references only make sense when you know where in the transaction lifecycle they were written. A log emitted pre-commit may describe an operation that later rolled back. A post-commit log can also be lost if a process crashes. Therefore, use committed data to verify internal outcomes; for external effects, reconcile against the executing external system.

If the system uses a transactional outbox, inspect both the outbox table and event publication status. This links commit to emission, yet does not automatically ensure consumers process only once or make external payment calls atomic with the local database.

### 4.3. Authorization decisions require historical context

Investigating object-level authorization requires determining:

- Who the authenticated principal was; whether identity was delegated or legitimately impersonated.
- Which specific object and tenant the authorization applied to.
- Which ownership, roles, and policies were active at processing time.
- Which execution path applied the effect and whether required conditions were re-verified.
- Whether approval, if present, bound to the right object, amount, currency, and data version.

A user's current role does not prove their role at the time of the incident. An `allow` decision also does not prove authorization ran properly: code might have checked tenant authorization from the request payload instead of the server-loaded object's tenant.

## 5. Building timelines without mistaking ordering

### 5.1. Using multiple time dimensions

- **Event time:** when the source component recorded the action.
- **Observation time:** when the collection system received the data.
- **Transaction markers:** commits, versions, or sequences with known semantics within the same system.

Normalize timezones when displaying, preserve original precision, and note known clock skew. Never sort logs across multiple services and assume that order is guaranteed causal order. A later-arriving event may have occurred earlier; identical timestamps do not prove simultaneous execution.

For an object updated with version control, version order helps establish the mutation sequence. Never use an arbitrary table's auto-increment ID as proof of global commit order when the system lacks that guarantee.

### 5.2. Querying event sequences

Illustrative SQL on a normalized audit table. Placeholders must be bound via prepared statements or investigation tool parameterization.

```sql
SELECT
    occurred_at,
    observed_at,
    event_id,
    event_type,
    operation_id,
    request_id,
    entity_version_before,
    entity_version_after,
    transaction_reference
FROM business_audit_event
WHERE tenant_id = :tenant_id
  AND entity_type = 'order'
  AND entity_id = :order_id
  AND occurred_at >= :window_start_utc
  AND occurred_at < :window_end_utc
ORDER BY occurred_at, observed_at, event_id;
```

`event_id` at the end only provides deterministic display sorting; it creates no business happens-before relationship. When source timestamps are missing or skewed, also query by operation, transaction reference, and observation window. Querying solely by event time can miss logs recorded with skewed clocks.

If the audit table contains duplicates of the same event, identify duplicates using the producer's deduplication rules before counting. Never deduplicate by amount, actor, and timestamp, because two valid transactions can share those values.

### 5.3. Timelines should document gaps

| Milestone | What was observed | Source | What cannot yet be concluded |
| --- | --- | --- | --- |
| Request receipt | Two distinct requests hit the same endpoint | Gateway | Whether two commands were created |
| Authorization check | Two `allow` decisions | Authz audit | Whether policy checked the right target object |
| Limit check | Two traces logged the same remaining balance | App trace | Whether the balance was protected until write |
| Transaction write | Two operations have committed records | Business ledger | Whether the external provider executed both |
| Reconciliation | Two external references show succeeded | Provider data | Whether an effect was reversed in a later step |

Documenting gaps explicitly prevents over-claiming. Without limit-check logs, the conclusion "both requests read the same value" must wait for other evidence or controlled reproduction.

## 6. Running investigation case: refund exceeding limit

### 6.1. Business model of the example

An order has an eligible refundable amount of **1,000,000 VND**. The system allows partial refunds. Each refund may execute only with proper authorization and meeting approval policy. In this case, both amounts have verified valid approvals and the actor holds authorization on the order.

The example model has no chargebacks, reversals, or changes to the eligible amount during the investigation window. The invariant to uphold is:

```text
Total successful refund amount for the order <= 1,000,000 VND
```

Suppose the observed data is:

| Time (UTC) | Operation A | Operation B |
| --- | --- | --- |
| 09:00:00.100 | Received 700,000 refund request, key `key-a` | |
| 09:00:00.105 | | Received 700,000 refund request, key `key-b` |
| 09:00:00.110 | Read total refunded = 0 | |
| 09:00:00.112 | | Read total refunded = 0 |
| 09:00:00.120 | Committed 700,000 refund | |
| 09:00:00.125 | | Committed 700,000 refund |
| After reconciliation | Provider confirmed transaction A succeeded | Provider confirmed transaction B succeeded |

Use the two "Read total refunded" rows as evidence only if backed by reliable traces or equivalent instrumentation. Otherwise, keep them in the hypothesis model rather than the confirmed event table.

### 6.2. Separating competing hypotheses

| Hypothesis | Evidence to inspect | Signal that weakens the hypothesis |
| --- | --- | --- |
| Only duplicate delivery logs | Event ID, ledger ID, external reference | Two business transactions and two independent external effects exist |
| Retried command executed twice | Key scope, fingerprint, operation ID | Two distinct keys and two independent commands per API contract |
| Missing authorization on order | Object data and historical authz decisions | Object-level authorization verified properly |
| Approval bypass | Approval ID and approved content | Each amount has a valid approval bound to its exact payload |
| Race condition reserving limit | Overlapping timing, read/write pattern, transactions and locks | Atomic limit reservation actually spans both execution paths |
| Accounting bug or lagged reconciliation | Mapping operations to ledger and provider | Both independent sources confirm combined effect over limit |

Two different keys do not prove malicious intent. They simply show you cannot rely on same-key deduplication to protect a cumulative amount invariant. A race condition can be triggered by a legitimate user, an internal job, or deliberate behavior.

### 6.3. Verifying impact using committed data

Suppose the example's `refund_posting` table has exactly one row per posted refund; `amount_minor` is always positive and `posting_id` is unique. `order_refund_limit` holds the eligible limit per order and currency. There are no reversal records in this simplified model.

```sql
SELECT
    p.tenant_id,
    p.order_id,
    p.currency,
    SUM(p.amount_minor) AS refunded_minor,
    l.refundable_minor,
    SUM(p.amount_minor) - l.refundable_minor AS excess_minor
FROM refund_posting p
JOIN order_refund_limit l
  ON l.tenant_id = p.tenant_id
 AND l.order_id = p.order_id
 AND l.currency = p.currency
WHERE p.tenant_id = :tenant_id
  AND p.order_id = :order_id
GROUP BY
    p.tenant_id,
    p.order_id,
    p.currency,
    l.refundable_minor
HAVING SUM(p.amount_minor) > l.refundable_minor;
```

With two 700,000 VND postings, total refunded is 1,400,000 VND, exceeding the limit by **400,000 VND**. This query detects the violation in the stated model; it does not by itself establish root cause or actor intent.

Do not filter only refunds within a short window and compare against the order's full limit. To conclude a cumulative limit violation, include all postings relevant to the state being verified. For historical investigations, use the limit and ledger entries as of that time; current limits may have changed.

In models with double-entry ledgers, multi-line entries per transaction, reversals, or pending items, build a semantically accurate projection before aggregating. Never use `DISTINCT amount_minor` to remove duplicates: two independent refunds of the same amount are still two separate effects. And never sum across currencies.

### 6.4. Technical root cause to prove

An error-prone handling pattern in this case:

```text
Read total refunded
If total refunded + requested amount <= limit:
    Insert new refund posting
Commit
```

If two transactions both read the old total without coordination protecting the predicate, each appears valid locally while their combined outcome breaks the invariant. Simply wrapping both steps in a transaction is insufficient; it depends on isolation level, data model, locks, constraints, and actual update paths.

Remediation can use a conditional update on a shared limit row, locking a shared record before checking, or appropriate serialization. Any choice must handle contention, rollbacks, and retries under the specific database's semantics.

An illustrative fix model:

```text
BEGIN TRANSACTION
    Identify command within published idempotency scope
    If command already exists:
        Verify fingerprint; return saved result or current state

    Verify object authorization and related approval data
    Reserve amount via conditional atomic update:
        succeed only when remaining allowable amount >= requested amount

    Write operation and reserved amount
    Write execution intent to outbox
COMMIT

Worker sends external call with stable identifier
Reconcile external outcome; convert reserved amount to refunded amount
Release reservation only after confirming no external effect occurred
```

This is a sketch of responsibilities, not a complete implementation algorithm. Design uniqueness and wait behavior when two requests with the same key arrive concurrently. On provider timeout, never assume the transaction failed and immediately release the limit: the external effect may have happened.

With this asynchronous workflow, the in-flight invariant must include reserved amounts:

```text
Successful refunded amount + reserved amount <= limit
```

Investigations must follow the same model; counting only settled transactions can miss that the system already admitted too many pending commands.

### 6.5. Conclusions matching the evidence

An example conclusion:

> Order `order-781` has two independent refunds of 700,000 VND each, recorded as succeeded in both the business ledger and the external provider. Total refunds exceed the 1,000,000 VND limit by 400,000 VND. The two commands used distinct keys, so same-key retry deduplication did not collapse them. Processing evidence and concurrency testing confirm the limit-reservation condition was not atomically protected. Insufficient evidence exists to conclude intent on the part of the requester.

If not yet reproduced or lacking read/write evidence, downgrade the causal statement accordingly: "suspected race condition at the limit-check step; requires further verification."

## 7. Investigating other types of logic abuse

### 7.1. Approval bypass or reuse

Do not just check for a non-null `approval_id`. Cross-check:

- Did the approver hold the exact approval authority at approval time?
- Does policy require separation of requester and approver?
- Is the approval bound to the specific object, tenant, amount, currency, and data version?
- Was the payload altered after approval; if so, is the old approval still valid under policy?
- Was the approval revoked, expired, or reused beyond allowed uses?
- Did the transaction verify approval conditions at the authoritative execution point?

A valid approval for 100,000 VND does not authorize executing a 900,000 VND command. If payload history or fingerprint at approval time is unavailable, record that explicitly as an evidence gap.

### 7.2. Price tampering or promotion abuse

Compare client-submitted prices against server-calculated prices, but do not treat every discrepancy as an attack. Check quote expiration, rounding rules, quantities, taxes/fees, currency, and promotion rules active at checkout.

Key questions:

- Does the execution endpoint treat client-supplied price as authoritative?
- Was a voucher used past per-user, per-order, or per-campaign limits?
- Were limits preserved across concurrent checkouts?
- Did the order mutate after prices or promotions were confirmed?

A steep discount may be completely legitimate during a campaign. Conclusions must name the specific violated rule and policy version.

### 7.3. Unauthorized object access

Match the actor against the object actually accessed, not merely the object cited in the request. Inspect every read/write path, including bulk APIs, exports, and downstream workers.

For example: an API verifies the user belongs to `tenant-A`, yet looks up the order solely by `order_id` and updates an order in `tenant-B`. Logs showing `role=operator` and HTTP 200 do not prove validity. Cross-check the authoritative object's tenant against the scope granted to the actor.

When tracing scope, inspect both rejected requests and succeeded requests. Rejected requests help reveal the action sequence, while impact is recorded only where actual effect evidence exists.

### 7.4. Invalid state transitions

Compare committed state sequences against the active state machine. For instance, `DRAFT -> APPROVED -> EXECUTED` is valid; jumping `DRAFT -> EXECUTED` is only valid if policy defines a controlled path for it.

A log gap alone does not prove a step was skipped. Check state history, approval records, and execution operations. Conversely, an "approved" log entry from a rolled-back transaction does not prove an approval ever existed.

For async flows, check whether data changed between validation and execution. Validating at an ingress API protects the system only if required conditions remain preserved or are re-verified when the effect executes.

## 8. Separating noise, bugs, and intentional behavior

### 8.1. Baselines require the right comparison group

Compare against behavior of the same role, business type, channel, seasonality, and scale. Batch-processing staff can generate far more actions than ordinary customers. A flash sale increases traffic without relaxing authorization rules or monetary limits.

Baselines gauge unusualness; invariants gauge validity. Widespread behavior can still be invalid if many clients trigger the same bug.

### 8.2. Signals of intent are only part of the profile

Patterns like rapidly rotating object IDs, probing multiple states, swapping keys to spawn independent commands, or timing requests may support assessing intent. Read them in context: buggy clients, authorized test tools, or partner integrations can produce similar patterns.

Separate two decisions:

1. Must we fix a vulnerability or contain ongoing impact?
2. Is there sufficient evidence to attribute intentional abuse to a principal?

You can answer "yes" to the first decision while the second remains unclear. You do not need to prove motive before fixing a broken invariant.

### 8.3. Result labels must state what was verified

| Outcome | What is known | Next action |
| --- | --- | --- |
| Legitimate behavior | Authorization, state, and invariants all conform | Tune signal if noisy |
| Observation data bug | Alert caused by duplicate logs, mapping, or wrong aggregation | Fix pipeline and recompute scope |
| Violation from system bug | Wrong effect confirmed, intent unconfirmed | Fix protection mechanism and remediate affected data |
| Confirmed abuse | Violation exists plus corroborating evidence of intentional behavior | Handle incident across confirmed scope |
| Insufficient evidence | Missing decisive data | Document gaps, add observability, schedule follow-up review |

Never use "insufficient evidence" as an excuse to ignore an ongoing risk. Targeted restrictions can still be applied while investigation continues.

## 9. Determining scope and containing impact

### 9.1. Count distinct units accurately

Report requests, operations, objects, tenants, and confirmed effects separately. For example, 500 requests might correspond to 20 operations and 3 erroneous payouts. A single number misleads readers about scale.

For money, separate:

- Confirmed erroneous value per currency.
- Value pending reconciliation.
- At-risk value sharing the same failure condition.
- Compensated or recovered value, with reconciliation references.

"Ran on the buggy version" defines at-risk scope, not proof that every transaction in that scope failed. Extend investigation backward from discovery time if the bug existed earlier; also inspect other code paths sharing the same mechanism.

### 9.2. Temporary containment must match the suspected root cause

| Measure | When useful | Limits to remember |
| --- | --- | --- |
| Pause execution of related effect type | Erroneous payouts or permission changes ongoing | Must handle pending commands and have a resumption plan |
| Route sensitive actions to manual approval | Need business verification before proceeding | Increases ops load; approvals must still bind properly |
| Restrict by actor or object | Evidence concentrated in specific scope | Does not replace fixing shared bugs |
| Serialize per object | Contention suspected on same object | Must cover every write path and every active instance |
| Rate limiting | Reduce traffic and effect velocity | Does not guarantee authorization, state machine, or monetary invariants |

Never delete logs or overwrite transactions to make metrics look normal again. For financial records, reversals/adjustments must follow business rules, reference the original transaction, and preserve audit trails.

## 10. From conclusions to abuse-case tests

Investigations yield lasting value only when the right mechanism is fixed and new behavior verified. Test cases should derive from the threatened invariant rather than merely replaying the alert's request count.

| Scenario | Outcome to verify |
| --- | --- |
| Two 700,000 commands against 1,000,000 limit concurrently | Refunded plus reserved never exceeds limit; both are not fully accepted |
| Two requests with same key and payload concurrently | One effective operation within contract; consistent status/result returned |
| Same key with different payload | Second payload does not execute; conflict returned per API contract |
| Different keys targeting same object | Each command still verifies authorization, state, and cumulative limit |
| Amount modified after approval | Request rejected or requires re-approval per policy |
| Object ID belonging to another tenant | Cannot read or write outside granted scope |
| Redelivering the same event | Consumer creates no extra business effects beyond commitment |
| Timeout after provider accepted command | Retries and reconciliation create no extra transaction; limit not prematurely released |
| Process crashes post-commit before HTTP response | Client can retrieve outcome without creating a new operation |
| Transaction conflict followed by retry | Authorization/approval checks preserved and no duplicate effect written |

To reproduce race conditions, use synchronization barriers in the test environment so two transactions hit the sensitive window together. Firing random concurrent requests may miss the bug and produce flaky tests. Transactions must genuinely use independent connections or processes matching the concurrency mode under test.

Do not inspect only HTTP status codes. Read committed state, ledger entries, reserved balances, and execution counts on the provider mock. An error HTTP response can still accompany a committed transaction if a crash happened afterward.

Alert fixes should also reflect findings: add invariant-violation signals, preserve correlation identifiers, reduce double counting, and expose observation gaps clearly. Never lower alert sensitivity or add actors to allowlists merely to make alerts disappear.

## 11. Conclusion record and closure criteria

A concise yet sufficient record should cover:

```text
Case ID:
Relevant business rule and policy version:
Investigation window, timezone, and precision limits:
Confirmed scope / remaining at-risk scope:
Impact summary, broken down by currency if applicable:
Timeline and evidence references:
Hypotheses tested, hypotheses ruled out:
Confirmed root cause and confidence level:
Remaining data gaps:
Containment measures, owner, and removal criteria:
Long-term fix and test results:
Reconciliation or compensation outcomes:
Post-fix monitoring and risk owner accepting any backlog:
```

Close an investigation when conclusions match evidence, ongoing impact is contained, fixes are verified across relevant scope, and remaining items have accountable owners. If root cause could not be determined, document that status, its reasons, and next steps; never mark "all safe" merely because no alert fired for a period.

Post-fix monitoring should include invariant violation counts, remaining reconciliation mismatches, useful alert rate, and linkage identifier completeness. A drop in alert counts is only meaningful while the pipeline still receives data and measurement remains enabled.

## 12. Self-check

**Can an HTTP 500 request be excluded from impact investigation?**

No. The transaction may have committed or the external provider may have executed before the error response was sent. Cross-check via operation and transaction references.

**Do two request IDs mean two refunds were issued?**

No. Two requests may be retries of the same command. Distinguish requests, operations, committed records, and external effects.

**If two commands used different keys, did idempotency break?**

Not necessarily. Same-key deduplication may be working properly; the bug may lie in the cumulative invariant or command-identification contract. Business rules must hold even across independent commands.

**If a user currently lacks permission, does that prove their earlier action was unauthorized?**

No. You need permissions, object relationships, and policy versions as of execution time, plus verification that code checked the right object.

**Are two close timestamps sufficient to conclude a race condition?**

No. They are only a clue to inspect. You need evidence of overlapping processing and read/write mechanics, or controlled tests confirming the failure condition.

**When can an alert be called a confirmed business violation?**

When you can cite the applicable invariant or rule, point to reliable evidence of violating state or effect, and state the scope and limitations of the conclusion. Determining intentional abuse is a separate question requiring matching evidence.
