# Recovery request replay handling

An account recovery request can reach the server multiple times even though the user clicked the button only once. A browser retries after losing connectivity, a mobile app retries due to a timeout, a proxy retries, or a queue delivers the same message for two processing attempts. An attacker can also actively replay requests to flood emails, generate multiple tokens, or repeatedly invalidate the link a victim just received.

This lesson belongs to the **Initiation Requests** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module. The focus is replay handling at the recovery initiation step for lost passwords, MFA, passkeys, or authentication devices. The design needs to permit legitimate retries, bound side effects, and preserve identity verification requirements before changing security credentials.

After this lesson, you can:

- Distinguish retries, idempotency, anti-abuse, and token-reuse prevention.
- Establish transaction boundaries so duplicate requests do not create extra challenges or dispatch commands.
- Handle race conditions, queue redeliveries, and errors where it is uncertain whether the provider already sent the message.
- Design retention periods, resend policies, and public responses that do not disclose accounts.

## 1. What is replay at the initiation step?

Suppose an app sends an illustrative request:

```http
POST /account-recovery/requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: 4f2c8d46-84ec-4dd3-82ce-4b84f54ee243

{
  "identifierType": "EMAIL",
  "identifier": "lan@example.com",
  "purpose": "PASSWORD_RESET"
}
```

The server saves the request and creates an email dispatch job, but the connection drops before the app receives the response. The app does not know whether the request failed or only the response was lost. If every call creates a new token and sends a new email, a single operation can spawn multiple side effects.

Different forms of repetition require different handling:

| Form of repetition | Example | Primary mechanism |
|---|---|---|
| Same operation resent | Retry with same key and same content | Idempotency within a defined scope |
| Multiple new requests targeting one account | Each uses a different key | Limits per account, channel, and active-challenge policy |
| Two requests arriving concurrently | Two instances both read non-existent state | Unique constraints, locks, or conditional updates |
| Same event redelivered by queue | Consumer finished processing but lost ACK | Idempotent event handling |
| Re-invoking the resend-instructions action | Clicking “Resend” multiple times | Separate idempotency and dispatch cooldown |
| Reusing a consumed link or code | Submitting an old token after changing password | Single-use token checks and atomic state transitions |

Idempotency means repeated executions of the same operation produce no additional business effects beyond the already-accepted effect. It does not prove the sender is the account owner. Attackers can generate new keys, switch browsers, or drop cookies, so idempotency does not replace rate limits and risk evaluation.

Preventing initiation request replay also does not automatically protect the token redemption step. The two steps have separate states and invariants.

## 2. Invariants to protect

Before choosing Redis, a database, or a retry library, define the outcomes the system must uphold:

1. Within the committed window, the same valid operation creates at most one durable initiation intent.
2. Same key with different content must never silently become a new operation.
3. Duplicate requests do not automatically create new challenges, extend old challenges, or reset attempt counters.
4. New requests using different keys remain subject to limits per account and verified channel.
5. The initiation step does not change passwords, delete MFA, register new passkeys, or revoke user sessions.
6. Recovery messages are sent only to eligible channels on file, never to arbitrary addresses supplied in requests.
7. Public responses do not confirm whether an account exists, has an active challenge, or had a message sent successfully.
8. Any authority to perform sensitive actions still requires evidence matching the purpose and risk level.

A request can be recorded successfully yet blocked from sending by internal policy. Therefore, “accepted” does not mean “email definitely arrived” or “sender has been verified”.

## 3. Designing idempotency keys and usage scope

### 3.1. A key represents one operation

The client generates an unpredictable key for one instance of the user actively starting recovery and keeps the key identical across retries of that operation. When the user actively performs a new operation, the client may generate a new key, yet the server still applies independent anti-abuse policies.

The server must bound key length, character set, and the number of keys stored per sender source. Do not accept arbitrarily long keys and use them directly in logs or as resource names.

An illustrative scope:

```text
scope = tenant_id + endpoint + server_flow_id
operation_key = scope + idempotency_key
```

`server_flow_id` can be a random identifier issued by the server for a pre-authentication flow, protected in transit via cookies or an equivalent mechanism. It scopes the operation; it is not proof of account ownership.

Do not trust an arbitrary `tenant_id` or flow ID asserted by the client without validation. Do not use IP address alone as the scope: multiple users can share an IP, and one user can change IPs between two retries.

Creating a new flow or changing keys must not help bypass account quotas. Limiting layers after account resolution must operate across those flows.

### 3.2. Binding keys to business content

Store a fingerprint of fields affecting operation meaning, such as:

- Server-resolved tenant.
- Identifier type and identifier key under the system's common policy.
- Permitted recovery purpose.
- Channel choice if the API actually allows selecting from a set of verified channels.
- Other context that could alter the challenge or message.

Data must be serialized unambiguously. Do not concatenate strings with a delimiter without defining escaping. Do not hash raw JSON and assume two semantically identical requests have identical bytes: field order, whitespace, and identifier representations can differ.

An HMAC over a canonical content representation can be used to reduce identifier exposure if the idempotency store is read. Plain hashes of common emails can be guessed by testing email lists; HMAC requires a separate secret key and proper key management.

| Scenario | Internal decision |
|---|---|
| Key absent in scope | Attempt to create the operation record atomically |
| Key present, identical fingerprint | Reuse receipt; create no additional work |
| Key present, different fingerprint | Refuse to apply new content; do not modify old operation |
| Key present, operation processing | Return generic receipt; leave running work unchanged |
| Key present, operation completed or dispatch blocked | Do not reopen the operation solely because the client retried |

In a public recovery API, the same generic response can be used for these syntactically valid requests, including key conflicts. Conflict details serve internal observability. If choosing a distinct error code for key misuse, that error must depend solely on the caller's request contract, never on account state.

Do not return recovery tokens in idempotency results. Knowing a key or receipt must not grant permission to view contact channels or retrieve tokens.

## 4. Data and state to persist

A conceptual model comprises three data groups:

```text
RecoveryInitiation
  operation_id
  tenant_id
  scope_digest
  key_digest
  payload_fingerprint
  state
  accepted_at
  retain_until
  internal_outcome

RecoveryChallenge
  challenge_id
  account_id
  purpose
  channel_id
  channel_version
  security_version
  token_digest
  expires_at
  attempts_used
  state

OutboxEvent
  event_id
  operation_id
  event_type
  challenge_id
  generation
  encrypted_payload_reference
  delivery_state
  attempts
  next_attempt_at
```

`internal_outcome` can represent account not found, blocked by quota, reused eligible challenge, or dispatch job created. Do not include this field in public responses.

Critical constraints:

- Unique single record per scope and key.
- One operation does not spawn two identical initiation events.
- A specific dispatch command has a stable event ID and generation on retry.
- Decisions to create challenges are serialized per account and purpose, even when operations use different keys.

To lock the decision when no challenge exists yet, a stable slot record keyed by `(account_id, purpose)` can be used. Merely running `SELECT ... FOR UPDATE` on an empty result set does not automatically provide every guarantee needed across all databases. An explicit unique-slot creation mechanism, isolation level, or equivalent primitive is required.

Not every table name in the example has to be adopted. What is mandatory is that invariants are enforced by appropriate storage boundaries, not merely by an `if` statement in application code.

## 5. Accepting requests and handling concurrency

### 5.1. Do not use decoupled “check then write”

The following approach has a race condition:

```text
if not exists(idempotencyKey):
    createChallenge()
    sendEmail()
    saveIdempotencyKey()
```

Two instances can simultaneously see the key does not exist, then both create challenges and send emails. If a process dies after sending but before saving the key, retries will send again too.

An in-memory mutex only protects a single process. Time-bounded distributed locks also do not replace durable state: a lock can expire while an old worker is still running. Business writes still need unique constraints, version checks, or conditional updates so a stale worker cannot overwrite newer results.

### 5.2. Persisting intent and outbox in the same transaction

One way to organize this is accepting the request first, then resolving the account in background work. For syntactically valid accepted requests, the receipt-writing path does not need to reflect whether the account exists.

```text
acceptRecovery(input, trustedContext):
    validateBoundedRequest(input)
    enforceIngressAbuseLimits(trustedContext)
    scope = deriveScope(trustedContext)
    fingerprint = fingerprintSemanticInput(input, trustedContext)

    begin transaction
        inserted = insertInitiationIfAbsent(scope, input.key, fingerprint)

        if not inserted:
            existing = readInitiation(scope, input.key)
            if existing.fingerprint != fingerprint:
                recordInternalKeyConflict()
            commit
            return genericAcceptedResponse()

        insertOutboxEvent(
            eventId = stableEventIdForNewOperation,
            type = PROCESS_INITIATION,
            operationId = newOperationId
        )
    commit

    return genericAcceptedResponse()
```

`insertInitiationIfAbsent` must rely on an atomic operation and a unique constraint. When two transactions race, the branch reading the existing record must respect the database's locking behavior and isolation level; bounded retries may be used on concurrency errors. It is not a separate read-then-write merely renamed.

If the transaction rolls back, neither the receipt nor the event was accepted. If commit succeeds but the HTTP response is lost, the retry reads the existing record and adds no events.

Do not try to send emails inside the database transaction to “bundle everything into one”. Network sends do not roll back with the database and can hold locks too long. The outbox durably records processing intent, after which a dispatcher delivers events with retry mechanisms.

### 5.3. Account limits must be checked after lookup

The worker processing initiation events needs to be idempotent:

```text
processInitiation(operationId):
    begin transaction
        operation = lockInitiation(operationId)
        if operation.state == APPLIED:
            commit
            return

        account = resolveAccountExactly(operation)
        if account.notEligible:
            markAppliedWithSuppressedOutcome(operation)
            commit
            return

        slot = lockOrCreateRecoverySlot(account.id, operation.purpose)
        channel = selectEligibleVerifiedChannel(account.id)

        recheckSecurityVersionChannelAndRisk(account, channel, operation)

        if activeChallengeCanBeReusedWithoutSending(slot):
            markAppliedAsCoalesced(operation)
        else if cannotReserveAccountAndChannelSendBudget():
            markAppliedWithSuppressedOutcome(operation)
        else:
            challenge = createChallengeWithFixedExpiry(account, channel)
            insertUniqueDeliveryEvent(challenge, operation)
            updateRecoverySlot(slot, challenge)
            markApplied(operation)
    commit
```

This is pseudocode about state boundaries, not library code. Branches with no eligible channel, requiring additional verification, or where security version changed must finish or route to an appropriate flow without wrongly issuing challenges.

Decisions to reserve sending quota and record dispatch commands must coordinate atomically or via an equivalent consistency mechanism. Do not check quota in one place and then let multiple workers send based on the same stale balance. Expensive evaluation steps can live outside the transaction, yet security conditions affecting issuance must be re-checked on write.

Two operations with different keys targeting the same account will contend on the slot and quota. Thus, per-request idempotency and per-account policy complement each other.

## 6. Retries and resending instructions are two different intents

A retry aims to learn the result of the same operation again. “Resend instructions” is an intentional request to create another dispatch. These two intents should not share a “every request issues a new token” logic.

An illustrative policy:

| Scenario | Behavior |
|---|---|
| Retry with same key | Add no challenge or dispatch command |
| New request during dispatch cooldown | May coalesce into active state, send nothing extra |
| User actively resends after cooldown | Check quota and risk, then create a new dispatch command with its own idempotency |
| Challenge expired | Create a new challenge only if policy permits; never resurrect old token |
| Account changed channel or security state | Re-evaluate eligibility and invalidate appropriately |

For example, a product may set a 60-second dispatch cooldown and a 10-minute token expiration. These are purely illustrative numbers; actual timings must follow risk, channel type, and operational capability.

Rules to preserve:

- Retries do not update `expires_at` of an existing challenge.
- Retries do not reset `attempts_used` or code-guessing counters.
- Unverified requests do not continuously rotate tokens and invalidate the victim's previous link.
- Expiration of a dispatch cooldown does not itself prove the requester is the account owner.
- Do not revoke existing sessions simply because someone entered the victim's email into recovery.

If choosing to resend the same token, the system needs a secure way to supply that token to the sending service. Having only `token_digest` does not allow recovering the original token to resend. An encrypted payload with restricted lifetime and read access can be used, or another evaluated issuance policy selected. Never switch to storing plaintext tokens just for resend convenience.

If choosing to generate a new token, replacing the prior token requires an explicit policy to curb disrupting the victim's recovery. Never turn a public resend action into a button that continuously invalidates tokens.

## 7. Queues, delivery services, and limits of once-only guarantees

An outbox prevents losing dispatch intent if the process dies after database commit. It does not by itself guarantee external email or SMS is sent strictly once.

Consider the sequence:

```text
1. Dispatcher calls the email provider.
2. Provider accepts and sends the email.
3. Connection drops before dispatcher receives the result.
4. Dispatcher has not recorded SENT and retries.
```

At step 4, the system is uncertain whether the previous attempt already sent. If the provider supports idempotency or status lookup by request ID, use the same stable dispatch ID to deduplicate within the window they guarantee. Without that capability, you cannot strictly promise “email sent exactly once” using your own database transaction alone.

A practical design should:

1. Keep event ID and payload stable across retries of the same dispatch command.
2. Never create a new challenge when only retrying delivery.
3. Record delivery attempts and indeterminate-outcome states.
4. Apply backoff, retry limits, and retry deadlines not exceeding the challenge's usefulness.
5. Reconcile status with the provider when possible; escalate persistent errors to operational handling.
6. Check challenge, channel, and security version before resending backlogged jobs.

Workers processing jobs can be marked with leases, yet a worker whose lease expired must not freely overwrite a newer worker's state. Use versions or conditional updates for job ownership. Late completion of a stale network call must still be accounted for.

Events arriving late after a challenge expires or an account changes channels must not restart an old recovery. If a message left the system before state changed, the redemption step must still reject invalid tokens.

The goal achievable in the database is one valid business state transition and one dispatch intent per authorized operation or generation. The actual number of messages reaching the recipient still depends on the external channel's deduplication capabilities.

## 8. Replay windows, retention, and anti-abuse

### 8.1. There is no single TTL for everything

| Duration type | Meaning |
|---|---|
| Idempotency retention period | Duration the same key is still recognized as the same operation |
| Challenge lifetime | Duration a token can still be accepted |
| Dispatch cooldown | Minimum interval between permitted dispatches |
| Delivery retry deadline | Duration the system keeps trying to deliver a message |
| Event-processing marker retention | Duration processed queue events are recognized |

Idempotency retention must cover the retry window promised by the API. Event-recognition retention must account for broker redeliveries or operational replays of old data. Cleaning up in-progress records solely because a TTL elapsed can allow the same job to be re-accepted.

Once retention expires and no trace remains, the system may not recognize that the same key was used before. Do not claim infinite replay protection. When a request is treated as new, active-challenge, quota, and risk checks must still hold.

If tombstones are needed to block reopening operations, store only minimal data with an explicit lifecycle. Do not retain emails, tokens, or entire requests indefinitely solely for deduplication.

### 8.2. Timestamps and nonces have their own limits

Client-sent timestamps do not by themselves prove a request is fresh: an attacker can alter timestamps. Signatures can protect integrity in a proper protocol, yet signed requests can still be replayed within the validity window without corresponding nonce or state checks.

A server-issued nonce can bind to flow, purpose, and expiration. Nonce consumption must be atomic if single-use is required. When a nonce is consumed but the response is lost, valid retries need to map to the existing receipt; do not create a new operation just because the nonce was already used.

A public recovery form nonce is not proof of account ownership. An attacker can still open a new flow to obtain a new nonce.

Use server clocks or storage-layer time as the basis for enforcing expirations. Clock skew across nodes must be accounted for; never delegate challenge-extension authority to client timestamps.

### 8.3. Rate limits remain necessary before and after idempotency

Incoming requests must be limited so replays cannot consume infinite database reads or log writes. Simultaneously, after lookup, limits by account ID and verified channel are needed so different keys cannot create infinite dispatches.

Track both raw request counts and spawned side effects. Successful deduplication does not mean that traffic is harmless. Conversely, internal delivery retries should not be counted as a new user resend request and trigger another issuance cycle.

Do not use strict IP locking as a condition of token ownership: users can switch networks during recovery. Network and device data are better suited for risk assessment and abuse throttling.

## 9. Public responses and security boundaries

An illustrative response for a syntactically valid request:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches an eligible account, recovery instructions will be sent via the registered channel."
}
```

Keep this message consistent for non-existent accounts, accepted operations, coalesced requests, and cases suppressed by policy. Never return details like “this email requested 3 times”, “token still active”, or “MFA recovery pending review” to unauthenticated callers.

Inspect status codes, sizes, headers, response times, and receipt-reading endpoints together. If a receipt ID exists, it must be unpredictable and lookup endpoints must not return sensitive state based solely on that ID. An idempotency key is not a credential.

If infrastructure cannot record an operation that should be persisted durably, do not treat a local cache as proof of completion. Return a generic availability error for the entire endpoint so clients can retry, or execute a defined load-shedding policy; never skip deduplication and issue unchecked. Intentionally suppressing a dispatch by policy is a different outcome from an unexpected persistence failure.

TLS protects transport, and POST merely selects the HTTP method; neither by itself prevents all application-layer replays. For browser- and cookie-based flows, apply appropriate CSRF protections alongside origin and cookie policies. These checks reduce certain unwanted triggers, yet do not replace anti-bot defenses on public endpoints.

Avoid putting identifiers, sensitive keys, or tokens into URLs that enter browser history, access logs, and referrers. Never put recovery tokens in logs, error messages, or idempotency query results.

## 10. Relationship to tokens, MFA, passkeys, and sessions

Replays at the initiation step often multiply attack surface. For instance, if each request creates an additional parallel valid code, the number of codes an attacker could guess increases. Active-challenge caps and per-account quotas must be defined, rather than bounding only individual codes.

At token redemption, the system still needs to verify purpose, account ID, expiration, consumption state, channel, and required security version. Marking the token used and applying the sensitive change must coordinate atomically or via a state workflow with equivalent guarantees. Two concurrent redemption requests must never both change security credentials as if each held a separate privilege.

A replayed initiation operation must never:

- Clear a token's consumed flag.
- Grant permission to bypass pending identity checks.
- Downgrade MFA or passkey recovery flows to merely knowing an email.
- Redirect delivery to a newly entered unverified email.
- Re-invoke session revocation simply because a queue redelivered an initiation event.

After successful recovery, session or refresh-token revocation policies, security notifications, and re-authentication depend on the action performed. Those effects belong to the authorized completion step; dedicated deduplication is required when background jobs are redelivered.

## 11. Timeline scenario

Lan forgets her password and taps “Recover” on her phone:

| Time | Event | Expected outcome |
|---|---|---|
| T0 | Client sends operation K1 | Persist one receipt and one processing event |
| T1 | Database commits but HTTP response is lost | Work still exists |
| T2 | Client retries K1 with same content | Return generic response, add no events |
| T3 | Broker delivers initiation event to worker | Create one eligible challenge and one dispatch intent |
| T4 | Worker finishes processing but loses ACK | Redelivery sees operation applied, creates no new challenge |
| T5 | Attacker sends K2, K3 both targeting Lan's account | Subject to challenge slots, quotas, and per-account cooldown |
| T6 | Lan actively clicks resend after cooldown | Evaluate a separate resend operation per policy |
| T7 | Lan redeems token and finishes password change | Consume privilege once and apply appropriate session controls |
| T8 | An old request or event reappears | Do not restore old state or reopen consumed token |

If a dispatch event at T3 reached the provider but the response was lost, retrying with the same dispatch ID may be needed. That differs from creating a second challenge. This is why operations, challenges, and delivery events must be distinguished in data and system observability.

## 12. Design verification criteria

The scenarios below help evaluate a subsequent implementation; they do not mandate a specific tool or framework:

| Scenario | Invariant to observe |
|---|---|
| Send 10 sequential requests with same key and payload | One operation; do not multiply challenges or dispatch intents |
| Two instances receive same key concurrently | Unique constraint arbitrates; neither both accept as a new operation |
| Same key but changed identifier or purpose | Do not modify old operation, do not execute new payload |
| Different keys for same account | Quotas and slots still limit side effects |
| Process dies before commit | No half-written receipts or orphaned dispatch intents exist |
| Process dies after commit, before HTTP response | Retry reads stored result and creates nothing new |
| Broker redelivers already-processed event | Do not reissue challenge or reopen operation |
| Provider already sent but response lost | Retry keeps same dispatch ID; acknowledge limits of external channels |
| Worker lease expires while old worker has not stopped | Old worker does not overwrite new results via unconditional updates |
| Repeated retries as token nears expiration | Expiration and attempt counts are not reset |
| Channel changed or security version incremented before delivery | Old job is re-evaluated, never sent to wrong channel |
| Event arrives after token expired or consumed | Do not recreate privileges from stale state |
| Idempotency data cleanup | Honor committed window; never clean up in-progress jobs recklessly |
| Deduplication state store fails | Do not fall back to unchecked issuance |
| Existing vs. non-existent account | Public responses and observable behavior do not disclose private state |

In operations, monitor duplicate request rates, key conflicts, coalesced operations, new challenges, delivery attempts, queue wait times, and quota blocks. Logs use correlation IDs and internal IDs with proper access controls, avoiding tokens and full identifiers.

A reliable initiation flow preserves user intent across network failures and retries, while recovery privileges and side effects remain governed by durable state, quotas, and security policy. Authority to change passwords, recover MFA, or re-register passkeys appears only after the corresponding verification steps complete.