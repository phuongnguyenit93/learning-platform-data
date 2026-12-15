# Replay prevention: Preventing Request Replay in High-Risk Actions

## 1. Context and objectives

In the **High-risk action** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, *replay prevention* is the set of controls ensuring that a request, authentication proof, or authorization decision intended for **a single execution** cannot be reused to cause unintended actions.

Suppose Alice has permission to change a vendor's bank account. The system requires Alice to authenticate with a passkey before confirming the change. If an attacker captures a valid request and resends it multiple times, or Alice accidentally clicks the button twice, the system must control **how many executions one business intent can produce**. For money transfers, repeating requests can send funds multiple times; for privilege grants, replaying after permissions are revoked can cause unauthorized changes.

This lesson connects to authorization fundamentals: **subject, action, resource, context**; distinguishing authentication from authorization decisions; server-side enforcement, object/tenant permission checks, auditing, and testing invalid access scenarios.

After this lesson, learners can:

1. Identify replay across APIs, tokens, authentication proofs, challenges, background jobs, and webhooks.
2. Distinguish malicious replay, legitimate retries, idempotency, and exactly-once semantics.
3. Design time-bounded nonces/challenges bound to the exact transaction and consumed at most once.
4. Combine live authorization checks with **atomic** server-side anti-replay mechanisms.
5. Handle concurrency, timeouts, retries, disconnections, and multi-system side effects.
6. Test modifications to payloads, tenants, subjects, resources, and reuse attempts.

## 2. What is replay, and why is a valid signature insufficient?

A **replay attack** occurs when a previously valid message or proof is re-submitted so the server accepts or executes it again. Messages may be captured from exposed logs, compromised intermediaries, hijacked browsers, message queues, or poorly implemented authentication flows.

Example:

~~~http
POST /api/tenants/t-a/payouts
Authorization: Bearer <access-token>
Idempotency-Key: payout-intent-402
Content-Type: application/json

{
  "beneficiaryId": "vendor-42",
  "amount": 10000000,
  "currency": "VND"
}
~~~

If the backend checks only whether the access token is valid and executes a transfer **every time a POST arrives**, resending the same payload creates multiple transactions. TLS protects data in transit but does not prevent a valid request from being re-sent by a client, intermediary, or someone holding stolen credentials.

Similarly, digital signatures or MACs prove only that the message was unaltered and likely originated from a key holder. **A validly signed message can still be replayed** if the system does not check timestamps, usage scope, or consumed state.

| Layer | What gets replayed | Illustrative consequence |
| --- | --- | --- |
| **HTTP/API** | POST modifying data, granting roles, or transferring money | Produces multiple effects from one intent |
| **Authentication** | Verification codes, challenge responses, bearer tokens | Reuses proof to bypass verification steps |
| **Step-up authorization** | Strong auth proofs, old transaction approvals | Executes a different action or after conditions changed |
| **Business command** | Delete, export, transfer, or change-payee commands | Repeats costly or hard-to-reverse operations |
| **Message queue / job** | Messages re-delivered on retry or redelivery | Worker applies duplicate effects |
| **Webhook** | Same partner event delivered multiple times | Credits payment or grants access twice |
| **Service-to-service** | Signed internal request lacking anti-replay | Service executes extra commands |

The fact that someone **was authorized on the first attempt** does not mean subsequent re-submissions remain permitted. Replay can occur after a user's permissions are revoked, policies change, or the resource enters a state forbidding that action.

## 3. How replay prevention differs from idempotency and retry

| Concept | Question | Common mechanisms |
| --- | --- | --- |
| **Replay prevention** | Is a single-use proof/request being reused outside its permitted scope? | Block used, expired, wrong-subject, or wrong-transaction proofs |
| **Idempotency** | When a client resends **the exact same intent** after network loss, can duplicate effects be avoided? | Idempotency keys storing intent state and outcome |
| **Retry** | How to recover when a request transiently fails or has an unknown outcome? | Controlled retries keeping the same intent identity |

Example: Alice genuinely intends to make **one** 10M VND transfer. The server creates the transaction, yet the network response is lost. The client retries with the **same idempotency key**. Appropriate behavior is returning the status/outcome **of the prior transaction**, without transferring funds a second time.

Conversely, a stranger capturing a single-use challenge and using it for a different action must be denied; that must never be treated as a valid retry.

**Idempotency does not replace authorization.** When querying a prior result via an idempotency key, the server must still verify the requester/tenant to avoid exposing results or leaking details to others. If the user lost permissions, policy may permit returning only minimal status or deny detail retrieval.

**Exactly-once** is hard to guarantee across multiple systems. Within a single database transaction, single updates can be guaranteed using unique constraints and transactions. When calling payment providers or external systems, you need additional idempotency, outbox/inbox, and reconciliation mechanisms. Never claim network-wide exactly-once simply because you used a nonce.

## 4. Threat model for high-risk actions

Before designing controls, identify **what needs protection** and the **trust boundaries**.

**Replayable artifacts** include access tokens/session cookies, OTPs, WebAuthn assertions, strong auth proofs, recovery codes, signed business commands, manager approvals, message IDs, and webhook event IDs.

**Replay vectors** include logged requests, compromised browsers, misconfigured proxies, user double-clicks, two tabs submitting together, retries after timeouts, queue redeliveries, and internal services skipping checks.

Security invariants to establish:

1. Single-use evidence binds to **one subject, tenant, action, resource, and transaction intent**.
2. Evidence must still be active when used: unrevoked, unexpired, unconsumed.
3. Under concurrent requests, **at most one request** transitions state from unused to used.
4. Baseline permissions are re-checked at execution; valid challenges **do not create permissions**.
5. Every business intent has a stable identity so retries do not duplicate side effects.
6. When anti-replay state cannot be verified, high-risk actions must **fail closed**.

## 5. Layers of replay prevention

| Mechanism | Purpose | Limitations to remember |
| --- | --- | --- |
| **Random nonce/challenge** | Distinguishes individual verification attempts | Randomness alone is insufficient; must track consumption |
| **TTL / timestamp** | Bounds the valid usage window | Still replayable within the window without consumed state |
| **Signature/MAC** | Protects message integrity and origin | Valid signatures can still be replayed |
| **Transaction binding** | Ties proof to action, resource, and exact changes | Requires server-side payload canonicalization and matching |
| **Single-use state** | Blocks consuming challenge/proof more than once | Checking and state transition must be atomic |
| **Idempotency key** | Preserves one outcome for one intent across retries | Bind to actor/tenant/action/payload and check permissions |
| **Version/CAS lock** | Blocks applying approvals to modified objects | Does not stop creating multiple new objects via POST |
| **Auditing and rate limits** | Detects, investigates, and throttles abnormal repeats | Does not replace per-request checks |

### Single-use nonces and challenges

A nonce (number used once) is an unpredictable value drawn from a strong cryptographic random generator. For random challenges, 128 bits or more is typically good practice; choices depend on protocol and threat model. The server must store **unused/used** state, expiration, and bound context.

**A nonce is not automatically single-use** if the backend merely signs it and accepts signatures without tracking consumption. A signed token carrying expiration and action narrows scope, yet guaranteeing one-time usage generally requires **persistent single-use state** or an equivalent strongly consistent mechanism.

### Idempotency keys

Clients can generate a random UUID for each **new intent**; keep the same key when retrying that exact intent. The server stores the relationship across tenant, actor/caller, action or endpoint, key, normalized payload fingerprint, state, and outcome. If **same key, different payload** arrives, return a conflict without altering the recorded intent.

Retain idempotency records for a duration matching business lifecycles and consequences. Record expiration is **not a license** for clients to re-submit unintended commands; for money or irreversible resources, maintain durable transaction identities beyond short retry windows.

## 6. Binding evidence to a specific transaction

Suppose a user wants to change the payout account of **V42** in tenant **T-A**. The challenge must bind:

~~~text
actorId         = alice
tenantId        = T-A
sessionId       = session-7
action          = payee:change-bank-account
resourceId      = V42
resourceVersion = 12
newBankCode     = BANK-A
newAccount      = normalized destination account, stored securely
policyVersion   = policy-2026-11
expiresAt       = server-determined expiration timestamp
~~~

The client confirms meaningful change details; the server stores the normalized payload or a reference to the protected payload. A **transaction digest** can be computed as:

~~~text
digest = HMAC(serverSecret, canonicalEncode({
  tenantId, actorId, sessionId, action,
  resourceId, resourceVersion,
  newBankCode, newAccount
}))
~~~

HMAC mitigates predictable plain hashes leaking content if the digest is exposed. Digests **do not replace encryption** for sensitive stored data. Canonicalization must be consistent server-side: specify numeric types, field ordering, Unicode, currency units, and data formats; avoid ad hoc string concatenation that invites ambiguous representations.

If the user confirms account **Y** yet the commit request switches to **Z**, the digest mismatches and the server rejects it. If V42's version changed, re-evaluate; approvals for an old version do not automatically apply to a new version.

### Step-up authentication evidence

Reauthentication outcomes must be verified by a trusted service and bound to challenge, user/session, and timestamp. For WebAuthn/passkeys, the server verifies the expected challenge alongside protocol checks like origin, RP ID, signature, and user verification per policy. Assertions for challenge A cannot be reused for challenge B.

OTPs or backup codes also need reuse protection. For TOTP, consider rejecting reuse of the same code within the same time step for single-use flows, alongside attempt limits. TOTP's time window alone **is insufficient to stop all replay**.

Client-sent **mfaPassed: true** flags are untrusted. When policy requires confirming transaction details, a generic "recently authenticated" proof is also insufficient unless bound to the transaction by design.

## 7. Challenge lifecycle

A state model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Create challenge
    PENDING --> VERIFIED: Verify valid proof
    PENDING --> EXPIRED: Deadline exceeded
    PENDING --> CANCELLED: Cancelled or privilege lost
    VERIFIED --> CONSUMED: Atomic commit
    VERIFIED --> EXPIRED: Expired before commit
    VERIFIED --> CANCELLED: Policy or resource changed
    CONSUMED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

If verification and execution occur in one operation, you can transition directly **PENDING → CONSUMED**. When approvals are needed, states like **WAITING_APPROVAL / APPROVED** can be added. Crucially, there must be no path from **CONSUMED** back to **VERIFIED** to reuse a proof.

The server must check:

1. Subject in the right tenant/session holds permission for this request.
2. Challenge is unexpired, uncancelled, unconsumed, and matches action/resource.
3. Proof meets the method, freshness, and context required by policy.
4. Payload and `resourceVersion` match confirmed content.
5. Mandatory approvals remain valid and satisfy separation of duties.
6. Baseline permissions and tenant/object constraints still hold at execution.
7. Consumption transition and business effect occur within the same consistency unit.

When a challenge expires, create a **new challenge** after re-checking permissions; never extend an expired challenge's deadline or reset `CONSUMED` back to usable.

## 8. Atomic execution, preventing two concurrent requests

The following pattern is **unsafe**:

~~~typescript
const challenge = await db.challenges.findById(challengeId);
if (challenge.status === "VERIFIED") {
  await performSensitiveAction();
  await db.challenges.updateStatus(challengeId, "CONSUMED");
}
~~~

Two requests can both read `VERIFIED` before either writes `CONSUMED`, executing the action twice. This is a **race condition**. Keeping state only in each instance's memory also fails to guarantee atomicity across servers.

### 8.1. Conditional update (compare-and-set)

PostgreSQL example for claiming a challenge:

~~~sql
UPDATE authorization_challenges
SET status = 'CONSUMED',
    consumed_at = now()
WHERE challenge_id = $1
  AND tenant_id = $2
  AND actor_id = $3
  AND action = $4
  AND resource_id = $5
  AND status = 'VERIFIED'
  AND expires_at > now()
RETURNING challenge_id, resource_version, transaction_digest;
~~~

If **RETURNING** yields zero rows, **do not execute**. Actor, tenant, action, resource, and transaction content must be verified against trusted data; SQL alone illustrates only part of the guard, **not the entire authorization decision**.

Keep challenge consumption and effect **inside the same transaction** when both live in the database. If UPDATE returns a row yet business logic fails and the transaction rolls back, consumption rolls back too. If you CAS first and call an external service without tracking, you risk marking "consumed" while not knowing whether the action succeeded.

### 8.2. Locking data during execution

Example flow inside a database transaction:

~~~sql
BEGIN;

SELECT request_id, tenant_id, actor_id, action, resource_id,
       resource_version, transaction_digest, status, expires_at
FROM authorization_requests
WHERE request_id = $1
FOR UPDATE;

-- Service checks tenant/actor/proof/policy/approval/TTL
-- and transaction digest from server-stored payload.

SELECT id, tenant_id, version
FROM payees
WHERE id = $2 AND tenant_id = $3
FOR UPDATE;

-- Check resource version and current permissions.
UPDATE payees
SET bank_account_encrypted = $4,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $5;

-- Must update exactly 1 row, otherwise ROLLBACK.
UPDATE authorization_requests
SET status = 'CONSUMED', consumed_at = now()
WHERE request_id = $1
  AND status = 'VERIFIED'
  AND expires_at > now();

-- Must update exactly 1 row; write audit/outbox in same transaction.
COMMIT;
~~~

Comments in the example represent **mandatory service-enforced steps**, not automatic SQL features. If any check fails, the service executes **ROLLBACK**. Maintain a consistent lock order to minimize deadlocks and ensure all execution paths (API, worker, admin tools) uphold the single-use invariant.

Place checks for mutable permissions within the same consistency boundary as the commit, or use appropriate versioning/locks. Checking only at request start and waiting before writing leaves a **TOCTOU (time-of-check to time-of-use)** window.

### 8.3. Unique constraint for business intents

~~~sql
CREATE UNIQUE INDEX uq_business_intent
ON business_intents (tenant_id, actor_id, operation, idempotency_key);
~~~

When two requests with the same key arrive concurrently, only one intent record is created. You must still **compare request fingerprints** and manage in-progress/completed states; otherwise a different intent could be mistaken for a valid retry.

## 9. API pattern with authorization and idempotency

~~~http
POST /api/tenants/t-a/privileged-operations
Authorization: Bearer <access-token>
Idempotency-Key: 0d8b1f7e-5e3c-42f4-99b1-8d2e0b89c47a
Content-Type: application/json

{
  "action": "payee:change-bank-account",
  "resourceId": "vendor-42",
  "newBankAccount": "..."
}
~~~

On the server, execute these steps:

1. Authenticate session; extract **actorId** and **tenantId** from verified data. Never trust a body-claimed tenant without checking tenant-switching permission.
2. Load resource scoped to tenant; verify RBAC/ABAC, ACLs, and object permissions.
3. Canonicalize action/payload and compute fingerprint; validate key format.
4. Look up or create the idempotency record by **(tenantId, actorId, action, key)** atomically.
5. If key exists with a different fingerprint → **409 Conflict** or equivalent code.
6. If key exists with the exact same intent → return permitted status/result; **never re-create actions/challenges** arbitrarily.
7. If new intent is high risk → create scoped challenge/approval with TTL.
8. At commit → re-check permissions, proof, content/version; consume once and execute business logic.
9. Persist final state and result reference for safe retries.

### TypeScript illustrating the commit flow

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type CommitResult = {
  kind: "PROCESSING";
  operationId: string;
};

async function commitHighRiskOperation(
  principal: Principal,
  requestId: string,
  proofHandle: string
): Promise<CommitResult> {
  // Proof must be verified by a trusted service, bound to
  // request and session. The handle itself proves nothing.
  const proof = await stepUpService.verifyProofHandle({
    principal, requestId, proofHandle
  });
  if (!proof) throw new Error("STEP_UP_REQUIRED");

  return database.transaction(async (tx) => {
    const request = await tx.requests.findForUpdate(requestId);
    if (!request) throw new Error("NOT_FOUND");

    if (
      request.tenantId !== principal.tenantId ||
      request.actorId !== principal.userId ||
      request.sessionId !== principal.sessionId
    ) throw new Error("FORBIDDEN");

    if (
      request.status !== "VERIFIED" ||
      request.expiresAt <= tx.now()
    ) throw new Error("EXPIRED_OR_ALREADY_USED");

    await stepUpService.assertProofBoundToRequest(
      proof, request, tx.now()
    );
    await approvals.assertRequirementsSatisfied(tx, request);

    const resource = await tx.resources.findForUpdate(
      request.resourceId,
      principal.tenantId
    );
    if (!resource) throw new Error("NOT_FOUND");
    if (resource.version !== request.resourceVersion) {
      throw new Error("RESOURCE_CHANGED");
    }

    // Payload stored on server when creating challenge; client
    // cannot change amount or recipient at commit time.
    const command = await decryptStoredCommand(request);
    if (digestCanonicalCommand(principal, resource, command) !==
        request.commandDigest) {
      throw new Error("COMMAND_MISMATCH");
    }

    await policy.assertCanExecute({
      subject: principal,
      action: request.action,
      resource,
      command,
      evidence: proof,
      request
    });

    // The following operations must commit together.
    const changed = await tx.requests.consumeIfVerified(request.id);
    if (!changed) throw new Error("ALREADY_USED");

    const operation = await tx.operations.createFromIntent(request);
    await tx.outbox.insertOnce({
      operationId: operation.id,
      eventType: "EXECUTE_HIGH_RISK_ACTION",
      payload: buildRestrictedCommand(command, request)
    });
    await tx.audit.recordAuthorizedCommit(principal, request);

    return { kind: "PROCESSING", operationId: operation.id };
  });
}
~~~

Functions in this example are **illustrative interfaces**, not complete implementations. **findForUpdate**, **consumeIfVerified**, and **insertOnce** must be backed by database transactions, locks, and constraints. **assertProofBoundToRequest** must verify the evidence is active, meets authentication strength, and matches user/tenant/session/action/resource/payload per policy. If modifying only an internal table, changes may apply directly inside the transaction; if calling external systems, use an outbox and deduplicate downstream.

Idempotency creates no permissions. Callers retrying to fetch results must still be authenticated and checked for tenant/object access and permitted disclosure scope.

## 10. Replay through background jobs, queues, and webhooks

An HTTP request may execute once, yet **workers can still receive messages multiple times**. Many message brokers provide at-least-once delivery: if a worker crashes after processing but before acknowledging, the message is redelivered.

### Inbox/outbox and operation IDs

~~~mermaid
flowchart LR
    A[API commit with valid proof] --> B[DB transaction]
    B --> C[Intent + Consumed + Outbox]
    C --> D[Outbox publisher]
    D --> E[Message broker]
    E --> F[Worker]
    F --> G{Operation ID already processed?}
    G -- Yes --> H[Return old state and acknowledge]
    G -- No --> I[Claim operation and execute]
    I --> J[Record outcome and acknowledge]
~~~

- **Transactional outbox:** write outbound messages inside the same transaction as the intent and proof consumption, reducing the risk of committing the DB without emitting the message.
- **Inbox/deduplication:** consumers store message/operation IDs and results under unique constraints; redeliveries create no new effects within guaranteed boundaries.
- **Provider idempotency:** when calling payment APIs or external services, pass provider-supported idempotency keys and store correlation IDs; never assume external services offer exactly-once semantics.
- **Reconciliation:** on external boundary timeouts, query status by operation ID or reconcile before retrying. If a provider lacks idempotency/status lookups, design dedicated safe recovery procedures.

Never mark a job **COMPLETED** merely because a network request was sent. Distinguish **PENDING, PROCESSING, SUCCEEDED, FAILED**, and **UNKNOWN_OUTCOME** to avoid turning ambiguous orders into brand-new ones.

### Webhook replay

Partners may deliver the same event multiple times. The server should:

1. Verify signature/webhook secret and origin per partner protocol.
2. Check timestamp within a reasonable window accounting for clock skew.
3. Deduplicate by issuer-provided event ID within **partner scope**, using unique constraints/transactions.
4. Perform conditional business state transitions; e.g., **PENDING → PAID** at most once, never re-granting privileges or re-crediting funds.
5. Write audit logs and return appropriate response codes to avoid unnecessary redelivery loops.

If a webhook lacks reliable event IDs, select a fingerprint aligned with event semantics; hashing the entire raw body may fail to recognize "the same event" if timestamps or field order vary.

## 11. Common implementation pitfalls

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| **Signed token without storing consumed state** | Valid proof reused before expiration | Single-use state, challenge binding, and atomic consumption |
| **Checking `used=false` then writing `used=true`** | Two concurrent requests both pass check | CAS/locks/transactions in trusted storage |
| **Nonce not bound to actor/tenant/action/resource** | Proof carried over to another subject or operation | Bind identity and transaction at every step |
| **Timestamp check only** | Replay within valid window | Track nonce/message ID and TTL |
| **Idempotency key stored per-process only** | Retries hitting other instances repeat effects | Shared storage, unique constraints, and retention policies |
| **Same key with different payload accepted** | Swaps transaction under same key | Compare normalized fingerprint; return conflict |
| **Proof reused for new command** | Bypasses transaction confirmation | Transaction binding, version, action scope |
| **No permission recheck at commit** | Old proof used after permission revocation | Re-evaluate RBAC/ABAC/ACL and tenant |
| **Retrying external API after timeout** | Duplicate transfers or dispatches | Provider idempotency and reconciliation |
| **Worker skips policy due to service account** | Replayed jobs run under broad privilege | Attach intent, authorization context, and policy |
| **Logs contain tokens/proofs** | Leaked secrets become replayable | Redact and restrict log access |

### Why doesn't Redis SET NX solve everything?

Redis can claim a nonce once using an atomic command like **SET key value NX EX ...** with a TTL. However, that operation holds only under Redis semantics and configuration; **it does not participate in transactions with your business database or external APIs**. Writing the key and crashing before commit can lose the ability to execute; committing business logic first and claiming the key afterward risks duplicate execution.

For high-risk actions, rely on a **consistent transactional state store**, typically a database transaction with unique constraints/row locks. Across distributed systems, combine outbox/inbox patterns and clear recovery strategies. Redis is suitable only once its failure modes and actual guarantees have been evaluated.

## 12. Testing replay prevention

Testing must cover **API, database, and workers** using genuinely concurrent requests. Clicking UI buttons or sending single requests will not catch race conditions.

| Test case | Expectation |
| --- | --- |
| Same challenge for two different-payload commands | Second command rejected |
| Valid proof for another action/resource | Rejected |
| User A/tenant A proof used by B | Rejected |
| Challenge after `CONSUMED` | Produces no additional effect |
| Challenge after TTL or `CANCELLED` | Rejected |
| Two parallel commits with same `requestId` | At most one commit takes effect |
| Retry with same idempotency key and payload | Returns appropriate status/result, no new command |
| Same key with altered amount/resource | Conflict |
| Someone else guesses idempotency key | Cannot access data due to missing permission/tenant |
| `ResourceVersion` changes after verification | Commit rejected or requires re-confirmation |
| Permissions revoked after challenge issuance | Commit rejected |
| Two workers pick up same operation ID | No duplicate effect executed |
| Crash after sending external order before ack | Recovers via state/idempotency, no blind resend |
| Validly signed webhook re-delivered | Business state updated at most once |
| Policy/nonce store down | High-risk action halts safely; audited |

### Concurrency integration test

~~~typescript
// Illustrative code: run against real service and test database.
it("commits a high-risk intent at most once", async () => {
  const intent = await fixture.createVerifiedPayeeChange({
    tenantId: "tenant-a",
    actorId: "alice",
    resourceId: "vendor-42"
  });

  const attempts = await Promise.allSettled(
    Array.from({ length: 10 }, () =>
      api.commitAs("alice", intent.requestId, intent.proofHandle)
    )
  );

  const payee = await fixture.loadPayee("vendor-42");
  const mutations = await fixture.countEffectiveChanges(intent.id);

  expect(mutations).toBe(1);
  expect(payee.version).toBe(intent.originalVersion + 1);
  expect(attempts.length).toBe(10);
});
~~~

The essential point is that the **actual side effect is recorded exactly once**. Depending on your API contract, duplicate requests may receive an "already processed" error or the prior success state without re-executing; not every retry must return HTTP 4xx. Ensure tests exert real concurrency pressure against production-equivalent state storage.

## 13. Case study exercise: changing a payout recipient

A system has two tenants **T-A** and **T-B**. Alice (Finance Editor of T-A) is allowed to propose account changes for **Vendor-42**. Bob is Finance Approver of T-A. Carol is T-B's administrator with no permissions in T-A.

Alice creates request **R500** changing the payout account from X to Y. The server checks object permissions and creates challenge **C500** with a 5-minute TTL and a transaction-bound digest. Alice completes step-up with a passkey; Bob approves R500. The commit request creates operation ID **OP500** with idempotency key **K500**.

Evaluate each case:

1. Alice sends two concurrent commits for R500 by double-clicking confirm.
2. Carol learns C500 and sends a commit request from tenant T-B.
3. Alice tries changing the account to Z while reusing C500/R500.
4. Alice's edit permission on Vendor-42 is revoked after Bob approves.
5. Worker receives OP500 again after crashing before acknowledging.
6. Client times out after OP500 succeeds and retries with K500.
7. Client uses K500 but submits a different account.
8. C500 expires just as Bob finishes approving.

**Answers and explanations:**

1. Transactions/unique constraints permit **at most one execution**; the second receives the old outcome or a safe error.
2. **DENY** due to different tenant/subject and missing permissions on the request. Knowing an ID is not permission.
3. **DENY** due to transaction binding mismatch; must create a new request/challenge after permission checks.
4. **DENY at commit** upon re-evaluating permissions. Old step-up and approvals do not restore revoked permissions.
5. Worker deduplicates by OP500 and reconciles state, creating no second effect.
6. Server locates K500 under matching actor/tenant/action and returns the valid status/outcome after permission checks, executing no new command.
7. **Conflict** because same key carries a different payload fingerprint.
8. **DENY** because the challenge expired; valid evidence per policy is required.

## 14. Production adoption checklist

- [ ] Classify high-risk operations and business intents that must execute at most once.
- [ ] Check subject, tenant, action, resource, RBAC/ABAC/ACL before creating challenges and before commit.
- [ ] Strong random nonces/challenges with TTL, single-use state, and method verification.
- [ ] Proofs bound to exact subject, session, action, resource, version, and content.
- [ ] Never treat timestamps, signatures, or MFA success alone as sufficient anti-replay proof.
- [ ] Consume challenges and apply DB effects with transactions, CAS/locks, or unique constraints.
- [ ] Idempotency keys carry scope, fingerprints, and durable state; same key/different payload rejected.
- [ ] Permissions and policies re-checked at execution; data/approval changes versioned.
- [ ] Jobs and webhooks enforce operation/event IDs, deduplication, safe retries, and reconciliation for unknown outcomes.
- [ ] External system side effects enforce idempotency or explicit `UNKNOWN_OUTCOME` handling.
- [ ] Replay audits/alerts exclude tokens, proofs, OTPs, and unnecessary sensitive data.
- [ ] Test concurrency, network failures, crashes, cross-tenant, payload tampering, permission revocation, and expiration.

**Key takeaway:** Replay prevention ensures **a proof unlocks only the permitted action in the right context, and a business intent never duplicates side effects on resubmission**. Authorization decisions, transaction binding, single-use state, and idempotency must coordinate across trust boundaries. No single nonce, signature, or confirmation button solves all replay scenarios alone.
