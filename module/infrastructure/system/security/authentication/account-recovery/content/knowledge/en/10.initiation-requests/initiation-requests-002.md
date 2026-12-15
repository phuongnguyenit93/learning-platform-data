# Correlating account recovery requests across the processing flow

In the **Initiation Requests** chapter, recovery request correlation is the accurate linking of API calls, verification challenges, and events belonging to the same recovery request. In a **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** system, a single click on “I can’t sign in” can travel through an API, a risk assessment service, a queue, an email service, and multiple verification attempts across different devices.

Users may lose a password, MFA, passkey, or authentication device. The system needs to know which evidence belongs to which request, which action is being authorized, and which account is the target. Correlating solely by email, IP, or close timestamps can cause evidence from one flow to be attributed to another. Merely adding an ID to logs lets the system observe the journey while still mis-handling recovery privileges.

This lesson builds two correlation layers: an observability layer for investigation and a business-logic layer to protect the integrity of the recovery process. The two layers support each other but do not replace one another.

## 1. A recovery request is not a single HTTP request

Lan submits a recovery request at 09:00. The API persists the data, but the response is lost due to an unstable mobile network. The app retries at 09:00:02. The email service receives the same event twice. Lan opens the email on a desktop computer and enters the verification code later.

In that journey there are multiple technical executions, yet there may be only a single initial recovery intent:

```text
One recovery intent
  ├─ Initial HTTP request
  ├─ HTTP retry after timeout
  ├─ Initial email dispatch task
  ├─ Redelivered email dispatch task
  ├─ HTTP open verification page
  └─ HTTP submit evidence
```

If every HTTP request creates an independent recovery session, the user can receive unnecessary emails and tokens. Conversely, if all operations for the same email are merged into a single session, another person can interfere with or alter Lan's flow.

The right model must distinguish **technical execution**, **business intent**, and **security evidence**.

## 2. Distinguishing types of identifiers

| Identifier | What does it represent? | When does it change? | Can it be used to grant privileges? |
|---|---|---|---|
| `http_request_id` | A single API intake and request execution | Every call, including retries | No |
| `trace_id` | An execution graph tracked by the tracing system | By trace boundary; retries may create a new trace | No |
| `recovery_request_id` | A server-side recovery request entity | When creating a new business request | No, knowing the ID alone is not enough |
| `challenge_id` | A specific challenge within a request | When issuing a new challenge | No, if it is only a lookup ID |
| `event_id` | A published event | Each new event; redelivery keeps the same ID | No |
| `idempotency_key` | Intent to repeat the same operation within a scope | Kept identical when retrying that operation | No |
| Recovery token or verification code | Secret used to prove permission to proceed under policy | Follows challenge lifecycle | Valuable as evidence, within the exact scope |

Field names are illustrative design choices for this lesson. Systems may use different names while preserving the same semantic distinctions.

`recovery_request_id` is not a recovery token. The ID may appear in internal logs; the token must be protected as a secret. An unpredictable ID helps reduce enumeration, yet permission and state checks are still required on every operation.

Similarly, `trace_id` helps link API logs with email service logs. It does not grant permission to change a password or bypass MFA. Furthermore, a trace can be sampled, expire from retention, or split at queue boundaries; therefore, do not use tracing data as the recovery state ledger.

## 3. Invariants to preserve

A secure correlation design must ensure:

1. **No silent target drift:** once a request is bound to an account, subsequent steps do not automatically switch accounts based on a new email from the client.
2. **Explicit purpose:** evidence for a password reset does not automatically grant permission to remove MFA or register a new passkey.
3. **Scoped evidence:** challenges are bound to the required request, account, tenant, purpose, and version.
4. **Re-validated state:** proper correlation does not make an expired, consumed, or revoked token valid.
5. **Retries do not multiply effects:** repeating the same operation must not create additional recovery completions or unintended side effects.
6. **Client data is not a trust relationship:** the client can supply an ID for lookup, but the server decides ownership relationships and continuation conditions.
7. **Initiation is not a security change:** an unverified request does not automatically change credentials, revoke active sessions, or overwrite recovery channels.

These invariants must be enforced in data models and state transitions. Simply writing them to logs is not enough to prevent misattribution of evidence.

## 4. Request entities and server-side relationships

An illustrative data model:

```text
RecoveryRequest
  id
  tenant_id
  account_id                  may be null before target resolution
  purpose                     RESET_PASSWORD / RECOVER_MFA / ...
  status                      INITIATED / AWAITING_PROOF / ...
  created_at
  expires_at
  current_generation
  version                     for optimistic concurrency control
  initiation_context_ref      context reference; not identity evidence

RecoveryChallenge
  id
  recovery_request_id
  tenant_id
  account_id
  purpose
  generation
  channel_record_id
  channel_verification_version
  token_digest
  expires_at
  consumed_at
  revoked_at

RecoveryEvent
  event_id
  recovery_request_id
  challenge_id                may be null for non-challenge events
  event_type
  occurred_at
  causation_id                the event or command that directly caused this event
```

`account_id` must be a stable internal identifier. Do not use email as the sole linking key because emails can change, have multiple input forms, or be reassigned to another person.

In this design, if re-resolving a target by a different identifier is needed after a request has already been bound to an account, the system creates a new request or a separately controlled target-transfer step. Do not silently update `account_id` on a request that already has challenges.

Database constraints and application logic need to protect the constraint that a challenge belongs to the exact request. Appropriate composite foreign keys can prevent a challenge from carrying a different `tenant_id` or `account_id` than its parent entity. Even with database constraints, endpoints must still verify business conditions such as purpose, expiration, and verification channel version.

`current_generation` describes the current challenge generation if the product uses a policy of replacing old challenges on resend. This is a policy choice, not a requirement to invalidate every old token in every product. If used, incrementing the generation and revoking old challenges must be performed consistently so there are never two conflicting views of which challenge is active.

## 5. Establishing correlation from intake

At the API boundary, the server generates a new `http_request_id` for the current execution. Only after checking size, input structure, rate limits, and appropriate context does the server decide whether to create or reuse a `RecoveryRequest`.

General workflow:

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Recovery API
    participant D as Database
    participant W as Email Worker
    U->>A: Initiate, with idempotency key if present
    A->>A: Generate http_request_id and validate input
    A->>D: Look up or create intent within proper scope
    A->>D: Write request, challenge, and outbox in transaction
    D-->>A: Commit succeeds
    A-->>U: Generic response and opaque reference if design uses one
    W->>D: Read outbox events
    W->>W: Check correlation and active dispatch conditions
    W-->>U: Send instructions to registered channel
```

Do not accept an arbitrary `recovery_request_id` from the client and overwrite that record as if the client owned it. When a client wants to continue an existing request, the server must look up and verify the conditions corresponding to the requested action.

If the client sends a correlation header to assist investigation, accept only a bounded format and length. It may be stored as untrusted data in a separate field; do not replace server-generated internal IDs, and do not concatenate it directly into filenames or free-form log lines.

Tenant context comes from the application's trust boundary. A `tenant_id` field in JSON does not itself prove the request is authorized to act on that tenant.

## 6. Retries, idempotency, and concurrent requests

### 6.1. Retrying the same intent

Idempotency helps the server recognize that a second request is a retry of the same operation rather than a new request. For example:

```http
POST /recovery/requests
Content-Type: application/json
Idempotency-Key: <client-generated-random-value>

{
  "identifier": "lan@example.com",
  "purpose": "RESET_PASSWORD"
}
```

The header and endpoint above are an illustrative contract. If this header is supported, scope, retention duration, and behavior on repeated requests must be documented.

An idempotency record can bind:

```text
trusted_scope + operation + idempotency_key
  -> payload_fingerprint
  -> recovery_request_id or public response reference
  -> response_snapshot
  -> expires_at
```

For unauthenticated flows, `trusted_scope` can be based on a server-issued opaque initiation context and a resolved tenant. This context helps isolate operations; it does not prove the account owner. It must be designed so that someone else choosing the same key cannot read back the user's private results.

Same key, same scope, and same business content return the appropriate previous result. Same key with different content must be handled as a conflict per contract, without reusing the request of the old account or purpose. The conflict response must also not reveal whether the identifier exists.

The fingerprint must reflect all content affecting meaning, including tenant, policy-normalized identifier, and purpose. If it contains a guessable identifier, protect the fingerprint with an appropriate keyed mechanism rather than assuming a plain hash is anonymous data.

Do not extend `expires_at`, reset failed attempt counts, or automatically send another email simply because the client retried the same operation. If the business request has expired, idempotency must not resurrect it. Restarting or resending an email requires a separate contract and remains subject to rate limits.

### 6.2. Two tabs or two devices

Two requests for the same account are not necessarily retries. A user might open two tabs; an attacker might also send an independent request at the same time.

Do not use the following rules to merge automatically:

- Same email means definitely the same person.
- Same IP means definitely the same device.
- Same user-agent means definitely the same browser.
- Two requests a few seconds apart mean definitely the same intent.

These signals can support abuse evaluation, but they are insufficient as ownership keys or idempotency keys.

A product may limit the number of concurrent requests or challenges per account. However, an unauthenticated party sending a new request should not invalidate the victim's legitimate flow. Replacement policies must consider denial-of-service potential and whether trustworthy evidence has already been provided.

### 6.3. Concurrent updates

Two requests can simultaneously pass a “does not exist yet” check and both create records. Use unique constraints and transactions for idempotency records within the exact scope; do not check only at the controller layer.

When transitioning request state, use row locking or conditional updates by `version`. If an update affects zero rows, read and handle the current state; do not assume the state transition succeeded.

## 7. Propagating correlation across queues and other services

An internal envelope may carry:

```json
{
  "event_id": "<event-id>",
  "event_type": "RecoveryChallengeDispatchRequested",
  "recovery_request_id": "<request-id>",
  "challenge_id": "<challenge-id>",
  "generation": 3,
  "causation_id": "<prior-command-or-event-id>",
  "schema_version": 1
}
```

The envelope does not need to contain the raw email or recovery token in correlation fields. The email worker fetches the verified delivery channel from trusted data and checks that the challenge still belongs to the request and remains eligible for dispatch.

If secrets need to be passed to build an email, use a protected payload or temporary secret store with appropriate access controls and lifetime. Storing `token_digest` in the challenge table does not mean the token can be recovered from the digest for resending. Token transport must be designed separately, and secret payloads must not enter ordinary tracing logs.

A transactional outbox ensures business state and event-publishing intent are recorded in the same transaction. It does not by itself guarantee the email service sends strictly once. Queues or workers may redeliver after network errors; consumers must record `event_id`, handle concurrency, and coordinate with provider deduplication capabilities if available.

If a worker sends the email but crashes before marking completion, duplicate delivery can still occur if the provider lacks appropriate deduplication. The design must limit harm: do not generate a different token upon redelivering the same event, do not extend the challenge, and do not allow the business action to complete multiple times.

Duplicate emails and double recovery are two different problems. A system may tolerate the possibility of two identical emails arriving under failure conditions, while still consuming evidence and executing the permitted action strictly once according to server state.

When the generation has incremented or the verification channel has changed, old events must be recognized as stale. Pre-dispatch checks reduce stale emails, yet tokens must still be re-verified at redemption time because state may change right after the email is sent.

## 8. Verifying correlation when receiving evidence

Dangerous bugs often occur when stitching client-supplied data together:

```text
request = load(request_id_from_client)
challenge = load(challenge_id_from_client)
if verifyToken(challenge, supplied_token):
    request.status = VERIFIED
```

This snippet omits checking which request, account, and purpose the challenge belongs to. A valid token for request A must not verify request B just because the client sent both IDs in the same HTTP request.

A safer illustrative sequence:

```text
candidate = findChallengeByPresentedSecret(presented_secret)
if candidate is absent:
    rejectWithSafeResponse()

begin transaction
    request = lockRecoveryRequest(candidate.recovery_request_id)
    challenge = reloadChallenge(candidate.id)

    require request is active and not expired
    require request.id equals expected_request_reference, if supplied
    require challenge.recovery_request_id equals request.id
    require challenge.tenant_id equals request.tenant_id
    require challenge.account_id equals request.account_id
    require challenge.purpose equals request.purpose
    require challenge.generation is accepted by current policy
    require challenge is unconsumed, unrevoked and not expired
    require channel ownership and verification version are still valid
    verify presented_secret against challenge using the secret policy

    consume challenge atomically
    append evidence bound to this request and purpose
    advance only the state allowed by accumulated evidence
    append audit event
commit
```

This is pseudocode describing invariants, not an API or complete code. For short codes, the server usually needs a challenge reference to select the context and then verify the digest and attempt limits; a short code cannot be assumed to be a globally unique lookup key. For sufficiently strong random tokens, lookup by an appropriate digest can be designed. Both approaches must maintain correlation and lifecycle checks.

Gaps between check and update must be avoided: consuming the challenge, recording evidence, and transitioning state must be coordinated within a transaction or equivalent mechanism. If two requests submit the same token concurrently, only one may be accepted as a new use.

The `AWAITING_PROOF` state can transition to a state with sufficient evidence for a restricted step. Do not assume by default that one email challenge suffices to complete all types of recovery. Changing MFA, adding a passkey, or changing notification channels may require additional verification and risk evaluation.

Changing credentials or revoking sessions in a later stage also requires commands and states explicitly correlated with the authorized request. A redelivered event must not create extra sessions or repeat sensitive actions outside policy.

## 9. Public references, polling, and device switching

An initiation response may use a generic message:

```json
{
  "message": "If the information matches, instructions will be sent via the registered channel.",
  "reference": "<opaque-reference>"
}
```

If `reference` is present, do not issue it only for existing accounts. Public behavior must remain indistinguishable regardless of lookup outcome, or omit the reference from the response. An opaque reference must also not decode to an email, phone number, or sequential account ID.

Polling endpoints by reference must not become an account enumeration tool. If someone without evidence can ask “was the email sent yet?”, “what MFA does the account use?”, or “what digits does the recovery channel end with?”, the generic initiation message loses its value.

Restrict public status to what is safe for the holder of the current context. Detailed information requires specific permissions or evidence. An unpredictable ID does not replace this requirement.

Recovery may start on a phone while the email link is opened on a computer. Requiring the same IP or same cookie for every step is not always appropriate, because the user may have lost the original device itself. Instead, the link from the email must lead back to the right challenge and request via a secret mechanism designed for continuing on another device.

If a product requires binding to the initiating browser for a specific action, that policy must be clearly specified and enforced. An initiation cookie can aid context binding or abuse prevention; having that cookie alone still does not prove permission to recover the account.

After proving sufficient authority to proceed, the server can issue a restricted recovery session bound to the request and purpose. This session needs an appropriate lifetime, action scope, and controls; it does not automatically become a full sign-in session merely because correlation succeeded.

## 10. Logs, auditing, and sensitive data

An audit event may include:

```json
{
  "event_type": "RECOVERY_CHALLENGE_CONSUMED",
  "http_request_id": "<call-id>",
  "trace_id": "<trace-id-if-present>",
  "recovery_request_id": "<request-id>",
  "challenge_id": "<challenge-id>",
  "result": "ACCEPTED",
  "reason_code": "PROOF_BOUND_TO_REQUEST",
  "policy_version": "<policy-version>"
}
```

Use structured fields, finite reason codes, and appropriate access controls. Internal references can help link data to a person, so access restrictions and retention periods are still needed. Critical audits must have durability and appropriate integrity protections; do not rely solely on debug logs or sampled traces.

Do not log tokens, OTPs, new passwords, recovery codes, cookies, or full URLs containing secrets. Excluding them from business fields is not enough if reverse proxies, error trackers, or tracing automatically capture query strings and request bodies. This must be addressed at those collection points.

Client-supplied correlation fields must be bounded to avoid log injection, high-cardinality metric labels, or pushing personal data into observability systems. Do not use per-request IDs as aggregate metric labels; keep them in controlled logs or traces, while metrics use finite sets of event types and result codes.

Correlate events by `recovery_request_id` to build timelines, by `causation_id` to identify the direct trigger, and by `http_request_id` to locate a specific call. Multiple requests for the same account must remain separate timelines unless a relationship is confirmed by the server.

## 11. Real-world scenario: two requests, one token

Lan creates request A to reset her password. Someone else concurrently creates request B with the purpose of MFA recovery on the same account. The email service issues challenge A1 for request A.

If the system simply looks up “the latest request for the account,” by the time Lan uses A1, request B might be the latest. Attributing the verification result to B would turn password-reset evidence into evidence for changing MFA.

The correct design preserves the relationships:

```text
A1 -> request A -> Lan's account -> RESET_PASSWORD
B  -> Lan's account -> RECOVER_MFA
```

When token A1 is used, the server reads request A from the stored relationship. If the client also sends B's ID, the system detects the mismatch and does not transition B's state. Request B does not benefit from Lan having just proved mail-receipt authority on request A, unless there is an explicit evidence-reuse policy that has been security-reviewed and enforced within its permitted scope.

Even when both A and B are `RESET_PASSWORD`, a challenge still does not automatically transfer to another request. Same account and same purpose are necessary conditions in many designs, not the complete constraint.

## 12. Behaviors to verify during implementation

The following scenarios are behavioral specifications to verify during implementation, not test results already run alongside this article.

| Scenario | Required behavior |
|---|---|
| API timeout after commit, client retries with same key | Reuse the same intent per contract; do not create extra challenges or emails solely due to retry |
| Same idempotency key with different identifier or purpose | Detect conflict within proper scope; do not reuse old request |
| Two users send the same key string in different contexts | Neither reads nor alters the other's result |
| Two tabs create two independent intents for the same email | Do not auto-merge by email, IP, or close timing |
| Submit token from request A with request B's ID | Do not record evidence or transition B's state |
| Challenge matches request but wrong purpose or generation | Reject under active policy |
| Two concurrent submissions of the same token | Only one new consumption is accepted |
| Email dispatch event redelivered | Recognize `event_id`; do not create a new token or extend the challenge |
| Email changed or challenge revoked after queuing | Stale task grants no privileges; token usage must re-check |
| Client sends oversized correlation ID or control characters | Reject or handle within limits; do not inject arbitrary data into logs |
| Polling with reference of an unverified flow | Do not disclose account existence, channels, or sensitive state |
| Trace not saved due to sampling | Recovery state and audit remain sufficient for correct processing |
| Initiation request without evidence | Does not automatically change credentials or revoke victim's sessions |

A system with good correlation must answer three independent questions: **which request does this event belong to**, **which action is this evidence permitted to authorize**, and **does the current state still allow that action**. Missing any one answer, merely having the same ID in the logs still does not secure the recovery flow.