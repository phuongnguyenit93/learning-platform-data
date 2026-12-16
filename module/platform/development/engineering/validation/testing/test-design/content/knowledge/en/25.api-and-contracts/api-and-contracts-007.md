# Idempotency, Duplicate Requests, and Resent Operations

In an API, a client may send the same request multiple times because a user double-clicks a button, an application retries automatically, a proxy resends a request, or the network drops before the client receives the response. If every received request triggers a new effect, the system may create duplicate orders, charge customers multiple times, over-reserve capacity, or cause unwanted side effects.

**Idempotency** is the property enabling an operation to be executed repeatedly while producing a final business outcome equivalent to executing it once, within defined scopes and conditions. For APIs, the idempotency contract specifies how the server recognizes repeated requests, handles identical requests, responds to retries, and retains tracking records.

Designing tests for idempotency requires checking more than HTTP codes. You must observe counts of created records, payment captures, order states, emitted events, inventory quantities, responses across requests, and behavior when two requests arrive concurrently. Each test must tie back to a contract or business rule to distinguish safe retries from new business requests.

## 1. What Is Idempotency?

An operation is idempotent when executing it once or repeatedly with the same intent yields the same defined business effect.

Example of setting profile status to Active:

~~~http
PUT /customers/123/status
Content-Type: application/json

{"status":"ACTIVE"}
~~~

If the request is resent, the status remains Active. The server may write additional access logs or update technical metadata, yet the core business effect—the profile's status—is not duplicated.

Conversely, an operation incrementing a quantity by one:

~~~http
POST /counters/123/increment
Content-Type: application/json

{"amount":1}
~~~

If executed twice, the counter increases by two. This is not idempotent in the sense above unless the API adds a mechanism to identify retries of the same logical operation.

### 1.1. Idempotency Concerns Effects, Not Necessarily Identical Responses

A common misconception is that every repeat of the same request must return the exact same response. What must be guaranteed first is the business effect per contract.

For example, deleting a resource:

- The first call deletes the resource and returns 204 No Content.
- The second call finds the resource already gone; the server may return 204, or 404 if the contract specifies responding based on current state.

The two responses differ, yet the final state remains "resource does not exist." If the contract requires replaying the original response, the server can return the stored response; that is a specific API policy.

Clarify what the test is verifying:

- Is the business effect duplicated?
- Is the final state accurate?
- Must the response be replayed verbatim?
- Are audit logs or telemetry permitted to record each request attempt?

Do not require every response field to match identically unless the contract commits to it.

## 2. Idempotency in HTTP Semantics

HTTP defines idempotent semantics for several methods. At the protocol level, executing the same request multiple times has the same intended effect on the server as executing it once.

| HTTP method | Common semantics | Testing focus |
|---|---|---|
| GET | Safe and idempotent | Repeated reads cause no off-contract business mutations |
| HEAD | Safe and idempotent | Metadata reads remain stable with the resource |
| OPTIONS | Safe and idempotent | Capability queries create no business effects |
| PUT | Idempotent | Sets resource to desired representation or state |
| DELETE | Idempotent | Repeated deletes cause no extra deletion effects |
| POST | Not idempotent by default | May create a resource or new effect on each call |
| PATCH | Not idempotent by default | Depends on transformations defined in the patch document |

Methods only convey protocol-level semantics. The system must still implement the contract properly. For instance, an endpoint using PUT that creates a new transaction on every call fails the idempotent expectation of its method.

### 2.1. PUT: Setting Desired State

PUT is commonly used to create or replace a resource representation at a target URI. Sending the same representation repeatedly must leave the resource in an equivalent final state.

Example:

~~~http
PUT /profiles/42
Content-Type: application/json

{"displayName":"Lan","language":"vi"}
~~~

Tests should verify:

- Resource holds the expected values.
- Resending the same body creates no extra profiles.
- Associations and business side effects are not duplicated.
- Fields absent from the representation are handled per contract.

If the server creates an audit record per request, that may be permitted behavior; separate technical auditing from the operation's business effect.

### 2.2. DELETE: Absent State

DELETE is generally considered idempotent because its intended effect is that the resource no longer exists. Repeated requests must not produce additional business impacts.

Responses can vary by contract:

- 204 when the resource was deleted or is already absent.
- 200 with a body describing the outcome.
- 404 when the resource does not exist at processing time.

Tests must follow the API's contract. What matters is that final state and side effects—such as releasing resources, removing links, or emitting events—obey the rules.

### 2.3. PATCH: Idempotency Depends on the Transformation

PATCH describes a partial resource update. A patch setting a field value can be idempotent:

~~~json
{"op":"replace","path":"/status","value":"ACTIVE"}
~~~

Resending still sets `status` to ACTIVE.

A patch incrementing a value is not idempotent:

~~~json
{"op":"increment","path":"/quantity","value":1}
~~~

Resending may increment `quantity` again. Thus you cannot conclude PATCH is always idempotent or never idempotent; examine the patch document semantics and contract.

### 2.4. POST and Application-Layer Idempotency

POST is typically used to create resources or trigger actions. If a client resends POST after a timeout, the server can create a second resource unless a recognition mechanism exists.

An API can define an idempotency key to recognize multiple submissions of the same logical operation. This is an application-layer contract; do not assume all POST APIs share the same header or policy.

## 3. Why Are Requests Resent?

Duplicate requests can originate from many sources:

- User clicks the Submit button multiple times.
- Client times out before receiving a response and retries automatically.
- Mobile device switches networks or experiences flaky connectivity.
- Gateway or proxy retries per configuration.
- Message broker redelivers a message when the consumer failed to acknowledge.
- Worker restarts after a crash and reprocesses work not yet marked complete.
- Scheduled job re-scans pending records.
- User reloads a page and resubmits a form.
- Two tabs or two devices submit the same operation.

The tricky part is that the client may not know whether the server processed the request. For instance, the server captured a payment, yet the response was lost in transit. Seeing a timeout, the client retries. If the retry creates another charge, the customer is billed twice.

### 3.1. Timeout Does Not Mean the Server Did Not Process It

After a timeout, at least three possibilities exist:

1. Request never reached the server.
2. Request arrived but did not finish.
3. Server finished and committed, yet the response was lost or missed by the client.

The client cannot infer business outcomes merely from a missing response. APIs need safe retry mechanisms, status lookup, or returning the prior operation's result.

### 3.2. Retry Differs from a New Business Operation

A retry resends the same intent because the prior outcome was uncertain. A new operation is a fresh user or system intent, even if the payload resembles a previous one.

Examples:

- User clicks pay on an order, loses network, and the app retries: same intent, must use the same idempotency key.
- User intentionally buys another unit identical to the previous order: new intent, requires a new key if the API uses keys to identify operations.

If the client mints a new key per retry, the server cannot recognize the requests belong to the same operation. If the client reuses an old key for a new intent, the server might return the old result without performing the new action.

## 4. What Is an Idempotency Key?

An idempotency key is an identifier generated by the client or issued by the system to bind to a logical operation. On retry, the client resends the same key so the server recognizes a previously submitted request.

Example contract specifying an `Idempotency-Key` header:

~~~http
POST /payments
Idempotency-Key: pay-order-8472-attempt-1
Content-Type: application/json

{"orderId":"8472","amount":250000,"currency":"VND"}
~~~

If the client misses the response, it resends the same request with the same key. The server finds the already-processed key and applies replay policies or returns an in-progress status per contract.

The header name and usage in the example are illustrative. The API must publish the exact header name, key format, uniqueness scope, retention window, and response when keys are reused.

### 4.1. Key Must Represent One Logical Intent

A key should be generated once per business operation and preserved across every retry of that operation.

Example:

| Scenario | Key |
|---|---|
| Initial payment request | K-1001 |
| Retry due to timeout | K-1001 |
| Retry after client restart for the same operation | K-1001 |
| User creates a new payment | K-1002 |

Do not generate a fresh random key on each retry. Also avoid reusing one static key across every request of an account.

### 4.2. Keys Require Appropriate Uniqueness

Keys can be UUIDs or sufficiently strong random identifiers per design. The contract must specify uniqueness scope, such as:

- Within one merchant account.
- Within one tenant.
- Within one endpoint or operation type.
- Within a retention time window.

Keys do not necessarily have to be globally unique across the entire system if the server pairs the key with scope. However, scope must be consistent and tested to prevent collisions across two different users or operations.

### 4.3. Do Not Use Sensitive Data as Keys

Keys should be opaque tokens without passwords, card numbers, access tokens, or personal data. Servers must not rely on key unpredictability as a substitute for authentication and authorization checks.

## 5. Scope of an Idempotency Key

A key has meaning only within a defined scope. If scope design is unclear, two unrelated requests may accidentally share results, or a valid retry may go unrecognized.

Common scope dimensions:

- Tenant or merchant.
- API caller identity.
- Endpoint or operation type.
- Target resource.
- Environment or account.
- Key retention window.

For instance, key `K-1001` in tenant A must not return tenant A's payment result to tenant B. Also decide whether keys are shared across endpoints.

### 5.1. Scope and Authorization Checks

Idempotency does not replace authorization. Upon receiving a repeated request, the server must still ensure the current caller is permitted to view the result or access the target resource.

Tests must verify:

- Callers in the same scope receive results per contract.
- Callers in another tenant cannot read responses of keys belonging to another tenant.
- Users whose permissions were revoked cannot retrieve sensitive data via old keys if policy forbids it.
- Keys never serve as a bypass around endpoint permission checks.

## 6. Same Key with Different Payloads

A critical scenario is when a client sends the same key with a different body. This can indicate a client bug, key reuse, or a new request mistakenly tagged with an old key.

Example:

First request:

~~~http
POST /payments
Idempotency-Key: K-2001
Content-Type: application/json

{"orderId":"A-10","amount":100000,"currency":"VND"}
~~~

Subsequent request using the same key with changed `amount`:

~~~http
POST /payments
Idempotency-Key: K-2001
Content-Type: application/json

{"orderId":"A-10","amount":200000,"currency":"VND"}
~~~

The server must not silently treat the second request as an identical retry if the contract binds the key to the original payload. A common policy is returning a conflict or key-reuse error while preserving the outcome and side effects of the first request.

### 6.1. Request Fingerprinting

The server can store a request fingerprint alongside the key to detect payload changes. The fingerprint may be computed from semantically meaningful fields or a normalized representation.

Do not assume hashing the raw body bytes is always appropriate. Two JSON objects may differ in key order while carrying identical meaning; a tracing header can vary across retries without altering business intent.

The contract must specify:

- Which fields contribute to the fingerprint.
- Which fields are ignored, such as trace IDs or technical timestamps.
- Normalization rules for numbers, strings, nulls, and default fields.
- Handling omitted optional fields vs. explicit default values.
- Behavior when fingerprints differ.

### 6.2. Same Payload with Different Keys

The same body with two different keys is typically treated as two independent logical operations. For order or payment creation endpoints, the server may create two resources if allowed by contract.

This differs from payload-based deduplication. Do not automatically collapse requests merely because their bodies match, since a user may genuinely want to place two identical orders.

## 7. Storing Idempotency Outcomes and Replaying Responses

To recognize repeated requests, servers usually persist the key alongside processing details. An idempotency record might contain:

- Scope and key.
- Request fingerprint.
- Processing state.
- Created resource or transaction ID.
- HTTP status and response body to replay if required by contract.
- Start and completion timestamps.
- Expiration timestamp.
- Error info or final outcome.

Storage design must prevent concurrent requests from both creating side effects for one key.

### 7.1. Processing States

A simple model:

| State | Meaning | Behavior on request with same key |
|---|---|---|
| ABSENT | Key does not exist yet | Can begin processing |
| IN_PROGRESS | A request is currently executing | Wait, return in-progress status, or conflict per contract |
| COMPLETED | Final result exists | Replay or return stored result |
| FAILED_FINAL | Terminal failure recorded | Replay error or permit retry per policy |
| EXPIRED | Record passed retention window | Handle per expired-key rules |

Not every system needs every state. However, the contract must explain how the server handles in-flight, completed, failed, and expired keys.

### 7.2. Replaying Responses

An API may save and return the original response on retries:

- Status code.
- Body.
- Certain meaningful headers.
- Resource or transaction ID.

Not every header should be replayed. Headers such as `Date`, trace IDs, or transport metadata can change per new request. Identify which parts of the response belong to the persisted business outcome.

### 7.3. Differing Responses with Unchanged Effects

Another contract may return the current response rather than the original response. For instance, the second request returns the latest resource representation. Tests must verify what the API commits to, rather than enforcing byte-for-byte replay if not required.

## 8. Idempotency and Concurrency

Two requests sharing a key can arrive almost simultaneously. If the server checks the key first and writes the record afterward without synchronization, both requests might observe the key as absent and both execute side effects.

Example:

1. Request A checks key K-3001: absent.
2. Request B checks key K-3001: also absent.
3. A creates payment.
4. B also creates payment.
5. Both write outcomes.

The result is one key producing two payments. This is an idempotency defect even when sequential tests pass.

### 8.1. Protection Mechanisms

Common mechanisms:

- Unique constraint on scope and key.
- Transactions or compare-and-set.
- Bounded leases/locks with recovery mechanisms.
- Atomic creation of an `IN_PROGRESS` record.
- Deduplicating queues or workers.
- Uniqueness constraints on the business resource itself.

Details depend on the database and architecture. Tests must verify final effects and recovery capability, not merely assert that the server uses a lock.

### 8.2. Valid Outcomes for Concurrent Requests

Contracts may specify:

- One request processes while the other waits and receives the stored response.
- First request returns the result; second receives 409 or `IN_PROGRESS` and retries.
- Second request receives 202 with lookup information.

Responses may differ. The critical invariant is that only one business effect occurs for the same key and same intent.

### 8.3. Controlled Concurrency Testing

Do not use fixed sleeps hoping two requests collide. That approach depends on hardware and load, making reproduction unreliable.

Instead, use:

- Barriers to launch multiple clients simultaneously.
- Test hooks or seams right after the key lookup.
- Deterministic worker and request counts.
- Timestamp and correlation ID logging.
- Repeating campaigns with traceable seeds or execution schedules.

Tests should inspect the database and side effects after all requests settle.

## 9. Transaction Boundaries and Atomicity

A major challenge is persisting the idempotency record and executing the business effect. If the two are not coordinated properly, the system can enter an inconsistent state.

Example:

1. Server successfully calls the payment gateway.
2. Server crashes before saving the result in the idempotency table.
3. Client retries with the same key.
4. Server finds no record and calls the payment gateway again.

The result can be a duplicate charge.

### 9.1. Same Transaction When Possible

If the business effect and idempotency record live in the same database, a transaction can commit both as one unit. Tests must verify:

- Both effect and record commit together.
- If the transaction rolls back, no half-finished state remains.
- Retries after rollback proceed per contract.
- Unique constraints prevent two transactions from creating duplicate effects.

### 9.2. When Side Effects Live Outside the Database

With payment gateways, email, message brokers, or external services, a single database transaction cannot always span all systems.

Design patterns can include:

- Forwarding the idempotency key to the provider if supported by the provider.
- Transactional outbox to record events to publish in the same data transaction.
- Inbox or deduplication at the consumer.
- Sagas and compensation mechanisms for multi-step workflows.
- Querying provider state before deciding to retry.

Tests must focus on cross-component contracts: identical operation IDs must not duplicate effects, intermediate states must be recoverable, and compensation steps must have explicit expected results.

### 9.3. Do Not Equate Idempotency with Exactly-Once

In distributed systems, requests or messages can be resent, responses can be lost, and components can fail independently. Idempotency helps repeated deliveries of one intent produce one controlled business effect, yet does not prove every component executed only once.

A consumer might receive the same message multiple times and apply it once via inbox deduplication. Another external provider might still duplicate effects if it lacks key support or reconciliation.

Therefore, state guarantees per boundary:

- Client retries with the same key.
- API deduplicates within defined scope and retention.
- Worker handles duplicate messages.
- External provider handles repeated requests.
- Reconciliation handles uncertain outcomes.

Avoid claiming end-to-end "exactly-once" if the architecture only guarantees safe repeat handling at certain boundaries.

## 10. Error Handling and Retries

Not every error should be retried identically. Contracts must distinguish errors before side effects begin, transient errors, terminal errors, and uncertain outcomes.

| Scenario | Risk | Behavior to specify |
|---|---|---|
| Validation failed | Invalid request | Are the key and error outcome persisted? |
| Authorization failed | Caller lacks permission | Can old results be replayed? |
| Server error before side effect | No impact yet | Can retries with the same key restart execution? |
| Provider timeout after receiving request | Outcome may be uncertain | Query state or retry with same key to provider |
| Database rollback | Result not committed | Is key state restored? |
| Server crash post-commit, pre-response | Side effect occurred, client unaware | Retry must retrieve the committed outcome |
| Transient failure mid-workflow | Partial impacts may exist | Use intermediate states, retries, or compensation |
| Terminal failure | Should not auto-retry | Replay error or require a new operation per contract |

### 10.1. Retrying with the Same Key

When the outcome is unknown, retrying with the same key lets the server recognize the prior operation. Clients must preserve the key and request identity across retries.

If changing the payload after the initial send, the client must treat it as a new operation or follow key-mismatch rules; never mutate the body while keeping the old key.

### 10.2. Backoff and Retry Limits

Clients often use exponential backoff and jitter to avoid overloading troubled services. Contracts should publish or agree upon:

- Which errors are retryable.
- Wait durations or `Retry-After` if present.
- Maximum retry attempts.
- Overall operation deadline.
- Preserving the key throughout the retry loop.

Idempotency tests should separate server-side verification from client backoff policies. Dedicated client tests can verify the key stays constant across retries.

### 10.3. `IN_PROGRESS` State

If the first request is still running, a second request with the same key may:

- Wait for the first request to finish.
- Receive a response indicating processing is underway.
- Receive a conflict instructing to retry later.

Tests must verify error codes, body, `Retry-After`, or lookup status per contract. Simultaneously verify the second request does not initiate a second side effect.

## 11. Idempotency Key Retention Windows

Servers generally do not retain keys forever. Contracts must define retention periods or expiration rules.

Examples:

- Keys are retained for 24 hours after completion.
- `IN_PROGRESS` keys do not expire before a recovery mechanism runs.
- After expiration, the server may treat the key as new.
- Clients must look up status before retrying past the retention window.

These are illustrative policies; real values depend on business rules, providers, and reconciliation needs.

### 11.1. Testing Time Boundaries

Check:

- Retry immediately after completion.
- Retry right before expiration.
- Retry exactly at expiration per timestamp rules.
- Retry after expiration.
- Long-running key processing exceeding normal durations.
- Expired record cleanup racing with an incoming request sharing the key.

Test clocks should be controlled or mocked to avoid real-time flakiness. If the system uses cache or database TTLs, test behavior when background eviction lags.

### 11.2. Expiration Does Not Mean the Prior Operation Never Happened

Once a key expires, the server may no longer have enough record to detect duplicates. Resending the old key may be processed as a new operation depending on contract.

For financial or critical creation flows, retention must match practical retry windows and reconciliation policies. Clients should never blindly retry after key expiration without checking whether the previous operation succeeded.

## 12. Designing Idempotency Test Cases

A strong idempotency test must specify:

- What constitutes a logical operation.
- Which key and scope identify the operation.
- Which payloads count as the same request.
- What responses the system returns on initial and repeated sends.
- Which side effects must happen at most once.
- Which state must exist after failures or retries.
- How long keys are retained.

### 12.1. Core Scenario Categories

| Group | Scenario | Objective |
|---|---|---|
| First request | New key, valid payload | Process and store outcome |
| Exact retry | Same key, same payload | Do not repeat side effects |
| Same key, changed payload | Same key, different body | Reject or handle per mismatch contract |
| Same payload, new key | Identical body, new key | Treat as a new intent |
| Concurrent duplicate | Two requests sharing key arrive simultaneously | Only one effect |
| In-progress retry | Second request arrives while first is running | No parallel duplicate execution |
| Retry after commit | Server commits but response drops | Return persisted outcome or status |
| Retry after rollback | Transaction fails before commit | Recover per contract |
| Expired key | Resent after retention window | Follow expiration rules |
| Scope collision | Same key across different tenants | Isolate outcomes |
| Authorization change | Caller loses permission before retry | Do not leak unauthorized response |
| Provider retry | Re-calling external provider or consumer | No duplicate effects across boundaries |

### 12.2. Sample Test Case: Retry with Same Key

| Field | Content |
|---|---|
| Test ID | TC-IDEM-001 |
| Requirement | REQ-API-IDEM-01 |
| Objective | Retrying the same operation does not create a second payment |
| Preconditions | Valid account; unpaid order; key does not exist yet |
| Input | POST payment with key K-001 and order A-10 payload |
| Action | Send request first time, then resend with same key and body |
| Expected response | Per contract: replay initial result or return completed status |
| Expected state | Only one payment recorded; order holds one payment reference |
| Oracle | Payment ledger, transaction ID, and response |
| Traceability | Requirement, API contract, and test run |

### 12.3. Sample Test Case: Same Key with Different Payload

| Field | Content |
|---|---|
| Test ID | TC-IDEM-002 |
| Requirement | REQ-API-IDEM-02 |
| Objective | Disallow reusing a key for an intent with a different payload |
| Preconditions | First request with key K-002 has completed |
| Input | Second request uses K-002 with modified amount |
| Action | Send second request |
| Expected response | Conflict or key-mismatch error per contract |
| Expected state | No new payment created; initial result stays intact |
| Oracle | Payment ledger, fingerprint, and response |
| Traceability | Requirement, API contract, and test run |

### 12.4. Sample Test Case: Two Concurrent Requests

| Field | Content |
|---|---|
| Test ID | TC-IDEM-003 |
| Requirement | REQ-API-IDEM-03 |
| Objective | Concurrent requests sharing a key produce only one effect |
| Preconditions | Key K-003 absent; payment fixture ready |
| Input | Two identical requests sharing key and body |
| Action | Synchronize send timing using a barrier |
| Expected response | One processing outcome; remaining request gets replay, in-progress, or conflict per contract |
| Expected state | One payment and one business impact |
| Oracle | Ledger, idempotency record, response, and audit |
| Traceability | Requirement, concurrency risk, and test run |

## 13. Testing Side Effects, Not Just Responses

An endpoint can return identical responses on retries yet still execute side effects twice. Tests must inspect authoritative data stores.

Side effects to consider:

- Creating order or payment records.
- Debiting funds or writing ledger entries.
- Decrementing stock or holding reservations.
- Publishing messages or events.
- Sending emails or SMS.
- Granting permissions or issuing credentials.
- Calling external services.
- Crediting loyalty points or balances.

### 13.1. Separating Business Side Effects from Technical Logs

Repeated requests may generate extra access logs, trace spans, or metrics. That does not necessarily violate idempotency.

Classify them:

- Business side effects: must not duplicate when the contract requires idempotency.
- Technical side effects: may record every received attempt.
- Notification side effects: may need separate deduplication to avoid duplicate emails or SMS.

If a confirmation email is sent twice even though payment was created once, there is still a bug at the notification boundary. Tests must inspect each effect per requirements.

### 13.2. Verifying Counts and Uniqueness

For instance, after payment retries:

- Count of payments sharing the logical operation ID equals 1.
- Count of debits in the ledger equals 1.
- Order has only one active payment reference.
- Total debited amount does not exceed the operation's amount.
- Payment success events are not emitted repeatedly outside contract.

Do not inspect record counts in only one table if side effects reside in a separate ledger or external provider.

## 14. Idempotency in Message Consumers and Workers

Idempotency is not limited to HTTP APIs. Message brokers typically provide at-least-once delivery, meaning consumers can receive the same message multiple times.

Example message:

~~~json
{
  "eventId": "evt-9001",
  "type": "PaymentCaptured",
  "paymentId": "pay-1001",
  "amount": 250000
}
~~~

The consumer can persist processed `eventId` values to skip duplicate messages.

### 14.1. Inbox Deduplication

An inbox table may store:

- Consumer or handler scope.
- Event ID.
- Processing state.
- Received and completed timestamps.
- Result or error.

Upon receiving an already completed event, the consumer does not reapply the effect. If the event is in progress, behavior must follow the concurrency policy.

### 14.2. Testing Duplicate Messages

Tests should cover:

- Same event ID, same payload.
- Same event ID, different payload.
- Same payload with different event IDs.
- Message arriving simultaneously at two consumers.
- Consumer crashes before commit.
- Consumer commits then crashes before ACK.
- Message redelivered after ACK timeout.
- Out-of-order events if business logic relies on sequences.

Oracles must verify business state, event application counts, inbox records, and ACK behavior.

### 14.3. Keeping Inbox and Business Effects Consistent

If a consumer marks an event processed before committing the business effect, a crash can drop the effect. If it commits the effect before recording the inbox entry, a crash can cause duplicate message processing to apply the effect twice.

When both live in the same database, commit the inbox marker and business update in the same transaction. Across external systems, use appropriate coordination and reconciliation mechanisms.

Tests should inject failures around commit and ACK boundaries rather than merely sending the same message twice sequentially.

## 15. Idempotency vs. Other Deduplication Concepts

Idempotency is often implemented alongside deduplication, though the two terms are not identical.

| Concept | Meaning |
|---|---|
| Idempotency | Repeating one logical operation produces no unintended extra business effects |
| Deduplication | Identifying and filtering duplicates by an identifier or rule |
| Retry | Resending an operation due to uncertain outcome or transient failure |
| Exactly-once processing | Claiming execution happens once within a scope; requires stating exact boundaries and assumptions |
| At-least-once delivery | Message may be delivered one or more times |
| Replay | Returning a stored outcome for an already processed operation |

Deduplication by event ID helps consumers achieve idempotent effects. However, deduplication by payload alone can mistakenly collapse two valid, distinct operations that happen to look alike.

### 15.1. Idempotency Keys vs. Business Uniqueness

Idempotency keys protect retries of a single intent. Business uniqueness enforces rules prohibiting two entities with identical business attributes.

For example, an order may only have one external reference code. Even if a client sends two distinct keys due to a bug, a unique constraint on the external reference can prevent creating two orders.

These two protections serve different purposes:

- Idempotency keys handle retries of one operation.
- Business constraints protect data invariants.

Tests must verify both when required by the business.

## 16. Common Idempotency Design Mistakes

- **Minting a new key per retry:** server treats every attempt as a new operation.
- **Reusing one key for a new operation:** server returns an old outcome.
- **Not checking payload mismatch:** same key alters amount or target resource.
- **Not scoping keys:** one tenant's key affects another tenant.
- **Ignoring concurrency:** two requests with the same key both execute side effects.
- **Recording key post-effect without recovery:** crash between steps causes duplicate effects.
- **Marking complete before business commit:** retries get skipped even though the effect was never persisted.
- **Replaying responses before authorization:** exposes data to an unauthorized caller.
- **TTL too short:** legitimate delayed retries get treated as new.
- **Unmanaged TTL:** key storage grows without bound.
- **Not distinguishing transient vs. terminal errors:** retries repeat effects or get wrongly blocked.
- **Testing only responses:** misses duplicate side effects in databases or providers.
- **Using payload as unique identifier:** merges two separate identical business intents.
- **Believing idempotency guarantees exactly-once:** ignores system boundaries and independent failure modes.

## 17. Idempotency Test Matrix

The matrix below provides a starting point for designing tests on payment or order creation APIs. Adjust per specific contract.

| ID | Key | Payload | Timing | Primary expectation |
|---|---|---|---|---|
| IDEM-01 | New | Valid | First time | Create one effect |
| IDEM-02 | Same key | Identical | After completion | Create no second effect |
| IDEM-03 | Same key | Different amount | After completion | Key mismatch per contract |
| IDEM-04 | Same key | Different resource ID | After completion | Do not reuse wrong outcome |
| IDEM-05 | New key | Same payload | After prior completion | Process as new operation if defined by contract |
| IDEM-06 | Same key | Identical | Concurrent | Exactly one effect |
| IDEM-07 | Same key | Identical | While `IN_PROGRESS` | Do not start a second side effect |
| IDEM-08 | Same key | Identical | Post-commit, pre-response | Retry retrieves committed outcome |
| IDEM-09 | Same key | Identical | Post-rollback | Recover per contract |
| IDEM-10 | Same key | Identical | Near TTL | Per retention rules |
| IDEM-11 | Same key | Identical | After TTL | Per expired-key policy |
| IDEM-12 | Same key, different scope | Identical | Two tenants | No leakage or merged outcomes |
| IDEM-13 | Same key | Identical | Caller lost permission | Do not bypass authorization |
| IDEM-14 | Same event ID | Same payload | Consumer redelivery | Apply event only once |
| IDEM-15 | Same event ID | Different payload | Consumer redelivery | Detect conflict or reject |
| IDEM-16 | Same key | Identical | Provider timeout | Reconcile or retry safely |

## 18. Failure Injection Testing

Critical idempotency bugs often hide between two steps, such as when a side effect completed yet the result wasn't saved. Failure injection tests these seams.

Scenarios to simulate:

- Client disconnects mid-request.
- Server receives request then process stops before starting work.
- Server finishes side effect then stops before writing response.
- Database commits successfully yet response is lost.
- Provider succeeds yet API gateway times out.
- Worker finishes processing yet ACK is lost.
- Lock expires while old worker is still running.
- Cache loses data while database keeps the transaction.

### 18.1. Defining Injection Points

Each fault point needs:

- Position in workflow.
- Pre-fault data state.
- Whether side effects already occurred.
- Whether server results committed.
- Expected retry action.
- Oracle to verify recovery.

Avoid injecting faults arbitrarily where tests lose clarity on what scenario is simulated. Use test hooks or fake dependencies to create controlled pauses.

### 18.2. Example Test: Crash After Commit

| Field | Content |
|---|---|
| Test ID | TC-IDEM-FAIL-004 |
| Requirement | REQ-PAYMENT-RECOVERY-01 |
| Preconditions | Key K-004 absent; valid payment fixture |
| Action | Have server commit payment and idempotency result, then drop response before client receives it |
| Retry | Client resends same key and payload |
| Expected | Server returns stored outcome or replayed response per contract |
| Invariant | Only one payment/debit exists |
| Oracle | Payment ledger, idempotency record, response, and provider transaction |

### 18.3. Example Test: Crash Before Commit

| Field | Content |
|---|---|
| Test ID | TC-IDEM-FAIL-005 |
| Requirement | REQ-PAYMENT-RECOVERY-02 |
| Preconditions | Key K-005 absent |
| Action | Force transaction rollback before business effect and idempotency result commit |
| Retry | Resend same key and payload |
| Expected | Request can be reprocessed per contract |
| Invariant | No half-finished records or duplicate side effects |
| Oracle | Database snapshot, ledger, and key state |

## 19. Observability and Traceability

When investigating duplicate request bugs, you must correlate attempts belonging to the same logical operation.

Useful observable fields:

- Idempotency key or hash with sensitive info masked.
- Operation ID.
- Unique Request ID per transmission attempt.
- Tenant or merchant scope.
- Request fingerprint.
- Processing state.
- Resource ID or transaction ID.
- Received, started, committed, and completed timestamps.
- Retry count or retry source.
- Correlation ID and trace ID.

Never use idempotency keys as authentication credentials. When logging, avoid logging sensitive bodies or storing plaintext keys if security policy requires masking.

### 19.1. Distinguishing Operation ID and Request ID

One logical operation can have multiple request transmissions:

| Attempt | Operation ID | Request ID | Idempotency key |
|---|---|---|---|
| Initial | OP-100 | REQ-1 | K-100 |
| Retry 1 | OP-100 | REQ-2 | K-100 |
| Retry 2 | OP-100 | REQ-3 | K-100 |

Operation ID and key remain fixed to identify intent; Request ID varies per transmission. This distinction lets you trace retries without losing individual request visibility.

### 19.2. Tracing from Requirement to Test

A traceability chain might look like:

~~~text
REQ-PAYMENT-IDEM-01
  -> API contract: POST /payments
  -> Rule: same key + same payload => one payment effect
  -> Risk: duplicate debit
  -> Test: TC-IDEM-001, TC-IDEM-003, TC-IDEM-FAIL-004
  -> Evidence: ledger, idempotency record, provider transaction
~~~

When the contract changes, teams can identify impacted tests and risks.

## 20. Practical Example: Payment API

Suppose a payment API has this contract:

- Client sends `POST /payments` with an idempotency key.
- Key is scoped per merchant and endpoint.
- Same key and same payload within retention return the stored result.
- Same key with different payload returns a conflict error.
- Request currently executing returns `IN_PROGRESS` status.
- One logical operation creates exactly one payment and one debit.
- Keys are retained for 24 hours after completion.

This rule set is hypothetical for illustration; real projects must use rules approved by the API owner.

### 20.1. Initial Request Test

Input:

~~~http
POST /payments
Idempotency-Key: K-PAY-001
Content-Type: application/json

{"orderId":"ORD-10","amount":250000,"currency":"VND"}
~~~

Expected:

- Success response per contract.
- One payment ID exists.
- Ledger holds one debit for 250,000 VND.
- Idempotency record is in `COMPLETED` state.

### 20.2. Retry Same Request Test

Resend the exact key and payload.

Expected:

- No new payment ID created.
- No second debit created.
- Outcome replayed or returned per published policy.
- Operation ID remains the original operation.

### 20.3. Key Reuse with Different Amount Test

Keep key `K-PAY-001` but change amount to 300,000 VND.

Expected:

- Server detects fingerprint mismatch.
- Returns error per contract.
- No extra debit written.
- Original outcome is not overwritten.

### 20.4. Two Concurrent Requests Test

Send two requests sharing key and body from two clients synchronized via a barrier.

Expected:

- Only one payment created.
- One request may receive the completed outcome; the other gets replay or in-progress status.
- No two debits.
- Final idempotency record is `COMPLETED`.

### 20.5. Lost Response Test

Let the server commit the payment, yet block the response before it reaches the client.

Expected:

- Client does not mint a new key on retry.
- Retried request with the same key receives the committed outcome.
- Ledger still holds only one debit.

### 20.6. Key Expiration Test

Use a mocked clock to advance past the 24-hour retention window.

Expected:

- Before expiration, key still recognizes the old request.
- After expiration, server processes per retention contract.
- Client has a status lookup flow before resending an operation that might have already completed.

## 21. Distinguishing Product, Client, and Contract Bugs

When duplicate effects are found, the root cause is not always on the server.

| Symptom | Likely investigation target |
|---|---|
| Retries create new keys | Client failed to preserve operation identity |
| Same key, changing body | Client mutated payload during retry or reused key |
| Same key, same body creates two effects | Server concurrency, transaction, or dedup defect |
| Server replays properly yet email sent twice | Notification consumer lacks deduplication |
| Key expires before client retries | Retention too short or client retrying too late |
| New request receives old outcome | Client reused key or key scope too broad |
| Another tenant's request gets response | Scope or authorization defect |
| Consumer gets duplicate message and applies twice | Inbox/deduplication or transaction boundary defect |

Triage must collect request IDs, operation IDs, key scope, fingerprints, timelines, and authoritative side effects before drawing conclusions.

## 22. API Idempotency Design Checklist

| Category | Review question |
|---|---|
| Intent | How is one logical operation identified? |
| Method | Do HTTP method semantics align with endpoint behavior? |
| Key | Which header or field carries the idempotency key? |
| Uniqueness | Within what scope is the key unique? |
| Client | Does the client preserve the key across every retry of the operation? |
| Fingerprint | Which fields define an identical payload? |
| Mismatch | How is same key with different payload handled? |
| Replay | Which response parts are saved and returned? |
| In progress | What does a retry receive while the first request is running? |
| Concurrency | What prevents two requests from both creating side effects? |
| Atomicity | Are business effects and idempotency results consistent? |
| Failure | How are crashes pre/post-commit recovered? |
| Provider | Do external side effects support keys or reconciliation? |
| Retention | How long are keys kept and how do they expire? |
| Security | Do scope and authorization prevent outcome leakage? |
| Side effects | Are payments, events, emails, and inventory checked individually? |
| Observability | Are operation ID, request ID, and key correlated? |
| Regression | Do confirmed findings have permanent regression tests? |

## 23. Idempotency Testing Checklist

| Test group | Question |
|---|---|
| First request | Does the initial request create exactly one result and state? |
| Exact retry | Do same key and body prevent a second side effect? |
| Payload mismatch | Is same key with a different body detected? |
| New operation | Is a new key treated as a new intent per contract? |
| Concurrency | Do concurrent requests sharing a key produce only one effect? |
| In progress | Is retrying while the initial request runs safe? |
| Commit boundary | Is a crash post-commit, pre-response handled properly? |
| Rollback | Does a pre-commit crash leave half-finished state? |
| Provider | Do retries to external systems avoid duplicate transactions? |
| Retention | Do keys behave properly before, at, and after expiration? |
| Scope | Are other tenants or merchants isolated? |
| Authorization | Does replay perform proper permission checks? |
| Consumer | Are redelivered messages prevented from applying twice? |
| Side effects | Are ledger, events, notifications, and inventory counts exact? |
| Traceability | Do tests tie to requirements, risks, operations, and evidence? |

## 24. Practical Workflow

When designing tests for APIs facing duplicate requests and resent operations:

1. Read the API contract and identify which operations require idempotency.
2. Separate retries of the same intent from new business operations.
3. Identify key, scope, uniqueness, and retention.
4. Define fingerprints and payload-change conflict policies.
5. Define responses for initial requests, completed retries, and in-progress retries.
6. Model key states and commit boundaries.
7. Identify side effects requiring verification across databases and external services.
8. Write sequential tests for first request, exact retry, and payload mismatch.
9. Write concurrency tests using barriers or synchronization hooks.
10. Inject faults at pre-commit, post-commit, and pre-response points.
11. Test expired keys, different scopes, and changing authorization.
12. Test message redelivery and consumer deduplication if applicable.
13. Gather operation IDs, request IDs, keys, fingerprints, ledgers, and events.
14. Link tests to requirements, risks, and API contracts.
15. Turn every finding into a reproducible regression test.

Idempotency helps systems handle resent requests and messages safely, yet remains effective only within designed scopes, lifetimes, and boundaries. A meaningful test suite verifies responses alongside state and side effects, covering concurrency, timeouts, crashes, and post-commit retries. When the contract clearly specifies keys, payload identity, replay, retention, and recovery, test cases have concrete expected results traceable to business rules.
