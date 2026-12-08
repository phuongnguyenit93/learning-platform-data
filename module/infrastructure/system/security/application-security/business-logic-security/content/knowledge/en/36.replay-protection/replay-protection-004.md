# Nonce validation

## 1. What does a nonce protect in business logic?

A nonce is a value used only once within the scope defined by a protocol. In replay protection, a nonce helps the server recognize when a valid piece of proof or a valid command is being sent again to trigger additional effects.

For example, a user confirms a 150,000 VND refund for an order. If the system only checks the signature or login session, a previously valid request can be replayed to demand another refund. A nonce properly bound to the user, refund intent, and operation enables the server to reject reuse of that proof.

**Nonce validation is not just checking whether a random string exists.** The server must determine whether the nonce comes from the right source, matches the right scope, is still valid, has not been used or revoked, and can be consumed atomically alongside the business execution entitlement.

Within business logic security, invariants to preserve include:

- One nonce cannot authorize two committed business state transitions.
- A nonce issued to one user or tenant cannot be used in another scope.
- A nonce for one intent cannot confirm a different amount, object, or operation.
- A valid nonce does not replace approvals, object-level authorization, and business limit checks.
- Timeouts or retries do not reopen an execution entitlement that has already been consumed.

## 2. Distinguishing nonces from related mechanisms

| Mechanism | Primary question solved | What it does not guarantee on its own |
|---|---|---|
| Authentication | Who is sending the request? | That the valid request has not been replayed |
| Signature or MAC | Was the protected data tampered with, and did it come from the key holder? | That an intact copy was never accepted before |
| Timestamp | Is the request within the accepted time window? | That it is not sent multiple times within that window |
| Anti-replay nonce | Is this single-use value still allowed to be used? | That the caller has permission to perform the business action |
| Idempotency | How are resends of the same intent handled to avoid duplicate effects? | That confirmation proof is fresh or single-use per protocol |
| Business constraints | Does the system uphold rules on money, state, approvals, and objects? | That every replayed request is recognized at the protocol layer |

TLS protects data in transit but does not prevent a party that already holds a valid request from resending it. A valid signature is also insufficient: an exact copy retaining the signature can still verify successfully.

A self-contained token with a nonce field and a valid signature does not automatically become a single-use token. The system still needs consumption state or an equivalent effective constraint where the action is executed.

## 3. Two nonce models to distinguish

### 3.1. Server-issued nonce

The server creates a challenge, stores state, and gives the nonce to the client. When executing the action, the client sends the nonce back. The server looks up the issued challenge, checks constraints, and then consumes it.

```text
Client requests confirmation of an intent
    → Server performs preliminary checks, creates challenge and nonce
    → Client completes required confirmation step
    → Client submits command with nonce and corresponding proof
    → Server verifies, consumes nonce, and executes business logic
```

In this model, a nonce absent from the challenge store must be rejected. Do not auto-create a new record from the client-submitted nonce and treat it as a valid challenge.

### 3.2. Client-generated nonce in an integrity-protected request

A client issued with credentials can generate its own nonce, place it inside the signed or MACed data, and send the request. The server verifies the request and records the seen nonce atomically.

Here, an unseen nonce can be a condition for first use. However, the nonce is only meaningful if protected together with command content, sender identity, and receiving context. An unsigned nonce field can be arbitrarily changed on a copied request.

| Checkpoint | Server-issued challenge | Client-generated nonce with signature/MAC |
|---|---|---|
| Valid source | Existing issued challenge record or valid token with consumption mechanism | Request verified using appropriate key |
| First use | Challenge exists, is valid, and is unconsumed | Nonce not yet present in anti-replay scope |
| Storage method | Transition state of existing challenge | Insert seen-nonce marker with unique constraint |
| When record missing | Reject nonexistent challenge | May accept if all other checks pass |

Do not mix the two models. The "if absent, insert and accept" rule of the second model is a serious bug if applied to server-issued challenges.

## 4. Constraints on a valid nonce

A challenge for a sensitive action can be bound to the following attributes:

| Attribute | Meaning |
|---|---|
| `tenant_id` | Tenant allowed to use the challenge |
| `subject_id` | Principal issued the challenge |
| `session_binding` | Binding to session or authentication context if policy requires |
| `action` | Specific command, e.g., `refund.confirm.v1` |
| `resource_id` | Target object, e.g., order ID |
| `intent_id` | Business intent identified by the server |
| `intent_digest` | Digest of meaningful intent data |
| `resource_version` | Object or intent version to hold if required by business logic |
| `issued_at`, `expires_at` | Server-determined issuance and expiration times |
| `state`, `consumed_at` | State and consumption timestamp |
| `proof_reference` | Link to confirmation or approval proof when present |

Not every system needs every field. Each constraint must correspond to a real requirement, such as whether a challenge remains usable after re-login or after session revocation.

### 4.1. Binding to action semantics

Suppose the server creates an intent:

```json
{
  "action": "refund.confirm.v1",
  "intent_id": "refund-intent-42",
  "order_id": "order-125",
  "amount_minor": 150000,
  "currency": "VND",
  "intent_version": 7
}
```

The nonce issued for this intent must not be usable after changing the amount to 900,000 VND, changing the order, or changing the currency. The server should bind the challenge to the stored intent or compute a digest from a canonical representation with an explicit contract.

The digest must not include the nonce itself in a self-referential loop. Transport fields like trace IDs do not need to determine business semantics. Amounts, defaults, ignored fields, and data ordering must be canonicalized under consistent rules.

The server must compute or verify the digest from trustworthy data. Do not merely compare against a client-supplied digest while ignoring that the actual body changed.

Values such as selling prices or limits must still be determined by business logic. Binding a nonce to a client-sent amount does not turn that amount into a valid price.

### 4.2. Do not infer authorization from possessing a nonce

For a challenge issued to an authenticated user, the nonce is a piece of evidence, not an independent license. The server must still verify that the current sender matches the principal, still holds object-level permissions, and satisfies required approvals.

If a flow intentionally uses a token as a capability—for example, a narrowly scoped action link—possessing the token must be treated as its own authorization model: scope, secrecy, lifetime, revocation, and allowed effects must be explicitly defined. Do not accidentally turn a nonce into a capability simply due to missing authorization checks.

## 5. Generating nonces and validating format in Java

Server-issued nonces for challenges should usually be unpredictable so other parties cannot guess and claim the challenge. A practical choice is 32 random bytes from a cryptographically secure generator, encoded in URL-safe Base64 without padding.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class Nonces {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder ENCODER =
        Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
        Base64.getUrlDecoder();

    private Nonces() {}

    public static String create() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return ENCODER.encodeToString(bytes);
    }

    public static byte[] decodeStrict(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid nonce format");
        }

        byte[] decoded = DECODER.decode(value);
        if (decoded.length != 32
                || !ENCODER.encodeToString(decoded).equals(value)) {
            throw new IllegalArgumentException("Non-canonical nonce");
        }
        return decoded;
    }
}
```

This example checks length, alphabet, byte count, and canonical representation. Encoding 32 bytes without padding produces a 43-character string. The re-encoding step rejects different representations that decode to the same bytes.

Do not automatically trim whitespace, alter case, or accept multiple encodings if the contract allows only one format. Proxy, framework, and application layers must agree that the nonce is a single value; duplicate headers or parameters must be handled explicitly so layers do not select different values.

Do not use timestamps, predictable sequential numbers, or simulation-only generators as challenge secrets. In some integrity-protected protocols, uniqueness of a client-generated nonce may matter more than secrecy; specific requirements must follow the threat model, rather than assuming all nonces serve the exact same purpose.

Do not return stack traces from decoding errors to the client. Translate errors into invalid-input responses per the API contract, while bounding input size before performing expensive processing.

## 6. Storing challenges and lifecycle

A simple lifecycle for a server-issued challenge is:

```mermaid
stateDiagram-v2
    [*] --> ISSUED: issue challenge
    ISSUED --> CONSUMED: verify and commit action
    ISSUED --> REVOKED: revoke
    ISSUED --> EXPIRED: expire by time
```

`EXPIRED` can be derived from `expires_at` without requiring a worker to update the status field. A challenge must not be accepted merely because its status is still `ISSUED` if its deadline has passed.

In a shared-transaction model, `CONSUMED` becomes durable together with the business change. If the transaction rolls back before commit, consumption also rolls back. This allows retrying an uncommitted execution, provided the challenge is still valid and other conditions hold.

If the protocol requires burning the challenge immediately on attempt even when a subsequent step fails, that is a different policy. A safe re-issuance mechanism and lost-response handling are required; do not mix it with an assumption that "rollback returns the nonce to unused".

### 6.1. Illustrative minimal data

```text
challenge_id
nonce_digest                 UNIQUE
tenant_id
subject_id
action
resource_id
intent_id
intent_digest
intent_version
issued_at
expires_at
state                        ISSUED | CONSUMED | REVOKED
consumed_at
operation_id                 linked result or operation
```

For high-entropy random nonces, you can store the SHA-256 of the nonce bytes instead of the raw value to reduce token exposure if the store is read. This is not encryption and does not replace database protection. If using HMAC as a lookup derivation, key management and key versioning policies are needed.

A unique constraint protects against duplicate issuance in the store; on an extremely rare random collision, generate a new value rather than overwriting the old challenge. Do not use upsert to change the principal, intent, or expiration of an existing nonce.

## 7. Verification sequence before acceptance

The following flow applies to a server-issued challenge whose effect resides in the same database:

1. Limit request size and validate nonce format.
2. Authenticate sender; verify signature/MAC or additional confirmation proof if required by protocol.
3. Derive tenant, principal, and operation from trusted sources.
4. Look up the challenge within that scope; do not create a challenge when missing.
5. Lock or use conditional atomic update to verify state and expiration.
6. Check target object, intent, digest, version, and session binding if applicable.
7. Check current authorization, approvals, and business invariants within an appropriate synchronization boundary.
8. Consume the nonce and transition business state in the same transaction.
9. Return success only after commit succeeds; if confirmation is lost, look up via a stable identifier.

Do not consume a nonce just to check whether it is valid in a pre-check endpoint. A preview command that burns nonces can be abused to cause denial of service for legitimate users.

External error messages may be grouped to limit probing, yet internal logs should still distinguish scope mismatch, expiration, already used, intent mismatch, and missing permissions. Do not put raw nonces or sensitive data into logs.

## 8. Atomic consumption inside a transaction

### 8.1. Why read-then-update is insufficient

The pattern below has a race condition if operations are not properly synchronized:

```text
Request A: reads unused nonce
Request B: reads unused nonce
Request A: executes refund
Request B: executes refund
Request A/B: marks nonce as used
```

Merely having a `used` flag in the database does not guarantee single use. What matters is how a request claims the right to change the flag and how that right binds to the business effect.

### 8.2. Example of row locking and conditional update

In PostgreSQL, the application can start a transaction and read the challenge with a lock:

```sql
SELECT challenge_id,
       action,
       resource_id,
       intent_id,
       intent_digest,
       intent_version,
       expires_at,
       state
FROM action_challenges
WHERE nonce_digest = :nonce_digest
  AND tenant_id = :tenant_id
  AND subject_id = :subject_id
FOR UPDATE;
```

If no row is found, reject. If a row exists, compare the action and intent constraints; then lock or conditionally update the business data following a consistent lock ordering convention.

After required checks pass, consume the challenge with a final condition:

```sql
UPDATE action_challenges
SET state = 'CONSUMED',
    consumed_at = clock_timestamp(),
    operation_id = :operation_id
WHERE challenge_id = :challenge_id
  AND tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND state = 'ISSUED'
  AND expires_at > clock_timestamp();
```

Require exactly one updated row. Zero updated rows means there is no permission to proceed with execution in this transaction.

Next, perform the business change and save the outcome within **that same transaction**, then commit. If any business condition or save step fails and must abort, roll back both the nonce consumption and the business change.

A second request waiting on the lock will see the consumed state after the first commits, or can continue checking if the first rolls back. Thus, at most one use leads to a committed effect under this model.

The queries illustrate synchronization boundaries, not a complete schema. Compare-and-set can be used instead of locked reads, yet consumption, intent checks, and business changes must still hold equivalent guarantees.

### 8.3. At what moment is time checked?

In PostgreSQL, `CURRENT_TIMESTAMP` reflects the start time of the transaction. If a transaction waits long on a lock, using it for expiration can yield a different result than actual time at consumption. The example uses `clock_timestamp()` above to evaluate using the database clock when executing the condition.

The contract must state clearly whether the challenge must be unexpired at request arrival, at consumption time, or at another point. This example checks at consumption time; it does not claim all subsequent changes finish before `expires_at`.

Keep transactions short and set appropriate wait limits. If business logic requires proof to be fresh right at a sensitive step, verify at that boundary and design the flow accordingly, rather than relying on a check performed long before.

## 9. Java pseudocode for the confirmation flow

```java
Response confirmRefund(Request request, AuthContext auth) {
    byte[] nonce = Nonces.decodeStrict(request.nonce());
    TrustedScope scope = scopes.fromAuthenticatedContext(auth);

    return transactions.runAndCommit(() -> {
        Challenge challenge = challenges.findForUpdate(
            scope, digests.sha256(nonce)
        );
        requireIssuedChallenge(challenge);

        RefundIntent intent = intents.findForUpdate(
            scope.tenantId(), request.intentId()
        );

        requireMatchingActionAndIntent(challenge, intent, request);
        authorization.requireCanConfirmRefund(auth, intent);
        approvals.requireValidFor(intent);
        refunds.requireBusinessInvariants(intent);

        OperationId operationId = operations.newId();
        int consumed = challenges.consumeIfStillValid(
            challenge.id(), scope, operationId
        );
        if (consumed != 1) {
            throw new ChallengeNotUsable();
        }

        RefundResult result = refunds.applyInSameDatabaseTransaction(
            operationId, intent
        );
        return responses.from(result);
    });
}
```

This is pseudocode demonstrating transaction boundaries, not standalone runnable code. `requireMatchingActionAndIntent` must fully check the object, digest, version, and bindings per policy. Locking order must be consistent across paths handling the same data to avoid unnecessary deadlocks.

`runAndCommit` returns a response to the HTTP layer only after commit succeeds. If it is unknown whether commit occurred, do not immediately create a new operation. Look up the operation, challenge, and business outcome using a stable identifier.

This flow is for internal effects inside the same database. Do not replace `applyInSameDatabaseTransaction` with a call to a payment provider and assume an error can roll back both systems.

## 10. A valid nonce still requires checking business state

A user may request two different challenges for the same intent. If each challenge is used exactly once yet both create refunds, business rules are still broken.

The intent must be checked and protected, for example:

- The intent must still be in a state allowing confirmation.
- An already-completed intent must not be re-executed with a new challenge.
- Cumulative refunded amount must not exceed the allowed limit.
- Approvals must bind to the exact amount, object, and intent version.
- Object-level authorization must still be valid under policy at execution time.

If intent data changes after issuing a challenge, reject the old challenge via version/digest checks and require re-confirmation. Do not silently apply an old challenge to new content.

Unique constraints on intent identity, row locks, or conditional updates on balances/limits may be necessary tools. The nonce controls reuse of proof; the state machine and data constraints control whether the business action is permitted to happen.

## 11. Coordinating nonces with idempotency and retries

Single-use nonces generally require rejecting reuse for execution. Idempotency, on the other hand, needs to help the client retrieve the outcome after a request succeeded but lost its response. These two needs can work together if **re-execution** and **re-reading results** are clearly separated.

A viable design:

1. The new request carries an idempotency key, intent content, and confirmation nonce.
2. The server authenticates, identifies the same intent, and atomically claims processing rights.
3. Inside the transaction, it verifies and consumes the nonce, applies the business change, and saves the idempotency result or operation link.
4. When the same request retries, the server checks scope, fingerprint, and current permissions and returns the existing result; it does not consume the nonce again and does not execute a new command.

The branch returning the old result can run before requiring the nonce to still be usable, because it does not grant authority to create a new effect. However, this branch may only be used once it is verified with certainty that it corresponds to the same accepted intent and the caller is authorized to receive the information.

It must be clearly defined how the challenge links to the original request. Do not let a client keep an idempotency key while changing the nonce or intent to gain a new processing entitlement. The associated challenge ID and command fingerprint can be stored per contract; all matching must be consistent.

If there is no result-replay contract, a request reusing a consumed nonce can be rejected and the client uses an authorization-protected status endpoint to query. Do not ask the user to request a new nonce and re-submit the same action just because the server could not find the response.

## 12. External effects and queues

If confirmation requires sending money or calling a provider outside the database, separate authorized acceptance from external execution:

```text
Internal transaction:
  check challenge and business logic
  consume nonce
  record confirmed operation/intent
  write outbox event
  commit

Worker:
  send command with stable operation identity
  receive outcome or reconcile when unknown
```

In this design, the nonce is used to authorize accepting a specific operation. Worker retries do not need—and must not seek—additional authority by re-consuming the challenge; they continue the recorded operation per execution policy.

However, the outbox can emit duplicate messages. The worker and receiver still need idempotency, an inbox, or appropriate business constraints to avoid duplicate effects. A nonce at the initial endpoint does not automatically stop a consumer from processing the same event twice.

If the provider times out, do not reset the nonce to unused and issue a new command. The effect may have occurred; look up using a stable identifier and reconcile. Similarly, an expired worker lease does not prove the old worker stopped or did not call the provider.

## 13. Client-generated nonces: verify before recording

For signed or MACed requests, the nonce must be inside the integrity-protected portion along with components defining command meaning. Depending on the protocol, these may include:

```text
credential/key identifier
recipient or audience
HTTP method
canonicalized path and query
digest of actual body
timestamp
nonce
```

Do not arbitrarily concatenate strings across systems without agreeing on canonicalization. Different interpretations of paths, repeated query params, repeated headers, or bodies can cause a signature to authorize a different meaning than what the handler executes.

Anti-replay scope is typically bound to the verified credential identifier, for example:

```text
UNIQUE(credential_id, nonce_digest)
```

If scoping by operation, version, or region, prove that the split does not reopen the same proof in another context. Do not use an unverified `credential_id` from the body as a source of authority.

The basic order is: validate format, verify sender and integrity, check timestamp/context, and claim permission via atomic insert. Do not write an unbounded number of unverified nonces into the store, because parties without valid credentials could fill the system.

If the effect resides in the same database, tie inserting the nonce trace to the business transaction. If the nonce is burned beforehand in a separate system, there must be a recovery procedure when the business step fails and a way to retrieve results; two separate operations do not create an atomic guarantee.

## 14. Expiration, clock skew, and trace retention

### 14.1. Server-issued challenges

Issuance and expiration times must be determined by the server. Do not accept a longer `expires_at` just because the client sends that value. Reliable clocks and consistent policies across instances are needed.

If a grace period is permitted for clock skew, that is a real extension of the usage window. Do not stack tolerances at the gateway, application, and database without knowing how wide the final window has become.

After deleting expired challenges, corresponding requests are still rejected because the challenge does not exist. This only holds true if the handler does not auto-create challenges from client-supplied values.

### 14.2. Client nonces in timestamped requests

Suppose the contract accepts timestamp `t_req` when:

```text
server_now - W_past <= t_req <= server_now + W_future
```

A request with that timestamp can still be accepted until `t_req + W_past`. Therefore, the seen-nonce trace must be retained at least until that mark, plus a safety margin for cleanup and designed clock skew.

For example, at 12:00 the server accepts a request with timestamp 12:02 given `W_past = 5 minutes` and `W_future = 2 minutes`. A copy can remain inside the timestamp window until around 12:07. If the trace is deleted 5 minutes after first receipt at 12:00, the remaining gap can allow a replay to be accepted.

A fixed TTL measured from first receipt must cover the worst case of the allowed window. If a request with an old timestamp arrives near the end of the window, the remaining time may be shorter; the calculation must be consistent and never prune early.

If there is no age limit, you cannot delete traces after an arbitrary interval and still claim replay protection for all past requests. You must change the protocol, use a bounded window, or maintain state appropriately longer.

## 15. Multi-instance and multi-region deployments

Local memory of a single process is insufficient if requests can hit other instances. Two instances must be subject to the same effective consumption decision for the nonce's scope.

Do not read from a lagging replica and treat "unused" as permission to execute. A cache miss also does not prove a nonce has not been consumed. Permission must be granted via an atomic operation on a source with suitable guarantees.

In active-active multi-region writes, two independent nonce stores can simultaneously accept the same request. Route a given scope to a single decision location with safe failover, or use a cross-region consistent store meeting requirements. Do not treat a local unique constraint as a system-wide constraint.

A delete or set-flag command on a cache may be atomic within the cache yet still non-atomic with the business database. You must analyze eviction, failover, and partial failure where one side succeeds and the other fails.

When the consumption store is unavailable, a sensitive action without a determined outcome should be deferred or return a retryable error per contract. Do not skip validation to preserve availability unless an equivalent fallback mechanism has been designed and verified within the same guarantee scope.

Backups and restores must also be considered: if nonce state rolls back prior to consumption while an external effect still exists, replay can return. Operation identities and business constraints must support post-restore reconciliation.

## 16. Error responses and resource limits

| Situation | Internal handling | Applicable external response |
|---|---|---|
| Invalid format or oversized value | Reject early, no expensive lookup | Input error per contract |
| Missing challenge or wrong scope | Grant no authority, create no substitute record | Invalid challenge error, limit disclosure |
| Challenge expired or revoked | Do not execute; require appropriate re-issuance flow | Machine-readable error if no information leak |
| Challenge already consumed | Do not re-execute | Reject replay or return determined result via idempotency branch |
| Mismatched digest, action, or version | Do not alter challenge to match | Reject; may require re-confirming new intent |
| Insufficient permissions/approval | Create no effect | Permission or business error per policy |
| State store error | Do not infer nonce is still usable | Temporary error; retry per contract |

You do not need to return one fixed HTTP status code for every nonce error. What must be preserved is consistent meaning and preventing the client from treating a temporary error as a reason to automatically create a new action.

Both the challenge-issuance endpoint and confirmation endpoint need rate limits per principal, tenant, and action type. Cap active valid challenges, failed attempts, and requests waiting on locks to prevent resource exhaustion.

One failed attempt should not automatically consume someone else's challenge. If a lockout policy exists after multiple failures, account for an attacker using it to cause denial of service and provide an appropriate recovery path.

Do not put nonces in URLs unnecessarily because URLs can enter logs, history, or unintended shared channels. Protect nonces as sensitive data according to their role; avoid logging raw nonces, auth tokens, or full requests in telemetry.

## 17. Testing attack and failure scenarios

### 17.1. Context-binding tests

Take a valid challenge and sequentially vary tenant, principal, session, action, target object, amount, currency, and intent version. Only changes allowed by the contract may proceed; no business effect may occur outside the confirmed scope.

Try submitting a nonce not present in the challenge store. Expect rejection, with no "auto-register nonce" path appearing in the confirmation handler.

### 17.2. Concurrency tests

Send multiple requests with the same nonce across independent connections or instances. Confirm at most one execution leads to a committed business change under the chosen model.

Do not check only the count of `CONSUMED` rows. Count actual transactions, total amounts, and intent state. A nonce might be marked only once while the effect was created twice elsewhere.

Continue by testing two different nonces for the same intent. This scenario verifies the state machine and business constraints, not just the nonce store.

### 17.3. Time-boundary tests

Test immediately before, exactly at, and after expiration according to the published comparison operator. Inject lock wait time to verify the server does not check expiration solely at request start.

For client-timestamped requests, test a future timestamp within limits, then replay near the end of the window after cleanup runs. Anti-replay traces must remain throughout the entire period a request can still be accepted.

### 17.4. Transaction failure and retry tests

| Fault point | What to observe |
|---|---|
| After check, before consumption | No second use allowed due to race |
| After consumption, before business update | In shared transaction, rollback leaves no half-consumed nonce |
| After business update, before commit | No internal effect committed separately from nonce state |
| After commit, before response | Retry creates no extra effect; appropriate result-retrieval path exists |
| Lost commit confirmation | Look up/reconcile, do not open a new command based on guessing |
| Provider timeout | Nonce is not returned to unused to send a new transaction |

If the protocol intentionally burns the nonce immediately on attempt, replace the rollback expectation in the table above with that policy and test the re-issuance flow. Tests must reflect the actual model, not mix two contradictory policies.

### 17.5. Operational and input tests

Test non-canonical encoding, disallowed padding, oversized nonces, duplicate headers, case changes, and duplicate nonces across different scopes. Test disconnected state stores, failover, concurrent cleanup, and backup restoration.

Also test permissions revoked between challenge issuance and consumption, intents modified after approval, and other endpoints that might cause the same effect without going through validation. Blocking replay on one route is insufficient if another execution path bypasses equivalent checks.

## 18. Observability and self-check questions

Monitor counts of challenges issued, consumed, expired, revoked, and rejected for context mismatch. Combine with lock wait times, state-store errors, and counts of operations with unknown outcomes to detect real issues.

Do not use raw nonces as metric labels or log them by default. When correlation is needed, use internal challenge IDs or an appropriate derivation and grant only necessary access. An increase in used-nonce hits could be valid retries or intentional replays; evaluate with context rather than concluding from a single counter.

Before finalizing a design, you should be able to answer:

1. Who issues the nonce, and what proves that source is valid?
2. Which tenant, principal, intent, and content is it bound to?
3. At what point in time does the server require the nonce to still be valid?
4. Which operation atomically decides that a request is allowed to consume the nonce?
5. Does nonce consumption commit together with the business effect or accepted operation?
6. If the response is lost, how does the client retrieve the outcome without re-executing?
7. Can two different nonces break the same business invariant?
8. When the store fails, TTL expires, failover happens, or data is restored, what still prevents duplicate effects?

Nonce validation is effective when single-use proof is checked in the proper context, consumed atomically, and tied to business execution boundaries. Anti-replay capability must be maintained across authentication, object-level authorization, transactions, retries, and subsequent processing steps.
