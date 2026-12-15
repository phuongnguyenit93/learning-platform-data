# Replay on retry in HMAC HTTP request authentication

## 1. Retry does not mean replay, yet a retry can become a replay

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, the client signs HTTP requests with HMAC using a **shared secret**. Signed data is a **canonical request**: HTTP method, raw URI/query, contracted headers, and/or SHA-256 of body bytes. Timestamps limit how long a signature can be used; nonces tell the server whether a **signing attempt** was previously accepted. Key rotation governs which secrets remain verifiable; **authorization** checks whether the principal has permission to perform the action on the actual resource.

In distributed systems, requests can suffer **timeouts, connection resets, lost responses, gateway failures, or 5xx errors**. Clients typically **retry** to achieve their business goal. However, a re-sent request is not necessarily one the server has not yet executed.

Consider this scenario:

```text
Client                         API / payment service
  | POST /payments, nonce=N1, valid HMAC |
  |------------------------------------->|
  |                                      | MAC PASS
  |                                      | reserve N1
  |                                      | create payment P-100
  |              [response lost]         |
  |                X                     |
  |                                      |
  | Retry verbatim request, nonce=N1     |
  |------------------------------------->|
  |                                      | MAC PASS yet N1 already used
  |<------------- replay rejected -------|
```

If the client tries to "fix" this by re-signing with **nonce=N2 and a fresh timestamp**, the second request can pass anti-replay. Yet without **business idempotency**, the server may create **payment P-101** even though the user intended only a single payment.

**Replay protection and retry safety must be designed together while solving two distinct problems:**

- **Anti-replay:** a **signed attempt** (or the same nonce within a replay domain) must not be accepted twice inside the freshness window.
- **Retry safety/idempotency:** multiple **valid attempts with distinct nonces** for the same **business intent** must not duplicate side effects outside policy.

> **Principle:** Never disable nonce checks to "allow retries"; never automatically assume a timeout means business failure; and never use a nonce in place of an idempotency key. A safe retry typically **re-signs a new attempt** while **keeping the idempotency key stable** for the same intent — and the idempotency key must be **HMAC-protected** or equivalently bound.

This lesson, **"Replay on retry"** in the **"Replay protection"** chapter, examines the ambiguity of "not knowing whether the first request succeeded," how to re-sign attempts, designing idempotency state machines, and what guarantees do or do not hold when gateways, nonce stores, and payment databases operate asynchronously.

### Learning objectives

After this lesson, you can:

1. Distinguish deliberate replays, duplicate nonces, network retries, and duplicate business intents.
2. Decide **when to preserve the idempotency key, when to generate a new timestamp/nonce**, and when not to auto-retry.
3. Use a canonical contract signing `Idempotency-Key` as well, preventing valid-HMAC requests from having their retry semantics altered.
4. Design two independent mechanisms: **atomic nonce reservation** and **idempotency records** backed by unique constraints/transactions.
5. Handle **indeterminate** first-request outcomes: timeouts before/after commit, lost responses, server crashes, and in-flight requests.
6. Write a Java 17+ client signer freezing the body, creating fresh attempts with `SecureRandom`, and using `HttpClient` without altering the body post-signing.
7. Handle key rotation, timestamp/nonce TTLs, gateway trust boundaries, multi-region setups, and authorization.
8. Build an end-to-end test matrix verifying **no double-charging**, no cross-principal result leaks, and no HMAC/replay bypasses.

## 2. Four concepts to place at the right level

| Concept | Identified by | Goal | Can repeat on retry? |
| --- | --- | --- | --- |
| **HTTP transport attempt** | A single send over a connection/request pipeline | Transport bytes to the server | Can retry multiple times on network failures. |
| **Signed attempt** | Canonical bytes + key ID + timestamp + nonce + HMAC | Proves request was built by secret holder, binds content | Retrying verbatim signature = same attempt; re-signing fresh nonce = different attempt. |
| **Replay nonce** | `(authenticated principal, audience, nonce)` in sample contract | Stops one nonce from being accepted twice in the time window | **Must not** be reused within the replay domain. |
| **Business intent** | Transaction ID/idempotency key + request fingerprint + principal | Prevents two side effects for one business intent | **Yes**: multiple signed attempts can share one intent. |

Example of a customer clicking "Pay" once:

```text
Business intent          = payment-intent-2026-00017
HTTP attempt 1           = timestamp=T1, nonce=N1, signature=S1
HTTP attempt 2           = timestamp=T2, nonce=N2, signature=S2
HTTP attempt 3           = timestamp=T3, nonce=N3, signature=S3

T1/T2/T3 may differ, N1/N2/N3 MUST be fresh.
Idempotency key stays UNCHANGED for the same business intent.
Payload/action/target must share the same fingerprint per contract.
```

If the user genuinely wants to create a **second transaction**, a **new business intent/idempotency key** must be issued, even when the amount and recipient are identical. Conversely, if the same idempotency key is used with a **different payload**, the server must return a conflict rather than treating it as a safe retry.

### 2.1 Key outcome distinctions

- **Valid HMAC**: client proved ability to use the secret on the selected fields; does not yet prove valid timestamp/nonce.
- **Valid timestamp**: request is neither too old nor too far in the future; does not prove the request was not already received.
- **Fresh nonce**: signed attempt has not yet been reserved in the replay domain; does not prove the client has not sent another attempt for the same intent.
- **Authorization passes**: principal is permitted for the action/resource; does not prove the intent has not been processed.
- **Idempotency match/record**: enforces deduplication policy on **business effects**, never replacing authentication/authorization.

A server missing any of these steps can be "HMAC-correct" yet still fail retry safety goals.

## 3. Unknown outcome: a network error does not mean the server did not execute

This is the hardest challenge. Clients usually observe only **whether a response arrived**, without knowing for certain **whether the server committed the business effect**.

### 3.1 Four distinct failure points

```mermaid
flowchart TD
    A[Client sends signed request] --> B[Gateway receives/forwards]
    B --> C[Verifier: MAC + timestamp + nonce]
    C --> D[Authorization + idempotency claim]
    D --> E[Commit DB/payment effect]
    E --> F[Response to client]
    A -. error before gateway .-> U1[Unknown what server received]
    C -. error between verification and business .-> U2[Nonce may already be reserved]
    E -. error after commit .-> U3[Side effect already occurred]
    F -. lost response .-> U4[Client unaware of U3]
```

| Where the client sees an error | What might the server have done? | What the client **must not** infer |
| --- | --- | --- |
| Cannot connect before send evidence | Likely not received; details depend on HTTP stack/proxy | Never assume every `connect` error matches a post-send error. |
| Timeout during upload | Possibly partially received, possibly fully received via proxy | Never treat "timeout" as guaranteed non-processing. |
| Timeout waiting for response | May have verified, reserved nonce, and committed DB | Never generate a new payment with a fresh idempotency key just because no response arrived. |
| HTTP 502/503/504 from gateway | Backend may have processed while gateway lost upstream connection | Never assume all 5xx mean zero side effects. |
| HTTP 409 request `IN_PROGRESS` | Another attempt with the same intent is running | Never create a new intent; wait/poll per policy. |
| Client crashes after send | Unknown if request arrived/committed | Must durably persist intent key and retry state for safe recovery. |

**HTTP semantics** help yet are insufficient: `POST` is not idempotent by default, whereas `GET` is designed as safe/read-only. Even so, regardless of method, if an HMAC API requires a fresh nonce per attempt, re-sending **the verbatim request** can still be blocked by the replay guard. Business retry policies must understand the specific endpoint and its contract.

### 3.2 Never promise "exactly-once HTTP delivery"

Networks can duplicate attempts and drop acknowledgments. A single HTTP retry loop cannot imply **exactly-once execution** across an entire workflow, especially involving DBs, message queues, and payment providers.

More realistic, verifiable promises are:

- **At-most-once admission per nonce** within the freshness window, backed by a replay store with appropriate consistency/durability.
- **At-most-one committed business effect per idempotency key + fingerprint** within the published retention period, provided state machines/transactions and downstream integrations are designed properly.
- **Retries can return the prior result** after fresh authentication and authorization, without running side effects a second time.

When effects cross a transaction boundary (e.g., calling an external payment gateway), rely additionally on **provider idempotency / transaction IDs**, outbox/state machines, and reconciliation; a local DB idempotency row **does not by itself ensure exactly-once** at an external service.

## 4. Two retry strategies: re-sending the old signature or signing a new attempt?

### 4.1 Retrying the verbatim signed request

Keep unchanged:

```text
method, raw URI/query, signed headers, body bytes
X-HMAC-Timestamp = T1
X-HMAC-Nonce     = N1
X-HMAC-Signature = S1
```

If the first request **already reserved N1**, the retry must be **rejected as duplicate/replay**, whether business processing succeeded or crashed. If the first request never reached the verifier or never reserved N1 and the timestamp stays fresh, the retry **may** succeed. Clients cannot rely on this to define safe retries.

**Never carve out an exception "same nonce yet same body hash so allow it."** That would let an attacker with a signed copy replay the exact body to repeat side effects. In the illustrative contract, replay detection runs **before** returning cached idempotency results.

### 4.2 Retrying with a newly signed attempt

Keep **business intent** stable, yet create a **new timestamp and nonce**, and compute a new HMAC:

```text
Attempt 1: idempotencyKey=payment-intent-00017, nonce=N1, HMAC=S1
Attempt 2: idempotencyKey=payment-intent-00017, nonce=N2, HMAC=S2
Attempt 3: idempotencyKey=payment-intent-00017, nonce=N3, HMAC=S3

N1 != N2 != N3 per random nonce policy.
S1/S2/S3 all sign idempotencyKey in the canonical request.
```

The server can authenticate all three attempts. Yet the **business layer** should execute **only one payment intent** per fingerprint; later attempts can receive the completed result or in-progress status.

### 4.3 Client error-handling decision table

| Scenario | Should client retry immediately? | Safety rule |
| --- | --- | --- |
| `401` due to invalid MAC/timestamp/nonce | **Do not retry blindly** | Fix key/clock/canonicalization; never skip authentication. |
| `403` insufficient permissions | **No** | Fix permissions or target resource; re-signing does not grant access. |
| `409` idempotency fingerprint conflict | **No**, if payload differs | Indicates key reuse on a different operation; never auto-generate a new key to "bypass" conflict. |
| `409` or `202` in progress | May **poll/wait per API contract** | Never start another payment intent; honor published `Retry-After`. |
| `408`, `429`, `502`, `503`, `504` | **Conditionally**, per endpoint/`Retry-After` | Apply retry budget/backoff, keep intent key unchanged, fresh nonce/timestamp per attempt. |
| `500` or disconnect while awaiting response | **Outcome may be ambiguous** | Retry side-effecting APIs only when idempotency/reconciliation is guaranteed. |
| Network error confirmed prior to send | Allowed per client policy | Still consider proxy/stack behavior; use a new attempt to avoid stale timestamps. |
| Unreplayable request body stream | Do not auto-retry a consumed stream | Must keep a replayable snapshot/spool or use a resumable protocol. |
| Business deadline expired | **Stop auto-retrying** | Reconcile intent state; never loop retries indefinitely. |

Some HTTP clients automatically retry/redirect under certain statuses. With HMAC, control **automatic redirects**, because host/URI/method/body can change after signing. This lesson uses `HttpClient.Redirect.NEVER` in examples.

## 5. Illustrative contract RETRY-V1: signing Idempotency-Key too

This lesson uses a learning contract named `HMAC-REQUEST/RETRY-V1`, not the default HMAC format of AWS, HTTP Message Signatures, or every other API. A core feature of this version is that **`Idempotency-Key` must reside inside the HMAC**.

### 5.1 Sample HTTP request

```http
POST /v1/payments?mode=online HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Idempotency-Key: payment-intent-2026-00017
X-HMAC-Key-Id: merchant-42:k7
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signed-Headers: content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
X-HMAC-Signature: <base64-full-hmac-sha256>

{"amountMinor":125000,"currency":"VND","beneficiaryId":"b-7"}
```

This is an illustrative fixture. Timestamp `1767268800` corresponds to `2026-01-01T12:00:00Z`, **do not use verbatim in production**; signature is a placeholder. Body is defined as **the exact UTF-8 bytes of the JSON above, without a trailing newline**.

### 5.2 Protected components

| Field | RETRY-V1 rule |
| --- | --- |
| Canonical version | `HMAC-REQUEST/RETRY-V1`, version pinned by server key metadata. |
| Algorithm | `HmacSHA256`, full 32-byte tag, padded standard Base64, 44 chars. |
| Method | Actual `POST`, no method override supported. |
| Raw target | Exact origin-form `/v1/payments?mode=online`; no auto-sorting/query-decoding. |
| Audience | `payments-api/prod` from key/service policy, preventing cross-service replay. |
| Content-Type | Single header, canonical value `application/json`. |
| Idempotency-Key | Singleton, ASCII token `[A-Za-z0-9._:-]{8,128}`, kept stable by client across retries of same intent. |
| Key ID | Singleton `X-HMAC-Key-Id`, mapped server-side to secret/version/principal/status. |
| Timestamp | Canonical decimal Unix epoch **seconds**, signed in HMAC. |
| Nonce | 16 random bytes, 32 lowercase hex chars, **fresh on every attempt** and signed in HMAC. |
| Signed header manifest | Fixed sorted lowercase ASCII list of five names; server **pins** it instead of accepting client-chosen subsets. |
| Body bytes | Raw application bytes post-HTTP framing and pre-content transform; demo **forbids Content-Encoding**. |
| Body digest | SHA-256(raw body bytes) in 64 lowercase hex chars. |
| Canonical encoding | **12 UTF-8 lines** joined with LF `0x0A`, no trailing LF. |
| Replay domain | `(principalId, audience, nonce)`, using a shared atomic nonce store. |
| Business idempotency scope | `(principalId, audience, idempotencyKey)` + fingerprint of method/target/content-type/body. |

**Never use an unsigned `Idempotency-Key`.** If an attacker alters the idempotency header after client MAC generation and the verifier misses it, the request can be processed as a different intent or return an unintended cached result. The value must appear in a **canonical header line** and policy-pinned manifest.

The sample contract **forbids** `X-Tenant-Id`, `X-HTTP-Method-Override`, and `Content-Encoding` because they can alter semantics outside the signature. A real API needing extra signed fields must version its contract or enforce strict server-side bindings.

### 5.3 Canonical request has exactly 12 lines

```text
HMAC-REQUEST/RETRY-V1
HMAC-SHA256
POST
/v1/payments?mode=online
audience:payments-api/prod
content-type:application/json
idempotency-key:payment-intent-2026-00017
x-hmac-key-id:merchant-42:k7
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
x-hmac-timestamp:1767268800
signed-headers:content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
body-sha256:<lowercase-sha256-hex-of-exact-json-body>
```

The final line is a descriptive **placeholder**; never sign `<` or `>` literally. The client computes the digest from the **exact `byte[]` sent over HTTP**, then builds 12 lines with no trailing LF:

```text
bodyHashHex       = hexLower(SHA256(rawBodyBytes))
canonicalBytes    = UTF8(joinLF(12_lines, noFinalLF))
fullMacBytes      = HMAC_SHA256(sharedSecretBytes, canonicalBytes)
signatureText     = Base64StandardPadded(fullMacBytes)
```

The server must **construct** canonical bytes from the received raw request, never trusting a client-sent canonical string. `X-HMAC-Signed-Headers` is a manifest verified against the version; `X-HMAC-Signature` **never** signs itself to avoid circularity.

### 5.4 Which lines change on retry?

Initial attempt:

```text
idempotency-key:payment-intent-2026-00017
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
x-hmac-timestamp:1767268800
body-sha256:<digest-of-body-A>
```

Valid retry attempt for the same intent:

```text
idempotency-key:payment-intent-2026-00017    (UNCHANGED)
x-hmac-nonce:<fresh-128-bit-nonce>
x-hmac-timestamp:<fresh-epoch-seconds>
body-sha256:<digest-of-same-body-A>         (UNCHANGED)
```

`method`, `rawTarget`, and business payload must remain unchanged under the fingerprint contract. If the client changes the amount or beneficiary, it is **no longer the same intent**; the server must reject idempotency-key reuse with a conflict error rather than treating it as a normal retry.

## 6. Replay guard: timestamp + atomic nonce reservation

### 6.1 Proper verification sequence

```mermaid
flowchart TD
    A[Ingress: HTTP method/URI/headers/body] --> B[Validate framing, size, duplicate headers]
    B --> C[KeyId exact lookup + active policy]
    C --> D[Canonical bytes + HMAC verify full tag]
    D --> E{MAC valid?}
    E -- No --> X[Reject, do not reserve nonce]
    E -- Yes --> F[Clock health + timestamp freshness]
    F --> G{Within window?}
    G -- No --> X
    G -- Yes --> H[Atomic nonce reserve]
    H --> I{Outcome?}
    I -- Duplicate --> R[Reject replay]
    I -- Store timeout/error --> U[Fail-closed]
    I -- Reserved --> J[Principal from key metadata]
    J --> K[Authorization action/resource]
    K --> L{Permitted?}
    L -- No --> Y[Deny permission]
    L -- Yes --> M[Idempotency claim + fingerprint]
    M --> N[Read cache / wait / process one effect]
```

Never reserve a nonce from a header not yet verified by MAC. Otherwise, someone lacking the secret can submit forged requests to occupy a valid request's nonce (**nonce poisoning**) or bloat the replay store.

When HMAC is valid yet the nonce is already reserved:

- Return **replay rejected** per policy; never skip straight to cached payment results, or an attacker holding a signed request copy could extract retry results.
- A legitimate client wishing to **query transaction status** must send a fresh attempt with its own timestamp/nonce/HMAC, using the **old idempotency key** or an authenticated dedicated status endpoint.
- Duplicate nonce does not prove the first request committed. It only proves a prior **reservation** exists in the replay domain.

### 6.2 Must use atomic operations, not GET then SET

Redis example:

```redis
SET hmac:nonce:v1:<digest-of-principal-audience-nonce> 1 NX EX 360
```

- `NX`: write only if key is absent.
- `EX 360`: set TTL in the same operation.
- `OK`: freshly reserved; proceed.
- `nil`/already exists: duplicate.
- Timeout/unknown outcome: **fail-closed**, never treat as "unused."

Never use standalone per-JVM/per-region `ConcurrentHashMap` instances in place of a replay store if requests can hit multiple replicas. Never use two-step `GET` then `SET` or local mutexes; they fail to stop system-wide races.

### 6.3 TTL covers past age, future skew, and replica clock drift

Under the sample policy:

```text
maxPastAge         = 300 seconds
maxFutureAllowance =  30 seconds
maxServerClockErr  =   5 seconds
safetyMargin       =  20 seconds

minimumNonceTtl >= 300 + 30 + 2*5 + 20 = 360 seconds
```

Rationale: a fixed timestamp `T` is accepted when `now − 300 <= T <= now + 30`, equivalent to `T − 30 <= now <= T + 300`. That spans **330 seconds** even with exact clocks; adding ±5s replica skew reserves 10s plus 20s buffer in the illustrative model.

`360` is an example value, **not a universal TTL for every API**. If clocks jump backward past tolerance, Redis failover drops reservations, premature eviction occurs, or multi-region stores fall out of sync, this formula **no longer guarantees** replay protection. Clock-health fail-closed checks, storage consistency/durability, quotas, and failover testing are required.

### 6.4 What happens if a request reserves a nonce and then the server crashes?

```text
MAC PASS
  -> SET NX succeeds for nonce N1
  -> crash BEFORE writing idempotency/payment
  -> client retries verbatim N1
  -> DUPLICATE; cannot blindly continue processing
```

This is an inherent trade-off of decoupling **anti-replay** from **business commits**. Safe retries must use a **fresh attempt N2** while **keeping the same idempotency key**, allowing the server to execute the intent if the first never committed or return the prior outcome if it did.

**Never auto-delete N1 on request errors**: an error post-commit or during response delivery can mean side effects actually ran. Deleting the nonce reopens verbatim signed request replays. If finer recovery is needed, design a transaction/idempotency state machine rather than weakening the nonce store.

## 7. Idempotency key: binding multiple attempts to one business intent

### 7.1 Idempotency keys have their own scope

This lesson chooses:

```text
Idempotency record identity:
  (authenticatedPrincipalId, audience, idempotencyKey)

Intent fingerprint:
  (canonicalContractVersion, method, rawTarget,
   canonicalContentType, SHA256(rawBodyBytes))
```

`principalId` and `audience` must come from server-side key metadata **after authentication**. `idempotencyKey` is a client-generated, **signed** header. The fingerprint is also computed server-side from the **validated actual request**, never trusting a client-declared fingerprint.

**Never include timestamp, nonce, or key ID in the business intent fingerprint**, since they legitimately change across attempts/retries or key rotations. Conversely, method, target, content type, and body digest must remain identical per contract. If an endpoint selects tenant/resource via another field, the fingerprint must capture **that exact semantics**, or disallow unsigned fields.

### 7.2 Fingerprint conflicts are serious errors

Suppose:

```text
Attempt A:
  key = payment-intent-00017
  POST /v1/payments?mode=online
  body = {"amountMinor":125000,...}
  fingerprint = F1

Attempt B:
  key = payment-intent-00017
  POST /v1/payments?mode=online
  body = {"amountMinor":250000,...}
  fingerprint = F2

F1 != F2 -> conflict (e.g., HTTP 409).
```

Never return F1's cached success as if F2 executed; likewise never execute F2 under an intent key already owned by F1. The client must **fix its key-reuse bug**, never silently invent a new key after 409 just to bypass conflict errors.

SHA-256 used as a fingerprint component **is not a credential**. The HMAC request already protects the body digest and idempotency header; the DB unique constraint enforces business-intent atomicity.

### 7.3 Key reuse across principals

`Idempotency-Key: payment-intent-00017` could collide between two different merchants. Using an unscoped global key lets one merchant conflict with another or leak cached results. Unique keys should therefore include **principal/audience and relevant resource/operation scopes**.

Even when the same principal retries, the server must enforce **authorization on the new request** before returning stored results. If the merchant's permissions were revoked or it queries an out-of-grant resource, never expose the cached response solely because the idempotency key matched.

### 7.4 Idempotency retention differs from nonce TTL

| Store | Purpose | Example lifetime | What must be guaranteed |
| --- | --- | --- | --- |
| Nonce store | Block duplicate signed attempts in freshness window | 360 seconds in sample policy | Atomic reserve, no early state loss, clock health. |
| Idempotency store | Store intent fingerprint/status/result for business retries | Contract-dependent; possibly hours/days | Unique claim, durable effect, retention and sensitive-data controls. |
| Ledger/payment DB | Store actual financial transactions | Regulatory/business requirements | Consistency, auditing, recovery/reconciliation. |

**Do not reuse the same TTL** for nonces and idempotency by default. Once an idempotency record expires, a very late client retry can be treated as a **new intent**. Publish retention windows, deadlines, and an operation-ID lookup/reconciliation API to avoid accidental duplicate payments.

## 8. Idempotency state machine: PENDING, COMMITTED, and UNKNOWN

Typical design:

```mermaid
flowchart TD
    A[HMAC/replay/authz PASS] --> B[Atomic claim intent key + fingerprint]
    B --> C{Row already exists?}
    C -- No --> D[Claim PENDING]
    C -- Yes --> E{Fingerprint matches?}
    E -- No --> F[409 Conflict]
    E -- Yes --> G{State?}
    G -- COMMITTED --> H[Return prior result after permission checks]
    G -- PENDING --> I[202/409 IN_PROGRESS or poll]
    G -- UNKNOWN --> J[Reconcile, no double effect]
    D --> K[Business transaction/controlled effect]
    K --> L[COMMITTED + result in same boundary]
    L --> M[Response, may be lost]
```

### 8.1 Meaning of each state

| State | Meaning | Retry behavior for same key and fingerprint |
| --- | --- | --- |
| **PENDING/PROCESSING** | A worker claimed it, effect outcome not yet final | Do not spawn parallel effect; return 202/409 + Retry-After or status endpoint. |
| **COMMITTED/SUCCEEDED** | Effect committed and result durably stored | Return stored result **after current authz**; never commit twice. |
| **DEFINITIVELY_FAILED** | Known zero side effect, failure recorded per policy | Return failure or allow retry via defined safe state transition. |
| **UNKNOWN/NEEDS_RECONCILIATION** | External/DB effect occurrence uncertain | **Never** initiate a new effect; query downstream via operation ID/idempotency token. |

Never delete a `PENDING` row just because it feels "too old" and start fresh without proving the first effect **never ran**. A process timeout does not mean the operation rolled back; DB commits, queue publishes, or payment provider calls may have finished.

### 8.2 Atomic claims via unique constraints

Illustrative SQL schema:

```sql
CREATE TABLE payment_idempotency (
    principal_id         VARCHAR(100) NOT NULL,
    audience             VARCHAR(100) NOT NULL,
    idempotency_key      VARCHAR(128) NOT NULL,
    request_fingerprint  CHAR(64) NOT NULL,
    state                VARCHAR(32) NOT NULL,
    payment_id           VARCHAR(100),
    response_payload     TEXT,
    created_at           TIMESTAMP NOT NULL,
    updated_at           TIMESTAMP NOT NULL,
    PRIMARY KEY (principal_id, audience, idempotency_key)
);
```

Conceptual atomic claim:

```text
BEGIN;
  INSERT (principal_id, audience, idempotency_key,
          fingerprint, state='PENDING', ...)
  ON CONFLICT DO NOTHING;
  IF inserted:
      this request becomes the intent owner
  ELSE:
      read existing row through consistent/locking path
      IF fingerprint differs: reject conflict
      IF COMMITTED: return stored safe result (after authorization)
      IF PENDING/UNKNOWN: do not launch duplicate effect
COMMIT/continue via documented transaction boundary;
```

`ON CONFLICT` syntax belongs to RDBMSs like PostgreSQL; other databases require equivalent unique-insert/locking mechanisms. **A `SELECT` seeing "absent" followed by an unconstrained `INSERT` still races** when two attempts hit two replicas.

### 8.3 Local DB transactions and outbox

For effects **entirely inside the same database transaction**, atomicity can look like:

```text
BEGIN TRANSACTION
  lock/claim idempotency row
  verify fingerprint + state
  insert payment (unique business operation ID)
  update idempotency row to COMMITTED, store payment ID/result
  insert outbox event (if needed)
COMMIT
```

This transaction boundary prevents scenarios where the payment row commits yet the idempotency row is lost (or vice versa), **provided all writes truly stay in the same transaction under suitable isolation**.

When calling an **external payment provider**, never hold a DB transaction open and pretend the HTTP call is atomic. Use **outbox + worker**, a stable provider idempotency token bound to the intent, and reconciliation via provider references. **An outbox handles durable event emission, yet consumers still need idempotency**, because delivery can be at-least-once. Never claim a local DB unique index protects external system effects by itself.

### 8.4 Two fresh requests arriving concurrently with the same idempotency key

When N2 and N3 differ and both pass MAC/replay, unique claims elect **only one intent owner**:

```text
Request A: nonce=N2, key=I, fingerprint=F -> reserve N2 -> claim I
Request B: nonce=N3, key=I, fingerprint=F -> reserve N3 -> sees I/PENDING

A executes business logic.
B DOES NOT create a new payment; B polls/waits/returns IN_PROGRESS per policy.
```

Atomic nonces protect individual attempts; unique idempotency keys protect **business intents**. **Both layers are required**.

## 9. Java 17+: client re-signing every attempt while keeping intent key

The Java 17 code below implements the **client-side signer** for RETRY-V1. Input `byte[] frozenBody` must be a **frozen serialization snapshot**; retries reuse the exact same bytes. `SecretKey` must come from secure configuration; never hardcode production secrets in source.

### 9.1 HMAC-SHA256 signer

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class RetryRequestSignerV1 {
    public static final String AUDIENCE = "payments-api/prod";
    public static final String MANIFEST =
            "content-type;idempotency-key;x-hmac-key-id;"
          + "x-hmac-nonce;x-hmac-timestamp";

    private static final SecureRandom RANDOM = new SecureRandom();

    private RetryRequestSignerV1() {}

    public record SignedAttempt(
            String method,
            String rawTarget,
            byte[] body,
            byte[] canonical,
            Map<String, String> headers) {

        public SignedAttempt {
            body = Objects.requireNonNull(body).clone();
            canonical = Objects.requireNonNull(canonical).clone();
            headers = Map.copyOf(Objects.requireNonNull(headers));
        }

        @Override public byte[] body() {
            return body.clone();
        }

        @Override public byte[] canonical() {
            return canonical.clone();
        }
    }

    public static SignedAttempt signNewAttempt(
            String rawTarget,
            byte[] frozenBody,
            String idempotencyKey,
            String keyId,
            SecretKey secret,
            Clock clock) {

        Objects.requireNonNull(frozenBody);
        Objects.requireNonNull(secret);
        Objects.requireNonNull(clock);

        // Fixed endpoint/URI sample. Multi-endpoint routers require
        // proper raw URI parsers & contracts, not arbitrary normalization.
        if (!"/v1/payments?mode=online".equals(rawTarget)
                || idempotencyKey == null
                || !idempotencyKey.matches("[A-Za-z0-9._:-]{8,128}")
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._:-]{1,100}")) {
            throw new IllegalArgumentException("Invalid signing inputs");
        }

        byte[] body = frozenBody.clone();
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);

        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
                clock.instant().getEpochSecond());

        final String bodyHash;
        try {
            bodyHash = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(body));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        String canonicalText = String.join("\n",
                "HMAC-REQUEST/RETRY-V1",
                "HMAC-SHA256",
                "POST",
                rawTarget,
                "audience:" + AUDIENCE,
                "content-type:application/json",
                "idempotency-key:" + idempotencyKey,
                "x-hmac-key-id:" + keyId,
                "x-hmac-nonce:" + nonce,
                "x-hmac-timestamp:" + timestamp,
                "signed-headers:" + MANIFEST,
                "body-sha256:" + bodyHash);
        byte[] canonical =
                canonicalText.getBytes(StandardCharsets.UTF_8);

        final byte[] macBytes;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secret);
            macBytes = mac.doFinal(canonical);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC signing failed", e);
        }

        String signature = Base64.getEncoder()
                .encodeToString(macBytes);

        Map<String, String> headers = Map.of(
                "Content-Type", "application/json",
                "Idempotency-Key", idempotencyKey,
                "X-HMAC-Key-Id", keyId,
                "X-HMAC-Nonce", nonce,
                "X-HMAC-Timestamp", timestamp,
                "X-HMAC-Signed-Headers", MANIFEST,
                "X-HMAC-Signature", signature);

        return new SignedAttempt(
                "POST", rawTarget, body, canonical, headers);
    }
}
```

**Explanation:**

1. **One `signNewAttempt` call = one fresh nonce**, 16 bytes generated by `SecureRandom`. Never store nonces in a singleton request profile or reuse them across retries.
2. `idempotencyKey` is passed in **stable for the same business intent** from outside; the signer **does not** invent a new key per retry.
3. `frozenBody.clone()` and record cloning ensure HMAC and HTTP send identical byte snapshots. If the body changes, the fingerprint differs and the idempotency server must reject key reuse.
4. `String.join("\n", ...)` builds **12 lines** without trailing LF; lowercase hex body digest, full HMAC-SHA256, and standard Base64.
5. Uses `Mac` once over **canonical bytes**. `X-HMAC-Signature` is omitted from canonical bytes to avoid self-signing loops.
6. `SecretKey` is retrieved by the caller from a secure key store tied to key ID/algorithm/version/audience. The server must check against **server-side** metadata, never trusting client-declared claims.
7. Code restricts to one exact raw target so the example never accidentally accepts ambiguous URIs. Multi-route APIs need dedicated parsers/security policies for percent-encoding, duplicate queries, and gateway rewrites.
8. Production must bound body sizes and avoid cloning huge uploads; for large bodies use **prehashing/spooling/replayable body sources** and a dedicated versioned signing contract.
9. `SignedAttempt` freezes only client-held data. HTTP stacks/gateways can still rewrite URIs/headers; integration-test **actual bytes arriving at the verifier**.

### 9.2 Java HttpClient: disable automatic redirects on signed POSTs

Example placed inside a method holding `SecretKey secret` and an existing intent:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;

byte[] stableBody =
        "{\"amountMinor\":125000,\"currency\":\"VND\","
      + "\"beneficiaryId\":\"b-7\"}"
            .getBytes(StandardCharsets.UTF_8);

String stableIntentKey = "payment-intent-2026-00017";

HttpClient httpClient = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// For each permitted retry attempt:
//   keep stableIntentKey + stableBody
//   generate fresh timestamp/nonce/signature
RetryRequestSignerV1.SignedAttempt signed =
        RetryRequestSignerV1.signNewAttempt(
                "/v1/payments?mode=online",
                stableBody,
                stableIntentKey,
                "merchant-42:k7",
                secret,
                Clock.systemUTC());

HttpRequest.Builder request = HttpRequest.newBuilder(
        URI.create("https://payments.example.test"
                + signed.rawTarget()))
        .timeout(Duration.ofSeconds(15))
        .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()));

signed.headers().forEach(request::header);
HttpResponse<String> response = httpClient.send(
        request.build(), HttpResponse.BodyHandlers.ofString());
```

**Java 17:** `HttpClient` does not yet directly use `try-with-resources`; reuse clients across the application lifecycle. This snippet illustrates **one attempt**, not an unbounded retry loop. Callers must handle `IOException`, `InterruptedException` (preserving interrupt status), deadlines, rate limits, and **conditions under which retrying is safe** per API contract.

### 9.3 What should the retry loop manage?

Pseudocode:

```text
intent = durablePersist(idempotencyKey, target, bodySnapshot)
deadline = businessDeadline
attempts = 0

while attempts < retryBudget AND now < deadline:
    attempts += 1
    signed = signNewAttempt(intent)
    try:
        response = sendWithoutAutomaticRedirect(signed)
        if response is COMMITTED:
            persistSuccessAndStop()
        if response is IN_PROGRESS:
            waitOrPollStatusAccordingToContract()
        if response is FINGERPRINT_CONFLICT or AUTHENTICATION/ACCESS_ERROR:
            stopAndInvestigate()
        if response is transient/ambiguous:
            applyBackoffWithFullJitterAndRetryAfter()
    catch IOException:
        // Unknown whether server committed.
        reconcileOrRetrySameIntentWithFreshSignature()
    catch InterruptedException:
        preserveInterruptAndStop()
after budget/deadline:
    return UNKNOWN/PENDING_RECONCILIATION, NOT "PAYMENT FAILED"
```

**Backoff** prevents retry storms yet never excuses skipping HMAC/nonces. Apply **exponential backoff with jitter**, total deadlines, attempt caps, and distinguish `Retry-After` from endpoint policies. Never change the idempotency key after 5xx; if a key conflicts due to a differing payload, fix the client bug or create a **user-confirmed new business operation**.

## 10. Java 17+: separating ReplayGuard and IdempotencyService

This is a **server-side** skeleton, not a complete production library. Two interfaces specify primitives that Redis/RDBMS backends must provide. The HMAC verifier and HTTP adapter sit outside this layer; never let callers build a "verified context" directly from unverified raw headers.

### 10.1 ReplayGuard only blocks duplicate signed attempts

```java
import java.time.Duration;
import java.util.Objects;

interface AtomicNonceStore {
    enum Result { INSERTED, ALREADY_PRESENT }

    // Timeout/unknown/error MUST throw, NEVER return INSERTED.
    Result reserve(String replayKey, Duration ttl);
}

record VerifiedRequestIdentity(
        String principalId,
        String audience,
        String keyId) {}

final class ReplayGuard {
    private final AtomicNonceStore store;
    private final Duration ttl;

    ReplayGuard(AtomicNonceStore store, Duration ttl) {
        this.store = Objects.requireNonNull(store);
        this.ttl = Objects.requireNonNull(ttl);
        if (ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("Invalid nonce TTL");
        }
    }

    boolean reserveFreshNonce(
            VerifiedRequestIdentity identity, String nonceHex) {
        Objects.requireNonNull(identity);
        if (nonceHex == null || !nonceHex.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid nonce");
        }
        // Never join IDs with unvalidated ':' causing namespace collisions.
        String replayKey = storageKey(identity, nonceHex);

        AtomicNonceStore.Result outcome = store.reserve(
                replayKey, ttl);
        if (outcome == AtomicNonceStore.Result.INSERTED) return true;
        if (outcome == AtomicNonceStore.Result.ALREADY_PRESENT) return false;
        throw new IllegalStateException("Unknown nonce-store result");
    }

    private static String storageKey(
            VerifiedRequestIdentity identity, String nonceHex) {
        String audience = Objects.requireNonNull(identity.audience());
        String principal = Objects.requireNonNull(identity.principalId());
        if (!audience.matches("[A-Za-z0-9._:/-]{1,100}")
                || !principal.matches("[A-Za-z0-9._:-]{1,100}")) {
            throw new IllegalArgumentException("Invalid replay domain");
        }
        // Length-prefix prevents two distinct tuples from concatenating identically.
        String tuple = audience.length() + ":" + audience
                + principal.length() + ":" + principal
                + nonceHex;
        try {
            byte[] digest = java.security.MessageDigest
                    .getInstance("SHA-256")
                    .digest(tuple.getBytes(
                            java.nio.charset.StandardCharsets.UTF_8));
            return "hmac:nonce:v1:"
                    + java.util.HexFormat.of().formatHex(digest);
        } catch (java.security.NoSuchAlgorithmException error) {
            throw new IllegalStateException("SHA-256 unavailable", error);
        }
    }
}
```

**Properties:** `reserveFreshNonce` returns true when a **nonce was just reserved**. It says nothing about whether the transaction ran. `VerifiedRequestIdentity` must originate from key metadata after MAC passes; key ID is excluded from nonce scope in this version so rotating keys does not reset the replay namespace.

`storageKey` uses **length-prefixed tuple + SHA-256** to yield a fixed-size Redis key name without ambiguity when IDs contain `:`; this hash **is not an HMAC replacing authentication**. The Redis adapter must guarantee atomic reserve/TTL, zero early eviction, and the same replay domain across all ingresses. This skeleton **does not** solve multi-region consistency.

### 10.2 IdempotencyService must compare fingerprints and states

```java
import java.util.Objects;

record IntentKey(String principalId,
                 String audience,
                 String idempotencyKey) {}

record IntentFingerprint(String canonicalVersion,
                         String method,
                         String rawTarget,
                         String contentType,
                         String bodySha256Hex) {}

sealed interface IntentDecision {
    record OwnerCreated() implements IntentDecision {}
    record ExistingCommitted(String paymentId)
            implements IntentDecision {}
    record InProgress() implements IntentDecision {}
    record FingerprintConflict() implements IntentDecision {}
    record NeedsReconciliation() implements IntentDecision {}
}

interface AtomicIdempotencyRepository {
    // Requires real unique constraints and transactions/locking.
    // Never use SELECT then INSERT without uniqueness.
    IntentDecision claimOrRead(
            IntentKey key, IntentFingerprint fingerprint);
}

final class IdempotencyService {
    private final AtomicIdempotencyRepository repository;

    IdempotencyService(AtomicIdempotencyRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    IntentDecision beginOrRecover(
            VerifiedRequestIdentity identity,
            String signedIdempotencyKey,
            IntentFingerprint fingerprint) {

        Objects.requireNonNull(identity);
        Objects.requireNonNull(fingerprint);
        if (signedIdempotencyKey == null
                || !signedIdempotencyKey
                    .matches("[A-Za-z0-9._:-]{8,128}")) {
            throw new IllegalArgumentException(
                    "Invalid idempotency key");
        }

        IntentKey key = new IntentKey(
                identity.principalId(),
                identity.audience(),
                signedIdempotencyKey);

        return repository.claimOrRead(key, fingerprint);
    }
}
```

`IntentFingerprint` includes **canonicalVersion/method/rawTarget/contentType/bodyHash**, **excluding timestamp/nonce/key ID**. For APIs where raw targets have multiple representations for the same semantic resource, enforce **safe canonical/route rules**; never normalize arbitrarily in ways that merge distinct resources under one fingerprint.

`IntentDecision.ExistingCommitted` carries only a payment ID; never automatically return sensitive data to callers. The endpoint must still enforce **current authorization** and verify ownership of the result. `AtomicIdempotencyRepository` must genuinely back its operations with unique indexes and consistent state transitions; a Java interface cannot enforce atomicity by itself.

### 10.3 Integration pipeline (pseudocode)

```java
// Types/services below are application abstractions, NOT JDK classes.
ValidatedRequest req = ingress.validateRequest(http);

// Never use req.keyId as principal.
KeyPolicy policy = keyRegistry.lookupExactAllowed(req.keyId());
byte[] canonical = canonicalizer.buildFromActualRequest(req, policy);

if (!hmac.verifyFullTagConstantTime(
        policy.secretHandle(), canonical, req.signature())) {
    rejectUnauthenticated();
    return;
}

if (!clockHealth.isHealthy()
        || !timestampPolicy.accepts(req.timestamp(), clock.instant())
        || !keyRegistry.stillCurrentAndVerifiable(policy)) {
    rejectUnauthenticatedOrUnavailable();
    return;
}

VerifiedRequestIdentity identity =
        identityFromVerifiedKey(policy);

// Replay reserve runs before authz under this contract.
boolean newNonce = replayGuard.reserveFreshNonce(
        identity, req.nonce());
if (!newNonce) {
    rejectReplay();
    return;
}

// Check permissions on the actual resource router/DB will access.
if (!authorization.canCreatePayment(
        identity.principalId(), req.actualTenant(), req.actualResource())) {
    rejectForbidden();
    return;
}

// Both Idempotency-Key and bodyHash come from the HMAC-protected request.
IntentFingerprint fingerprint = intentFingerprinter.fromVerified(req);
IntentDecision decision = idempotency.beginOrRecover(
        identity, req.signedIdempotencyKey(), fingerprint);

// Java 17: instanceof pattern matching, no preview switch needed.
if (decision instanceof IntentDecision.OwnerCreated) {
    paymentWorkflow.processDurablyAndCommitIntent(req);
} else if (decision instanceof IntentDecision.ExistingCommitted done) {
    returnPreviouslyCommittedResultAfterOwnershipChecks(done.paymentId());
} else if (decision instanceof IntentDecision.InProgress) {
    respondInProgressWithRetryPolicy();
} else if (decision instanceof IntentDecision.FingerprintConflict) {
    respondConflictWithoutProcessing();
} else if (decision instanceof IntentDecision.NeedsReconciliation) {
    respondPendingReconciliation();
} else {
    throw new IllegalStateException("Unsupported intent state");
}
```

**Important:** `instanceof` pattern matching in the `ExistingCommitted` branch is Java 17-compatible without preview flags. The pipeline remains **application pseudocode** because `ingress`, `paymentWorkflow`, and the other services are not JDK types. Every business action under `OwnerCreated` must run inside a properly idempotency-bound transaction/workflow, never assuming a bare method call is atomic.

### 10.4 Why place idempotency after the replay guard?

This lesson selects the order:

```text
Authentication → timestamp → nonce → authorization → idempotency
```

Thus someone holding only an **old signed request copy** cannot replay the nonce to query cached payment results; the replay attempt is blocked earlier. A valid client holding the secret can sign a **fresh attempt** with the same intent key to retrieve status safely under current permissions.

Other APIs may look up idempotency earlier as an optimization, yet returning results before verifying request/nonce/permissions exposes replay and IDOR risks. Any reordering must be threat-modeled and documented in the protocol, never treating cache lookups as security bypasses.

## 11. Key rotation, long retries, and clock skew

### 11.1 Retrying across two key versions

Suppose `merchant-42:k7` transitions to `VERIFY_ONLY` while new key `merchant-42:k8` is `ACTIVE`:

```text
Attempt 1:
  keyId = merchant-42:k7
  nonce = N1
  intentKey = I
  bodyHash = H

Attempt 2 after rotation:
  keyId = merchant-42:k8
  nonce = N2
  intentKey = I
  bodyHash = H
```

The server looks up the exact **single key record** for each attempt's key ID, computes MAC using that key's secret/version, and maps to the **same `principalId`**. Anti-replay scope `(principal, audience, nonce)` and idempotency scope `(principal, audience, intentKey)` do not split in two simply because key ID changed.

If key k7 is **REVOKED**, requests signed with k7 are rejected even if their timestamp was once valid and nonce is fresh. Never use the client timestamp to roll back to an earlier permitted key state. Retrying with k8 **does not** grant new permissions either: authorization must verify the current principal against the resource.

### 11.2 Key, nonce, and idempotency TTLs are distinct

- **Key verify lifetime**: governed by metadata state, `verifyNotBefore`, `verifyUntil`, and revocation; metadata caches must meet revocation SLOs.
- **Nonce TTL**: covers the full freshness acceptance lifetime plus server clock error; a few hundred seconds in the example.
- **Idempotency record retention**: long enough for retries and reconciliation of **business intents**, often substantially longer.
- **Retry budget/deadline**: client bounds attempt counts and total wait time, never defaulting to nonce TTL.

If a client still holds an idempotency key yet its old key was revoked, the server should reject the old HMAC; an authorized client issued a **new key** must sign a fresh attempt. Never re-enable a revoked key just to fetch cached results.

### 11.3 Retrying after timestamp expiration

An expired T1/N1 request cannot be reused. When the business contract permits, the client can generate fresh **T2/N2/S2** for the same intent I. However, the first request **may already have committed**; the idempotency store must recognize I and return the prior outcome or in-progress state.

The freshness window is not a business deadline. Once idempotency store retention expires, retries are no longer guaranteed deduplication; clients must call an **operation status/reconciliation API** or confirm a fresh intent rather than blindly submitting a second payment.

### 11.4 Clock skew and gateway buffering

A client signs right before sending, yet a gateway may buffer the request long before the verifier sees it; the timestamp may expire. With HMAC depending on a full-body digest, long uploads can also pass **preflight** and expire by EOF. An explicit **acceptance-time policy** is needed:

- The sample enforces **verify-time freshness** after reading the full body, which can reject slow uploads.
- If using trusted ingress-arrival time, protect the timestamp source and bound upload duration—never let clients set `X-Arrived-At`.
- Never blindly add a client-declared `X-Clock-Offset` to the window.
- If widening the window, raise nonce TTL and test clock/replica behavior accordingly.

## 12. Proxies, HTTP/2, and data that retries can mutate

### 12.1 Same business intent yet different signed bytes

| Component | Common retry bug | Impact |
| --- | --- | --- |
| Raw URI/query | SDK auto-sorts query; gateway decodes `%2F` | Canonical bytes differ; MAC fails or fingerprint conflicts. |
| `Idempotency-Key` header | Retry middleware generates a new key | Server treats it as a **new business intent**, risking double-charging. |
| `Content-Type` header | HTTP library appends `charset=utf-8` | Signed header value differs, MAC mismatch. |
| `X-HMAC-Timestamp`/nonce | Middleware reuses old values on re-send | Duplicate nonce/expired rejection. |
| JSON body | Re-serializes Map, altering key order/whitespace | Body SHA-256 differs, fingerprint conflict despite semantic equivalence. |
| Content-Encoding | Gateway auto-gzips/ungzips | Client and verifier body hashes diverge if contract forbids transforms. |
| HTTP framing | HTTP/1.1 chunked ↔ HTTP/2 DATA frames | Framing bytes differ; contract must hash **application bytes** as defined. |
| Duplicate security headers | Gateway merges or picks first/last | Verifier/router may diverge, opening auth bypass risks. |
| Method override | `POST` signed yet downstream runs `DELETE` | Must forbid or bind inside signed contract. |

Protect by **freezing the request snapshot** before signing, validating raw URI/headers/body at ingress, and preserving consistent semantics to the backend. With Java `HttpClient`, test across real HTTP/1.1/HTTP/2 gateways; `BodyPublishers.ofByteArray` sends the exact signed body bytes, while URI/headers still need integration tests.

### 12.2 Gateway verifying on the backend's behalf

If the gateway verifies HMAC/nonce itself:

- Gateway must **strip/overwrite** all Internet-supplied identity/tenant forwarding headers.
- Pass the **authenticated principal** and verification status over a trusted channel to the backend (e.g., mTLS, network policy), never trusting bare client `X-Verified-Principal`.
- Backend still enforces **authorization** on the actual resource and **idempotency** on the signed key/fingerprint.
- If gateway body transforms deliver different bytes to the backend than were verified, enforce a transform contract and protect post-verification objects/bytes; never rely on vague "verified" flags.
- Replay stores and idempotency stores need proper consistency across multi-region gateways/backends. A nonce reserved in region A cannot be treated as reserved in B if stores are isolated.

### 12.3 Retry storms and rate limiting

An outage causing tens of thousands of clients to retry simultaneously can overload the key registry, nonce store, database, and payment provider. Enforce:

1. **Exponential backoff with jitter**, honoring `Retry-After` and deadlines;
2. Concurrency/attempt limits per principal and endpoint post-authentication; preliminary pre-HMAC admission control is still needed against DoS;
3. Quotas on body size, timeouts, retry counts, pending intents, and request budgets;
4. Idempotency claims lighter than business effects, yet preventing unbounded pending-row growth;
5. Conditional circuit breakers and fail-closed behavior for **critical security dependencies** like nonce stores and key status;
6. Metrics distinguishing duplicate nonces, idempotent cache hits, fingerprint conflicts, and unavailable backends.

**Never treat 429/503 as permission to drop signatures or nonces**. Clients can retry afresh per policy, yet every attempt must be fully verified.

## 13. Testing every boundary, not merely valid HMACs

### 13.1 Golden vectors for request and retry

A fixture suite can define:

```text
canonicalVersion = HMAC-REQUEST/RETRY-V1
algorithm        = HmacSHA256
audience         = payments-api/prod
principalId      = merchant-42 (resolved from metadata on verify)
rawTarget        = /v1/payments?mode=online
method           = POST
contentType      = application/json
idempotencyKey   = payment-intent-2026-00017
bodyBytes        = UTF8(exact_json_without_final_newline)
bodySha256Hex    = lowercase_hex_sha256(bodyBytes)

attempt1:
    keyId        = merchant-42:k7
    timestamp    = 1767268800
    nonce        = 7d46b2dd65d618a32ba74de99da88d80
    canonical    = exact_12_lines_UTF8_LF_no_final_LF
    signature    = HMAC_SHA256(secret_k7, canonical)

attempt2:
    keyId        = merchant-42:k7
    timestamp    = new_valid_epoch_seconds
    nonce        = independently_random_128_bits
    canonical    = same_intent, new_freshness_fields
    signature    = HMAC_SHA256(secret_k7, canonical)
```

Fixtures require **test-only secret bytes** and **independently computed** expected raw MAC/Base64; placeholders above are not precomputed vectors. Use `Clock.fixed` to verify timestamp windows; cross-check canonical bytes from Java and at least one other implementation.

### 13.2 States to simulate

- Request A **never reached the server**; fresh attempt B for the same intent is accepted.
- A **reserved nonce yet never claimed intent**; B signs a new nonce and claims the intent.
- A **claimed PENDING**; B with a new nonce sees `IN_PROGRESS`.
- A **COMMITTED yet response lost**; B with a new nonce gets the safe cached result.
- A called **external provider, outcome UNKNOWN**; B does not issue a second payment effect.
- Two attempts for the same intent hit two replicas **simultaneously**; unique index blocks double ownership.
- Same signed attempt replayed across regions; shared/consistent nonce store blocks it.
- Key rotated between retries; replay/idempotency scopes stay bound to principal/audience.
- Authorization revoked between attempts; cached result must not leak if caller lost access.
- Gateway rewrites URI/body; HMAC/fingerprints never silently normalize to "make it work."

### 13.3 Never assume a test framework proves distributed exactly-once

Java unit tests against mocked `AtomicNonceStore`/`AtomicIdempotencyRepository` test only single-process logic. Integration tests require production-like database/replay stores while **actively injecting failovers, post-commit disconnects, clock skew, and duplicate deliveries**.

A unique constraint plus Redis NX suffices for many **local DB transaction** apps; for workflows transferring funds through payment providers, test **duplicate provider requests / late callbacks** and reconciliation. Never claim "exactly-once" from two test HTTP requests.

## 14. Replay-on-retry test matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| R01 | First signed attempt, valid MAC/time/key, unseen nonce. | Reserve succeeds; proceeds to authorization/idempotency. |
| R02 | Re-send **verbatim request** with same timestamp/nonce/signature. | Reject replay; never return cached result before replay guard. |
| R03 | Retry same intent key, **fresh nonce**, unchanged body/target. | Authentication passes; no second payment created. |
| R04 | Retry same intent key yet altered body/amount. | Fingerprint conflict, no execution. |
| R05 | Retry same intent key yet different raw URI/tenant. | Fingerprint conflict or authorization rejection per route policy. |
| R06 | Attempt with different nonce, same key, and COMMITTED payment. | Return stored result after current permission check. |
| R07 | Attempt with different nonce hits PENDING row. | Return IN_PROGRESS/poll, no parallel effect. |
| R08 | External provider outcome UNKNOWN. | Reconcile; never blindly issue a new effect. |
| R09 | Request A never reached server; B signs fresh attempt with same intent. | B can claim/commit once. |
| R10 | A reserves nonce then crashes before DB claim. | B with fresh nonce processes; verbatim A rejected as replay. |
| R11 | A commits DB and idempotency row, response lost. | B with fresh nonce returns old result, no double charge. |
| R12 | A commits payment yet idempotency row missing due to broken transaction. | Test detects double effect, requires atomic transaction/recovery. |
| R13 | Two attempts with distinct nonces for same intent hit two replicas concurrently. | Unique constraint admits only one owner. |
| R14 | Idempotency code uses `SELECT` then `INSERT` without uniqueness. | Race test exposes double claim; reject design. |
| R15 | Same intent key/fingerprint yet different principal. | Independent scope, never leaks prior principal's cached result. |
| R16 | Principal loses permissions between attempt 1 and retry. | Never return sensitive data or commit unauthorized effects. |
| R17 | Key rotates k7→k8, same principal/intent, fresh nonce. | Looks up exact secret per key; same idempotency scope. |
| R18 | Key k7 REVOKED, new attempt signed with k7. | Authentication rejects despite existing idempotency record. |
| R19 | Client alters Idempotency-Key after signing. | HMAC mismatch, no silent business-intent tampering. |
| R20 | Client declares manifest omitting `idempotency-key`. | Server pins RETRY-V1 manifest, rejects. |
| R21 | Duplicate `Idempotency-Key` headers differing in case. | HTTP ingress rejects, no first/last-wins. |
| R22 | JSON body re-serialized with different whitespace across retries. | Fingerprint conflict; client keeps frozen body bytes. |
| R23 | Multi-byte UTF-8 body, signer used `String.length` instead of bytes. | Golden vector catches bad digest/length. |
| R24 | `POST` auto-redirected to another path/host/method. | Never reuse signature; redirects blocked per policy. |
| R25 | HTTP/2 gateway rewrites `:path` or query. | MAC mismatch/reject; never fall back across canonical variants. |
| R26 | Gzip transforms body after signing. | RETRY-V1 forbids Content-Encoding; reject. |
| R27 | Duplicate `X-HMAC-Nonce` or signature headers. | Ingress rejects before picking a value. |
| R28 | Nonce store returns `ALREADY_PRESENT`. | Replay reject, never treat as 5xx to run business logic. |
| R29 | Redis times out **after reserve actually succeeded**. | Fail-closed; fresh attempt for same intent recovers safely. |
| R30 | Redis store unavailable. | Fail-closed, no local `Map` fallback. |
| R31 | 300s nonce TTL with [-300,+30] window. | Test reproduces replay slipping before timestamp expiry; bad config. |
| R32 | TTL ≥360s under ±5s error / 20s margin model. | Passes config validation; test clocks/eviction/failover separately. |
| R33 | Regions A/B use two independent nonce stores. | Test exposes double admission; requires replay consistency. |
| R34 | Redis failover loses recent reservation. | Replay risk; must fix durability/consistency. |
| R35 | Client retries verbatim attempt after 6 minutes. | Timestamp/nonce policy rejects; no bypass. |
| R36 | Client retries with fresh timestamp/nonce yet same idempotency intent. | Can pass auth; business dedup per retention. |
| R37 | Idempotency record expired, client retries very late. | Per contract must reconcile/stop, never blindly double-charge. |
| R38 | Client creates new key on every 503. | Test detects multiple intents created; fix SDK. |
| R39 | `401` due to wrong secret, SDK retries continuously. | Stop and report misconfig; never widen clock window or skip HMAC. |
| R40 | `403` missing permissions, client re-signs. | Grants no access; authorization still rejects. |
| R41 | `409` fingerprint conflict, client swaps intent key automatically. | Never treat as valid retry; fix input bug/new intent. |
| R42 | `202` PENDING with `Retry-After`. | Poll/backoff per contract; never start another effect. |
| R43 | Worker crashes, leaving stale `PENDING` row. | Reconcile before re-claiming; never delete rows blindly. |
| R44 | Payment provider response lost after external side effect. | Provider idempotency/transaction ID prevents double charge. |
| R45 | Outbox event delivered twice. | Consumer idempotency; never assume outbox is exactly-once. |
| R46 | Server clock unhealthy or drifted beyond tolerance. | Fail-closed; never auto-widen freshness window. |
| R47 | Key registry/cache stale after revocation mid-upload. | Recheck current status; never accept revoked keys. |
| R48 | Large upload body, header signature depends on full body digest. | Spool/hash completely then HMAC; zero side effects pre-verify. |
| R49 | Internet-supplied `X-Verified-Principal` header. | Gateway strips/overwrites, backend trusts only protected channel. |
| R50 | Same idempotency key/canonical vector in Java and Go/Node. | HMAC bytes, fingerprint, nonce verdict, and effect semantics match. |

### 14.1 Assertions more important than status codes

End-to-end tests must verify **side effects** too:

```text
assert unauthorized_request => no_payment_created
assert invalid_mac => nonce_not_written + no_payment_created
assert duplicate_nonce => no_new_payment_created
assert idempotency_conflict => no_new_payment_created
assert same_intent_two_fresh_nonces => exactly_one_business_commit
assert unknown_provider_outcome => no_second_provider_charge
assert cached_result => current_authorization_checked
assert key_revoked => no_business_effect_even_if_old_mac_valid
```

"Exactly one business commit" in assertions should inspect a **unique business operation ID/effect** in storage/provider, not merely count HTTP 200 responses. A worker can fail after committing; what matters is how many real transactions occurred.

## 15. Operations and observability during retry spikes

### 15.1 Separating replay, retry, and backend error signals

| Metric | What it illuminates | Caveats |
| --- | --- | --- |
| `hmac_nonce_replay_total` | Exact signed attempt or nonce reuse | Do not equate with "attacker"; could be broken SDK retries. |
| `hmac_timestamp_out_of_window` | Client clocks, queue delays, long uploads | Use client timestamps only post-verification for reliable skew stats. |
| `hmac_invalid_signature` | Canonical/key/body/gateway mismatch or malicious traffic | Never log expected MACs/secrets. |
| `idempotency_record_created` | New business intents | Never use raw intent keys as unbounded metric labels. |
| `idempotency_cache_hit` | Fresh attempts returning prior results | Separate authz denials before returning results. |
| `idempotency_in_progress` | Intents currently held by another worker | Needs SLOs and stale-pending recovery. |
| `idempotency_fingerprint_conflict` | SDK reusing keys for differing payloads | Can signal bugs or abuse. |
| `business_effect_duplicate_detected` | Unique constraint/provider blocking double effects | Design/race alert; must classify. |
| `nonce_store_unavailable` | Unable to guarantee at-most-once admission | Fail-closed, alert. |
| `payment_provider_outcome_unknown` | External charge may have occurred | Escalate reconciliation priority. |

Never log shared secrets, full signatures, sensitive bodies, or unredacted cached payment responses. `Idempotency-Key`, raw URI/query, and fingerprints can also carry identifying data; restrict logging, retention, and access. When gathering retry telemetry, never trust an unverified `keyId` as a real principal.

### 15.2 Runbook for "client got 401 replay yet payment succeeded"

1. Verify whether the **exact same nonce/signature** was re-sent after timeout, without disabling MAC checks.
2. Look up the signed **business intent/idempotency key** and committed outcome **using access-controlled internal tools**.
3. Direct the client to an **authenticated status endpoint** or to sign a fresh attempt with the same intent key—never turn off the replay guard.
4. If the row is `PENDING/UNKNOWN`, initiate reconciliation instead of creating a new payment.
5. Inspect whether the client SDK auto-retries reusing nonces or invents new idempotency keys.
6. Check whether gateways/proxies dropped responses, retried internally, or rewrote bodies/URIs.
7. Inspect nonce/idempotency store consistency, failovers, and key rotation.
8. If a double charge occurred, follow financial/incident processes; never "delete nonces to fix retries."

### 15.3 Never turn retries into control bypasses

Dangerous "hotfixes" to block in code review:

- Allowing duplicate nonces when body hashes match.
- Skipping HMAC if the same `Idempotency-Key` already exists in the DB.
- Skipping authorization when returning cached responses.
- Auto-generating a new intent key after 409/5xx.
- Letting client-sent `X-Retry-Count` or `X-Bypass-Nonce` extend the time window.
- Trying multiple secrets/algorithms/canonical variants on signature mismatch.
- Falling back to a local in-memory nonce map during Redis outages.
- Treating every 5xx as "uncommitted" and blindly re-calling the external payment provider.

## 16. Practice scenario: lost response after commit, retry causes two payments

A Java API receives `POST /v1/payments?mode=online` through an API gateway. The client computes HMAC-SHA256 over method, raw target, Content-Type, key ID, timestamp, nonce, and SHA-256(raw body). The backend uses Redis to store nonces yet has **no idempotency record**. Whenever `HttpClient.send()` times out, the SDK generates **a fresh nonce and a fresh Idempotency-Key**. Once, the server committed the first payment, yet the response vanished at the gateway. The second attempt carried a valid signature, fresh timestamp, fresh nonce, and fresh intent key, so the backend created a second payment.

The team proposes: "For retries, allow re-sending the old nonce; the server will bypass Redis if the body hash matches." Meanwhile, the system deploys region B with an independent Redis and one replica still caches an old `REVOKED` key.

**Task:** Fix the flow end-to-end without sacrificing HMAC/replay protection or double-charging.

**Solution guide:**

1. **Never disable the replay guard.** Letting an old nonce trigger side effects reopens replays of valid signed requests. Nonces must remain atomically reserved.
2. **Clients need a stable business intent key** per payment request, persisted durably across crashes/restarts. Retries generate **fresh timestamp/nonce/HMAC** while keeping the idempotency key and body snapshot unchanged.
3. **Upgrade the canonical contract** to sign `Idempotency-Key`, with the server pinning the signed header list. If unsigned, attackers/proxies can change retry semantics while keeping the MAC valid.
4. **Backend uses a unique record** scoped by principal/audience/intent key and fingerprint of method/target/content-type/body hash. `COMMITTED` returns the prior result after authorization; `PENDING` returns in-progress; `UNKNOWN` triggers reconciliation; conflicts reject.
5. **Payment commit + idempotency update** share a consistency boundary. For external providers, send a stable provider idempotency token and use outbox/reconciliation. Never claim a local DB transaction wraps HTTP calls.
6. **Regions A/B must share replay decisions** or route to domains with matching consistency/durability; independent async Redis instances can accept the same nonce concurrently.
7. **REVOKED keys must be rejected** across all replicas; status caches must meet revocation freshness/invalidation SLOs. New keys use exact metadata; never fall back to old secrets on verification failure.
8. **Authorization remains mandatory:** A merchant with a valid HMAC must never create or read another tenant's payments. Even when an idempotency record exists, verify the current principal and permissions before returning cached data.
9. **Test the whole path:** timeout post-DB commit, crash post-nonce reserve, two concurrent retries N2/N3, key conflicts, provider response loss, Redis failovers, clock skew, gateway URI rewrites, authz revocations, and retries past idempotency retention.
10. **Measure success by business effects:** One executed payment intent **never creates two transactions**, even if HTTP responses are delivered repeatedly or lost.

### Self-check questions

1. Why does an HTTP client timeout not prove the server failed to commit?
2. How does retrying an exact HMAC signature differ from retrying with a fresh timestamp/nonce?
3. Why should a reserved nonce not be deleted automatically when business logic returns 500?
4. When retrying with a fresh nonce, which mechanism prevents a second payment?
5. Why must `Idempotency-Key` be signed or equivalently bound inside the HMAC contract?
6. What belongs in an intent fingerprint, and why are nonce/timestamp/key ID **excluded**?
7. If the same intent key arrives with a different body, how must the server respond?
8. If two requests with distinct nonces and the same intent hit two replicas concurrently, what primitive is needed beyond Redis NX?
9. How do `PENDING`, `COMMITTED`, and `UNKNOWN` differ when answering retries?
10. Why does a local DB unique index not automatically prevent double charges at an external provider?
11. When a client loses a response after commit, how must the status endpoint enforce authn/authz?
12. During key rotation, should replay/idempotency namespaces vary by key ID or principal?
13. With freshness [-300,+30], ±5s clock error, and 20s margin, what is the minimum nonce TTL in the model?
14. Why can retrying through a gateway break HMAC even though the user changed no data?
15. What is the right handling when the nonce store times out and it is unknown whether Redis recorded the reservation?
16. Why should clients never auto-generate a new idempotency key after `409 FingerprintConflict`?
17. Which HTTP errors permit automated retries, and why do they still require endpoint-specific contracts?
18. If a cached intent result belongs to a principal whose permissions were revoked, may the server return it?
19. Replay guards block secretless attackers holding signed request copies; what distinct case does idempotency block?
20. How would you verify **business commit counts** and external provider effects in integration tests?

**Remember:** **Replay on retry** must be solved with **two independent barriers**: HMAC + timestamp/nonce with **atomic nonce reservation** stops the same signed attempt from being admitted twice, while a **signed idempotency key + durable state machine** stops multiple valid signed attempts from producing duplicate business effects. Retrying side-effecting requests requires acknowledging **unknown outcomes**, keeping intent keys/body fingerprints stable, re-signing nonces/timestamps, managing backoff/deadlines, and avoiding weak fallbacks. Key rotation, gateways/multi-region setups, clock health, and storage consistency must all be tested; **authorization still checks permissions on the actual resource on every attempt**, even when returning stored results.
