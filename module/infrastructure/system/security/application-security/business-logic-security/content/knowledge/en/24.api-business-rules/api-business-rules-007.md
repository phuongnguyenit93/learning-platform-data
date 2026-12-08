# API rule documentation: Documenting API business rules

## 1. Endpoint descriptions alone cannot express a business contract

Documentation stating:

```text
POST /expense-requests/{id}/approve
Authentication required.
Returns 200 on success.
```

still leaves readers unaware of who may approve, whether self-approval is allowed, which version is being approved, whether one vote completes the workflow, or whether resending after a timeout creates another decision.

These gaps easily turn into conflicting assumptions across backend, frontend, workers, and QA. A client might assume `200` means fully approved; a consumer might issue a payout instruction right after the first vote.

**API rule documentation** is describing the business rules, conditions, and guarantees each API operation must enforce, together with its limits and how outcomes are observed.

In business logic security, documentation should enable readers to determine:

- Which action is requested and who is allowed to perform it.
- Which data the client proposes and which data the server must decide.
- Which invariants must hold before and after the operation.
- Which state, version, and basis are used.
- What has committed, what is pending, and what has an unknown outcome.
- What the client must do on errors, conflicts, or resends.

Documentation does not enforce these rules itself. Its value lies in establishing a contract clear enough for implementation, testing, and operations to share one meaning.

## 2. Distinguish schemas, rules, and enforcement guarantees

| Description layer | Question answered | Example |
|---|---|---|
| Protocol contract | Which method/path to call, what responses to receive? | POST action, error codes, headers, body format |
| Data schema | Which fields appear, with what types and representation bounds? | `expectedVersion`, note, basis identifier |
| Business rules | Under what context is data/action accepted? | No self-approval; right round and limit |
| Consistency guarantees | How far do conditions hold under concurrency? | Decision and progress update in same transaction |
| Operational contract | What to do on retry, dependency failure, or event delivery? | Replay creates no new vote; events may redeliver |

### 2.1. Schemas do not express full semantics on their own

`state` being a valid enum does not prove the client may assign that state. `approvedBy` having a valid ID format does not prove that person approved. A positive value does not prove the price matches an authoritative source.

Specifications such as OpenAPI can describe structures, responses, and attach references to business rules. However, writing rules in descriptions or custom extensions does not make the server enforce them without corresponding implementation.

The following example illustrates only a project-specific documentation link:

```yaml
operationId: recordExpenseApproval
x-business-rule-ids:
  - AUTH-01
  - AUTH-02
  - BASIS-01
  - QUORUM-01
  - IDEM-01
```

Values like `x-business-rule-ids` are not built-in authorization mechanisms. Project tooling must be built if you want to validate against them or generate documentation from them.

### 2.2. Separate mandatory rules, options, and examples

Mandatory statements must be specific: "the server records no decision if the actor belongs to the excluded maker set of the current basis".

A recommendation like "should use idempotency" does not describe an endpoint contract. State whether the header is mandatory, its scope, fingerprint, and replay behavior.

Payload examples help readers understand rules without replacing rules. Never let a number, role, or state in an example turn into an implicit limit that code and tests infer differently.

## 3. Build a rule catalog with identifiers and scopes

### 3.1. What information should a rule entry contain?

A rule entry can include:

```text
ruleId and version
target/invariant to protect
applicable action and object type
tenant/scope and involved subjects
authoritative input data
permitted or prohibited conditions
evaluation timing and consistency bounds
outcome when unmet or unevaluated
intentional exceptions if any
references to implementation and tests
```

Do not turn every prose sentence into a complex configuration system. The goal is having enough clarity so critical security conditions are never left to guesswork.

### 3.2. Example catalog for recording an approval vote

| Rule ID | Normative statement in the example |
|---|---|
| `AUTH-01` | A new command is recorded only when the actor holds active approval permission within the record's tenant and scope |
| `AUTH-02` | Actors in the policy-excluded maker set may not approve that basis, including across accounts/delegations required to be reconciled by policy |
| `BASIS-01` | Decisions apply only to the confirmed basis package and approval round; never implicitly inherited by new content |
| `STATE-01` | New commands require the record in `IN_REVIEW`, an open current round, and a matching version |
| `QUORUM-01` | A record reaches approval only when valid decisions meet required independent counts and roles |
| `TX-01` | Decision, record progress, success audit, and mandatory outbox commit or roll back together within the designed transaction scope |
| `IDEM-01` | Resending the same intent under the idempotency contract creates no additional business decision |

These rules are examples for this lesson, not assertions that a specific system already implements them.

### 3.3. Write by meaning, not locked to a line of code

"No self-approval under policy-defined identity" is more durable than "check two different fields on line X". Implementations can change while the invariant still must hold.

Conversely, stating "proper authorization" is too vague to test. Specify relationships, scopes, and prohibited conditions.

## 4. Contract template for a concrete endpoint

### 4.1. Purpose and success semantics

Suppose the endpoint records **one actor's approval decision** for the current round/basis. The illustrative workflow requires two independent people in configured roles.

```http
POST /tenants/{tenantId}/expense-requests/{expenseId}/approve
Content-Type: application/json
Idempotency-Key: client-command-key

{
  "expectedVersion": 12,
  "basisPackageId": "basis-4",
  "note": "Cross-checked supporting documents"
}
```

Command success means the decision was recorded per contract. It does not automatically mean the record reached quorum, was paid out, or completed external effects.

### 4.2. Document every field and authority source

| Field/fact | Source | Rule in template |
|---|---|---|
| `tenantId` in route | Client selects, server verifies | Grants neither membership nor permission merely by appearing in URL |
| `expenseId` | Client specifies target | Loaded within permitted tenant/scope |
| `expectedVersion` | Client declares basis to act upon | Non-negative integer; server compares against current version |
| `basisPackageId` | Client selects basis to confirm | Case-sensitive opaque ID per contract; must match current basis |
| `note` | Client supplies | Optional in example, max 500 Unicode code points |
| Actor, role, limit | Server-verified context/sources | Never read from body to decide permissions |
| Approver, timestamp, result state | Server | Generated after required checks |

The `note` limit is an example with an explicit measurement unit; implementation must check the exact published unit. Never write "max 500 characters" and leave layers interpreting bytes, code points, or string units differently.

The template chooses to reject out-of-contract fields. If a project chooses to ignore unknown fields for compatibility, state that explicitly and ensure downstream mappers do not apply them.

### 4.3. Explicitly state fields not updatable by this action

The endpoint does not accept changing `amount`, `currency`, `ownerId`, `approvedBy`, `state`, roles, or approval-bypass flags. Changing the basis requires a separate command and permission.

Do not describe an endpoint using a broad entity schema and hope readers guess which fields are display-only. Requests and responses serve distinct roles.

## 5. Authorization, state, and approval basis

### 5.1. Describe permissions by action and object

"Requires `APPROVER` role" is insufficient. Specify which department/unit scope the actor has, which limits and currencies apply, which relationships are excluded, and how delegation is evaluated.

If one person belongs to multiple tenants, permissions must be resolved inside the target tenant. If multiple accounts of one person must be treated as one identity, documentation must specify the namespace and linking source per system model.

Never assume the name `ADMIN` grants permission to bypass every invariant. Exceptions, if any, need their own authority, scope, and trail.

### 5.2. State transitions must tie to action semantics

Part of an illustrative workflow contract:

| Action | Source state | Outcome | Notable conditions |
|---|---|---|---|
| Record approve | `IN_REVIEW` | Remains `IN_REVIEW` or moves to `APPROVED` | Matching basis/round, independent actor, sufficient evidence; completes only when quorum met |
| Record reject | `IN_REVIEW` | `REJECTED` | Authorized actor, reason per policy; closes round per rules |
| Withdraw | `IN_REVIEW` | `DRAFT` | Permitted withdrawer; in the example, before a terminal decision; invalidates old round |

If one approval vote exists prior to quorum, the example policy allows withdrawal and retains the old vote as non-counted history. That is a choice needing explicit documentation, not a universal default.

Concurrent approve and withdraw must preserve ordering/contention rules per designed versioning and transactions. Never allow both withdrawal to succeed and the old vote to remain effective against rules.

### 5.3. Distinguish version and basis

A new vote may increment the request version without changing basis content. An amount or recipient edit may force creating a new basis and round.

Documentation should state which data alters each version type and how clients handle conflicts. Never document just a `version` field and let everyone assume it covers ledgers, child tables, and permission sources alike.

### 5.4. Evidence conditions must be testable

"Sufficient supporting documents" must reference a concrete requirement set: exact object, evidence type, version, verification outcome, and expiration where applicable.

If requirements change during an open round, define a transition rule. Never count votes under two differing requirement sets without determining whether they satisfy the same contract.

## 6. Documenting responses and errors by meaning

### 6.1. Success responses state accurately what occurred

Example when the first vote is recorded synchronously:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "decisionId": "decision-81",
  "decisionRecorded": true,
  "workflowState": "IN_REVIEW",
  "requestVersion": 13,
  "basisPackageId": "basis-4"
}
```

If quorum is met, `workflowState` may be `APPROVED`. Never return a generic `success` flag forcing clients to guess whether it means vote recorded, fully approved, or payout completed.

If the API creates a decision resource with its own address and chooses `201`, document `Location` and the new resource data. If using `204`, do not include a response body contradicting a no-content contract.

### 6.2. Error tables need both causes and effect guarantees

| Category | Illustrative code | Contract behavior |
|---|---|---|
| Invalid structure / out-of-contract field | `400` | Business command not executed |
| Invalid authentication | `401` | Opens no data/effects requiring identity |
| Lacks permission, self-approval | `403` or chosen existence-hiding pattern | Creates no effective decision |
| No object in scope | `404` | Leaks no out-of-scope data |
| Wrong state, version, or basis | `409` | Does not auto-accept new basis for user |
| Unmet HTTP precondition | `412` if matching contract used | Client rehandles condition per API |
| Insufficient evidence / data rule | `400` or `422` per project choice | Records no approval violating requirements |
| Required dependency failed | Service error such as `503` | Never treats inability to check as permit |

Choose one concrete contract for a real endpoint. Do not let documentation tables list interchangeable codes without stating when each applies.

### 6.3. Never write "all errors leave nothing changed"

A response can fail after the transaction committed yet before the client received the result. Timeouts or response-path errors do not prove the command never ran.

Documentation must distinguish pre-commit deterministic failures from unknown-outcome states. Clients retry the same intent per the idempotency contract or look up permitted results, rather than generating a new key to retry an obligation that may already have run.

### 6.4. Authorization denial differs from recording a `reject` decision

Someone lacking permission calling `approve` does not turn the record into `REJECTED`. Conversely, someone authorized calling `reject` may receive HTTP success while the business outcome rejects the record.

Distinguish these in error codes, responses, events, and audits so consumers and UIs do not misinterpret them.

## 7. Idempotency and retry contracts must be concrete

### 7.1. Information to publish

- Whether headers/keys are mandatory and their representation bounds.
- Key namespace and subject/tenant/action/object scope.
- Which fields enter the fingerprint, along with meaningful canonicalization rules.
- Behavior for same key + same content, same key + different content, and in-flight requests.
- How long results are retained or what lifecycle rules govern them.
- Permissions needed to receive a saved result and behavior after key expiration.

No single retention duration fits every business domain. Real API docs need concrete values or deterministic rules, not just "for some period of time".

### 7.2. Example semantics for the approval endpoint

In the example, keys are bound to tenant, subject, action, and record. The fingerprint includes the command's meaningful fields after contract canonicalization.

Valid replays return the committed result without recording an extra vote and without requiring the old source state to persist as for a new command. Same key with different content receives a conflict per contract.

A new command requires current vote-recording permission. For replay, the template checks current permission to read the corresponding receipt; losing approve permission does not erase history, yet also does not grant broad access to read any result. If a project chooses to still require approve permission for replay, document that difference explicitly.

### 7.3. Different keys do not grant extra execution rights

Per-round/per-identity uniqueness and state machines must still prevent one person from being counted multiple times. Idempotency never replaces domain invariants.

Documentation should explain when a client is retrying one intent versus when changing basis/content forms a new intent. Never tell clients to swap keys after every error without knowing the prior outcome.

### 7.4. Retry guidance by outcome type

Structural errors require fixing the request. Permission errors should not automatically retry with stronger credentials. Conflicts may require re-reading and re-confirming grounds. Transient errors can be retried safely under the old key if the intent remains identical.

This guidance must align with in-flight command states and actual retention, not just a context-free `retryable = true` field.

## 8. Transactions, permission freshness, and asynchronous effects

### 8.1. State atomic scope clearly

Example `TX-01` covers decision, request version/state, success audit, and outbox within the same local transaction. It does not claim that transaction can roll back funds transferred in an external system.

Document out-of-scope sources and coordination mechanisms: operations, reservations, outbox/inbox, idempotency, or designed reconciliation.

### 8.2. Permission freshness is part of the contract

"Permission check" must be understood by source and timing. If caching is used, specify staleness bounds per action type. If revocation must block commits relying on stale permissions, ensure a sufficiently strong protocol between revocation and execution paths.

Never document "revocations take effect immediately" solely because event invalidation exists or roles are read inside a transaction. External permission stores and delayed events must be reflected in realistic guarantees.

### 8.3. `202` must indicate what remains pending

If an endpoint returns `202`, documentation must explain what work was accepted, which operation can be tracked, terminal states, and result-read permissions.

Never use `202` merely because the workflow still needs another approver while the current vote-recording command committed completely. Those are two different concepts.

### 8.4. Events must state exact business milestones

| Illustrative event | What is confirmed | What must not be inferred |
|---|---|---|
| `ApprovalDecisionRecorded` | One decision committed for round/basis | Entire quorum is met |
| `ExpenseApproved` | Approval conclusion conditions met per policy | Funds were successfully disbursed |
| `PaymentRequested` | An operation was accepted for processing | External gateway executed successfully |

Document tenant, aggregate version, basis/round, operation, and deduplication semantics for events. If redelivery or reordering can occur, state so in consumer contracts rather than promising global ordering when the system does not guarantee it.

### 8.5. Denial audits differ from success audits

Success audits can reside in the business transaction. Denial audits need a mechanism that is not lost on rollback. Internal operational docs should specify related requirements and handling when observability channels fail.

Never treat recording "attempted operation" as a business decision, and never let audit unavailability become a reason to open permissions.

## 9. Queries, previews, and data clients must interpret accurately

### 9.1. Query docs must state commitment levels

A query for eligibility or capacity should document:

- Domain question and data sources used.
- Whether pending/reservations are included and with what semantics.
- Units, currency, formulas, and rounding rules where relevant.
- Freshness, snapshot/version, and how to interpret `dataAsOf`.
- Whether any reservation/commitment is created.
- Whether the result can serve as grounds for a later command or only supports decision-making.

Never let clients assume `canApprove = true` is a permanent entitlement or `refundable = 150000` exclusively reserves 150,000 for them.

### 9.2. A preview with a reference is not automatically a capability

A `previewId` or signed response must be accurately described: does it reference a calculation or grant a bounded right? If a commitment, what is held, until when, and how is concurrent use handled?

Commands must still verify required remaining conditions and acceptance/execution permissions. Never allow merely re-submitting a query response to bypass guards.

### 9.3. Client guidance must prevent creating bypasses

Clearly document UI-only display fields, non-authoritative caches, and steps requiring user re-confirmation when bases change.

Clients must not bump versions automatically to force commands through, select roles from cache, or treat timeouts as guaranteed failures. These belong in flow examples, not buried in a distant footnote.

## 10. Public docs, internal docs, and change management

### 10.1. Publish enough to integrate without leaking unnecessary secrets

Clients need input rules, business-meaningful permissions, outcomes, errors, and retry rules. Do not publish credentials, signing keys, private owner data, or every internal abuse-detection threshold.

Internal docs can add authority sources, coordination algorithms, constraints, events, tracing, and runbooks. Access to those docs should match the sensitivity of the data described.

Never rely on hiding role names or paths as a primary defense. The server must still validate properly when callers know the entire API contract.

### 10.2. One authoritative home for rule statements

Rule catalogs, endpoint specs, and tests can link via IDs. Avoid duplicating the same rule prose across many places and letting versions drift apart.

Endpoint docs state applicable rules and endpoint-specific semantics; shared rules can be referenced. Clarify which source is authoritative when discrepancies appear rather than letting clients pick whichever reading favors them.

### 10.3. Business compatibility is broader than JSON compatibility

Adding a document requirement, changing limits, or altering approver criteria can reject old requests even when schemas stay unchanged.

When changing rules, determine impact scope, effective time, open workflows, locked quotes/approvals, and legacy clients. Never assume only a URL version bump counts as a notable contract change.

### 10.4. Preserve rule and decision history

Recording policy/rule versions helps explain past decisions. It does not automatically let new commands use old policies to bypass revocations or current mandatory conditions.

If rule changes affect in-flight data, document migrations or transition workflows. Never rewrite history to pretend a decision was always made under the new policy.

### 10.5. Exceptions must be traceable contracts

If emergency actions or overrides exist, document who may perform them, conditions, scope, validity, audits, and extra checks. Never let a hidden flag in a general endpoint become an undocumented exception.

If an invariant is absolute, docs should also state no admin bypass exists within the designed scope. Direct underlying data modification is a separate privilege boundary requiring independent review.

## 11. Linking rules, code, and tests

### 11.1. Use identifiers for traceability, not in place of implementation

Example interface referencing rules:

```java
interface ApprovalUseCase {
    /**
     * Records one approval for the current request basis.
     *
     * Rules: AUTH-01, AUTH-02, BASIS-01, STATE-01, QUORUM-01.
     * A successful result does not imply payment completion.
     * Idempotent replay is governed by IDEM-01.
     */
    ApprovalResult recordApproval(
            ActorContext actor,
            ExpenseRequestId requestId,
            ApproveExpenseCommand command);
}
```

Comments do not make methods secure. They give reviewers a hook to locate normative statements and tests proving the corresponding behavior.

### 11.2. Illustrative traceability matrix

| Rule | Component enforcing it | Meaningful test |
|---|---|---|
| `AUTH-01` | Tenant/object policy | Right role with wrong tenant/department cannot record vote |
| `AUTH-02` | Maker-reviewer relationship & identity | Maker with approver role still blocked; secondary account yields no fake independence |
| `BASIS-01` | Basis package & version | Editing amount/recipient does not inherit decision against policy |
| `STATE-01` | State machine & conditional update | Approving after reject/withdraw writes nothing into closed round |
| `QUORUM-01` | Effective decision set | First vote leaves incomplete; completes only with sufficient people/roles |
| `TX-01` | Transaction, repository, outbox | Mandatory write failure commits no partial changes |
| `IDEM-01` | Idempotency ledger & uniqueness | Post-commit lost response + retry adds no extra vote |

### 11.3. Write Given-When-Then examples isolating causes

Example for `AUTH-02`:

```text
Given:
    Actor is the maker of the current basis.
    Actor holds approve role, right tenant/scope, and sufficient limit.
    Record is IN_REVIEW with valid version and evidence.

When:
    Actor sends approve command for that basis.

Then:
    Request is rejected per permission contract.
    No new effective decision exists.
    State/quorum unchanged and no payout-enabling event emitted.
```

If fixtures omit the approve role, tests can pass even if self-approval checks were deleted. Rule docs should guide building fixtures that prove the exact cause.

### 11.4. Test both happy paths and enforcement boundaries

Two independent users with appropriate roles must be able to complete the workflow. An implementation that always errors does not meet the contract.

Test via HTTP for schema/method/error mappings, via database for transactions/constraints, and via side-effect ports for events/operations. Never merely assert that a policy method name was invoked.

### 11.5. Documented examples are not test-run evidence

Payloads, rule tables, and test scenarios in documentation are descriptions. Concluding an implementation passes requires actual execution results matching that system's code, configuration, and data sources.

When contracts change, review related examples, tests, and client behaviors. Avoid leaving old examples promising an outcome whose implementation semantics changed.

## 12. Self-reviewing API rule documentation

Before considering an endpoint sufficiently documented, answer:

1. Do readers know what action success means actually happened?
2. Are permissions described by tenant, object, identity, and separation of duties rather than just a role name?
3. Are authority sources for every fact and non-writable fields clear?
4. Are states, bases, versions, and requirements specified clearly enough to test?
5. Do responses/errors distinguish denies, conflicts, reject decisions, and unknown outcomes?
6. Do retries/idempotency specify concrete scope, fingerprint, lifecycle, and result-access permissions?
7. Are transaction scope, permission freshness, and external-system limits stated accurately?
8. Could queries/previews, operations, and events be mistaken for broader commitments?
9. Are there transition rules for policy changes and explicit handling for intentional exceptions?
10. Does every critical invariant link to enforcement points and meaningful tests?

Good API documentation makes an operation's permissions, rules, and guarantees verifiable. It must state accurately what the system commits to, bound what is not guaranteed, and help every component maintain consistent business semantics.
