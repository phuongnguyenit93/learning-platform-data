# Replay

## 1. What is a replay attack?

A **replay attack** occurs when an attacker captures a previously valid message, authentication proof, or request and resends it to make the system accept it again. The replayed message can be a password, OTP code, signature, MAC, token, session cookie, signed API request, or a message within an authentication protocol.

The danger of replay is that **proof that was once valid is not necessarily still valid on a subsequent use**. If a verifier only checks that a signature/MAC is valid or a token is structurally sound without checking freshness, usage state, and context, a copy can be accepted multiple times.

Example: an API receives a request to transfer 5 million VND with a valid HMAC signature. An attacker records the entire request and resends it later. If the server only verifies the HMAC without recognizing the request was already processed, the second transaction could be executed. A valid signature only proves the request was created by a party holding the key; it does not by itself prove this is the first transmission.

Replay appears across multiple layers:

| Layer | Replayed data | Potential consequences |
| --- | --- | --- |
| Credential | Password, API key, bearer token | Logging in or calling APIs on behalf of the credential owner. |
| OTP | TOTP/HOTP or code sent via SMS/email | Re-authenticating within the window while the code is still accepted. |
| Challenge–response | Response to an old challenge | Bypassing authentication if the challenge is not fresh or consumed once. |
| Session | Stolen session cookie or access token | Continuing to use an authenticated session. |
| Request/API | Signed HTTP request or business command | Repeating an action, e.g., creating an order or transferring funds twice. |
| Network protocol | Recorded message from a session/channel | Reusing messages if the protocol does not properly protect sequence/freshness. |

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, replay must be viewed as a cross-cutting threat: a credential may verify correctly yet be used at the wrong time, in a different session, against a different verifier, or multiple times for the same action.

## 2. Distinguishing replay from similar attack types

Replay can accompany other attacks, but they should not be conflated:

| Attack type | How it works | How does it differ from replay? |
| --- | --- | --- |
| **Replay** | Capturing a valid message and resending that exact message. | Old proof is reused. |
| **Relay / real-time phishing** | Forwarding challenges and responses between victim and real verifier in real time. | The response can be completely fresh and never used before. |
| **Credential stuffing** | Trying username/password leaked from another service. | Attacker can initiate fresh logins using leaked credentials, not necessarily replaying a captured message. |
| **Brute force / guessing** | Guessing credentials or responses. | Attacker generates values to try rather than needing a captured valid message. |
| **CSRF** | Tricking the victim's browser into sending a request with automatically attached cookies. | Can generate a new request within the victim's session; does not necessarily resend an old request verbatim. |
| **Duplicate delivery / retry** | Client resends a request due to timeout or missing response. | Can be legitimate unintended behavior requiring idempotency to avoid duplicate processing. |

Example: an OTP valid for 30 seconds captured by an attacker and resent within the same window is replay. If an attacker sits behind a fake page and forwards the victim's OTP to the real website as soon as the victim enters it, that is real-time relay/phishing. Both can lead to session takeover, but require different countermeasures.

## 3. Why can old messages still be accepted?

A message with a valid signature or MAC only shows the data matches the corresponding key. If the message lacks fresh data, or the verifier does not track usage, the same proof can verify successfully multiple times.

Flawed design example:

~~~text
Server: Sign the fixed string "LOGIN".
Client: Sign(private_key, "LOGIN") -> signature
Attacker records signature.

Next login:
Server: Sign the fixed string "LOGIN".
Attacker resends old signature.
Verifier: signature valid -> accept.
~~~

The flaw is not in the signature algorithm. The signature accurately verified the old content. The bug is that the protocol creates no distinction between authentication attempts and fails to bind the response to the current attempt.

A better design must verify:

- **Freshness:** proof is bound to a new interaction.
- **Uniqueness:** the same challenge, nonce, sequence, or single-use token is never accepted again.
- **Context binding:** proof is bound to the exact principal, verifier, session, audience, purpose, and request.
- **Expiry:** proof can only be used within an appropriate timeframe.
- **Atomic consumption:** marking as used must be safe when multiple requests arrive concurrently or multiple nodes verify simultaneously.

Not every protocol uses all properties in the same way. Follow the protocol specification strictly rather than inventing custom fields that may alter canonicalization or verification semantics.

## 4. Anti-replay mechanisms

### 4.1. Random nonces and single-use challenges

A **nonce** is a value used once within a protocol context. In challenge–response, the verifier generates a fresh nonce using a cryptographically secure random number generator (CSPRNG), sends it to the client, and stores state. The client includes the nonce in the signed/MACed data. The verifier checks the response against the exact issued nonce, then consumes the challenge once.

Example generating a 32-byte nonce in Node.js:

~~~ts
import { randomBytes } from "node:crypto";

const nonce = randomBytes(32); // 256 random bits
~~~

Do not use timestamps, predictable incrementing numbers, or `Math.random()` as a security nonce. A nonce does not have to be secret; what matters is that it is fresh, unpredictable when needed, and properly protocol-bound.

A challenge record might look like:

~~~json
{
  "challengeId": "ch_8f7d",
  "nonce": "base64url-random-value",
  "principalId": "service-A",
  "verifier": "api.example.test",
  "purpose": "login",
  "flowId": "flow_123",
  "expiresAt": "2026-11-22T08:05:00Z",
  "status": "pending"
}
~~~

This is an illustrative model. The server must store and control trust-deciding fields. Never trust a JSON payload sent back by the client if the client could alter `principalId`, `purpose`, or `status`.

After verifying the response, the verifier must transition the challenge from `pending` to `used`. Checking and transitioning state must be atomic; if two concurrent requests check a pending challenge and then update it in two non-atomic steps, both could slip through.

### 4.2. Timestamps and time windows

Timestamps let the verifier reject messages that are too old or arrive too early. For example, a server only accepts requests signed within a few minutes of the current time.

Timestamps **alone do not prevent replay**. An attacker can resend the exact request within the still-valid window. Therefore, signed request designs usually combine:

1. Timestamp included inside the signature/MAC payload.
2. Random nonce or unique request identifier.
3. Replay cache or state store to reject already-used nonces/IDs.
4. Short expiration and reasonably synchronized clocks.

Timestamps help bound how long anti-replay state must be retained. If the acceptance window is ±5 minutes, the replay cache must keep the nonce long enough so no request can be accepted by another node after the record's TTL expires.

### 4.3. Sequence numbers or counters

Some protocols use monotonically increasing sequence numbers. The verifier stores the last accepted sequence and rejects older or duplicate numbers. This suits stateful peers with clear synchronization rules.

Limitations:

- Client restarts or snapshot restores can roll counters back to old values.
- Parallel requests can arrive out of order.
- Multiple devices or nodes sharing a credential require separate sequence rules.
- Desynchronization can lock legitimate users out of the flow.

Some protocols permit a *sliding window* to accept out-of-order messages within bounds. Implement per specification, persist state durably, and control concurrent updates.

### 4.4. Single-use tokens and server-side state

Password reset tokens, email verification codes, magic links, or challenges can be issued in a `pending` state and consumed only once. The server stores a hash or derived value of the token, along with subject, purpose, expiration, and status.

When the token is used, the server checks all conditions and marks it consumed atomically. Tokens must be purpose-bound: an email verification token must never be reusable as a password reset token.

### 4.5. Key/sender binding

With bearer tokens, anyone holding a copy can re-present it. Risk can be reduced by binding the token to a client key or certificate, such as mTLS or an appropriate proof-of-possession mechanism. Then, possessing the token alone is insufficient; the caller must also prove possession of the corresponding key.

Sender binding does not protect if an attacker compromises both the token and the private key, or controls the legitimate runtime. It is a mitigation layer against stolen-token replay, not a replacement for protecting endpoints, keys, and permissions.

## 5. Replay in challenge–response

A challenge–response flow resists replay when the verifier generates a fresh challenge, the response covers that challenge, and the verifier accepts the challenge only once in the right context.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant V as Verifier
    participant DB as Challenge store
    C->>V: Start authentication
    V->>DB: Create random nonce, pending status
    DB-->>V: challengeId + nonce
    V-->>C: Fresh challenge
    C->>C: Compute signature/MAC over challenge and context
    C->>V: challengeId + response
    V->>DB: Read challenge and credential
    DB-->>V: Pending record, not expired
    V->>V: Verify response and context
    V->>DB: Consume pending -> used (atomic)
    DB-->>V: Only one request wins
    V-->>C: Success or deny
~~~

An old response sent with an old challenge must be rejected because the challenge is expired or used. An old response sent with a new challenge fails because the signature/MAC does not cover the new nonce.

However, replay protection does not equal relay protection. An attacker can open a new session with the real verifier, forward the fresh challenge to the victim, and relay the response back before the challenge is consumed. The response is then fresh and valid. Additional verifier/origin binding, audience, channel binding, or protocol-level phishing resistance is needed, such as WebAuthn with properly verified RP ID/origin.

## 6. Replay with OTP

### 6.1. TOTP

TOTP generates codes from a secret and a time step. Servers commonly allow a skew of a few steps to tolerate slightly unsynchronized client clocks. That means a code can remain valid over a time window.

If the server only checks that the code is valid without recording accepted codes, an attacker can resend the same code within the same window. With an anti-replay policy, the server can store the last accepted time step for the credential and reject reuse of that step, updating state atomically. Clock sync and concurrent requests must be accounted for to avoid double acceptance or false rejections.

### 6.2. HOTP

HOTP relies on a counter. The verifier checks an allowed counter lookahead window, then updates the synchronized counter when valid. Failing to update state after acceptance allows the same code to be reused.

### 6.3. SMS/email OTP

Codes sent via SMS/email must bind to the exact flow, account, and purpose; have short lifetimes, attempt limits, and single-use consumption. A single-use code can still be phished or relayed in real time before the account owner uses it. Thus OTP is not inherently phishing-resistant.

## 7. Replay with session cookies and access tokens

After authentication succeeds, applications typically issue session cookies or access tokens. Many are **bearer credentials**: whoever holds a valid copy can resend it to be recognized as that session/subject.

Attackers can obtain tokens from:

- XSS or malware running on the device/browser.
- Logs, crash reports, URLs, history, proxies, or observability tools.
- Client-side storage, backups, or compromised machines.
- Malicious extensions, CI/CD configs, or committed secrets.
- Support channels or insecure token-sharing workflows.

TLS protects tokens in transit between authenticated endpoints, but does not prevent tokens from being taken from endpoints or logs. `Secure`, `HttpOnly`, and `SameSite` cookies reduce certain leakage and browser attacks, yet do not prevent a stolen bearer cookie from being replayed.

Mitigations include:

1. Short-lived access tokens with minimal scope/audience.
2. Revocable server-side sessions; handle sessions per policy upon logout, account lock, or credential change.
3. Protecting endpoints, preventing XSS, managing cookies securely, and avoiding token logging.
4. Using sender-constrained tokens like mTLS or DPoP when architecture supports it and benefits justify it.
5. Monitoring concurrent usage of the same credential from anomalous locations or behavior, without relying solely on IP/User-Agent as proof.

DPoP (Demonstrating Proof of Possession) binds access token usage to a client key via a signed proof per HTTP request, with claims such as method/URI and timestamp; servers can use nonces and proof-ID replay detection per specification. DPoP reduces the risk of a standalone stolen token being replayed from a client lacking the key. It does not stop an attacker who controls the legitimate client or steals the key too.

## 8. Replay at the network protocol layer: TLS and 0-RTT

TLS uses sequence numbers and record protection to detect modified, duplicated, or out-of-order records within a connection. An encrypted record from one TLS connection cannot simply be copied into another connection and accepted as a fresh record in an independent handshake.

However, **TLS 1.3 0-RTT early data** has specific replay characteristics: early data sent during session resumption can be replayed in certain scenarios, depending on implementation and infrastructure design. Therefore, do not allow 0-RTT to execute non-idempotent or financially impactful actions unless the system has suitable anti-replay controls.

Principles:

- Understand the 0-RTT policy of your TLS terminator, CDN, load balancer, and origin; replay can traverse multiple tiers.
- Only permit early data for operations that are safe/idempotent by design, or enforce application-layer anti-replay.
- Do not confuse single-TLS-connection record protection with application-layer HTTP request replay protection.
- Verify library and infrastructure settings per TLS specs; never hand-roll handshakes.

## 9. API request replay and idempotency

For APIs receiving signed/MACed requests, verifiers often need to verify both **authenticity** and **freshness**. For example, a signed request might include:

~~~text
signature = HMAC(
  secret,
  canonical(
    method,
    path,
    query,
    body_hash,
    audience,
    timestamp,
    nonce
  )
)
~~~

The server must reconstruct the exact canonical request, verify the signature, check the timestamp within the acceptance window, and reject already-used nonces. Nonces must be bound to the appropriate key/principal. Signing only the timestamp without storing used nonces/request IDs still lets an attacker replay the request within the window.

Canonicalization must be precisely defined: how method, path, query, headers, body encoding, parameter ordering, and character handling are normalized. If client and server interpret them differently, signatures can fail verification or critical data can remain unsigned. Prefer well-defined standards/libraries instead of inventing protocols.

### 9.1. Replay protection vs. idempotency

The two mechanisms solve two distinct problems:

| Mechanism | Question answered | Example |
| --- | --- | --- |
| **Replay protection** | Has this proof/request been accepted before? Is it still fresh and in the right context? | Rejecting a reused nonce in an API signature. |
| **Idempotency** | If a client resends the same valid operation due to a timeout, does the system avoid executing the business side effect twice? | Same idempotency key and payment payload returns the same transaction result. |

A legitimate client may resend a request because it never received a response. If the server rejects every duplicate request as replay, the client might not know whether the prior transaction succeeded. Idempotency lets the server return the recorded result without executing the side effect a second time.

Conversely, an idempotency key does not prove the request came from an authorized client. An attacker can submit forged requests if authentication and authorization are missing. Idempotency keys must bind to principal, endpoint, and payload; retain results long enough and update business state in a consistent transaction.

~~~text
Receive request
  -> Verify credential/signature
  -> Check freshness and replay nonce
  -> Check principal, scope, tenant, permissions
  -> Check idempotency key + payload
       -> Already completed with same payload: return cached result
       -> In progress: return appropriate status
       -> Not found: execute business logic and store result atomically
~~~

## 10. Example anti-replay handling in an API

Suppose a backend service signs each request with HMAC-SHA-256. The client generates a random nonce per request and signs the nonce along with method, path, body hash, audience, and timestamp. The server checks the signature first, then **inserts the nonce into a replay store with a uniqueness constraint**.

Pseudocode:

~~~ts
async function verifySignedRequest(req) {
  const key = await loadActiveKey(req.keyId);
  if (!key) return unauthorized();

  const signedBytes = canonicalize({
    method: req.method,
    path: req.path,
    bodyHash: sha256(req.rawBody),
    audience: EXPECTED_AUDIENCE,
    timestamp: req.timestamp,
    nonce: req.nonce
  });

  if (!constantTimeVerifyHmac(key.secret, signedBytes, req.signature)) {
    return unauthorized();
  }

  if (!isWithinAllowedClockWindow(req.timestamp, now())) {
    return unauthorized();
  }

  // INSERT with UNIQUE(key_id, nonce), TTL longer than the acceptance window.
  // Only one request can claim this nonce.
  const firstUse = await replayStore.insertIfAbsent({
    keyId: req.keyId,
    nonce: req.nonce,
    expiresAt: replayRetentionDeadline(req.timestamp)
  });
  if (!firstUse) return unauthorized();

  const principal = await resolvePrincipalAndCurrentPolicy(key);
  return authorizeAndHandle(req, principal);
}
~~~

This is pseudocode, not a drop-in library. When implementing, ensure:

- Validate format and length of nonce, timestamp, key ID, and signature before expensive processing.
- Use constant-time signature comparison, verifying the exact algorithm and key; never let the client pick disallowed algorithms.
- Sign only canonical data derived from the actual incoming request, including well-defined body bytes or digests.
- `insertIfAbsent` must be guaranteed unique and atomic across all instances/regions that can accept the same credential.
- Retain replay records longer than the entire window in which a request could be accepted, accounting for clock skew and latency.
- If the replay store is unavailable, sensitive endpoints should fail closed rather than skipping checks.
- Never log secrets or full signatures/credentials; log key ID, outcome, request ID, and needed investigation signals.
- Handle business idempotency separately if clients require safe retries.

## 11. Replay in distributed systems

Anti-replay is harder with multiple API nodes, geographic regions, or caches:

1. **Race conditions:** two nodes read a non-existent nonce simultaneously and both accept. Requires atomic insert-if-absent with a uniqueness constraint, transaction, or equivalent primitive.
2. **Eventual consistency:** node A consumes a nonce, yet node B has not seen the update and still accepts. The replay store needs consistency guarantees aligned with protection goals.
3. **TTL too short:** nonce records are evicted while the request is still within the accepted timestamp window; old requests can be accepted again.
4. **Clock skew:** clocks between client, gateway, and server drift; acceptance windows widen unexpectedly or legitimate clients get rejected.
5. **Fail-open:** when the state store fails, the system bypasses replay checks to preserve availability, inadvertently opening an attack path.
6. **Backup/snapshot restore:** consumed state rolls back after restore, making old nonces appear unused.

Design must explicitly define:

- Uniqueness scope of the nonce: system-wide, per key ID, per principal, per session, or per endpoint.
- State retention duration and TTL calculation relative to the acceptance window.
- Required consistency level across nodes; handling of concurrent requests.
- Behavior when the replay store, KMS, or time source fails.
- Post-incident recovery procedures so stale state is not resurrected.

Not every system needs a global replay store. State can be partitioned by credential or principal to scale, provided **everywhere that can verify the same credential shares appropriate anti-duplicate state**.

## 12. Replay threat modeling

When building a threat model, determine:

| Component | Questions |
| --- | --- |
| **Assets** | Which credentials, sessions, access rights, business commands, or funds/data need protection? |
| **Attackers** | Can attackers eavesdrop, read logs, compromise endpoints, read tokens, control proxies, or only send requests from the Internet? |
| **Observation points** | Can messages be captured in browsers, TLS terminators, gateways, queues, logs, CI, or client devices? |
| **Replay capability** | Can attackers resend at the same endpoint, another node, another tenant, another verifier, or after system recovery? |
| **Acceptance conditions** | Which signature/MAC, nonce, timestamp, sequence, single-use state, and context does the server verify? |
| **Impact** | Does replay create sessions, change passwords, add credentials, read data, process payments, or repeat operations? |
| **Detection and response** | Are logs sufficient for investigation, revoking credentials/sessions, disabling keys, and remediating impact? |

Example threat scenario:

~~~text
Asset: permission to create fund transfer orders in the payment service.
Weakness: API only checks HMAC and timestamp, without storing used nonces.
Attacker capability: reads requests from an exposed debug log.
Exploit: resends signed request within the 5-minute window.
Impact: transfer order is created a second time.
Controls:
  - sign method/path/body hash/audience/timestamp/nonce;
  - atomic replay store, UNIQUE(key_id, nonce);
  - authorization and limits on each order;
  - idempotency by transaction intent;
  - log redaction and key rotate/revoke workflow.
~~~

Threat models must distinguish two scenarios: an attacker only holding a signed request, and an attacker who compromised the secret/private key. In the second scenario, the attacker can mint **new requests** and fresh nonces; a replay cache cannot stop that. Credential revocation, key protection, privilege limits, and investigating the compromised runtime are required.

## 13. Anti-replay checklist

Before releasing an authentication or API flow to production, review:

1. Which messages can be captured and replayed? Where can an attacker observe them?
2. Is proof bound to a fresh challenge/nonce, sequence, or request ID per specification?
3. Does the verifier check the right principal, credential, audience, purpose, flow, and endpoint?
4. Are there appropriate lifetimes and server-side timestamp/clock-skew checks?
5. Is consumed state stored durably and updated atomically across nodes?
6. Does the replay cache TTL cover the entire acceptance window, including latency and clock skew?
7. Is replay distinguished from real-time relay/phishing, with origin/verifier binding where needed?
8. Are OTPs/TOTPs/HOTPs/reset tokens/magic links rejected after successful use per policy?
9. Do sessions/access tokens have revocation, lifetimes, and mitigations against bearer-token replay?
10. Do signed API requests enforce strict canonicalization, unique nonces, and audience/body binding?
11. Does idempotency handle business retries separately, bound to principal/payload with consistent result storage?
12. When the replay store or time service fails, do sensitive endpoints fail closed?
13. Are there replay monitoring, anomaly alerts, secret-free logs, and credential rotate/revoke workflows?

**Conclusion:** Replay exploits a system accepting previously valid proof or requests again. Preventing replay requires freshness, context binding, and single-use consumption state enforced reliably system-wide. Nonces, timestamps, sequences, single-use OTPs, sender-constrained tokens, and idempotency solve different parts of the problem; no single measure replaces protecting credentials, sessions, authorization, and key-compromise response workflows.
