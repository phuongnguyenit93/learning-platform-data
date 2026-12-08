# New workflow security checklist

## 1. Purpose and how to use it

This checklist is used when designing or extending a multi-step business workflow, such as refund approval, booking, quota allocation, subscription plan changes, or promotion redemption. In the **Security Checklists** chapter, the goal is to uncover execution paths that are syntactically valid yet violate business rules: skipping approval steps, tampering with prices, acting on another user's object, over-consuming resources, or sending duplicate side-effecting commands.

A secure workflow must be able to answer: **who can do what, on which object, from which state, with which data, and what evidence proves updates remain correct under retries or concurrency?** Requiring API login and only rendering UI buttons on the right step do not sufficiently answer these questions.

When applying the checklist, record for each item: scope, result, evidence, owner, and unresolved gaps. The following statuses can be used:

| Result | Meaning |
|---|---|
| `PASS` | Verified control evidence within the stated scope |
| `FAIL` | Observed a violating path or know a control is missing |
| `UNKNOWN` | Insufficient information or required checks have not been run |
| `N/A` | Not applicable, with justification based on the workflow model |

`UNKNOWN` must not be changed to `PASS` simply because no incident has been seen. `N/A` must not be used to skip a hard-to-test item. For example, a purely internal workflow might have no webhooks; a workflow with background jobs still needs permission and idempotency checks on that entry point.

The IDs in this document are internal illustrative checklist codes, not clause numbers of a standard. This is a guide for building and evaluating workflows; unchecked boxes are not audit results for a specific system. [OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) is a reference for invariants, server-determined values, explicit workflow states, and abuse-case testing.

## 2. Lock down scope, actors, and invariants before testing

### 2.1. Minimum workflow profile

| ID | Item to define | Minimum evidence |
|---|---|---|
| SCOPE-01 | Purpose, value, or resources allocated by the workflow | Description of a successful outcome and the impact if abused |
| SCOPE-02 | All entry points that can read or modify the workflow | List of APIs, batches, jobs, consumers, callbacks, admin tools, and related integration paths |
| SCOPE-03 | Actors and identity scope | Users, approvers, workers, partners; source of tenant and permissions for each |
| SCOPE-04 | Source of truth for critical data | Authoritative tables for price, funds, permissions, state, quota, expiration, and approval evidence |
| SCOPE-05 | Transaction boundaries and external effects | Diagram of reads/writes, messages sent, provider calls, and where data commits |
| SCOPE-06 | Invariants and who is accountable for explaining them | A list translatable into conditions and checks, rather than merely writing "business-valid" |

Do not inventory only user-facing screens. A legacy endpoint, admin button, or consumer writing state directly can become a bypass around the new API's controls.

### 2.2. Running example: refund approval

Suppose each refund request belongs to a tenant and an original transaction. A requester submits the request, another authorized person approves it, and a worker executes it with the provider. An illustrative set of invariants:

```text
actor is authorized for the exact tenant and refund
approver differs from requester
refund amount > 0 and matches original transaction currency
executed content matches approved content
refundedAmount + reservedAmount <= refundableAmount
each execution has a stable identifier, creating no duplicate refunds
only defined state transitions are permitted
```

`refundableAmount` is a server-determined value per system rules; do not default to whatever total the client sends. If there are multiple captures, fees, or adjustments, clearly define the denominator and calculation formula.

A sample state model:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit for approval
    DRAFT --> CANCELLED: Cancel
    SUBMITTED --> APPROVED: Approve and reserve funds
    SUBMITTED --> REJECTED: Reject
    SUBMITTED --> CANCELLED: Cancel
    APPROVED --> PROCESSING: Claim execution and write outbox
    PROCESSING --> SUCCEEDED: Confirm success
    PROCESSING --> FAILED: Confirm final failure
    PROCESSING --> RECONCILING: Uncertain outcome
    RECONCILING --> SUCCEEDED: Reconciliation succeeded
    RECONCILING --> FAILED: Reconciliation final failure
```

This is an illustrative model. `PROCESSING` means the system has persisted execution intent, possibly before any network call; `FAILED` is only used when external evidence allows concluding there is no remaining possibility of late success. `SUCCEEDED`, `FAILED`, `REJECTED`, and `CANCELLED` have no outgoing transitions in this model. If reopening, correction, or compensation is needed, design dedicated commands with explicit conditions and permissions.

## 3. Input data, pricing, and server-determined values checklist

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| DATA-01 | Are actor, tenant, and permission attributes taken from authenticated sources? | Altering corresponding headers/bodies cannot change scope illegally |
| DATA-02 | Are price, fees, discounts, quota, or maximum amounts looked up/recalculated on the server? | Sending fake values, stale values, or derived fields does not alter actual amounts/entitlements |
| DATA-03 | Does the DTO allowlist editable fields separately from the persistence entity? | Injecting `approvedBy`, `state`, `isAdmin`, `tenantId`, or sensitive fields does not bind unintentionally |
| DATA-04 | Are arithmetic and data combination conditions business-valid? | Negative numbers, zero, extreme values, overflow, mismatched currencies, sum mismatches, and rounding rules are handled explicitly |
| DATA-05 | Are related IDs checked for valid relationships to each other? | Refund belongs to payment, payment belongs to tenant; two valid but unrelated IDs cannot be paired arbitrarily |
| DATA-06 | Is data changing after display time handled? | When price, limit, or source state changes, the command is recalculated, reconfirmed, or rejected per contract |
| DATA-07 | Are size and element count limits enforced before processing? | Batches, recipient lists, and text fields cannot cause unbounded writes/reservations or uncontrolled resource consumption |

Do not test only malformed values. An amount of `1` is still a valid integer yet wrong if the request was approved for different content; an existing `paymentId` is still wrong if it belongs to another tenant.

For money, specify units, value domains, currency, and rounding rules. Do not assume every currency has two decimal places. With integers in minor units, check for overflow; with decimals, control scale and appropriate arithmetic operations. The exact same rules must be used across validation, storage, and execution.

An approval command payload should carry only intent and required concurrency conditions:

```json
{
  "refundId": "refund-123",
  "expectedVersion": 7
}
```

The amount to execute, tenant, approver, and target state are retrieved or derived by the server from verified data. A small payload does not by itself prove safety; evidence still requires showing that added or modified fields cannot bypass controls.

## 4. State machine and approval checklist

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| FLOW-01 | Is there a source/command/target transition table with guards for each edge? | Every undeclared state/command pair is rejected by the server |
| FLOW-02 | Can the final step be called directly while skipping required steps? | Calling the execution endpoint while draft/unapproved creates no intent or external side effect |
| FLOW-03 | Are out-of-order calls, repeated steps, and stale versions controlled? | Out-of-order commands or stale versions do not overwrite existing results |
| FLOW-04 | Are requester/approver separation and approver count rules clear? | Self-approval is blocked; when multiple approvers are required, only eligible and policy-distinct identities count |
| FLOW-05 | Is approval bound to specific content and version? | Changing amount, recipient, or critical data invalidates approval or requires an amendment with its own flow |
| FLOW-06 | Are approval expiration, challenges, and expiry conditions checked at execution time? | Expired cases, token reuse, or transferring a challenge to another transaction are rejected by design |
| FLOW-07 | Do cancel, reject, and terminal actions have clear semantics? | An already-sent effect is not canceled as if it never happened; terminal states are not reopened via arbitrary updates |
| FLOW-08 | Do callbacks, timers, and admin tools use the same transition contract? | No direct state-writing path bypasses the main service's guards |

For example, counting two approval records does not necessarily prove two valid approvers. You must prevent one actor from submitting the same decision twice, check delegation scope, and define whether "two people" means two accounts or two independent human principals per policy. If identity or authority changes while waiting, you must know when validity is re-verified.

When a significant change occurs after approval, do not leave state as `APPROVED` just because the status column did not change. You can lock content upon submission or bind approval to `contentRevision`; both the edit path and the execution path must enforce that rule.

[OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) describes preventing step-skipping, protecting transaction data, and checking authorization at the point of execution. Mechanisms such as OTP/challenges, if used, must also be bound to the exact operation and content; verifying only that the user recently authenticated does not prove they approved the current transaction.

## 5. Object-level authorization across all entry points checklist

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| AUTH-01 | Does every command check permission on the exact object rather than only login/role? | Same role but different owner or assigned scope is still blocked |
| AUTH-02 | Is tenant scoped in queries and data links? | Changing resource ID, nested ID, and tenant cannot read/modify out-of-scope data |
| AUTH-03 | Are permissions for viewing results, history, exports, and job statuses checked separately? | Job ID, correlation ID, or idempotency key cannot become a way to read someone else's results |
| AUTH-04 | Are sensitive functions protected at the service layer or true boundary used by all callers? | Calling secondary APIs, batches, consumers, or admin tools cannot bypass primary path controls |
| AUTH-05 | Do workers and integrations have clear identity, permissions, and scope? | Messages cannot self-assert privileged roles; payloads are cross-checked against server data |
| AUTH-06 | Are permission revocation, caching policies, and queued jobs defined? | Losing permission before execution produces outcomes per documented policy, not permissions from when the screen opened |
| AUTH-07 | Do denial responses avoid leaking unnecessary information? | Errors, timing, batch results, or lookup endpoints do not disclose sensitive data outside contract |

An unpredictable UUID is not an authorization control. An abuser can obtain IDs from logs, history, shared URLs, or a legitimate read API. [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) focuses on verifying whether the actor is permitted to perform the action on the object referenced by the ID.

In Java/Spring applications, evidence must pass through beans/proxies and real call paths if relying on method security. A unit test instantiating a service with `new` may only test the method body, missing framework-attached protections. Also verify whether background jobs or internal calls pass through that boundary.

## 6. Transaction, invariants, and concurrent updates checklist

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| TX-01 | Are critical checks and updates contained within an appropriate atomic operation? | Two concurrent commands cannot both pass a condition allowed to be consumed only once |
| TX-02 | Are source state and version checked on write? | Conditional updates or optimistic locking block lost updates; the app checks affected row counts / conflict outcomes |
| TX-03 | Are shared resources across multiple objects protected? | Multiple refunds on the same payment, multiple bookings on the same quota, or multiple uses of the same promo cannot exceed the total |
| TX-04 | Do data items requiring consistency commit/roll back together? | State, reservations, committed-success history, outbox, and idempotency results do not exist out of sync when errors are injected mid-step |
| TX-05 | Are isolation level, lock order, and retry strategy explicit? | Tested against target database with separate connections; deadlocks/serialization failures handled without duplicating external effects |
| TX-06 | Do storage constraints reinforce key invariants? | `NOT NULL`, foreign keys, unique keys, and value bounds are tested with violating data cases |
| TX-07 | Does batch processing define all-or-nothing vs. partial results? | Permissions, quotas, idempotency, and rollbacks match published scope; no overall success reported when parts failed |

Some questions cannot be answered merely by seeing `@Transactional`. You need to know which steps the transaction actually wraps, where external side effects occur, and what data can change after the check. Raising isolation does not let you skip error checking or retry arbitrarily.

In PostgreSQL, `READ COMMITTED` does not guarantee that all read-then-write sequences yield serializable outcomes. An `UPDATE` on a target row re-evaluates its predicate upon concurrent updates, but that does not automatically protect an aggregate invariant across different rows. See [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Example: a payment allows refunding at most 1,000,000 VND, and two different refunds each request 700,000 VND. Per-refund locks/versions may both be valid, yet the total exceeds the limit. TX-03 evidence must inspect the shared resource, such as a payment limit row updated conditionally, an appropriate lock, or a proven equivalent mechanism.

Do not use a `CHECK` constraint implicitly depending on other rows and assume the total is protected. [PostgreSQL Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html) notes the limitations of `CHECK` for data outside the row being checked. When using total counters, every increment/decrement path must synchronize with relevant transitions and have a way to detect drift.

A **pseudocode** flow can serve as a responsibility cross-reference map:

```text
authenticate and derive trusted context

begin transaction
    load scoped resources with a consistent concurrency protocol
    check object access and permission to read a stored command result
    inspect or claim idempotency key atomically
    if this command already committed:
        return its result according to current access policy

    check source state, version, approval and unchanged approved content
    check amount/currency and reserve shared budget atomically
    apply conditional transition; require the expected update outcome
    write committed-success history and any outbox intent
    store command result
commit
```

This is not complete implementation code. If any step fails, changes within the transaction must roll back. Lock ordering and key claiming must be consistent across all write paths; never hold locks across slow provider calls.

## 7. Idempotency, replay, and command outcomes checklist

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| IDEM-01 | Are side-effecting commands listed and assigned stable identifiers? | Create, approve, execute, cancel, callback, and worker actions are distinguished by actual side effect |
| IDEM-02 | Does idempotency key scoping prevent collisions and result leakage? | Keys are bound to tenant/actor/resource/operation per contract; permissions are checked before returning stored results |
| IDEM-03 | Is the same key with a different payload detected? | Normalized fingerprint mismatch of meaningful data is rejected rather than silently returning old results |
| IDEM-04 | Are two concurrent requests with the same key handled atomically? | Unique constraint or equivalent ensures at most one effective side effect; pending/conflict/replay outcomes are clear |
| IDEM-05 | Are idempotency results consistent with business commit? | Lost response after commit still returns the result without re-executing |
| IDEM-06 | Can key expiration or key rotation bypass invariants? | State machine and business locks still block improper reuse of the same resource; does not rely solely on key cache |
| IDEM-07 | Do retries to external systems preserve the same execution identifier? | Worker restarts or rollouts still recognize the same execution rather than generating a new key per time or attempt |

Idempotency does not mean all identical requests return HTTP 200. The contract must state how in-flight commands, mismatched payloads, or inconclusive failures are returned. Keys also do not grant permissions; someone knowing another user's key must not be able to read sensitive results.

Distinguish three identifiers: **command key** to identify repeated commands, **execution ID** to identify a business effect attempt, and **event ID** to identify a notification. Deduplicating event IDs does not ensure two notifications with different IDs do not describe the same side effect. Conversely, an actor rotating command keys must not create extra refunds when state and limits disallow it.

When handling retries, do not block every request simply because state changed and conclude idempotency is complete. The first request may have committed while the response was lost; return the stored command outcome under current permissions rather than evaluating it as a brand-new command.

## 8. External integrations, callbacks, and recovery checklist

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| EXT-01 | Is internal commit distinguished from success in the external system? | Status/response does not claim funds were refunded merely because outbox was written or request was sent |
| EXT-02 | Is divergence between database writes and message publishing handled? | Outbox or equivalent preserves intent if process stops after commit; consumers tolerate duplicate delivery |
| EXT-03 | Are timeouts treated as uncertain outcomes when appropriate? | Limits are not released and new executions are not created if external effects may have occurred |
| EXT-04 | Do callbacks verify origin and prevent replay per protocol? | Signatures/tokens, timestamps, and payloads are verified per provider contract, not trusted merely because the right URL was called |
| EXT-05 | Do callbacks match account, transaction, amount, and currency? | A real event belonging to another merchant/refund does not alter the current object |
| EXT-06 | Are duplicate, out-of-order, and conflicting callbacks handled? | No double financial recording, no backward transition from terminal states; conflicts enter reconciliation |
| EXT-07 | Is there recovery for interrupted jobs and unknown outcomes? | Identifiers, state, reservations, and lookup procedures are sufficient to resume after a crash |
| EXT-08 | Do recovery/compensation actions have dedicated permissions and audits? | State columns are not edited arbitrarily, nor are entire queues replayed just to clear dashboard errors |

A valuable failure injection test is having a simulated provider record the side effect, drop the response, and then terminate the worker. The system must recognize the previous execution and query or retry safely per protocol; it must not treat un-updated local state as proof that the external action did not occur.

Even valid webhooks are not guaranteed to be delivered once or in order. [Stripe Webhooks](https://docs.stripe.com/webhooks) is an example of provider documentation covering signature verification and handling duplicate/out-of-order events. For other providers, check the actual contract; do not assume identical semantics or identical ways to confirm final failure.

Recording `FAILED` must match the business definition. If the outcome could still succeed late, retain an uncertain state such as `RECONCILING` and continue holding related funds per policy. Backlog scheduling and recovery authorization are part of a new workflow's design, not merely operational afterthoughts.

## 9. Abuse of legitimate workflows and resource limits checklist

An authorized person can repeat a completely well-ordered workflow to cause harm: holding reservations and abandoning them, creating many small requests to evade approval thresholds, redeeming promos across multiple accounts, or flooding manual approval steps. This is not necessarily an authentication bug or an invalid transition.

[OWASP API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/) highlights the risk when sensitive business flows are automated or overused without business-specific controls.

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| ABUSE-01 | Are attacker gains identified even when following the valid workflow? | List of granted value, held resources, and how damage can accumulate |
| ABUSE-02 | Are quotas and rate limits scoped to the right actor? | Limits scoped by account/tenant/resource or appropriate boundary, not solely mutable or shared IPs |
| ABUSE-03 | Is transaction splitting to bypass thresholds detected? | Aggregation over justified business windows/scopes, concurrency-protected when acting as a hard limit |
| ABUSE-04 | Do reservations and in-progress flows have lifecycle limits? | Expiry/cancellation releases exact resources; funds with unknown external effects are not released prematurely |
| ABUSE-05 | Do limits and expensive tasks hold across multiple instances? | Quotas cannot be bypassed by switching nodes or hitting multiple entry points in parallel |
| ABUSE-06 | Can blocking mechanisms be weaponized against others? | Accounts/resources cannot be arbitrarily locked based solely on attacker-submitted data; recovery paths exist |

Rate limits support abuse control; they do not replace object authorization, state machines, or money invariants. A single request can still be unauthorized; conversely, thousands of authorized requests can still create business risks requiring separate controls.

## 10. Audit trails, discrepancy detection, and operational actions checklist

Preventing violations and having evidence to explain a decision are two related needs. When a refund is processed twice or a reservation is not released, operations must be able to link actor, command, approved version, execution attempt, and external result. A log line saying only "request succeeded" is insufficient.

| ID | Verification question | Evidence to mark pass |
|---|---|---|
| OBS-01 | Is every critical decision and state transition traceable? | Records include tenant, resource ID, command type, actor or worker, before/after state, revision, and appropriate outcome |
| OBS-02 | Are intent, rejection, commit, and external effect distinguished? | Do not log "refunded" before confirmation; failed traces are not mistaken for committed business history |
| OBS-03 | Can commands, executions, and events be linked across components? | Looking up a refund reveals outbox records, send attempts, callbacks, and reconciliation outcomes for that exact execution |
| OBS-04 | Are audit data and lookup tools protected? | Read/edit/delete permissions, retention, and stewardship are defined; tokens, secrets, and unnecessary sensitive data are omitted from logs |
| OBS-05 | Are business-meaningful violations or stuck states detected? | Indicators exist for total amount breaches, approval revision mismatches, processing delays, orphaned reservations, and conflicting outcomes |
| OBS-06 | Do operators have safe recovery commands and clear ownership? | Runbooks specify conditions, permissions, evidence to inspect, and how to resume the exact execution; actions are audited |

Specific fields depend on the system. If idempotency keys or correlation IDs contain sensitive information, use internal lookup identifiers or appropriately sanitized representations. Do not store entire requests just to have "enough evidence"; stored fields should serve investigation needs and data policies.

Committed state transition history should be consistent with business data, such as being written in the same transaction or having durable intent persisted with the commit. Logs of rejected requests are a different kind of evidence: they can be saved even when the business transaction rolls back, but they must clearly record the rejection outcome. If the audit sink is unavailable, the workflow needs defined behavior; for actions requiring mandatory auditing, it must not silently proceed as if an adequate trail existed.

A useful alert needs context and a next step. For example, "execution in `RECONCILING` beyond internal reconciliation window" accompanied by identifiers and lookup paths is more useful than total HTTP error counts. Thresholds must depend on transaction characteristics and provider contracts; there is no single universal threshold for every workflow. Endpoints exposing metrics, audit logs, or reconciliation status also require access controls.

## 11. Logic attack test checklist

### 11.1. Turn each invariant into an observable outcome

Each test must state initial state, actor, payload, interleaved operation or injected fault, and the invariant that must hold at the end. Outcomes must include persistent data and relevant external side effects. Checking only a `403` or `409` response does not prove an outbox entry or reservation was not created before returning the error.

| ID | Test scenario | Outcome to prove |
|---|---|---|
| TEST-01 | Call execute directly when refund is in `DRAFT` or `SUBMITTED` | Does not move to processing, emit refund intent, or call provider |
| TEST-02 | Swap refund ID, payment ID, or tenant to an out-of-scope object | No out-of-scope read/write; does not return idempotency results containing that object's data |
| TEST-03 | Requester self-approves, or one actor submits their decision multiple times | Separation of duties / approver count cannot be satisfied by repeating requests |
| TEST-04 | Modify amount, currency, recipient, or revision after approval | Prior approval cannot authorize execution of the new content |
| TEST-05 | Inject privileged or derived fields into payload | State, price, tenant, approver, or permissions cannot be illegally set; server data determines outcomes |
| TEST-06 | Two approval commands for two refunds race for the same payment limit | Total refunded plus reserved does not exceed limit and no approval exists without a corresponding reservation |
| TEST-07 | Two concurrent requests with the same key and content | At most one business effect; duplicate responses follow pending/conflict/replay contract |
| TEST-08 | Reuse key with different payload, or rotate keys to repeat effect | Different payload is not accepted as old command; new key still obeys invariants, permissions, and state machine |
| TEST-09 | Lose response after commit and resend exact command | Stored result returned/queried per current permissions without creating a new execution or reservation |
| TEST-10 | Kill process mid-flight and restart worker | Committed intent is not lost, no new execution is created for the same intent, and external effects do not duplicate |
| TEST-11 | Authentic callbacks that are duplicate, out-of-order, wrong merchant, or wrong amount | Only matching, permitted outcomes alter the workflow; anomalies never record false funds |
| TEST-12 | Revoke permissions, expire approval, or change policy while command waits | Decision at execution time follows stated policy; no semantically stale permission cache or snapshot |
| TEST-13 | Invoke same functionality via legacy API, batch, job, and admin tool | Every entry point enforces corresponding invariants, including authorization and concurrency controls |
| TEST-14 | Split requests or hold many unfinished workflows | Cumulative limits and reservation lifecycles hold; thresholds cannot be bypassed across nodes or paths |

For rejected tests, security logs or audit records of the attempt may still be written by design. What must be proven is the absence of **unauthorized business changes** and out-of-contract external effects, rather than requiring zero records of any kind to be written.

### 11.2. Example concurrency test on shared funds

Prepare a payment in tenant T with `refundableAmount = 1,000,000`, `refundedAmount = 0`, `reservedAmount = 0`. Create R1 and R2, each for 700,000 in the same currency, both in `SUBMITTED`. The approving actor must have permission on both and differ from the requester. Both commands use distinct command keys to test the money invariant rather than inadvertently testing single-command deduplication.

```text
connection A: prepare to approve R1, amount = 700,000
connection B: prepare to approve R2, amount = 700,000

synchronize so both commands contend for the same payment resource
execute and wait for both commands to finish per retry contract

expectations when no other changes occur:
    only one refund becomes APPROVED and reserves 700,000
    the other refund is not approved since only 300,000 remains
    refundedAmount + reservedAmount = 700,000 <= 1,000,000
    no committed approval history exists without its corresponding reservation
```

The concrete mechanism may be conditional updates, locks, or suitable isolation. With `SERIALIZABLE`, one run may hit a serialization error; the application must handle that error per contract, and retries must still stay within the limit. Do not merely catch an exception and mark the test passed while ignoring the final state.

Starting two tasks close together does not guarantee contention at the critical point. Coordinate timing with a barrier or controlled test hook, using separate transactions/connections and the target database. Avoid relying on fixed sleeps as sole evidence. If the whole test is wrapped in one shared transaction or uses a fake repository lacking real concurrency semantics, the result does not prove the invariant in production.

### 11.3. Example lost outcome when external effect already occurred

Continue with an approved refund holding a reservation. The execute command creates execution E1 and an outbox entry in an internal transaction. A simulated provider receives E1, succeeds in refunding, and drops the response; then the worker is killed.

Outcomes to observe across the full recovery:

1. After timeout, the system does not conclude "not refunded" solely from the network error and does not release the reservation while outcome is unknown.
2. Restarted worker recognizes E1; queries or retries per provider contract with the stable identifier. If the external side does not support safe retries, transition to reconciliation rather than creating another refund attempt.
3. Upon verifying valid success evidence, transition to `SUCCEEDED`, decrease reservation, and increase refunded total in the same consistent internal update.
4. Resent success callbacks do not increment `refundedAmount` again. Conflicting callbacks arriving later do not arbitrarily reverse the outcome; they trigger investigation/reconciliation per policy.

For confirmed final failure, separately test the transition to `FAILED` and releasing the reservation exactly once. "No callback received" does not by itself provide evidence of final failure.

### 11.4. Layering test evidence

| Layer | Suitable for proving | Limitations to document |
|---|---|---|
| Pure domain tests | Guards, money math, allowed states and revisions | Does not prove security proxies, commits, locks, or DB contention |
| Application + DB integration tests | Permissions on real call paths, constraints, transactions, idempotency, and contention | Insufficient to infer provider-side semantics |
| External integration + fault tests | Behavior on timeouts, retries, callbacks, process crashes, and reconciliation | Simulators must reflect real contract edge cases |

Do not use code coverage percentage as a substitute for TEST-01 through TEST-14. A service may execute every line yet never be tested with an actor from another tenant, two competing connections, or a lost response after commit. Important tests should tag invariant/checklist IDs in test names or fixtures so they can be located when the workflow evolves.

## 12. Application profile template for a new workflow

A checklist is a tool for evidence-based decisions. To use it operationally, consolidate information for **one specific workflow and version** into a short profile; do not check off an entire product after testing only one path.

```text
Workflow / version:
Purpose and abusable resources:
Business / technical / operational owners:
In-scope actors, tenants, and entry points:
State machine and guard table:
Invariants to uphold:
Trusted data sources and how approval binds to content:
Shared resources / concurrency protocol:
Command key / execution ID / event ID:
Commit / outbox / external system boundary:
Timeout / reconciliation / compensation policy:
Application version, schema, and config used as evidence:
Limitations or items lacking evidence:
```

Each evidence row can use the following structure:

| ID | Scenario / scope | Result | Evidence | Owner and next action |
|---|---|---|---|---|
| TX-03 / TEST-06 | Two refunds race for one payment's limit | `UNKNOWN` | Not run yet; need two-connection trace, state, and post-commit totals | DB owner; add concurrency test |
| FLOW-05 / TEST-04 | Modify critical content after approval | `UNKNOWN` | Edit path and execution path not yet cross-checked | Domain owner; specify revision/guard |
| EXT-03 / TEST-10 | Lost response after external execution | `UNKNOWN` | No E1 recovery and reconciliation trace yet | Integration owner; prepare failure injection |

The rows above are **examples of an evidence collection plan**, not test results for an existing system. In a real profile, record links to tests, sanitized traces, query results, or design descriptions matching the scope to be proven. For items requiring runtime behavior, pointing to a code snippet does not substitute for execution evidence.

If using `N/A`, justify it from the model. For example, "No provider calls, callbacks, or external messages; all effects occur inside a single DB transaction" may make some EXT items inapplicable, but it does not eliminate TX, AUTH, or IDEM. If a message-sending worker is added later, reopen the related items.

### 12.1. Walking through the checklist during development

1. **Before writing endpoints:** lock down actors, invariants, state machine, permissions, and entry points. An arrow saying "execute after approval" must be expressed as guards and the data those guards trust.
2. **When designing storage and integrations:** pinpoint where invariants hold under concurrency, idempotency scope, and how to distinguish unsent/sent/unknown outcome. Use TX, IDEM, and EXT to spot gaps between commits and external side effects.
3. **Once implementation exists:** gather DATA, FLOW, AUTH evidence and matching TEST cases along the real call paths. Execute contention and lost-outcome cases per the designed contract.
4. **Before going live:** identify who resolves stuck jobs, lookup/audit capabilities, and pause or recovery conditions. Core invariant items remaining `FAIL` or `UNKNOWN` must be explicitly resolved in the team's decision process.
5. **When modifying the workflow:** reopen rows affected by new states, new call paths, schema changes, policies, providers, retry configs, or key retention periods. Prior version evidence does not automatically carry over to the new version.

A feature flag can assist rollout control, though it does not automatically handle in-flight work. You must know how callbacks, workers, and reconciliation for already-sent executions proceed when new request creation is toggled off. Likewise, rolling back to an older application version must consider whether that version properly reads new states or schemas, avoiding guard-bypass windows during transitions.

### 12.2. Per-command application matrix

A workflow has multiple commands with distinct permissions and effects. Use a matrix to connect the state model to checklist IDs, then gather evidence for each row. The table below applies to the article's refund model; it describes design requirements, not results for any specific system.

| Command or processing path | Permission, state, and data conditions | Changes or effects to control | Checklist items to cross-check |
|---|---|---|---|
| Submit for approval | Authorized on refund and payment in same tenant; refund is `DRAFT`; content validated with defined revision | Transition to `SUBMITTED` with submitted content; client cannot set approver or target state | DATA-03, DATA-05, FLOW-01, FLOW-05, AUTH-01 |
| Approve | Authorized actor, different from requester; refund is `SUBMITTED`; revision matches; amount and currency from authoritative source | Record approval decision and reserve payment limit in an appropriate transaction; two refunds cannot both consume remaining funds | FLOW-04, FLOW-05, TX-01, TX-03, TEST-06 |
| Execute | Permitted executor; refund is `APPROVED`; content and approval evidence satisfy contract at execution point | Claim stable execution ID, transition to `PROCESSING`, write outbox in same commit; send externally per that execution's retry protocol | AUTH-04, FLOW-06, TX-04, IDEM-05, IDEM-07, EXT-02 |
| Cancel pre-approval | Actor authorized to cancel that object; state is `DRAFT` or `SUBMITTED` per chosen model | Conditional transition to `CANCELLED` so racing with approve cannot yield conflicting outcomes; never use on sent executions | FLOW-07, AUTH-01, TX-02, IDEM-06, TEST-13 |
| Record provider result | Verified result source; merchant, refund, execution, amount, and currency match; transition valid for current state | On final result, update state, reservation, and refunded total consistently; duplicate events do not double-record; conflicts go to reconciliation | EXT-04, EXT-05, EXT-06, TX-04, OBS-03, TEST-11 |

For each row, add at least one denied path and one duplicate or concurrency scenario as appropriate. For example, testing cancel racing with approve must inspect post-commit state, approval decision, and reservation: if cancel wins, there must be no active approval or new reservation; if approve wins, cancel must no longer satisfy the source state. Replay outcomes for a completed command follow the idempotency contract after read-permission checks.

Evidence scope must also document call paths. The fact that the API approve command preserves invariants does not prove an admin job invoking the same logic preserves them; either point to the shared enforcement boundary or supply separate evidence for that path. Whenever a command or state is added, update the matrix along with related checklist items and test cases.

## 13. Common premature conclusions when using the checklist

| Premature conclusion | Why evidence is insufficient | What else to verify |
|---|---|---|
| "Logged in and has approver role" | Role alone does not show permission for the specific refund, tenant, and content | AUTH-01, AUTH-02, FLOW-04, and FLOW-05 |
| "Execute button only appears after approval" | Client cannot dictate which commands the server allows | FLOW-01, FLOW-02, and all entry points |
| "Service already has a transaction" | Total amount invariant may span beyond the locked row; external effects do not roll back with DB | TX-03, TX-05, EXT-01, and EXT-03 |
| "Key is stored in cache" | Cache can expire, two requests can claim a key simultaneously, or actor can swap keys | IDEM-04, IDEM-05, IDEM-06, and business invariants |
| "Provider timed out so retry from scratch" | Timeout does not confirm whether the effect occurred or not | Stable execution ID, uncertain state, and reconciliation |
| "All tests are green" | Test suite may cover only happy paths or use a mock DB incapable of real contention | Scope of TEST-01 to TEST-14 and limits of each evidence layer |

The desired outcome after applying the checklist is an explainable, verifiable workflow model: every accepted command has a valid actor, in-scope object, trusted content, valid state transition, and invariant-preserving update. When commands are repeated, run concurrently, or lose outcomes across systems, identifiers, transactions, and recovery workflows must still pinpoint the single permitted business effect.
