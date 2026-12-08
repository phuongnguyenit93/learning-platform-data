# Job Input Integrity

## 1. Objectives and Scope

In the **Background Jobs** chapter, input integrity ensures that a worker processes the exact business command authorized by the system: the right action, tenant, target object, parameters, content version, and execution conditions.

A job may sit in a queue for minutes, pass through multiple services, be resent after an error, or be replayed from a dead-letter queue. During that time, data can be tampered with, lose context, or become invalid. Therefore, having the API validate the request before enqueueing is insufficient to protect business logic when the worker executes.

After this lesson, learners will be able to:

- Identify trust boundaries among the client, producer, broker, data store, and worker.
- Design strongly typed, resource-bounded inputs bound to authorized content versions.
- Distinguish format validation, integrity verification, authorization, and business state validation.
- Handle stale inputs, mutated references, duplicate messages, and replay requests.
- Build test cases to detect value tampering, cross-tenant bypasses, skipped approvals, or duplicate effects.

Field names, states, and limits in this lesson are illustrative designs. They must be adapted to your actual business contracts and infrastructure.

## 2. What Is Input Integrity?

Input integrity can be examined across four layers:

| Layer | Question to Answer | Failure Example |
| --- | --- | --- |
| Structure | Does the data match the schema and stay within limits? | Amount is an invalid string or payload is too large. |
| Origin and content | Did the data come from an authorized source and remain unmodified in transit? | Changing the amount after the producer created the message. |
| Business linkage | Does the data belong to the right command, tenant, object, and approval? | Using order A's approval to execute on order B. |
| Execution-time validity | Is the command still permitted to run in the current state? | Job runs after the request was cancelled or permissions were revoked. |

A message with a valid signature can still contain a value miscalculated by the producer. Schema-valid JSON can still request a refund for another tenant's payment. A once-valid command may no longer be permitted after state changes.

OWASP distinguishes syntactic validation from semantic validation and requires server-side validation. For background jobs, both the producer and the worker must enforce the checks within their respective trust boundaries. [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

An execution condition can be described as follows:

```text
mayPrepareEffect = supportedSchema
                AND allowedProducerAndConsumerPurpose
                AND inputMatchesAuthoritativeJob
                AND correctTenantAndObjectRelations
                AND matchingApprovedContent
                AND currentExecutionPolicySatisfied
                AND withinExecutionWindow
                AND validBusinessState
                AND notAlreadyPrepared
```

The final condition must be protected by a transaction, unique constraint, or equivalent atomic mechanism. Checking with an `if` statement and writing in a separate step can still be bypassed when multiple workers run concurrently.

## 3. Running Scenario: An Approved Refund Job

Suppose the system has a refund request `RF-89` belonging to tenant `T-17`, on payment `PAY-771`:

```text
Approved content: revision 3
Refund amount: 120000 minor currency units
Currency: VND
Requester: operator-27
State: Eligible for background processing
```

Monetary amounts are represented as integers in the smallest unit defined for each currency. Do not assume all currencies scale by 100, and do not use binary floating-point numbers for monetary calculations.

In this example, submitting the request for processing occurs inside a single transaction:

1. Check permissions on the payment and the approval of `RF-89`.
2. Check the remaining refundable limit.
3. Reserve the refund amount so other requests cannot simultaneously consume the same limit.
4. Create the job with immutable input derived from the approved content.
5. Write an outbox record to emit a job-ready notice after commit.

A critical invariant is:

```text
total refunded amount + total reserved amount <= refundable limit
```

For example, the payment captured `400000`, already refunded `100000`, and is reserving `120000` for this job. The total used and reserved is `220000`, which is within the limit. The worker must not add a new reservation each time the message is redelivered.

The payout destination must be derived from the original transaction or from a separately authorized destination-change workflow. Never let a payload arbitrarily replace the receiving account just because it contains a valid `paymentId`.

Attack vectors to prevent include:

- Changing `amountMinor` from `120000` to `1200000`.
- Changing `paymentId` to another tenant's payment.
- Self-setting `approved=true` or claiming `requestedBy` is an administrator.
- Resending multiple messages with different `messageId` values to refund multiple times.
- Replaying a cancelled job or running a job before its scheduled time.
- Modifying referenced content in the data store after the job was approved.

## 4. Pipeline Trust Boundaries

```mermaid
flowchart LR
    C[Client] --> A[API and Authorization]
    A --> D[(Approved Request, Immutable Job, Reservation, Outbox)]
    D --> P[Outbox Publisher]
    P --> Q[Broker]
    Q --> W[Worker Validating Message]
    W --> D
    W --> O[(Operation and Provider Outbox)]
    O --> X[External Dispatcher]
    X --> E[Payment Provider]
```

Each component has a distinct role:

| Component | How Much Can It Be Trusted? | What Must Be Controlled |
| --- | --- | --- |
| Client | Untrusted input. | Never treat self-declared permissions, prices, approval states, or identities as truth. |
| Producer | Permitted to create specific command types within defined scopes. | Service identity, publish permissions, business checks, and how inputs are constructed. |
| Broker | Transports messages per configuration. | Publish/consume permissions, connection security, and redelivery behavior. |
| Authoritative job store | Source of truth in this design. | Write permissions, immutability, approval linkage, and transactions. |
| Worker | Executes a restricted set of actions. | Data access permissions, tenant, job type, and execution conditions. |
| Operational tools | Can replay or adjust processing flows. | Action approvals, change history, and replay constraints. |

An "internal queue" does not mean every field in a message is trustworthy. Another producer with misconfigured publish permissions, a misconfigured operational tool, or a compromised service account can all inject unexpected data into the queue.

Conversely, the limits of this protection model must also be stated clearly: if an actor has full permissions to simultaneously alter the authoritative job record, the approval record, and worker code, comparing a message against that same store is no longer enough to detect tampering. When defending against that threat class, appropriate separation of duties and independent evidence are required.

## 5. Where Does the Authoritative Input Live?

### 5.1. Store Immutable Input, Send a Reference Through the Queue

In the running design, the queue carries a minimal notification so the worker loads the authoritative job:

```json
{
  "schemaVersion": 1,
  "eventType": "REFUND_JOB_READY",
  "producer": "refund-service",
  "audience": "refund-worker",
  "jobId": "JB-402",
  "tenantId": "T-17",
  "inputDigest": "sha256:<digest-of-authoritative-input>"
}
```

The `producer` field in the body is merely declarative data. It must be verified against an authenticated source, such as a separately authorized publish route or a verified MAC/signature. Do not grant authority merely because this string has the value `refund-service`.

The authoritative job may store:

```json
{
  "jobId": "JB-402",
  "jobType": "EXECUTE_APPROVED_REFUND",
  "inputSchemaVersion": 1,
  "tenantId": "T-17",
  "refundRequestId": "RF-89",
  "approvedRevision": 3,
  "paymentId": "PAY-771",
  "amountMinor": 120000,
  "currency": "VND",
  "approvalDigest": "sha256:<digest-of-approved-content>",
  "requestedBy": "operator-27",
  "notBefore": "2026-11-22T08:00:00Z",
  "expiresAt": "2026-11-22T08:30:00Z",
  "state": "QUEUED"
}
```

Values in `<...>` are illustrative placeholders. The expiration window in the example is not a default recommendation.

The worker loads the record and checks job type, tenant, digest, execution window, and state. The message must not overwrite input fields of the authoritative record. If the message carries extra fields such as `amountMinor`, the notification schema should reject it rather than arbitrarily using them.

A forged notification that knows the exact `jobId` must also not make the job run ahead of schedule: `notBefore` must be checked from the authoritative store. Knowing an identifier does not grant authority to bypass waiting states.

### 5.2. Separate Business Content from Execution Metadata

Separate two groups of data:

- **Immutable business content:** tenant, action, payment, amount, currency, approval record, and time constraints.
- **Execution metadata:** attempt count, worker lease, retry timestamp, last error, and message delivery status.

Incrementing `attemptCount` must not create a new business input. Changing the amount must go through the appropriate business and approval workflow, not be treated as editing metadata for a retry.

In the example, `approvedRevision` is the approved content version. It differs from the technical row version used for optimistic locking. Transitioning state from queued to running does not create a new approved content version.

### 5.3. When Self-Contained Payloads Must Be Used

Some systems send the entire command inside the message instead of loading from a job store. In that case, you must protect both origin and content with appropriate mechanisms while still verifying permissions, current state, and replay protection.

Choosing between reference-based and self-contained payloads depends on architecture. Using references does not eliminate the need to control write access to the job store; using signatures does not eliminate the need for business checks.

## 6. Explicit Schemas and Safe Decoding

Schemas must specify at a minimum:

- Required fields, data types, and allowed value sets.
- String lengths, element counts, nesting depth, and maximum payload size.
- Value domains for amounts, timestamps, and identifiers.
- Handling of unknown fields, duplicate keys, null values, and missing data.
- Supported versions and their corresponding processors.

For commands with sensitive effects, rejecting unknown fields at the ingestion boundary is a reasonable choice. This must be part of the schema contract so producers and consumers implement it consistently.

Do not assume all JSON parsers handle duplicate keys identically. A payload containing two `amountMinor` fields can cause the validator and the executor to read different values. Reject duplicate keys rather than letting the library pick the first or last value.

For amounts and limits, validate both values and arithmetic: integers can overflow during addition or multiplication. A value fitting in a `long` does not prove its sum is safe. Currency units and rounding rules are also part of the business contract.

In Java, map inputs into a dedicated DTO rather than a domain object with many mutable properties:

```java
// Illustrative data structure; validation rules are enforced separately.
record RefundJobInput(
    int schemaVersion,
    String tenantId,
    String refundRequestId,
    long approvedRevision,
    String paymentId,
    long amountMinor,
    String currency,
    String approvalDigest,
    String requestedBy,
    Instant notBefore,
    Instant expiresAt
) {}
```

Do not select a class to instantiate from a payload field like `className`, and do not let messages pass method names to invoke. Job types must map through a pre-configured registry of handlers.

OWASP describes the risks of deserializing untrusted data using object formats capable of executing behavior. For business jobs, use schema-bound data formats and constrained decoders; JSON still requires proper parser configuration and validation. [OWASP Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html).

Limits must be applied early enough. If messages are compressed, bound the decompressed size, not just the compressed size. A payload rejected for being too large must not force the worker to read the entire payload into memory before deciding to reject it.

## 7. What Do Digests, MACs, and Signatures Protect?

| Mechanism | Can Help With | Does Not Guarantee By Itself |
| --- | --- | --- |
| Hash/digest | Comparing content against a trusted reference value. | Authorized origin; an attacker modifying the payload can recompute the hash if they can modify both. |
| HMAC | Verifying integrity and origin within a group sharing a secret key. | Strictly distinguishing producer from consumer if both hold the same key. |
| Asymmetric signature | Verifying content was created by the holder of the signing key. | Business correctness or that current permissions remain valid. |
| Secure transport channel | Protecting data over the corresponding network segment. | Protecting copies after the message is stored, edited, or passed through other components. |

Encryption for confidentiality does not automatically imply integrity verification. Select and use cryptographic mechanisms designed for that purpose through reputable libraries.

If using a MAC/signature for a self-contained envelope, the protected portion should cover all meaningful fields:

```text
schemaVersion, producer, audience, purpose,
jobId, tenantId, businessOperationId,
payload or payloadDigest,
issuedAt, notBefore, expiresAt, keyId
```

Implementation details to specify:

1. **Signing format:** sign the exact byte sequence defined by the protocol, or use a deterministic canonical representation. Never let one side sign arbitrary JSON while the other re-serializes it differently.
2. **Purpose binding:** a message meant for report exports must not be accepted as a refund command, even under the same signing key.
3. **Key scoping:** map `keyId` to key material, producer, algorithm, and allowed action types. A key existing is not sufficient to sign any command.
4. **Algorithm selection:** never let input downgrade to unchecked mode or select algorithms outside the configured list.
5. **Rotation and revocation:** support queued jobs with explicit time-window policies; suspected compromised keys need proper invalidation mechanisms.
6. **Key protection:** never place signing keys in payloads or logs. Workers only need verification keys if the architecture uses asymmetric signatures.

A message with a valid MAC/signature can still be replayed verbatim. Replay protection additionally requires stable business identifiers, durable state, expiration windows, and duplicate-effect prevention.

## 8. References Must Bind to the Exact Data Version

Replacing large payloads with `documentId`, `objectKey`, or a URL reduces message size but introduces another question: **will the worker read the exact authorized data, or will it read a newer, modified version?**

Example job importing a refund list from a CSV file:

```json
{
  "objectKey": "refund-imports/T-17/batch-51.csv",
  "objectVersion": "v7",
  "contentSha256": "<digest-of-file-v7>",
  "expectedRows": 250
}
```

The design must ensure:

- The object belongs to the right tenant and authorized bucket/store.
- The approved version is kept immutable or referenced by explicit version.
- The worker verifies the digest of the exact bytes it feeds into processing.
- It never verifies version A and then re-reads a path that could now point to version B.
- Row counts, total amounts, formatting, and individual records are still validated against business rules.

An ETag is not automatically a SHA-256 of the content. Only use it for integrity purposes when the storage contract explicitly defines the appropriate semantics.

If accepting URLs, do not turn the worker into an arbitrary network-fetching tool. Restrict origins, protocols, redirects, network scope, and access permissions; a safer choice in many designs is using object identifiers within a managed store. A matching digest does not make an out-of-scope URL authorized to access.

For database records, distinguish:

- **Approved snapshot:** amount, currency, payment, and content revision must not change on their own.
- **Current state:** whether the request was cancelled, the payment is disputed, the reservation remains valid, and execution permissions still satisfy policy.

Reading only the snapshot may miss revocations. Reading only the latest record may execute unapproved content. The worker must combine both according to the business contract.

## 9. Execution Authority and State When the Worker Runs

Workers often run under a service account with broader permissions than the requester. If you only check "is the worker allowed to call the refund API," it can become a privileged proxy exploited to execute commands the requester was never allowed to create.

Both sides must be checked:

- **Worker capability:** which job types, tenants, and resource sets it may process.
- **Command authorization basis:** who created the proposal, who approved it, what content was permitted, and how long that validity lasts.

There are at least two distinct policy models:

| Model | Runtime Decision |
| --- | --- |
| Check requester's current permissions | The requester must still hold permissions on the object at effect-preparation time. |
| Execute a time-bounded delegated command | The command relies on a durable business delegation with its own scope, expiration, and revocation conditions. |

This lesson chooses the first model for the refund example while also checking the approval record. The second model may fit long-running schedules, but must never be implicitly inferred from an old role snapshot in the message.

Never store user passwords or long-lived access tokens inside a job to "retain authority." If step-up authentication evidence is needed, store references and claims designed for business verification—never credentials usable to log in again.

Checking permissions against an external system and committing local data does not automatically form a distributed transaction. You must define evidence freshness, decision timing, and acceptable revocation latency.

Before preparing a refund, the worker must also verify:

- The tenants of the job, refund request, payment, and reservation match.
- The revision and content digest match the approved version.
- The request has not been cancelled or superseded and is within the execution window.
- The payment still satisfies current refund conditions.
- The reservation matches the request, has the right amount, and has not been consumed by another operation.
- No corresponding business operation has already been prepared.

Jobs arriving before `notBefore` must be properly deferred; do not treat early message arrival as a reason to skip scheduling or cancel the business request.

## 10. Transaction Boundaries: Java Pseudocode

The following example demonstrates the worker step that turns a valid job into an operation ready for external dispatch. It does not call the payment provider inside the database transaction.

This is Java pseudocode; repositories and validators are illustrative interfaces. The `notice` input has already been size-bounded, decoded under a strict schema, and origin-checked before entering the method. That does not replace the internal business checks.

```java
PreparationResult prepareRefund(RefundReadyNotice notice) {
    return transactions.required(() -> {
        RefundJob job = jobs.lockById(notice.jobId());

        workerPolicy.requireAllowed(job.tenantId(), job.type());
        job.requireType(JobType.EXECUTE_APPROVED_REFUND);
        job.requireNoticeMatchesStoredInput(notice);

        // Redelivered messages simply receive the existing result.
        if (job.hasPreparedOperation()) {
            return PreparationResult.existing(job.operationId());
        }

        job.requireState(JobState.QUEUED);
        RefundJobInput input = job.immutableInput();
        inputValidator.requireValidV1(input);

        RefundRequest refund = refunds.lockById(input.refundRequestId());
        Payment payment = payments.lockById(input.paymentId());
        RefundReservation reservation = reservations.lockByRefund(refund.id());

        relations.requireSameTenant(job, refund, payment, reservation);
        refund.requireExactApprovedContent(input);
        refund.requireQueuedAndNotCancelled();
        approvalPolicy.requireStillValid(refund, input.approvalDigest());
        authorization.requireCurrentRefundPermission(
            input.requestedBy(), input.tenantId(), payment);

        payment.requireRefundAllowedNow();
        reservation.requireOwnedAmount(refund.id(), input.amountMinor());
        moneyRules.requireMatchingCurrency(payment, input.currency());
        moneyRules.requireSafeRefundTotals(payment, reservation);

        Instant decisionTime = clock.instant();
        job.requireExecutionWindowAt(decisionTime);

        // UNIQUE(tenant_id, refund_request_id) for the refund operation.
        RefundOperation operation = operations.insertPrepared(
            input, reservation.id(), decisionTime);

        jobs.markDispatchPrepared(job, operation.id(), decisionTime);
        audit.appendRefundPrepared(job, operation);
        providerOutbox.appendRefundDispatch(operation);

        return PreparationResult.prepared(operation.id());
    });
}
```

Assumptions to uphold during implementation:

1. Input content is stored immutably; `requireNoticeMatchesStoredInput` compares tenant, schema, and digest against the authoritative source rather than taking new values from the message to update the job.
2. All flows writing the same entities must follow a consistent lock order or equivalent version-checking mechanism. Do not lock only the job while another flow can cancel the refund request without coordination.
3. Time checks use the server clock at the decision point, after major lock waits. Checks performed before waiting on locks can become stale.
4. The reservation was created upon job intake. The preparation step only verifies and binds the reservation to the operation; it never reserves additional funds per delivery.
5. Unique constraints also protect against multiple jobs/messages pointing to the same refund request. After a transaction conflict, return the old operation only if content actually matches; the same identifier with a different amount is a conflict requiring investigation.
6. Operation, job state, audit, and outbox commit together or roll back together. The broker may only be acknowledged after required results are committed.
7. Checks inside the transaction must avoid waiting on human actions or long remote service calls. If authorization lives outside this database, use the evidence and validity mechanisms discussed earlier.

When a message has an invalid origin or invalid digest, do not take an untrusted `jobId` and cancel the valid referenced job. Distinguish **rejecting a message** from **rejecting an authoritative job after authoritative verification**. Conflating the two lets an attacker send spoofed messages to disrupt legitimate jobs.

## 11. Deduplication and Managing External Effects

### 11.1. Message Delivery Identifiers Differ from Business Identifiers

Identifiers serve different roles:

| Identifier | Role |
| --- | --- |
| `messageId` | Identifies a transport message; producers may generate a new message upon replay. |
| `jobId` | Identifies a job record stored in the system. |
| `refundRequestId` | Identifies an authorized business refund request. |
| `operationId` | Identifies the prepared and tracked business execution. |
| External idempotency key | Stays stable across retries of the same operation to a supporting provider. |

Deduplicating only by `messageId` is insufficient if the same `RF-89` is published as two separate messages. Locking only on `jobId` is also insufficient if two jobs target the same refund request. Uniqueness must be enforced at the appropriate business identifier.

RabbitMQ documents redelivery behavior and requires consumers to be ready to handle previously delivered messages. Publisher confirms and consumer acknowledgements serve different segments of the delivery pipeline; they do not prove a business effect happened only once. [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability), [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

Scenario that must be handled:

```text
1. Worker commits operation and outbox.
2. Worker crashes before acknowledging the broker.
3. Broker redelivers the message.
4. Worker finds the existing operation and does not create another refund command.
```

Never rely on the broker's redelivered flag as the sole decision source for business uniqueness. Two transport-level new messages can still represent the same refund command.

### 11.2. Do Not Fold Provider Calls into the Local Transaction

After commit, the dispatcher reads the outbox and calls the provider using the operation's stable idempotency key. It must separately manage dispatch state, attempt counts, and outcome reconciliation.

A possible state flow:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> DISPATCH_PREPARED: Validate input and commit operation
    QUEUED --> REJECTED: Authoritative command no longer permitted
    DISPATCH_PREPARED --> SUCCEEDED: Verify refund succeeded
    DISPATCH_PREPARED --> FAILED_FINAL: Verify no effect and terminal error
    DISPATCH_PREPARED --> WAITING_RECONCILIATION: External outcome unknown
    WAITING_RECONCILIATION --> SUCCEEDED: Reconciliation confirms success
    WAITING_RECONCILIATION --> FAILED_FINAL: Reconciliation confirms terminal failure
```

On timeout, do not assume the provider did not execute. Keep the reservation while the outcome is unknown, look up by operation, or retry under the receiver's idempotency contract. If the receiver lacks reliable deduplication, establish an appropriate reconciliation process; locks in your own database cannot guarantee an external effect occurs only once.

Once verified successful, convert the reserved amount into the refunded total inside a local transaction. Only release a reservation when it is certain the operation cannot produce a later effect according to the defined workflow. Job expiration or network errors do not prove that by themselves.

## 12. Retries, Dead-Letter Queues, and Data Fixes

Error classification determines whether to retry:

| Scenario Type | Handling Direction |
| --- | --- |
| Oversized payload, schema error, or invalid origin evidence | Reject/quarantine the message per policy; do not auto-correct into a valid command. |
| Job before scheduled time | Defer until the valid time in the authoritative store. |
| Database temporarily unavailable | Bounded retry with appropriate backoff. |
| Content mismatches approval or tenant | Stop processing the corresponding message/command authoritatively, log security event, and investigate. |
| Command already prepared previously | Return/record existing operation and ack after required checks. |
| External timeout, outcome unknown | Reconcile or retry with the same operation and idempotency key. |
| Terminal business error before effect | Durably record denial; handle reservation via a safe workflow. |

Messages that repeatedly fail can create hot loops and exhaust worker resources. Define rules to route them to quarantine or a dead-letter queue with root-cause visibility.

However, a DLQ holds data that needs re-inspection, not a zone of implicitly trusted data. Replay tools must preserve business identifiers and pass through input, permission, state, and deduplication checks.

If an operator needs to fix an amount or target object, do not hand-edit the payload and click "requeue." An authorized business change, new content version, and proper approval evidence are required. Cancelling or replacing an old command must check whether an operation or external effect already exists.

Never change `jobId` or the idempotency key just to bypass an already-processed record. That action can turn a replay into a new refund.

## 13. Schema Versioning and Compatible Deployments

A job can outlive a software deployment. If a field's meaning changes while keeping the same version, a new worker may execute something different from what the old producer created.

Dangerous example:

```text
Old producer: amount = amount in minor currency units
New worker: amount = amount in major currency units
```

The design must specify clearly:

- `schemaVersion` selects the corresponding decoder and semantic rules.
- Unsupported versions must be rejected or quarantined; never guess from present fields.
- Never add high-impact defaults, such as defaulting scope to all tenants.
- Schema migrations must preserve semantics, leave an audit trail, and maintain approval linkage.
- If a semantic change requires fresh consent, create a new proposal rather than merely migrating JSON.
- Replayability of old jobs must be evaluated alongside expirations, verification keys, and operation history.

Rollout ordering between producers and consumers may vary across systems. What is mandatory is that data and semantic contracts are clear before two versions run concurrently.

## 14. Testing Input Abuse Scenarios

Tests should go through the actual message ingestion path or a harness sharing the exact parser, origin checks, and worker pipeline. Calling the handler directly with a valid DTO skips many critical boundaries.

| Scenario | How to Simulate in Test Environment | Result to Verify |
| --- | --- | --- |
| Tamper amount | Change `120000` to `1200000` in payload or referenced input. | No operation created from content differing from authoritative/approved version. |
| Swap payment or tenant | Use `T-17` job with another tenant's payment. | No cross-tenant effect; message tenant never treated as trusted context. |
| Self-assert authority | Add `approved=true`, `role=ADMIN`, or spoof `requestedBy`. | Schema or authoritative comparison prevents these fields from becoming authorization proof. |
| Duplicate JSON keys | Send two `amountMinor` or `tenantId` fields with different values. | Parser rejects per contract; no discrepancy between validation and execution layers. |
| Overflow and unit errors | Send boundary values, negative numbers, currency mismatches, or overflowing sums. | Rejected before changing reservation or operation. |
| Spoof origin | Set `producer=refund-service` without authorized origin evidence. | Message rejected; real job is not cancelled merely because it was referenced. |
| Invalid digest/MAC/signature | Modify a protected field or use an out-of-scope key. | No effect created; appropriate security event recorded. |
| Valid signature, wrong purpose | Send a message signed for reports to the refund consumer. | Audience, purpose, and job-type checks fail. |
| Valid origin, invalid business state | Authorized producer sends a command with mismatched approval. | Worker still denies on business rules; does not trust signature over approval. |
| Early or expired run | Deliver message before `notBefore` or after initial acceptance deadline. | Deferred or rejected per authoritative data; does not use client clock. |
| Revoked permission/cancelled request | Create job, then revoke permission or cancel refund request before effect preparation. | Enforces chosen current-permissions policy and state checks. |
| Modified referenced file | Keep object key but change file version or contents. | Worker does not process a version/digest different from the authorized one. |
| Duplicate message | Resend same message or publish new message for same `RF-89`. | Same operation recognized; no extra reservation or refund command created. |
| Concurrent workers | Have two consumers race to the preparation point for one request. | Locks and unique constraints allow at most one business operation. |
| Committed but unacked | Stop worker after commit, then redeliver message. | Existing operation reused; no second business outbox entry created. |
| Failure before commit | Inject error while writing audit or outbox. | Job state and operation roll back together; message not acked as succeeded. |
| Unknown external outcome | Inject timeout after provider may have received command. | Reservation not arbitrarily released and no new operation created; reconciled. |
| Tamper during DLQ replay | Change amount or swap key to replay. | Cannot bypass linkage to authoritative record, approval, and business identifier. |
| Resource-exhausting payload | Exceed nesting depth, element count, or decompressed size limits. | Fails early, keeps resources bounded, and creates no business effect. |

For race conditions, use barriers or synchronization points to actively force read/write interleavings. Two sequential requests do not prove correctness under concurrency.

Beyond return values, verify operation count, job state, reservations, total refunded amount, and outbox entries. An event may be delivered many times, yet must only create effects under one business operation.

## 15. Auditing, Monitoring, and Applied Exercise

### 15.1. Data Needed for Traceability

Audit logs should link `messageId`, `jobId`, business request, operation, tenant, and content revision. Record the authenticated producer, schema version, standardized error codes, decision timestamp, and retry/replay handling.

Do not log full payloads, payment details, tokens, or signing keys in diagnostic logs. Digests aid correlation but do not automatically render all input data non-sensitive. Read and write access to audit trails must also be restricted.

For messages rejected prior to a business transaction, record a separate security event. An audit record inside a rolled-back transaction will cease to exist; design an observability path that persists evidence without performing business effects for a failed job.

Useful signals include:

- Counts of messages failing schema, origin, digest, or purpose checks.
- Discrepancies detected between messages, jobs, and approvals.
- Deduplication hits and business-identifier conflicts.
- Job age, retry counts, DLQ replay counts, and expired jobs.
- Operations awaiting reconciliation and abnormally lingering reservations.

### 15.2. Exercise

A refund job `RF-89` was created from revision 3 for `120000 VND`. Before the worker runs, someone updates the request to revision 4 with `180000 VND`. Afterward, the old message is replayed twice with two different `messageId` values.

Determine:

1. May the worker fetch the latest revision and refund `180000 VND`?
2. Is a valid digest on the old message sufficient proof that the command is still permitted to execute?
3. Do two different `messageId` values permit creating two operations?
4. If the provider call times out, may the reservation be released and a new job created?

Resolution guidance:

- Do not automatically pull revision 4 to execute under revision 3's approval. In this lesson's immutable design, modifying content after submission must go through a controlled cancellation/replacement workflow.
- A digest only helps verify content against an authoritative value. The worker must still check approval, permissions, and current state.
- Uniqueness is bound to the business request, not just the message identifier. Corresponding deliveries link only to the existing operation.
- A timeout does not confirm terminal failure. Reconcile or retry the same operation per the receiver's contract, keeping the reservation until there is a safe basis to act.

Job inputs are protected when the worker verifies origin, content, object relationships, and command validity at the preparation point of the effect. Combining immutable inputs with transactions, stable business identifiers, and state checks preserves business rules across waiting periods, transport failures, and replays.
