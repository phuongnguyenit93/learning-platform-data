# Command replay scenario

## 1. Objectives and scope

In the **Replay Protection** chapter of the business logic security module, a command replay is a situation where a state-changing command is sent or processed again, putting the system at risk of executing an additional business side effect beyond the original intent.

"Command" in this lesson refers to an action such as a refund, approval of a record, point transfer, or order confirmation; it is not an operating system command.

After this lesson, you will be able to:

- Describe the path of a replayed command, from the client to the database and external services.
- Distinguish between a valid retry, an intentional replay, and a new business intent.
- Identify command identity, deduplication scope, and invariants to preserve.
- Explain why authentication, signatures, timestamps, or idempotency keys alone are not sufficient.
- Choose the appropriate handling outcome when a command is in progress, completed, or has an unknown outcome.
- Write test scenarios to detect duplicate execution and privilege bypass during replay.

The running example is a full refund of an already-paid payment transaction. The "at most once" rules in this example belong to this specific contract; do not mechanically apply them to business workflows that allow multiple partial refunds.

## 2. Scenario: a refund command is received twice

### 2.1. Business context

The system holds server-managed facts:

| Component | Illustrative value |
|---|---|
| Tenant | T-A |
| Payment transaction | CAP-981 |
| Captured amount | 1,000,000 VND |
| Refund intent | RI-42 |
| Intent state | APPROVED |
| Approved version | 7 |
| Approved amount | 1,000,000 VND |
| Refund destination | Original payment method |

An employee is authorized to submit a refund command based on intent RI-42. A valid command must bind to the exact tenant, transaction, approval record, and approved version.

Illustrative request:

~~~http
POST /api/refund-intents/RI-42/commands HTTP/1.1
Host: payments.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 8a914a15-ff5f-4ad0-86ef-0ab454bf5bef

{
  "type": "EXECUTE_FULL_REFUND",
  "expectedVersion": 7,
  "amount": 1000000,
  "currency": "VND"
}
~~~

The tenant and principal must be derived from a trusted authentication context and authorization check; do not use an arbitrary `tenant_id` in the body as the basis of authority.

`amount` and `currency` are client-proposed or confirmation data. The server must cross-check them against the approved record and the original transaction, and must not use them to create a new refund entitlement on its own.

### 2.2. Sequence when the response is lost

1. The client sends command C1.
2. The server checks the caller and the approval record.
3. The payment service executes the refund.
4. The connection drops before the client receives the response.
5. The client does not know whether the operation succeeded, so it resends C1.
6. A buggy server treats the second receipt as a new command and calls the refund again.

The bug can occur even if the resend has no malicious intent. A malicious caller can also save their own valid request and resend it multiple times, or change the idempotency key to attempt to bypass the deduplication layer.

There is no need to assume the attacker broke TLS. A user who has permission to send a request already knows the content of that request.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant P as Payment service
    C->>A: Send command C1
    A->>P: Request refund
    P-->>A: Refunded
    A--xC: Response lost
    C->>A: Resend command C1
    Note over A: If old command is not recognized
    A->>P: New refund request
    Note over A,P: Risk of additional business effect being executed
~~~

Some payment services may themselves block exceeding the captured amount. That is not enough to conclude the application is safe: the internal ledger, reward points, emails, or intent state can still be updated twice. In other business workflows, an external system may also allow multiple similar operations.

### 2.3. What must be protected?

Under the contract of the example:

~~~text
Each approved refund intent -> at most one logical refund operation.

Each payment transaction -> at most one successful full refund.

Amount, currency, and destination -> within the approved scope.

Resending the same command -> creates no additional business effect.

Receiving the same payment confirmation again -> does not post to the ledger again.
~~~

A "logical operation" is the stable identity of an intent accepted by the system. An operation may require multiple network send attempts and multiple reconciliations; the number of attempts is not the number of times the business effect may be applied.

## 3. How are replay, retry, and a new command different?

### 3.1. Retry describes the reason; replay describes the repetition

A retry is typically an effort to recover after a timeout, network loss, or transient error. Replay describes a message or command being submitted for processing again, which may be legitimate or intentionally abusive.

The server usually cannot infer the caller's intent from two identical requests. The contract should specify outcomes based on command identity and persisted state, rather than trying to guess whether the caller acted accidentally or intentionally.

### 3.2. Identical content does not necessarily mean identical intent

Two commands transferring 100 points to the same recipient could be:

- One transfer resent due to a timeout.
- Two independent transfers that the user genuinely wants to execute.

If the system only compares the body, it may mistakenly merge two valid commands. If it only treats every incoming HTTP call as a new command, it may duplicate a single transfer.

There must be a way to express intent identity, such as an idempotency key within a defined scope or a command ID tied to a business record.

### 3.3. Variants to distinguish

| Subsequent submission | Meaning to consider | Handling in the illustrative contract |
|---|---|---|
| Same key, same content, same scope | Same command resent | Return the old receipt or in-progress status |
| Same key, changed amount | Reusing command identity for different content | Report conflict, do not execute the new content |
| New key, still using RI-42 which has been accepted for processing | New request pointing to an already-consumed intent | Do not create a second refund operation |
| New key, new intent for the same CAP-981 already fully refunded | Bypassing deduplication layer with a new identity | Full-refund invariant must block |
| Same key string but different tenant | Two independent scopes | Do not share receipts or leak results |
| Same command, expired access token | Call is not validly authenticated | Do not skip authentication because the command already exists |
| Message redelivered by broker | Same intent received again by consumer | Do not apply additional business effect |

A new key can make a request "new" at the API layer, but it does not turn a consumed record back into an unused one.

## 4. Four types of identity that should not be mixed up

### 4.1. Request ID or attempt ID

Identifies a single transmission or a single reception. Used to track logs, latency, and errors.

Two retries can have two different request IDs even for the same command.

### 4.2. Idempotency key

Indicates which submissions the caller wants treated as the same command within the API contract scope.

An illustrative scope is:

~~~text
scope = (tenant_id, caller_scope, command_type)
lookup = (scope, idempotency_key)
~~~

`caller_scope` can be the principal or a stable integration application identity. Do not use the raw access token as the scope because the token can change upon refresh.

This is a design choice, not the only rule. If multiple employees can continue the same record, the record itself still needs a shared business identity to prevent two people from creating two operations.

### 4.3. Business intent ID or command ID

Identifies the approved business intent, such as RI-42 and its EXECUTE_FULL_REFUND command.

A server-issued ID does not create security by itself. The server must still check tenant, object-level authorization, state, and the relationship between the ID and the approved data.

### 4.4. Operation ID and message ID

An Operation ID identifies work accepted by the system, for example RF-501.

A Message ID identifies a message sent to a worker. One operation can produce multiple message types and have multiple delivery attempts.

Do not use the message ID as the sole basis for a business invariant: the same operation can be wrapped into a new message with a different ID.

Relationship mapping:

~~~text
Business intent RI-42
  -> command EXECUTE_FULL_REFUND
  -> operation RF-501
     -> HTTP attempt REQ-1
     -> HTTP retry REQ-2
     -> outbox event EVT-1
     -> delivery attempt DEL-1
     -> delivery retry DEL-2
~~~

The number of requests, the number of messages, and the number of successful business effects are three distinct quantities.

## 5. What does idempotency mean in this scenario?

Idempotency requires that repeating the same operation does not change the intended effect compared to executing it once. This is also the core of the idempotent method definition in [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

Intuitively, this can be expressed as:

~~~text
apply(C, apply(C, S)) is equivalent to apply(C, S)
for the business effect defined by C's contract.
~~~

Logs of two receptions may differ. Idempotency does not require every observable state of the system to be identical, but it requires clearly defining which effects are allowed to occur only once.

In the refund example:

- There may be two access logs because there were two submissions.
- There may be two audit records for the two attempts.
- There is only one logical refund operation for the approved intent.
- There is no additional refund or ledger entry solely because the request was replayed.

You cannot simply add an `Idempotency-Key` header and assume the server enforces that contract. The server side must actually bind the key to the content and handle contention atomically.

Do not rely on the HTTP method name to guess the safety of a poorly written endpoint. For example, changing the refund route to `PUT` does not automatically eliminate calling the payment service twice.

## 6. Why familiar measures are not enough

| Measure | Practical value | What is still missing for command replay |
|---|---|---|
| HTTPS/TLS | Protects the transport channel between TLS endpoints | A legitimate sender can still resend the command |
| Access token | Authenticates the caller and supports authorization decisions | The same caller can repeat the operation |
| Signature or HMAC | Verifies authenticity and integrity of the signed parts | A valid old message can still be replayed |
| Timestamp | Limits accepted age | Multiple submissions are still possible within the valid window |
| Single-use nonce | Identifies a message that has already been used | A retry re-signed with a new nonce can still carry the same intent |
| Idempotency key | Identifies repeated commands within a scope | A new key must not bypass business invariants |
| Rate limit | Restricts frequency | Two requests are enough to cause a bug if only one is allowed |
| In-memory application lock | Coordinates within a single process | Cannot coordinate across multiple instances or across restarts |
| Disabling the button on the UI | Reduces accidental double-submissions from the interface | Does not constrain direct API calls or infrastructure retries |

Layers can work together. For example, a nonce protects a signed message, an idempotency key protects retrying a command, and intent state and constraints protect the right to create an operation.

Do not collapse everything into a single "request is valid" flag. Caller validity, message freshness, and permission to apply an intent are separate decisions.

## 7. Describing a clear processing contract

The following illustrative design uses an asynchronous API.

### 7.1. First reception

When the command is accepted, the server creates operation RF-501 and returns:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/refund-operations/RF-501

{
  "operationId": "RF-501",
  "intentId": "RI-42",
  "acceptance": "ACCEPTED"
}
~~~

202 means accepted for processing per the contract; it must not be interpreted as meaning the money has already been successfully refunded.

Current progress information is queried via the operation resource with corresponding authorization checks.

### 7.2. Same key and same command

After authentication and authorization to read the result, the server returns the stored acceptance receipt, still referencing RF-501. It does not create RF-502 and does not create an additional intent to call the provider.

In this contract, the receipt is the result at the time of acceptance. If RF-501 later completes, replaying the 202 receipt does not claim the current status is still pending. The client uses the status endpoint to learn the latest outcome.

A different API might return the current status. Choose one contract and test against that exact contract.

### 7.3. Same key but different content

The server returns a conflict error with an application code such as `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_COMMAND`. It does not overwrite the content bound to the key.

409 is one option for the illustrative API, not a mandatory code for every system.

### 7.4. Command currently being accepted by another transaction

The server can wait for a bounded period and then return the committed receipt, or return an in-progress status so the client retries according to policy.

An expired wait period must not be used as a reason to allow a second transaction to execute the same command.

Nor should the system conclude "succeeded" merely because it sees a placeholder marker without a business outcome.

### 7.5. New key but the record has already been consumed

In the example, the server refuses to create a new operation for RI-42 and may return the code `INTENT_ALREADY_SUBMITTED`.

Only provide a link to the old operation if the caller has permission to read it. Changing the key does not alter the approval or state of the record.

## 8. Binding the key to the exact content and authorization

### 8.1. Command fingerprint

A receipt must store a fingerprint of the command's meaning, not just the key.

Data that may need to be included in the fingerprint:

~~~text
fingerprint_schema_version
tenant_id
caller_scope
command_type
target_intent_id
capture_id
approved_snapshot_id or approved_version
expected_version
amount in the defined currency unit
currency
refund_destination_reference
~~~

The exact list depends on the API. The key point is that attributes changing the target object, amount, destination, or approval scope must be bound.

A hashed fingerprint is not proof that the caller is authorized. It only supports comparing content identity under a defined contract.

### 8.2. Intentional canonicalization

Do not concatenate fields with an arbitrary delimiter and assume the result is always unambiguous. Use a canonicalization format with an explicit schema and rules:

- Consistent representation of IDs and enums.
- Exact rules for whether an absent field differs from null.
- Defined units and representation for monetary amounts; avoid binary floating-point for money.
- Resolve default fields before computing the fingerprint.
- Version the canonicalization algorithm when upgrading the API.

Hashing raw JSON bytes distinguishes even whitespace changes or property ordering. That can be usable if the API defines commands byte-for-byte, but it does not automatically equate to comparing business semantics.

Tokens, trace IDs, retry timestamps, and transport nonces typically change across attempts. Do not include them in the intent fingerprint if the contract requires retries to still recognize the same command.

### 8.3. Authentication and authorization must also be evaluated on replay

A dangerous bug is:

~~~java
// Wrong approach: return cached response before authentication and scope checks.
Receipt receipt = receipts.findByKey(request.idempotencyKey());
if (receipt != null) {
    return receipt.response();
}
authenticateAndAuthorize(request);
~~~

Someone who knows or guesses the key can receive another person's result if the key lookup lacks scope.

The correct flow must authenticate the caller, establish a trusted tenant and caller scope, and only return results the caller is authorized to read.

Distinguish two permissions:

- **Execute a new command:** requires authorization and business conditions at the time the operation takes effect.
- **Re-read an old result:** requires permission to read the operation or receipt under current policy.

Revoking permission to submit new commands does not automatically decide whether a user may still read their own history; that is a policy that must be explicitly written. Whichever policy is chosen, replay must not bypass it.

For an already-completed command, do not re-check the old `expectedVersion` as if starting a new command and accidentally reject every retry. First determine whether it is indeed the old command, then apply result-read authorization. For a new command, current version and state must be checked.

## 9. Keeping deduplication decisions and business changes in the same transaction

### 9.1. Faulty check-then-act pattern

~~~java
if (!receipts.exists(scope, key)) {
    PaymentResult result = paymentProvider.refund(newRefundRequest());
    receipts.save(scope, key, result);
    return result;
}

return receipts.load(scope, key);
~~~

Two requests can both see "does not exist" and both call the refund. Additionally, the application can crash after the payment service succeeds but before saving the receipt.

Adding `synchronized` to this code block does not fully solve the issue across multiple instances, and still does not create an atomic transaction between the database and the provider.

### 9.2. Data-level constraints

A design can use the following constraints:

| Data | Illustrative constraint | What is protected |
|---|---|---|
| Command receipt | Unique by tenant, caller scope, command type, key | One key cannot simultaneously accept two contents within the same scope |
| Refund operation | Unique by tenant and refund intent | One intent does not create multiple operations |
| Full-refund reservation | Unique by tenant and capture | Two different intents do not both consume the full-refund entitlement |
| Ledger application | Unique by tenant, operation, and specific entry type | Duplicate confirmation does not post the same effect again |
| Initialization outbox | Unique by tenant, operation, and type `REFUND_REQUESTED` | Does not create duplicate startup intents for the same operation |

The full-refund constraint must reside in the authoritative data source and cover in-progress operations as well. Counting only succeeded refunds and allowing two new refunds to run concurrently still leaves a window to violate the invariant.

If an operation has an unknown outcome, do not automatically release the reservation. Only consider releasing it when there is sufficiently strong evidence that the external effect did not occur and policy permits it.

### 9.3. Command acceptance transaction

The following flow is pseudocode illustrating processing boundaries, not a complete implementation:

~~~text
Authenticate caller.
Validate request structure and derive trusted scope.
Canonicalize command.

BEGIN TRANSACTION

  Claim key via an atomic operation with a unique constraint.

  If key already exists:
      Compare fingerprint.
      If different: report conflict.
      If identical: check permission to read receipt/operation.
      Return the receipt or status allowed by the contract.

  If key was just claimed:
      Read and lock the intent for the correct tenant.
      Check execute permission on the intent.
      Check approval, version, and state.
      Verify amount, currency, and destination against server data.
      Acquire the full-refund reservation for the transaction.
      Create one operation.
      Transition the intent to QUEUED using state/version conditions.
      Write one REFUND_REQUESTED outbox event.
      Finalize the receipt linked to the operation.

COMMIT

Return the committed receipt.
~~~

An incomplete placeholder record must not be committed and then treated as a successful result. If the business decision is rejected in this model, the transaction rolls back the key claim as well. An API that wants to persist final rejections as well must separately define which outcome types are remembered.

On a unique conflict, how to proceed depends on the database and transaction manager. Do not catch every unique error and return "success". You must identify which key, intent, or reservation caused the conflict; if the transaction has been aborted, roll back and re-read in an appropriate transaction.

### 9.4. Conditional state transition

Example for the intent transition part:

~~~sql
UPDATE refund_intent
SET state = 'QUEUED',
    operation_id = :operation_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :intent_id
  AND state = 'APPROVED'
  AND version = :expected_version;
~~~

Only an updated row count of 1 allows finalizing the acceptance branch. A result of 0 must be classified according to the contract: stale version, unsuitable state, or intent already accepted for processing.

This `UPDATE` statement is only one part of the transaction. It does not by itself check permissions in another source, does not replace the per-capture reservation, and does not prove that the provider has refunded the money.

If permissions or approved content can change concurrently, the design must protect the relationship between them and the state transition step. An earlier permission check does not guarantee permission is still valid at the decision point.

## 10. Boundaries with external services and unknown outcomes

### 10.1. Why a local transaction is not enough

A database rollback cannot claw back a refund that the provider has already executed. An outbox persists the send intent within the business transaction, but the worker can still resend after a failure.

Therefore, it is necessary to combine:

- A stable Operation ID across all attempts.
- A provider-side deduplication key, if the protocol supports it.
- Outcome lookup using a stable operation/reference.
- Recording outcomes and posting to the ledger once on the application side.
- Reconciliation when it is unknown whether the external effect occurred.

The provider key should be derived from the stable operation identity and appropriate account scope. Do not generate a new key for each attempt of the same operation.

### 10.2. State machine must express uncertainty

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED: Command committed
    QUEUED --> IN_FLIGHT: Worker starts sending
    IN_FLIGHT --> SUCCEEDED: Confirmed succeeded
    IN_FLIGHT --> FAILED_FINAL: Confirmed not executed and terminal error
    IN_FLIGHT --> UNKNOWN: Timeout or connection lost
    UNKNOWN --> SUCCEEDED: Reconciliation finds already executed
    UNKNOWN --> FAILED_FINAL: Confirmed not executed and will not continue
~~~

A timeout is information about the application's observation, not proof that the provider has not refunded the money.

In the `UNKNOWN` state:

1. Do not create a new operation just to retry faster.
2. Look up or reconcile using the same identifier.
3. If the protocol allows retries, reuse the same identity and key per the provider's contract.
4. Maintain business invariants while no conclusion has been reached.
5. Only update the final outcome when corresponding evidence exists.

You cannot promise "exactly once" across multiple systems solely with a unique constraint in a local database. You must state the scope of the guarantee clearly: logically accepting a command once, potentially repeated message delivery, and deduplicated business effect application at each boundary.

### 10.3. Provider policies must be read individually

For example, Stripe API v1 describes saving results by idempotency key after the endpoint begins executing, validating parameters on key reuse, and having a key pruning policy. Do not generalize that contract to every API or every version. See [Stripe's idempotent requests documentation](https://docs.stripe.com/api/idempotent_requests).

When integrating a specific provider, determine the key retention period, which error types are remembered, how concurrent requests are handled, and how to look up an unknown outcome. The application's refund invariant must not depend entirely on how long the provider remembers a key.

## 11. When commands are signed: message replay and intent replay

For machine-to-machine APIs, commands may be signed or MACed. A valid signature does not by itself prove the message has never been used.

[RFC 9421, Section 7.2.2](https://www.rfc-editor.org/rfc/rfc9421.html#section-7.2.2) discusses signature replay risks, covering sufficient message components, and using nonces along with timing information to limit replay.

A policy must define:

- Which signers are authorized to execute this command type.
- Which method, target, body or verified digest, and security parameters must be covered by the signature.
- Acceptable time limits and clock skew.
- Uniqueness scope of the nonce, such as by signing key identity and audience.
- How used nonces are recorded via an atomic operation.
- How to handle unavailability of the replay-check store.

Data outside the signed scope does not automatically become trustworthy merely because another part of the request is signed.

For example, a timestamp only bounds the window:

~~~text
The message is valid within a time window.
Within that window, a copy can still be sent multiple times.
~~~

The nonce must be remembered long enough not to be forgotten while the corresponding signature is still accepted, accounting for the time policy and clock skew.

On the other hand, a legitimate client may re-sign a retry with a new timestamp and a new nonce. In that case the transport message is new, but the business command is still C1. The system still needs an operation ID, idempotency, and business invariants.

Do not use a nonce as a complete replacement for command identity if every valid retry is required to have a different nonce.

## 12. Retention periods and "forgetting what was done" bugs

### 12.1. Receipt TTL is not an invariant expiration

Suppose the idempotency store deletes receipts after a retention period. Someone resending an old request afterward can cause the lookup layer to treat the key as never seen before.

That must not revert RI-42 to `APPROVED` or grant CAP-981 another full-refund entitlement.

Layers have different lifecycles:

| Data | Purpose | Decision required |
|---|---|---|
| Response cache | Fast return of stored results | Can the response be reconstructed from the operation once the cache expires? |
| Command receipt | Binds a key to a command | After what period does the API allow key reuse, and how is it handled? |
| Used nonce | Prevents replay of signed messages | When is the corresponding message guaranteed to no longer be accepted? |
| Consumed intent and operation | Maintains history of business intents | How is an already-executed action still recognized after archiving? |
| Ledger or deduplication marker | Preserves correctness of financial/internal effects | Is there still sufficient evidence when an old event is redelivered? |

There is no single TTL suitable for all commands. Choose based on retry likelihood, message redelivery duration, business lifecycle, and how data is archived long-term.

### 12.2. Restarts and multiple instances

If "already processed" information only lives in a local map or cache, a restart can make the system forget the command. Two instances can also simultaneously accept the same key.

The authoritative data source needs durability and an appropriate contention arbitration mechanism. Caches can speed up lookups but must not lose constraints when evicted.

### 12.3. Leases with locks and slow workers

An expired lease does not prove the previous worker stopped or that the provider has not processed the request. The old worker can continue after a new worker has been assigned the job.

A mechanism is needed to prevent writes from stale ownership, maintain a stable operation identity, and deduplicate external effects per protocol capabilities. Lock renewal does not replace these invariants.

## 13. Consumers and callbacks also have replay scenarios

A properly accepted command can still be executed twice at a later step:

~~~text
Outbox stores REFUND_REQUESTED for RF-501.
Worker receives message, calls provider, then crashes before ACK.
Broker redelivers message.
New worker continues processing RF-501.
~~~

Additionally, the provider may send multiple callbacks for the same refund, or there may be multiple event IDs describing changes related to the same operation.

Therefore, two types of deduplication are needed:

- **Message deduplication:** identify events within the appropriate source scope.
- **Business effect deduplication:** constrain the operation and specific effect type, regardless of how many events arrive.

For example, a "refund succeeded" callback arriving twice must not create two refund ledger entries. If two different event IDs both confirm one refund, deduplicating by event ID alone does not protect sufficiently.

Marking a message as processed and recording the local effect must have an appropriate atomic boundary. Marking first and crashing can lose the effect; recording the effect and crashing before marking can create duplicates if there are no additional constraints.

Callbacks also need source authentication and reconciliation of account, operation, amount, and currency; an event with a valid signature must still be mapped to the correct application object.

## 14. Turning the scenario into tests

Do not assert only the number of successful HTTP responses. An error response can still accompany an effect that already happened.

Minimum matrix for the example:

| Case | Action | Expected observation |
|---|---|---|
| Valid acceptance | Submit a command matching approval | One operation, one startup intent, data matching snapshot |
| Sequential retry | Resend same scope, key, and content | Same operation, no additional effect |
| Retry after lost response | Command committed but response dropped | Old operation is retrieved |
| Two concurrent requests | Same key, same command, two transactions | Only one branch creates the operation |
| Key reused for different content | Same key, changed amount or target | Conflict, new content is not executed |
| New key for same intent | RI-42 already accepted | No second operation created |
| New intent for consumed capture | Change both key and intent | Reservation/invariant still blocks additional full refund |
| Different tenant | Use same key string | Does not receive other tenant's receipt or data |
| Permissions changed | Caller loses execute or read permission | Enforces current policy, not bypassed via cache |
| After restart | Reprocess old command | Durable data source still recognizes as processed |
| After cache expiration | Replay historical command | Business invariants still hold |
| Provider timeout | Unconfirmed whether refund succeeded | UNKNOWN or corresponding state; does not arbitrarily create new command |
| Message/callback redelivery | Same operation received multiple times | Does not post to ledger or grant benefits again |
| Replayed signed message | Same nonce still within acceptance window | Handled per message replay protection policy |
| Re-signed retry | New nonce but same command | Still maps to the old operation |

Key assertions can be written as:

~~~text
operation_count(tenant, intent) <= 1

successful_full_refund_count(tenant, capture) <= 1

ledger_application_count(operation, refund_effect) <= 1

recorded_amount = approved_amount
recorded_currency = approved_currency
recorded_destination = original_payment_destination

Every receipt returned to a caller is within the scope they are authorized to read.
~~~

To catch races on the acceptance path, place synchronization points aligned with the key-claiming or state-transition algorithm. Do not merely send two requests "almost at the same time" and assume a race window was created.

To test lost response after commit, inject the disconnection right after commit. A test that disconnects before the command is accepted only tests a different scenario.

When mocking the provider, distinguish the number of network calls from the number of applied effects: retrying with the same provider key can make multiple calls yet produce only one effect. Both metrics are useful, but they have different meanings.

## 15. Design smells vulnerable to abuse

When reading a command-handling flow, look for these signs:

- Controller calls an external service before establishing a durable operation identity.
- Key check via SELECT then INSERT without an atomic arbitration mechanism.
- Key remembered only in a single instance's memory.
- Same key with a new payload is accepted without comparing fingerprints.
- Receipt lookup is not scoped by tenant or caller scope.
- Cache hit returned before authentication or read-permission checks.
- A new key causes an already-processed intent to run again.
- `APPROVED` is checked without binding to the approved version and content.
- Timeout is directly translated into "nothing was done".
- Worker retries with a new provider key for the same operation.
- TTL-based deletion of deduplication markers also wipes out evidence that the intent was consumed.
- Duplicate callbacks create extra ledger entries even though the final status remains `SUCCEEDED`.

A final state that looks correct does not prove the process is safe. Two writes can both leave the status as `REFUNDED` while having generated two payouts or two benefits.

## 16. Practice

### Exercise 1: Classify the second submission

For the RI-42 refund command, decide how to handle four cases:

1. Same key, same body, refreshed token but still the same principal.
2. Same key, amount changed from 1,000,000 to 2,000,000.
3. New key, still using RI-42 which has already been accepted.
4. Same key string, coming from a different tenant.

For each case, state the scope used, whether an operation may be created, and what data may be returned.

### Exercise 2: Failure point analysis

The application crashes at one of these points:

~~~text
A. Before the acceptance transaction commits.
B. After commit but before returning the receipt.
C. After the provider refunds the money but before the worker saves the result.
D. After posting to the ledger but before ACKing the callback.
~~~

For each point, state the data source that enables recovery, which identity must be preserved across retries, and what prevents the effect from being applied again.

### Exercise 3: Switching to partial refunds

Suppose the system allows multiple partial refunds. Replace the "one refund per capture" invariant with the rule that the sum of refunded and reserved amounts does not exceed the refundable amount.

Explain why command-level deduplication is still needed, while keeping a unique constraint per capture is impossible if it forbids all subsequent valid refunds.

### Exercise 4: Write a contract for unknown outcomes

Design the response when the operation is in `UNKNOWN`:

- What is the client allowed to know?
- Can a new command be sent?
- Who performs reconciliation and using which identifier?
- When is it allowed to transition to `SUCCEEDED` or `FAILED_FINAL`?

Do not use "on timeout just retry with a new key" as a recovery policy.

## 17. Key takeaways

Command replay occurs when the same intent returns to the system through retries, intentional resending, message redelivery, or callbacks. A command that was valid the first time does not inherently have the right to create an additional effect on subsequent deliveries.

For the refund scenario, you must connect command identity to a durable operation, content-accurate approval, object-level authorization, the acceptance transaction, and transaction invariants. When an external outcome is unknown, preserve that identity for reconciliation and recovery rather than creating a new command and hoping it does not duplicate.
