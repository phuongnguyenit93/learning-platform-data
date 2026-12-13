# Before and after values in business auditing

## 1. Objectives and scope

**Before and after values** are values describing the state of data immediately before and after a well-defined business change. When captured accurately, they help answer: which object changed, which field changed, from what value to what value, who performed it, and which decision governed the change.

In the **Auditability** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, the goal goes beyond finding a log line containing the word "success." Sufficient evidence is needed to detect and explain price edits, permission changes, operations on out-of-scope objects, bypassed approvals, or replayed old requests.

This lesson focuses on how to select, capture, and protect before/after values. Audit records the outcome of business controls; it does not replace object-level permission checks, business invariants, state machines, transactions, or idempotency.

After this lesson, you should be able to:

- Distinguish client-requested data from data actually accepted and committed by the system.
- Choose snapshots or deltas appropriate to investigative questions.
- Preserve accurate meanings for null, absent fields, monetary amounts, collections, and redacted data.
- Capture consistent before/after values under concurrent updates, retries, or rollbacks.
- Explain a change in relation to actor, revision, policy, and business state.
- Design tests so audits never assert an unoccurred change or leak secrets.

## 2. Before and after relative to which event?

### 2.1. Business boundaries must be defined

Suppose a customer changes the quantity of a line item in a draft order from 2 to 3. For an accepted command, a before/after set might describe:

```text
Object: order-731, tenant-demo
Command: CHANGE_DRAFT_ITEM_QUANTITY
Previous revision: 41
New revision: 42

items[item-5].quantity: 2 -> 3
total_amount: 240000 VND -> 360000 VND
```

The example assumes the order has a single line item at a unit price of 120000 VND, with no taxes, fees, or discounts. Unit prices are determined by the server according to order rules; the client must not send a total amount for the system to trust as true.

"Before" is the authoritative state used as input to the transition at revision 41. "After" is the state saved by that transition at revision 42. It is neither the state when the user opened the page minutes earlier nor the latest state re-read later when the logging system collects records.

### 2.2. Separating requested, expected, and applied data

| Data type | Meaning | Can it be called an applied result? |
| --- | --- | --- |
| Client-sent value | Caller's intent or declared data | No; may be spoofed or invalid |
| Expected value | Computed result prior to transaction completion | No; may still be rejected or rolled back |
| Committed state | Durable change at the defined data boundary | Yes, within that exact scope |
| State at receiving system | Result recorded by a consumer or external service | Only when corresponding evidence exists from the receiving system |
| Current state during investigation | State that may have undergone subsequent changes | Must not replace the after state of a historical event |

A request sending `role=ADMIN` does not mean the role has changed to admin. An internal event recording "refund requested" does not mean the provider has issued the refund. Audit must record the exact decision layer and outcome it observes.

### 2.3. Do not use the client as the source for before

A client can send both `oldPrice` and `newPrice`. Never use that `oldPrice` as evidence of the prior state: the caller may tamper with it, the data may be stale, or it may belong to another object.

Clients may send `expected_revision` for conflict checking. The server must still read or compare against authoritative state. Expected revision is a command condition, not a trusted snapshot.

## 3. Selecting the scope of data to record

### 3.1. Full snapshots and deltas serve different goals

A **snapshot** records selected state at a point in time. A **delta** records only differences between two states within the monitored scope.

| Recording approach | Benefit | What must be handled |
| --- | --- | --- |
| Before/after snapshot of whole object | Easy to inspect context if object is small | Easily captures secrets, excess data, or out-of-scope data |
| Delta by business field list | Highlights key changes, smaller volume | Must know how to interpret paths, data types, and context |
| Delta combined with selective context | Balances explainability and data volume | Needs clear rules for changed fields vs. context fields |
| Text-only description | Convenient for quick human reading | Hard to reconcile automatically; may omit values or mislead |

There is no requirement to serialize the entire entity. For the quantity-change problem, the delta can record quantity and total amount, alongside order state, currency, and policy version as context.

### 3.2. Use an allowlist of recordable fields

Build a dedicated audit model with business-meaningful fields. For each field, specify:

- When changes to it must be recorded.
- Its data type and comparison method.
- Visibility level: clear, redacted, or controlled repository reference.
- Who may read it and its retention period per policy.
- Whether the field is input data, derived data, or context.

Do not use reflection or default serializers to dump every entity property into logs. When a developer adds a secret field to an entity, that approach can cause secrets to appear in audit logs automatically without any design decision.

The field list must also be maintained when the business model evolves. A new field like `approval_owner` must not vanish from evidence simply because an old mapper does not know about it.

### 3.3. Record important derived changes as well

Changing quantity can change the total amount. Changing a proposed amount can invalidate an old approval. Changing an owner can alter access permissions.

Recording only fields sent by the client misses consequences computed by the server. Capture derived changes significant to invariants while clearly distinguishing them from the directly requested edits.

Conversely, avoid turning irrelevant differences, such as cache refresh timestamps, into business order changes.

## 4. Example before/after event structure

### 4.1. Accepted quantity change event

The following example uses selective deltas. All IDs are illustrative; field names and schema versions are defined by the system.

```json
{
  "schema_version": 1,
  "event_id": "audit-event-904",
  "event_type": "ORDER_QUANTITY_CHANGED",
  "outcome": "APPLIED",
  "tenant_id": "tenant-demo",
  "aggregate": {
    "type": "ORDER",
    "id": "order-731",
    "previous_revision": 41,
    "new_revision": 42
  },
  "actor": {
    "actor_ref": "customer-82",
    "binding_method": "AUTHENTICATED_ACCOUNT"
  },
  "command_id": "command-772",
  "correlation_ref": "flow-218",
  "source": "order-service",
  "policy_ref": "draft-order-quantity-policy@3",
  "recorded_at": "2026-10-05T09:00:00.120Z",
  "context": {
    "order_state": "DRAFT",
    "currency": "VND",
    "pricing_revision": "price-7"
  },
  "changes": [
    {
      "path": "items[item-5].quantity",
      "value_type": "integer",
      "before": 2,
      "after": 3
    },
    {
      "path": "total_amount",
      "value_type": "decimal",
      "before": "240000",
      "after": "360000"
    }
  ]
}
```

`APPLIED` describes the order change within the source transaction. It does not mean the order has been paid, inventory has been reserved, or all consumers have finished updating.

The event is created by the server from verified state. Never accept a full audit object sent by the client and treat actor, revision, and outcome fields as trusted evidence.

### 4.2. Identifiers serve distinct roles

- `event_id` identifies the event to detect duplicate deliveries.
- `command_id` links attempts belonging to one business command.
- `correlation_ref` links a flow that may span multiple commands.
- Object ID together with tenant identifies the modified data scope.
- Revision indicates the position of the change in the object's history.

Do not use a shared correlation ID to conclude all changes belong to the same transaction. Nor treat knowing a hard-to-guess ID as permission to view audit events.

### 4.3. Actor source must be explicit

Actor must come from verified authentication context or service identity. If a staff member acts on behalf of a customer, record the operator and effective subject separately, with a delegation reference where needed.

Do not record every action as `system` merely because it passes through the backend. For background tasks, both the executing worker identity and the initiating command/actor may be needed. This information does not prove valid permission by itself; it helps cross-check the authorization decision that occurred.

Do not include access tokens, session cookies, or idempotency keys containing private data as identifiers in events. An internal reference designed for auditing can be used instead.

## 5. Preserving accurate value semantics

### 5.1. Null, absent field, and unknown are three different things

In partial updates, an omitted field may mean keep unchanged; a field present with null may mean clear the value, if the contract allows. Do not automatically map both to the same action.

For evidence, also distinguish omitting data due to policy from data genuinely not existing.

| Situation | Meaning to preserve |
| --- | --- |
| Field absent from object | Did not exist per the model at that time |
| Field has value null | Existed but held no value per the field's convention |
| Field absent from request | Usually no edit requested, depending on update contract |
| Value redacted in audit | Data existed, but the reader is not permitted to see its content |
| Historical value could not be collected | Insufficient evidence; must not fill in null automatically |

If the audit must represent these cases, an explicit envelope can be used:

```text
before:
    presence = VALUE
    disclosure = REDACTED
after:
    presence = NULL
    disclosure = CLEAR
changed = true
change_kind = CLEARED
```

These labels are illustrative conventions. The system must define their meanings in the schema, including `UNKNOWN` for incomplete historical data if needed. Never let readers mistake a redacted field for an actual null value. Here `CLEARED` means removing the value while retaining the field as null; deleting the field entirely must represent a separate absent state.

### 5.2. Currency, precision, and units

Monetary amounts must be accompanied by clear currency or units. In the order example, `240000` and `360000` are exact decimal values in VND; do not use floating-point numbers to compute monetary differences.

Canonical decimal strings or integers in defined minor units may be used. Rounding, scale, and interpretation must be consistent. Never change from VND units to thousand-VND units while keeping the same field name and schema.

If currency changes, record the currency change itself and how corresponding values were determined. A difference between `100 USD` and `100 VND` cannot be explained if both numeric strings are simply `100`.

### 5.3. Compare according to field semantics

A permission set may need order-independent comparison. An approval-steps list may depend on order. Name strings might normalize whitespace; case-sensitive codes must not silently alter comparison rules.

For permission sets, `added` and `removed` deltas often highlight grants or revocations clearly. For order line items, paths should use stable line IDs rather than only array indexes: deleting the first element must not make every subsequent line appear to change products.

Do not compute diffs simply from two arbitrary JSON strings. Property order or numeric representation can introduce spurious differences, while overly aggressive normalization can hide business differences.

### 5.4. Distinguish unchanged from redacted changes

Two different email addresses can both display as `***@example.test`. Redacting before comparing can cause the system to falsely conclude no change occurred.

Determine changes from data allowed within the business processing domain, then apply display rules. Audit can record `changed=true`, change kind, and a protected evidence reference, even if the before/after display values look identical.

Field names, change types, and the fact that a value exists can also be sensitive. Policy must govern metadata, not only the content inside the `value` field.

## 6. Capturing consistently with transactions

### 6.1. Execution order

A quantity change flow can be structured as follows:

```text
Authenticate caller; determine tenant from trusted context
Validate request shape and command identifier

BEGIN TRANSACTION
    Coordinate on the order via lock or optimistic version
    Read order within the right tenant
    Verify object-level permissions and current access conditions

    Look up idempotency result in the exact scope
    If command was already applied:
        Verify matching fingerprint
        Return stored result; do not modify order again

    Verify expected_revision, DRAFT state, and invariants
    Capture immutable snapshot of needed before values

    Apply permitted quantity
    Recompute total amount from authoritative pricing data
    Verify invariants after computation
    Save order and increment revision
    Read after values reflecting the saved result

    Build business delta per defined field list
    Write audit event or audit outbox in the same transaction
    Write command result
COMMIT

Return result; publisher forwards committed event to audit store
```

This is pseudocode describing responsibilities, not default guidance for a specific ORM or isolation level. Locking/version mechanisms, data constraints, and transaction boundaries must genuinely prevent concurrent updates from corrupting before/after values.

### 6.2. The before snapshot must be independent of the mutated object

A common mistake is keeping two variables pointing to the same entity:

```text
before = order
order.quantity = 3
after = order
```

At serialization time, both `before` and `after` may already be the post-edit object. Consequently, audit shows `3 -> 3`, whereas the database previously held 2.

Capture needed values into an immutable snapshot before mutating. Do not rely on a late-running serializer to remember old data. The snapshot must also avoid accidentally pulling in relations containing out-of-scope audit data.

### 6.3. After must reflect the saved data

Validation, normalization, computation, or database mechanisms can make the saved value differ from the request or the pre-write entity. When such steps exist, capture after values following the final value-producing step per the system's mechanics.

For example, the server recomputes the total amount as 360000 even if the client also sent `total_amount=1`. Uneditable fields may be rejected or handled per contract; audit must never report `240000 -> 1` as an applied change if the database never accepted it.

Capturing after values inside the transaction must still remain bound to the commit outcome. If the transaction fails afterward, never publish that event as an applied change.

### 6.4. Do not open an independent log transaction and treat it as atomic

If the order update commits while the audit write fails, history will have a gap. If the audit commits first while the order change rolls back, history will assert an event that never happened.

For operations where policy requires durable evidence at all times, write the event or outbox in the same data transaction. When this mandatory record fails to write, the operation must not be reported as complete under that contract.

The centralized audit store might not receive the event immediately. A durable outbox preserves the intent to deliver the event, while the publisher needs retries, backlog monitoring, and reconciliation. Do not call an in-memory asynchronous log dispatch equivalent to an audit outbox.

## 7. Concurrent updates and historical ordering

### 7.1. Wrong before values can produce a plausible-looking history

Suppose two requests both read quantity as 2 and revision as 41:

```text
A wants to change 2 -> 3
B wants to change 2 -> 4
```

If both write without coordination, the final state might be 4, while audit shows two independent changes both starting at 2. Investigators cannot tell whether B overwrote A or the changes belonged to different branches.

With properly enforced optimistic versioning, only one update based on revision 41 is accepted. The remaining request receives a conflict; if further changes are needed, the caller must use the new context per contract. A valid B applied after A will record `3 -> 4` and revision `42 -> 43`.

If locking is used, before data must be authoritative within that coordination window. Merely adding a `version` column without checking it on write does not solve lost updates.

### 7.2. Do not order history by timestamp alone

Timestamps are useful for investigation, but can collide, arrive late, or reflect differing clocks across systems. Per-object revisions establish the order of changes accepted by the source.

A consumer receiving revision 43 before revision 42 must not alter the old event's data to fabricate a neat sequence. Preserve original identifiers, detect gaps, and reconcile against the source.

Continuous revisions on an object indicate ordering only within that object's contract. If audit records only a subset of change types, revision gaps do not necessarily mean lost events. Schema and policy must clarify which changes are tracked.

### 7.3. Do not re-read after commit to guess an old event's after

After A commits revision 42, B might commit revision 43 before A's logging task re-reads the order. If that task fetches the latest state, A's audit will be wrong even though every business request succeeded.

Persist the payload or versioned snapshot right inside A's transaction, then forward that record to the audit store. The publisher must not replace historical payloads with current state at send time.

## 8. Retries, rejections, rollbacks, and unknown outcomes

### 8.1. Separate commands from individual calls

A command retried due to a lost response must not create extra changes just to produce a new audit line. Idempotency must bind the right actor/scope, material payload, and command result.

If a quantity-change command already committed revision 42, retrying the same command may return the old result. It does not re-apply as another quantity increase, create a new revision, or generate a second fake business event.

Individual attempts can be audited to investigate abuse. When doing so, attempt events must link to the original command/event and clearly indicate a retry rather than a new change.

### 8.2. Do not invent fake after values for rejected requests

| Outcome | Before/after interpretation |
| --- | --- |
| `APPLIED` | Change committed within the stated boundary |
| `NO_CHANGE` | Valid command that produced no change per defined semantics |
| `REJECTED` | Condition or permission unmet; no new after value applied |
| `ROLLED_BACK` | Expected change did not become a committed result |
| `UNKNOWN` | Observing component could not determine outcome; needs reconciliation |

Outcome names are illustrative, not mandatory standards. The key point is not lumping every case into "success" or "failure" and guessing how data changed.

A rejected attempt may record the requested action and reason at an allowed detail level. Do not read full existing values of an out-of-scope object merely to populate before fields. Nor should those values be returned in error responses.

### 8.3. Rejection audits have different storage boundaries

If an attempt audit is written inside a transaction that rolls back, that record can be lost too. If the product needs to retain blocked attack attempts, it must have an appropriate, protected write path with clear failure behavior.

This out-of-transaction record may assert only what was observed about the attempt. It must not be used as evidence that a data change committed.

For commands that change no values yet carry confirmation or workflow-step meaning, a separate event may still be needed. Never assume "empty delta" equals "no business event."

### 8.4. Lost response does not mean rollback

A process can crash after commit but before returning a result. The caller knows only of a timeout; the source state and audit outbox may already be fully saved.

Reconcile using the command ID or operation reference. Never definitively record `ROLLED_BACK` solely from a timeout, and do not automatically run a new command before resolving the unknown outcome per contract.

## 9. Protecting before/after data

### 9.1. Old values are also data requiring protection

Audit logs may retain an old email, old address, or old permission after primary data has changed. No longer seeing them in the current profile does not automatically remove them from logs, exports, backups, or analytics stores.

Never write passwords, access tokens, refresh tokens, session cookies, API keys, or authentication secrets into before/after values. For password changes, evidence can state "credentials changed," actor, verification method, and timestamp; neither old/new password values nor password hashes belong in audit logs.

### 9.2. Redaction, references, and access control

For private data needed for a specific evidentiary purpose, you can use:

- Masked values sufficient for routine work.
- References to detailed evidence in a separately authorized store.
- Encryption per the store's key management and retention design.
- A representation indicating only that a change occurred without disclosing content.

Not all data needs plaintext kept elsewhere. Create references to a detailed store only when there is an established need; a reference does not make data safe if anyone who knows the ID can download it.

Audit read permissions must account for tenant, object type, role, and detail level. Someone authorized to edit a current profile field is not necessarily allowed to read the entire history of that field. Someone viewing summary audits is not necessarily permitted to open detailed evidence.

### 9.3. Hashing does not automatically anonymize values

An easily guessable email or phone number can be brute-forced against a hash. Do not use unkeyed hashes as a default way to expose sensitive data in audits.

If the design requires a content-protecting matching mechanism, define the threat model, key management if applicable, and metadata access controls. A matching mechanism also does not replace actor evidence or business-decision validity.

### 9.4. Treat recorded values as untrusted data for display

Product names, adjustment reasons, or caller-entered strings can contain newlines, delimiters, or text mimicking another log record. Use structured events and proper encoding; when rendering in a browser, treat them as data, never execute them as HTML.

Do not dump raw request bodies or full exception contexts into fallback logs when the audit serializer fails. Error-handling paths must also obey the allowlist of recordable data.

## 10. Relationship with invariants and approvals

### 10.1. Audit must help explain decisions

A delta `discount: 0 -> 90%` shows a large change, but not whether the change obeyed permissions and policies. Link it to actor, object state, policy version, and approval reference if the operation requires approval.

Audit helps answer questions such as:

- Was the actor authorized to edit that exact order in that exact tenant?
- Was the order in a state permitting edits?
- Were prices or totals calculated from the authoritative source?
- Did the after value exceed limits or invalidate a previous approval?
- Was the command applied multiple times?

Recording the necessary answers or references does not mean the conditions were checked. The execution system must genuinely reject invalid operations.

### 10.2. Approval must bind to approved content

Suppose an approver accepted an amount of 500000 at revision 8. Then the caller changes the amount to 5000000 while keeping `approved=true`.

Recording only `amount: 500000 -> 5000000` is not enough to protect the workflow. The invariant must require approval to bind to the exact content/revision or equivalent condition. When decision-affecting data changes, the system must invalidate or re-evaluate the approval per the state machine.

Before/after values should then reflect both the amount change and the significant approval state/scope change. Never audit only the field the caller asked to edit while leaving the impact on approval invisible.

### 10.3. Audit results cannot fix a wrong decision

A complete record can still document an unauthorized change. Audit aids detection, reconciliation, and investigation; it does not make skipping permission checks acceptable.

If an investigation finds an event was recorded erroneously, retain the original event per policy and append a linked correction record. Never silently alter old before/after values so history appears to match current state.

## 11. Multiple objects and external effects

### 11.1. One command can modify multiple objects

When one command updates an order and an inventory reservation, determine whether they reside in the same transaction. Events can be recorded per object and linked via an appropriate command/transaction reference.

Order before/after values do not by themselves prove inventory changed. If two changes happen in separate services, do not depict them as a system-wide atomic snapshot when the design provides no such guarantee.

A subsequent compensating change is also a new change. Record the actual before/after values of the compensation; never delete the initial event and claim nothing happened.

### 11.2. Internal state differs from provider outcome

In a refund flow, milestones may include: request creation, internal acceptance, submission to provider, provider confirmation, and outcome reconciliation. Each milestone needs its own accurate outcome and evidence source.

If submitted but the response is lost, do not automatically record the "refunded" amount as equal to the "requested" amount. Use the operation reference to verify and prevent duplicate effects per the flow's contract.

When an external result arrives late, record a new event with the relevant reference and timestamp. Never overwrite the "request submitted" event into "refunded" as though everything occurred simultaneously.

### 11.3. Batches must not hide per-item outcomes

A job editing 1000 records may partially succeed if the design permits. A line saying "batch succeeded" does not explain before/after values for individual objects.

Link individual object outcomes, revisions, and errors per contract. Do not record every item with the same before or after value simply because the batch request carried a single target value.

## 12. Integrity and historical usability

### 12.1. Restrict arbitrary history edits

Segregate permissions for modifying business data, writing audits, reading audits, and executing retention/cleanup workflows. Admin, import, and special data-correction flows also need proper evidence-preservation mechanisms; never create a direct edit path that bypasses all auditing.

Append-only write models and storage controls can reduce unlogged history tampering. Checksums, signatures, or hash chains can aid integrity checks when trust anchors and proper key/metadata management exist.

Do not claim checksums prove the original data was truthful. If someone can modify both the event and the verification value without independent controls, tamper detection is limited.

### 12.2. Schemas and rules must be versioned

Historical evidence must preserve its meaning when field names, data types, or business states evolve. Schema versions, field definitions, and policy references allow reading old events without applying current-version meanings to the past.

If a `limit` field used to be calculated daily and is now calculated monthly, the same numeric value does not carry the same meaning. Migrations must not rewrite history as if the new rule existed at the time of old events.

### 12.3. Do not reconstruct full state solely from remaining deltas

Deltas record only partial changes. Reconstructing historical state requires a baseline, a contract-complete set of events, ordering, and appropriate application rules.

If a baseline was purged or a span of events is missing, explicitly state the evidence limitations. Never take current values and walk backward through incomplete deltas to reach definitive conclusions about the past.

Retention periods for audits, detailed references, policy artifacts, and backups must be coordinated to meet product needs. Keeping an event while losing all content it references can render the event unable to answer its intended questions.

## 13. Investigation case: was quantity overwritten or applied twice?

### 13.1. Scenario

A customer reports that line `item-5` used to have quantity 2 but ended up as 4. Multiple commands and retries occurred in the same flow.

| Business order | Evidence | Meaning |
| --- | --- | --- |
| Revision 41 | Trusted snapshot: quantity is 2 | Starting point of the interval under review |
| Command A commits revision 42 | `2 -> 3`, clear actor and policy reference | One applied change |
| Retry A | References A's result, no new revision | Did not increment quantity again |
| B using expected revision 41 | Rejected due to conflict | No new after value applied by this attempt |
| Command C based on revision 42 | `3 -> 4`, commits revision 43 | A new change on the new state |
| Audit store receives event 43 before 42 | Ingestion metadata differs from revision order | Network lag is not business decision order |

### 13.2. Assessment approach

Compare tenant, object, command, actor, outcome, and revision before looking at timestamps. Inspect deltas from committed sources rather than using request payloads to fill gaps in history.

If only deltas `2 -> 3` and `2 -> 4` appear marked as applied, investigate coordination mechanisms or how before values were captured. Fraud cannot be concluded automatically: it could be a lost update, stale snapshot, buggy mapper, or unclear revision semantics.

If the same command A produced two revisions, check idempotency and unique constraints. If revisions are right yet A's audit shows after as 4, check whether the logging task re-read state too late.

If the quantity delta is accurate yet total_amount remains 240000, check invariants and derived-field recording. A history with many events does not guarantee business data consistency.

### 13.3. Limits of conclusions

Before/after sets help explain observed changes. They do not by themselves prove an offline human acted deliberately, that a device was not compromised, or that all external effects succeeded.

Conclusions must remain proportional to the actor source, snapshot quality, history completeness, and integrity of the evidence store.

## 14. Testing abuse scenarios and capture bugs

| Scenario | What must be verified |
| --- | --- |
| Valid quantity change | Before from source state; after and total amount match committed revision |
| Client spoofs `oldQuantity` | Spoofed value not used as authoritative before |
| Client sends unauthorized total amount or unit price | Not applied outside contract; audit does not claim spoofed value was saved |
| Edit another tenant's order | Rejected; no before/after values of out-of-scope object leaked |
| Order not in editable state | No applied event for forbidden transition |
| Two updates with same expected revision | Only transitions allowed by concurrency control are applied |
| Before entity mutated via same reference | Snapshot still preserves actual old value |
| Normalization or recalculation at save step | After reflects saved value, not raw request or stale object |
| Transaction rolls back after creating delta | No applied event appears for uncommitted data |
| Mandatory audit/outbox fails to write | Transaction behavior follows contract, never silently drops evidence |
| Commit succeeds then response is lost | Retry reconciles command; no repeated business change |
| Same command key but different material payload | Handled as conflict; does not reuse one payload's result for another |
| Publisher redelivers or reorders | Preserves original event; detects duplicates and ordering per contract |
| Request omits field vs. sends null | Does not confuse keeping unchanged with clearing value |
| Sensitive value changes with identical masked form | Still detects change without exposing plaintext |
| Reorder permission set items only | Does not produce false delta if modeled as a set |
| Delete first row of a list | Remaining rows identified by stable IDs |
| Amount change requiring re-approval | Records consequences for approval as well; invariant enforced |
| String contains newlines or HTML content | No forged records and no content execution in audit UI |
| Serializer or exception failure | Does not fall back to logging full entity/request containing secrets |
| Valid command that changes no value | Accurate outcome; no fake delta and no missing confirmation event |
| Partially successful batch | Accurate separate outcomes and before/after values per object |
| Missing baseline or lost history span | Does not claim full reconstruction of past state |
| Out-of-scope audit/export access | Enforces permissions and returns data at appropriate detail level |

For each case, verify final data, revision, command result, and related events/outbox. Checking only HTTP codes or finding a log line is insufficient to detect duplicate updates and inaccurate evidence.

For concurrency, use synchronization points to place reads, writes, and commits in the exact order to test. For transaction failures, actively inject errors at meaningful boundaries. These tests must verify invariants and observable state rather than merely asserting that a logging function was called.

## 15. Self-check questions

**Can client-sent `oldValue` be used as before?**

No. It is merely declared data. A change's before value must come from authoritative state and be captured under coordination appropriate to the update.

**Why not re-read the object after commit to build the event?**

Another command may have already modified the object. The latest value is not necessarily the after value of the command being audited. Persist the payload or versioned snapshot for that exact change.

**Should an audit event contain every field of an entity?**

Not by default. Select fields serving evidentiary goals, record critical business consequences, and apply data governance policies to each field.

**Do identical masked before and after values mean no change occurred?**

No. Determine changes semantically before applying display rules, then record metadata or appropriate references without exposing content.

**Does an event with complete before/after values prove a change was valid?**

Insufficient. Cross-check object permissions, state, policy, approval, and invariants. Auditing does not enforce those conditions in their place.

**Does a retry require a new change event?**

No, if it is merely returning the result of an already applied command. Separate attempts may be recorded, but must be distinguished from a new business transition.

**Does an applied event mean all systems have changed?**

Only within the boundary defined by the event. Outcomes in consumers or external providers require separate evidence alongside reconciliation references.

**If a historical value is missing, can null be filled in to complete the pair?**

No. Represent missing evidence or unknown per the schema. Null is a meaningful value, not a placeholder for what the system does not know.
