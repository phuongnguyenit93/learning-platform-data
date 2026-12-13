# Critical action taxonomy

## 1. What is a critical action taxonomy?

A **critical action taxonomy** is a rule-based classification system for actions that require special control and traceability because they can alter entitlements, access rights, sensitive data, or the system's protective mechanisms. A taxonomy helps every component refer to the same action by the same name, understand the same meaning, and record the right evidence.

For example, an access log line such as `POST /refunds/42 200` does not indicate whether a refund request was just created, just approved, or actually refunded. It also does not show who initiated it, who executed it, which record version was approved, or which rule permitted the operation.

An appropriate taxonomy can distinguish:

```text
PAYMENT.REFUND.REQUEST
PAYMENT.REFUND.APPROVE
PAYMENT.REFUND.EXECUTE
```

These three codes represent three different actions with different execution permissions, state conditions, and evidence. A successful HTTP response at the approval step must not be interpreted as money having already been refunded.

In the **Auditability** chapter of the business logic security module, the taxonomy serves as the foundation for observing invariants: not bypassing approvals, not modifying prices without authorization, not operating on the wrong object, and not creating duplicate entitlements on retries. It also helps design tests and investigations around concrete questions, rather than collecting large amounts of logs without knowing what evidence is missing.

NIST SP 800-53, control family AU-2 and AU-3, addresses selecting the event types to log and the content of audit records to support auditing. The catalog in this lesson is a design example for an application, not a mandatory set of action codes prescribed by NIST. See [NIST SP 800-53 Rev. 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf).

## 2. Distinguishing action, event, criticality, and log level

| Concept | Meaning | Example |
|---|---|---|
| Business action | What a subject wants to perform | Approving a refund |
| Audit event | A record of something observed at a specific stage | An attempt rejected due to self-approval |
| Business criticality | Impact and evidence requirements of the action | Administrative permission changes have high criticality |
| Outcome | What happened at the recorded stage | Denied, committed, provider not yet confirmed |
| Log level | Operational priority of a log record by system convention | INFO, WARN, ERROR |
| Alert | A rule or signal requiring human or system response | Multiple attempts to self-approve the same record |

A valid critical action performed legitimately may have a log level of `INFO` by convention. A temporary connection error may be `ERROR` without implying any change to entitlements. Do not use log level as the sole field for classifying business risk.

One action can produce multiple events: request intake, denial decision, committed state transition, or external effect outcome. Conversely, a single request can perform multiple actions. Editing a profile via `PATCH` might simultaneously change the owner and raise a limit; recording only `UPDATE_PROFILE` would obscure two critical changes.

The taxonomy must clearly describe the semantics of each event so readers do not mistakenly sum attempt counts as change counts, or confuse a queued job with a completed effect.

## 3. Selecting actions based on assets and invariants

Start from the assets and rules that need protection, then identify the actions that can modify them.

| Asset or rule | Questions for selecting critical actions |
|---|---|
| Money, prices, reward points, quota | Does the action create, transfer, reduce, or release entitlements? |
| Access rights | Does the action grant new permissions, change ownership, or create delegation capability? |
| Workflow state | Does the action advance a step, bypass a condition, or replace an approver? |
| Sensitive data | Does the action read, export, share, publish, or delete data? |
| Privacy choices and rules | Does the action change the permitted scope for data usage? |
| Control configuration | Does the action weaken authentication, limits, policies, or auditing? |
| Availability | Can the action spawn large volumes of work or have broad impact? |
| Evidence | Can the action modify, delete, or disrupt traceability sources? |

Factors that increase criticality include broad multi-object scope, high monetary value, low reversibility, higher data sensitivity, higher privilege, or the ability to weaken another control.

Do not limit the taxonomy to administrator actions. Customers changing payout addresses, withdrawing consent, or requesting data exports can also perform critical actions. An automated worker executing a refund must still be classified as a refund action even when no human directly clicks a button at that moment.

Abuse cases should also be used to uncover missing actions:

- If a caller bypasses the approval step, you need to see in which state the execution attempt was denied.
- If a staff member edits the price after approval, you need to distinguish a price edit from a note update.
- If the same request creates two entitlements, you need to link the events to the same business command.
- If someone changes ownership and then reads data, you need to see both the relationship change and the subsequent sensitive access.

## 4. Naming conventions and semantic boundaries

A stable format can be used:

```text
GROUP.OBJECT.ACTION

ORDER.PRICE.OVERRIDE
PAYMENT.REFUND.APPROVE
IDENTITY.ROLE.GRANT
DATA.CUSTOMER.EXPORT_REQUEST
PRIVACY.CONSENT.WITHDRAW
GOVERNANCE.POLICY.PUBLISH
```

Codes must be determined by the server from the actual business operation. Do not trust `action`, `riskLevel`, or `auditRequired` sent by the client. A route named `updateNote` that actually changes the price must still be blocked from privilege bypass and classified according to the actual change if a valid path exists.

Naming principles:

1. Use one meaning per code, with a concrete description of inputs and effects.
2. Avoid overly generic codes like `UPDATE`, `ADMIN_ACTION`, or `SUCCESS`.
3. Separate steps that have different permissions, states, or consequences.
4. Keep resource IDs, user IDs, and transaction amounts in data fields, not embedded in action codes.
5. Use a controlled set of codes so queries, alerts, and metrics do not generate an unbounded cardinality of types.
6. Do not change the meaning of an old code when the UI or API path changes.

For example, `PAYMENT.REFUND.APPROVE` can be defined as "recording approval of a refund request for the exact reviewed version." It does not include sending the command to the provider. If an exceptional approval operation that bypasses normal rules is needed, its exception conditions and evidence must be described separately; do not hide it under the same generic success message.

If a command performs multiple critical changes, you can record sub-actions linked to the same command and transaction, or use a composite event contract that fully describes each effect. Avoid counting both a summary event and sub-events as multiple executions of the same entitlement.

## 5. Contextual criticality tiering

The following table uses **self-defined C0–C3 levels for this lesson**. An organization may use a different scheme as long as the meanings and evidence requirements are clear.

| Level | Illustrative meaning | Example | Classification requirement |
|---|---|---|---|
| C0 | Routine activity, small scope, and low contextual sensitivity | Viewing a public catalog | May still require operational logs or traffic protection |
| C1 | Business change requiring traceability, limited impact | Editing non-sensitive display preferences | Record subject, target object, and required change |
| C2 | Significant impact on entitlements, permissions, or data | Approving a refund, granting a role, exporting a personal record | Structured business evidence and outcome |
| C3 | Broad scope, high privilege, or changes to protective mechanisms | Publishing a system-wide policy, disabling a control, bulk deletion | Enhanced controls and evidence per policy |

The final level can be the action code's baseline level elevated by trusted context:

```text
criticality = classify(
  actionDefinition,
  affectedScope,
  dataClassification,
  privilegeChange,
  businessValue,
  reversibility,
  controlOverride
)
```

Values must come from verified records, policies, and changes—never directly from counts or sensitivity levels declared by the client. Even a bulk operation capped at ten items must record the actual count, rather than using a client-supplied number to lower the tier.

Do not use an arbitrary total score that lets a "low value" factor offset disabling auditing. Mandatory floor conditions can be applied, such as classifying every audit policy change into a tier requiring enhanced evidence.

A denied outcome does not automatically make an action non-critical. However, the evidence retention policy for a blocked attempt may differ from that of a committed change. Express that distinction in the catalog rather than dropping the event type altogether.

## 6. Sample catalog for business logic security

The catalog below only illustrates part of an e-commerce and administration application. Concrete levels must be approved according to the actual system.

| Action code | Key invariant or risk | Required business evidence |
|---|---|---|
| `ORDER.PRICE.OVERRIDE` | No price modification outside authority | Order, version, allowed before/after values, currency, exception policy |
| `ORDER.DISCOUNT.APPLY` | Valid conditions, no exceeding entitlements | Order, safely referenced campaign or coupon, calculated discount, revision |
| `PAYMENT.REFUND.REQUEST` | Request only for payments in scope | Requester, referenced payment, amount, and created state |
| `PAYMENT.REFUND.APPROVE` | No self-approval or approving wrong version | Requester, approver, version, and separation-of-duties rule |
| `PAYMENT.REFUND.EXECUTE` | No over-refunding or duplicate refunding | Execution command, approval used, amount, external effect status |
| `IDENTITY.ROLE.GRANT` | No privilege escalation | Grantor, recipient, role, scope, and authorizing policy |
| `IDENTITY.ACCOUNT.TRANSFER_OWNERSHIP` | No ownership takeover | Before/after relationship, verification evidence, and revision |
| `DATA.CUSTOMER.EXPORT_REQUEST` | Export only for authorized subject, purpose, and scope | Requester, job, projection, filter, and approved destination |
| `DATA.CUSTOMER.EXPORT_PUBLISH` | No unauthorized file publication | Job, artifact, result scope, authorization check at publication step |
| `DATA.ARTIFACT.DOWNLOAD` | No bypassing checks to fetch files | Downloading subject, artifact, authorization decision, and volume served |
| `PRIVACY.CONSENT.GRANT` | Accurate content and choice | Subject, actor, definition, artifact, scope, and revision |
| `PRIVACY.CONSENT.WITHDRAW` | No resurrecting old grants | Withdrawal scope, revision, and related event |
| `GOVERNANCE.POLICY.PUBLISH` | No bypassing approvals or implicitly opening access | Author/approver, version, effective scope, and controlled diff |
| `SECURITY.LIMIT.OVERRIDE` | No unauthorized quota or control bypass grants | Subject, target object, before/after limit, reason, exception expiry |
| `AUDIT.RETENTION.CHANGE` | No loss of evidence outside policy | Before/after policy, approver, and affected data scope |
| `AUDIT.RECORD.DELETE` | No arbitrary deletion of evidence | Valid deletion job, scope, retention policy, and outcome |

Reading sensitive data must also be included in the catalog when risk warrants it; not only write operations matter. The export category must cover requesting, generating output, and accessing output if they represent distinct authorization boundaries.

Do not copy entire orders, customer records, or tokens into audit logs just to satisfy the "evidence" column. The catalog must specify minimal required fields and prohibited data.

## 7. Contract for each action

A catalog entry needs to be specific enough for developers to implement and testers to verify. The following example is an illustrative configuration within the documentation:

```yaml
actionId: PAYMENT.REFUND.APPROVE
semanticVersion: 1
owner: payment-domain
description: Record approval of a refund request for the reviewed version
minimumCriticality: C2
targetType: refund-request
allowedActorKinds:
  - human-with-approval-authority
requiredDecisionContext:
  - policyVersion
  - requesterId
  - approverId
  - expectedResourceVersion
requiredBusinessEvidence:
  - refundId
  - paymentReference
  - approvedAmountMinor
  - currency
  - fromState
  - toState
captureRules:
  deniedDecision: protected-security-audit-path
  committedTransition: same-transaction-durable-audit-record
prohibitedData:
  - accessToken
  - fullPaymentInstrument
  - rawRequestBody
```

The contract must also describe valid outcomes, reason codes, recording timing, retention requirements, reconciliation, and behavior when required evidence cannot be recorded. The names in the example do not imply that YAML must be used to implement the catalog.

A field like `reason` must be cleanly separated:

- `reasonCode` is determined by the server, e.g., `SEPARATION_OF_DUTIES_VIOLATION`.
- `userJustification` is user-supplied content, with its own length limits, viewing permissions, and data handling rules.

Having free-text justification does not prove the user is allowed to bypass a rule. The catalog only describes evidence; authorization and workflow checks must still be enforced before any effect.

## 8. Representing events without conflating intent and effect

The catalog defines **action types**; each audit record is a **specific observation** of that type. There should be a common metadata section and an action-specific evidence section. The example below is a contract proposed by this lesson, not a standard schema:

```json
{
  "schemaVersion": 1,
  "actionId": "PAYMENT.REFUND.APPROVE",
  "actionSemanticVersion": 1,
  "eventId": "evt-approval-104",
  "commandId": "cmd-approval-61",
  "attemptId": "attempt-http-92",
  "correlationId": "refund-flow-42",
  "occurredAt": "2026-11-22T02:15:00Z",
  "producer": "refund-service",
  "tenantId": "tenant-a",
  "initiator": { "kind": "USER", "id": "user-18" },
  "executor": { "kind": "SERVICE", "id": "refund-service" },
  "target": { "type": "refund-request", "id": "refund-42" },
  "criticality": "C2",
  "phase": "LOCAL_COMMIT",
  "outcome": "COMMITTED",
  "reasonCode": "APPROVAL_RECORDED",
  "policyVersion": "refund-policy-v7",
  "evidence": {
    "requesterId": "user-11",
    "approverId": "user-18",
    "expectedResourceVersion": 6,
    "resourceVersionAfter": 7,
    "fromState": "PENDING_APPROVAL",
    "toState": "APPROVED",
    "approvedAmountMinor": 250000,
    "currency": "VND"
  }
}
```

`approvedAmountMinor` is an integer in the agreed smallest unit for the currency; in this VND example, `250000` represents 250,000 VND. Do not use the same field name for values denominated in main currency units and values denominated in minor units. This is evidence of approval in the database, not confirmation that the provider has refunded the money.

| Field group | What to specify in the catalog |
|---|---|
| Subject | Who initiated, who executed, and whether anyone acted on behalf of or delegated to another |
| Target | Trusted type, identifier, and tenant; not merely a URL from the client |
| Correlation | How events, commands, attempts, and business flows relate to one another |
| Outcome | The observed phase and the outcome belonging to that phase |
| Decision | Policy version, reason code, and business-condition evidence |
| Versioning | Schema version, action semantics version, and relevant object version |

Subjects in audit records must come from verified authentication and authorization contexts. A worker must not attribute direct execution to the customer merely because the command contains the customer's `userId`. For delegated tasks, preserve the initiator, executing service identity, and verified delegation reference where applicable.

`phase`/`outcome` pairs can be specified as follows. These are illustrative values; each action only accepts pairs that match its semantics.

| Phase | Illustrative outcome | What the record asserts |
|---|---|---|
| `DECISION` | `DENIED` | An attempt was blocked by a specific control |
| `DECISION` | `ALLOWED` | Checks permitted the operation at decision time; does not prove commit |
| `LOCAL_COMMIT` | `COMMITTED` | Local state change and corresponding evidence were committed |
| `REPLAY` | `REPLAYED` | Returned a previous command result; created no additional business change |
| `EXTERNAL_EFFECT` | `CONFIRMED` | Evidence exists that the provider confirmed the effect per integration contract |
| `EXTERNAL_EFFECT` | `UNKNOWN` | Insufficient evidence to conclude whether the external effect occurred |

An HTTP timeout after commit does not turn a committed action into a business failure. Conversely, merely sending a command over the network is not enough to record `CONFIRMED`. The catalog must state clearly what evidence allows transitioning from an unknown outcome to confirmed.

`occurredAt` also needs a specific meaning. If it is the timestamp when the record was created inside the transaction, do not call it the exact commit timestamp. An ingestion timestamp at the audit store can be added to distinguish transmission delay. Within the same object, use state versions and causal links to reconstruct ordering; do not rely solely on clocks across services.

OWASP recommends that logs provide sufficient information about when, where, who, and what event occurred, while using interaction identifiers to correlate records. OWASP also notes removing secrets and handling inputs to prevent log injection. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-attributes). The schema in the example is a design choice tailored to the concrete business questions of this lesson.

### Record minimal data with sufficient evidence

- Define an allowlist for `evidence` per `actionId`; do not serialize the entire request or entity.
- Enforce length limits and proper encoding for user-entered reasons. Strings containing newlines must not become a forged audit record.
- Do not log access tokens, passwords, session cookies, or secret keys; do not use hashing a secret as an excuse to collect it indiscriminately.
- For attempts to access cross-tenant objects, you may record the requested target identifier in a controlled manner alongside the denial code. Do not read and copy forbidden object data just to enrich audit logs.
- Before/after prices, monetary amounts, and personal identifiers may only be recorded according to the data contract and audit store access permissions. A good action taxonomy still requires an evidence protection policy.

## 9. Tying the taxonomy to transactions, state machines, and idempotency

A taxonomy does not prevent abuse by itself. Its value lies in clarifying which controls must run and what evidence must exist when an action crosses a business boundary.

### 9.1. Place recording points where business decisions are understood

If you only log in an HTTP filter, the system typically knows the route and response code, but not the record version, approved amount, or invariant that blocked the operation. If you only log in the UI, another API or worker can bypass the recording point entirely.

Evidence should be emitted within the business processing flow where sufficient trusted context is available. HTTP entry points, queues, scheduled jobs, and administrative tools must adhere to the same action contract, even though their intake mechanisms differ. Do not allow a generic status-update endpoint to bypass the approval command and its corresponding recording point.

### 9.2. Store success evidence together with local changes

For actions requiring durable evidence, one approach is writing the new state and the audit record in the same database transaction. If forwarding to a centralized audit store is needed, an outbox entry can be added in the same transaction:

```text
Within one transaction:
  verify authorization on the exact target object and tenant
  verify state, version, and invariants
  update state with concurrency overwrite protection
  write durable audit evidence
  write command result for idempotency
  write outbox referencing the same eventId if forwarding is needed
COMMIT

After commit:
  relay forwards the event from outbox to the audit store
  consumer receiving the same eventId deduplicates per contract
```

Do not write a `COMMITTED` message to an independent logging system before attempting the database commit: the transaction can still roll back. Likewise, do not merely call a logger after commit and assume durable evidence exists: the process can crash between the two steps.

An outbox narrows the gap between local commit and forwarding; it does not create an atomic transaction with a payment gateway. The relay may redeliver the same event, so consumers must distinguish redelivery from a new action. The audit store still requires access control, retention, and integrity protection; having an audit table does not by itself mean evidence cannot be altered.

If writing mandatory evidence within the transaction fails, the action must roll back according to the chosen policy. If only the centralized destination temporarily loses connectivity while the local record and outbox remain durable, the system may continue per policy and monitor the backlog. When the durable buffer fills up or exceeds its allowed threshold, predefined degradation behavior is needed per action group.

### 9.3. Preserve denial evidence outside the rolled-back transaction

An attempt at self-approval is still worth recording even though no state changed. If the denial audit sits inside the very transaction that rolls back on exception, the evidence can be lost with the transaction.

An appropriate write path is needed for denial decisions, such as a separate durable security audit channel or a write step after the business transaction has finished. Do not let an independent audit transaction wait on locks held by the failing transaction. The catalog must specify minimal data, error handling when this channel fails, and mechanisms to detect missing evidence.

Even if audit recording fails, the denial decision must stand. Never turn an unauthorized action into an allowed one to avoid a logging failure. At the same time, limit record sizes, protect storage capacity, and alert on anomalous traffic so attackers cannot exhaust the audit store with floods of denied requests.

### 9.4. Distinguish identifiers to understand duplicate requests

| Identifier | Scope in the example |
|---|---|
| `eventId` | A logical event; relay redeliveries keep this same ID |
| `commandId` | A durably identified business command; multiple retries may share the same command |
| `attemptId` | A specific invocation or processing attempt; retries receive a new ID |
| `correlationId` | A broader flow, potentially spanning request creation, approval, and execution |

Client idempotency keys must be bound to an appropriate scope, such as tenant, subject, operation type, and a canonical fingerprint of the business payload. The same key with different content must be handled as a conflict per contract. Do not log the raw key if it may contain sensitive data; the internal `commandId` is usually sufficient for audit correlation.

Before returning a cached result, current authentication and authorization for that result must still be verified. Knowing a key must not become a way to read someone else's record. Beyond idempotency keys, invariants such as never refunding more than the captured amount must still be enforced: a caller can send multiple different keys.

For example, attempt A succeeds in approving, but the response is lost. Attempt B resends the same valid command and receives the stored result. Audit has one `LOCAL_COMMIT/COMMITTED` event and may also have a `REPLAY/REPLAYED` event per catalog, rather than two new approvals. The call count may be two, while the committed state transition count remains one.

## 10. Example of approval handling based on the catalog

The snippet below is **pseudocode in Java syntax**, intended to illustrate control placement and evidence creation. APIs such as `transaction.run` or `commands.claimOrReplay` are illustrative names, not a copy-paste library ready to run.

```java
ApprovalResult approve(ApproveRefund cmd, TrustedContext ctx) {
    try {
        return transaction.run(() -> {
            Refund refund = refunds.lockInTenant(ctx.tenantId(), cmd.refundId());

            // Run even when a cached result might be returned.
            authorization.requireCanApprove(ctx.actor(), refund);

            // Must have real persistence, unique constraints, and concurrency handling.
            // Illustrates binding the key to scope + command fingerprint.
            CommandSlot slot = commands.claimOrReplay(
                ctx.tenantId(), ctx.actor().id(),
                "PAYMENT.REFUND.APPROVE", cmd.idempotencyKey(),
                canonicalFingerprint(cmd)
            );
            if (slot.isReplay()) {
                return slot.authorizedStoredResult();
            }

            RefundPolicy policy = policies.currentFor(refund);
            refund.requireState(PENDING_APPROVAL);
            refund.requireVersion(cmd.expectedVersion());
            policy.requireDifferentRequesterAndApprover(
                refund.requesterId(), ctx.actor().id()
            );
            policy.requireAmountWithinApprovalAuthority(ctx.actor(), refund);

            ApprovalEvidence evidence = evidenceFactory.forApproval(
                ctx, refund, policy.version(), slot.commandId()
            );
            refund.approve(ctx.actor().id());
            refunds.saveWithVersionCheck(refund);

            AuditEvent event = catalog.committedApproval(
                evidence, refund.version(), ctx.attemptId()
            );
            auditRecords.insert(event);       // same transaction
            auditOutbox.insert(event);        // same eventId; relay may retry

            ApprovalResult result = ApprovalResult.from(refund);
            commands.complete(slot, result);  // same transaction
            return result;
        });
    } catch (BusinessRejection rejected) {
        // transaction.run has already rolled back before reaching here.
        // Do not catch all errors and label them as "business rejections".
        denialAudit.recordWithDefinedFailurePolicy(
            catalog.deniedApproval(ctx, cmd.refundId(), rejected.reasonCode())
        );
        throw rejected;
    }
}
```

The example assumes the business layer cleanly separates `BusinessRejection`, contention errors, and infrastructure failures. If commit throws a connection error leaving the outcome uncertain, do not automatically record that no change occurred. Query the command result or reconcile before concluding.

`lockInTenant` is simply one way to illustrate loading the right object and serializing updates. Actual designs may use locks or version-conditioned updates, but must handle concurrency. In the example, policy changes and decision evidence also require clear versioning semantics; the function name `currentFor` alone does not solve race conditions during policy publication.

Taxonomy aspects highlighted in this flow:

1. The action code is chosen on the server from the catalog, not taken from the request.
2. Object-level and tenant-level authorization is checked before reading an idempotency result to return to the caller.
3. Evidence uses the amount and state from the authoritative record, together with the applied policy.
4. Self-approval or stale versions produce specific denial outcomes; they are not lumped into `UPDATE_FAILED`.
5. The successful approval event exists only alongside the commit of the state change and command result.
6. There is no external refund call inside the approval action; that belongs to `PAYMENT.REFUND.EXECUTE` with its own contract.

If replay auditing is needed, an event in the `REPLAY` phase must be added via a well-defined recording path. Do not emit another `COMMITTED` event simply because the function is returning a previously stored success result.

## 11. From taxonomy to test criteria

Each action in the catalog should have criteria for **decision, effect, and evidence**. Checking only that the API returns `403` or `200` is insufficient to prove the taxonomy is properly implemented.

| Scenario | Expected decision and effect | Evidence to verify |
|---|---|---|
| Valid approval request | Transitions exact version to `APPROVED` | Correct action, subject, amount, version, and `LOCAL_COMMIT/COMMITTED` |
| Requester attempts self-approval | Denied, no state transition | Separation-of-duties reason code; no commit event |
| User has role but wrong tenant or out-of-scope object | Denied before change | Audit does not copy forbidden cross-tenant data |
| Execution called before approval | No valid refund command created | Execution action and invalid-state reason code, not disguised as approval failure |
| Amount modified after review | Old approval not reused for new content | Version linkage and corresponding control decision |
| Two concurrent approvers on same version | Only one transition wins | One commit event; the other attempt's outcome properly classified |
| Retry after lost response | Returns old command result if still authorized | No extra commit event; replay event if required by catalog |
| Same idempotency key with changed amount or target | Content conflict rejected | Conflict reason code, without leaking results from another scope |
| Mandatory audit write fails in transaction | Local change rolls back | No success reported; appropriate infrastructure error signal |
| Relay redelivers same outbox event | Not counted as a new business action | Receiving store recognizes same `eventId` |
| Provider times out during execution | Keep outcome unknown for reconciliation | No refund confirmation recorded without sufficient evidence |
| Reason contains token or newline spoofing string | No secret leak or forged record injection | Data filtered, bounded, and encoded per schema |
| Operation from job or admin tool | Corresponding contract still applies | Execution identity and initiation source match context |

These are design criteria for the lesson. When implementing in a real system, test against real transaction boundaries and data stores appropriate to the test scope; a mock logger only proves a method was called, not that the audit record and state change committed together.

An investigative query can also serve as an acceptance criterion: for `refund-42`, can an operator reconstruct who requested it, who approved which version, which command executed it, and what evidence confirmed the external effect? If one must guess from a free-form message string, the catalog or schema is still missing information.

## 12. Managing taxonomy changes

The taxonomy must be managed as a contract between the application, audit store, incident detection team, and investigators. Each entry should have a business owner, an implementation owner, a data scope, and known consumers.

Distinguish two types of versioning:

- **Schema version** changes when the structure or representation of the record changes. Adding an optional field may remain compatible with existing consumers; changing a field type may be incompatible.
- **Action semantic version** changes when the business meaning changes. If `APPROVE` previously only approved but now also executes the refund, you must not silently keep the old meaning. Split the code or perform a clearly announced contract migration.

When adding a new operation path, follow these steps:

1. Identify assets, invariants, and command effects; check whether an existing code shares the same meaning.
2. Choose the code, baseline criticality, and elevation conditions from trusted context.
3. Declare permissions, states, outcomes, evidence fields, prohibited data, and failure behavior.
4. Define the commit point, denial audit path, idempotency, and how external effects are linked if applicable.
5. Update producers, consumers, query rules, and test criteria before putting the new path into use.

Do not rewrite history just so old records carry new names. If normalization is needed for queries, preserve the original record and add a versioned mapping so investigators know what the original record meant.

Unregistered action codes, missing required fields, or invalid phase/outcome pairs must be detected. For changes where auditing is mandatory, the processing path must validate the contract before the effect or roll back if valid evidence cannot be stored; never silently turn the action into `OTHER` and bypass controls.

Useful operational signals include unknown code counts, schema-rejected records, outbox lag, missing command links, missing evidence for committed changes, and replay counts. Monitor the health of the audit pipeline itself. Never assume silence means no critical actions occurred.

Reconciliation should rely on verifiable scopes, such as ensuring every committed approval record in the business ledger has matching evidence by command and version. Comparing two equal total log counts does not prove every individual object has complete evidence.

## 13. Common design mistakes

| Mistake | Consequence | Fix according to taxonomy |
|---|---|---|
| Using endpoint names as the entire classification | Route changes break queries; multiple effects get lumped together | Use stable business-action codes |
| Logging only admin operations | Misses critical actions by customers and workers | Select actions based on assets, entitlements, and invariants |
| Using `SUCCESS` for every stage | Confuses request intake with commit or external effect | Explicitly declare phases and meaningful outcomes |
| Letting clients choose criticality or disable audit | Callers can hide risky actions | Classify server-side using verified context |
| Counting every event as one execution | Retries and outbox redeliveries inflate entitlement counts | Define proper counting units, commands, and events |
| Writing audit before commit to an independent logger | Produces success evidence for rolled-back changes | Bind success evidence to durable commit |
| Writing only after commit to a standard logger | Process crash can leave evidence gaps | Use same-transaction records and recoverable forwarding |
| Storing entire requests for investigative convenience | Leaks secrets, excess data, and risks log injection | Evidence allowlists, data limits, and read access controls |
| Treating audit presence as an access control | Logs exist for an unauthorized action, yet the damage is already done | Enforce permissions, states, and invariants before effects |

A taxonomy entry can be considered clear enough to begin implementation when readers can answer: what the action changes; who is allowed to perform it on which target; what the state and version preconditions are; at which phase evidence must be recorded; how retries are interpreted; and whether an investigation can distinguish intent, decision, commit, and external effect.
