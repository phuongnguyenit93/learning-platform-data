# Testing Replay

## 1. What Is a Replay Attack in Token Security?

A **replay attack** occurs when an attacker captures a valid message, authentication proof, or request and re-submits it to execute the action again. In OAuth 2.0/OIDC systems, replayed artifacts may include access tokens, refresh tokens, DPoP proofs, signed requests, or previously sent business requests.

Example: `payment-api` receives a request to charge order `order-901`. A valid request is copied from logs or a compromised device. An attacker replays the request repeatedly to trigger duplicate transactions or abuse permissions carried by the stolen token.

Three phenomena must be distinguished:

- **Valid token reuse:** a bearer access token is used across multiple requests during its validity window, with the right audience and scope. This is normal Bearer token behavior; token reuse by itself does not signify an attack.
- **Replay attack:** an attacker replays a captured token, proof, or request in an unauthorized context or to repeat an unintended effect.
- **Legitimate retry:** a client resends a request after a timeout or network failure without knowing whether the server processed the first attempt. Retries must be designed to avoid duplicate business side effects.

Replay testing must answer: **which artifacts may be reused, within which time window, which proofs must be single-use, and whether business side effects can execute multiple times?**

## 2. Types of Replay to Test

| Replay Type | Example | Control to Evaluate |
|---|---|---|
| Stolen bearer access token | Token extracted from logs used from another machine | HTTPS, token protection, short TTL, narrow audience/scope, sender-constrained tokens |
| Replayed DPoP proof | Same proof JWT submitted twice | Verify `jti`, timestamps, nonce, and record used proofs |
| mTLS-bound token with wrong certificate | Token bound to cert A, yet request presents cert B | Match certificate thumbprint against `cnf` claim |
| Replayed refresh token | Already-rotated refresh token submitted again | Rotation, reuse detection, and token family revocation |
| Replayed business request | Re-sending an already-succeeded `POST /payments` | Idempotency key, transaction state, and deduplication |
| Replayed message/event | Consumer receives the same event multiple times | Event ID, inbox/deduplication store, and idempotent handling |
| Cross-API replay | Token intended for API A submitted to API B | Audience validation on each Resource Server |
| Cross-environment replay | Staging token submitted to production | Separate issuers, audiences, clients, and trust policies |

Not every token uses the same replay defenses. Access tokens are commonly reusable until expiration; DPoP proofs are designed to bind to a single request; refresh token rotation detects reuse of consumed tokens; and business requests need application-level deduplication.

## 3. Testing Bearer Access Tokens

### Bearer Tokens Can Be Reused

Under the Bearer scheme, whoever holds the token can present it to access authorized resources. A valid access token is usually used across multiple requests until it expires or is revoked. Therefore, in the test environment:

1. Issue a test access token with matching audience and scope.
2. Send a valid request to the Resource Server.
3. Send a second request with the same token, same permissions, and same resource.
4. Verify the API processes it per normal policy; do not treat every repeated use as an error.
5. Note the bearer risk: if the token is stolen, another party can use it while it remains valid.

This test confirms expected Bearer token behavior. It **does not prove the system prevents replay**. To restrict stolen-token usage by others, add measures like DPoP or certificate-bound access tokens alongside token protection and shorter lifetimes.

### Negative Tests for Bearer Tokens

| Case | Expected Result | Goal |
|---|---|---|
| Valid token, matching issuer/audience/scope, unexpired | Allow per policy | Baseline |
| Expired token | 401 | Block past-expiry tokens |
| Invalid signature or issuer | 401 | Block forged/untrusted tokens |
| Token with another API's audience | 401 | Block token substitution |
| Insufficient scope | 403 | Block out-of-scope actions |
| Revoked token when RS checks state | 401 | Confirm revocation takes effect within SLA |
| Leaked yet valid bearer token | May still be accepted without sender binding | Confirm risk requiring extra controls |
| Token passed in query string | Reject per policy/API gateway and do not log token | Prevent token leakage via URLs |

Do not write tests asserting a bearer token is rejected merely because it was used once before, unless the system has an explicit one-time-token contract. If a token must be single-use, there must be atomic server-side consumption and explicit retry semantics.

## 4. Testing DPoP Proof Replay

**DPoP (Demonstrating Proof of Possession)** per RFC 9449 is a sender-constraining mechanism for OAuth 2.0. The client constructs a proof JWT signed with its private key for each HTTP request. The Resource Server verifies the proof and checks its binding to the request, access token, and corresponding public key.

Fields commonly checked in a DPoP proof:

| Field | Role |
|---|---|
| `jti` | Unique identifier of the proof; used to detect already-used proofs |
| `htm` | HTTP method the proof is bound to |
| `htu` | HTTP URI the proof is bound to |
| `iat` | Timestamp when the proof was created |
| `ath` | Hash of the access token presented in the request, when using DPoP with an access token |
| `nonce` | Server-provided nonce if required by the server |
| `cnf.jkt` | Public key thumbprint bound to the access token in the DPoP-bound model |

The proof must pass signature and algorithm verification per DPoP rules; the public key is extracted from the proof header according to standard-permitted structure. The Resource Server must check that the proof binds to the access token via `ath`, verify `htm`/`htu`, timestamps, and nonce if applicable, and verify `jti` has not been previously accepted within the replay-protection window.

### Testing the Same Proof Sent Twice

Suppose a client creates a proof for `POST https://payment.example/payments/authorize` with `jti=proof-001`.

```http
POST /payments/authorize HTTP/1.1
Host: payment.example
Authorization: DPoP <access-token-bound-to-key>
DPoP: <proof-jwt-with-jti-proof-001>
Content-Type: application/json

{ "orderId": "order-901", "amount": 100000, "currency": "VND" }
```

Test procedure:

1. Send the request with a valid proof for the first time.
2. Confirm the proof is accepted and the business result is returned.
3. Resend the exact request with the same access token and **the exact same proof JWT**.
4. Confirm the Resource Server rejects the reused proof per replay-detection policy.
5. Create a fresh proof with a new `jti`, valid `iat`, and valid signature; resend the request.
6. Confirm the fresh proof passes replay protection, after which the business outcome depends on endpoint idempotency.

A typical error response is `400` with an appropriate OAuth/DPoP error such as `invalid_dpop_proof`; exact codes and bodies depend on the implementation. Do not check only the HTTP status—verify the request is blocked before causing a second business side effect.

### DPoP Negative Test Variants

| Test Case | Mutation | Expected Result |
|---|---|---|
| Duplicate proof | Reuse the same `jti`/proof | Reject |
| Wrong method | Proof has `htm=GET`, request is `POST` | Reject |
| Wrong URI | `htu` does not match request URI per normalization rules | Reject |
| Stale proof | `iat` outside the allowed time window | Reject |
| Future proof | `iat` exceeds allowed clock skew | Reject |
| Wrong access-token hash | `ath` does not match presented token | Reject |
| Wrong key | Proof signed by key not matching token's key binding | Reject |
| Invalid signature | Proof modified after signing | Reject |
| Missing required nonce | Server requires nonce, yet proof lacks a matching nonce | Reject and optionally instruct client to retry with nonce |
| Reused nonce | Submit already-consumed nonce when policy requires single-use nonces | Reject |
| Wrong proof type/algorithm | `typ` or algorithm violates DPoP policy | Reject |

DPoP proofs generally have a short acceptance window; clock skew and the `iat` window must be configured explicitly. The server must retain accepted `jti` values long enough to block old proofs from being replayed within their validity window. Replay-tracking keys should be scoped by public key or thumbprint as appropriate, not solely by client IP.

### Multi-Instance Replay

A common implementation bug occurs when each API instance maintains its own local replay cache:

- First request hits instance A; `jti` is saved in cache A.
- Replayed request hits instance B; cache B lacks `jti`.
- Instance B accepts the duplicate proof.

Tests must submit the same proof concurrently or sequentially across multiple instances behind a load balancer. The system requires shared replay state or an equivalent design guaranteeing the same proof cannot be accepted twice cluster-wide.

Checking and recording `jti` must be **atomic**. If two concurrent requests both check "absent" and then both write, both may be accepted. Use primitives like insert-if-absent / SET NX with TTL, unique constraints, or an equivalent atomic operation. The replay entry's TTL must cover the proof's acceptance window plus clock skew.

## 5. Testing DPoP Nonce

Nonces let a Resource Server require clients to prove freshness using a server-issued challenge. General flow:

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant API as Resource Server

    C->>API: Request + DPoP proof without nonce
    API-->>C: DPoP-Nonce + retry instruction
    C->>C: Create new proof embedding nonce
    C->>API: Request + proof with nonce
    API->>API: Verify signature, htm, htu, ath, iat, nonce, jti
    API-->>C: Process request
    C->>API: Replay old proof
    API-->>C: Reject already-used proof / invalid nonce
```

Key tests:

- Client receives a nonce from the right Resource Server and embeds it into a new proof.
- Wrong nonces or nonces from untrusted sources are rejected.
- Stale/expired nonces are rejected per policy.
- An already-used proof is not accepted again merely because its nonce has not expired yet.
- When the server issues a new nonce, the client creates a fresh proof; never modify the payload of a signed proof.
- Multiple instances share consistent nonce and replay-protection rules.

A nonce is an additional freshness mechanism. It does not replace verifying signatures, `jti`, `htm`, `htu`, `ath`, or token binding.

## 6. Testing mTLS-Bound Access Tokens

With OAuth 2.0 Mutual-TLS (RFC 8705), an access token can be bound to a client certificate. The Resource Server verifies that the actual certificate on the TLS connection matches the thumbprint referenced by the token, typically via `cnf` and `x5t#S256`.

Tests:

1. Issue a token bound to certificate A.
2. Send a request over TLS using certificate A; confirm acceptance when other conditions pass.
3. Send the same token using certificate B; confirm rejection.
4. Send the token to an endpoint that does not require or establish a client certificate; confirm failure per policy.
5. Swap certificates between connections or after certificate rotation; confirm old tokens only work with the bound certificate.
6. Verify proxies/load balancers forward certificate identity to the application over a protected internal channel and block clients from spoofing certificate headers.

**An mTLS-bound token is not a one-time token.** A client possessing the certificate's private key can still send multiple valid requests using the same token while it remains unexpired. mTLS stops attackers who steal only the token string, but does not prevent a legitimate client from replaying business requests or an attacker who compromises both workload and private key. Permission checks, TTLs, auditing, and idempotency are still required.

## 7. Testing Refresh Token Rotation and Reuse Detection

Refresh tokens are high-value targets because they can mint new access tokens. When the AS enforces **refresh token rotation**, each successful refresh issues a new refresh token and invalidates the previous one.

Normal flow:

1. Client holds refresh token `R1`.
2. Client sends `R1` to the token endpoint.
3. AS mints a new access token and refresh token `R2`.
4. `R1` is marked as consumed.
5. Client safely stores `R2` and discards `R1`.

If `R1` is submitted again after rotation, the AS can detect reuse and treat it as a signal of refresh token theft. With token-family-based rotation, the AS commonly revokes the associated family per policy so the attacker cannot keep using descendant tokens.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server

    C->>AS: Refresh using R1
    AS->>AS: Verify R1, mark consumed
    AS-->>C: New access token + R2
    C->>AS: Replay R1
    AS->>AS: Detect reuse of rotated token
    AS-->>C: Reject, apply reuse response / revoke family
```

### Refresh Token Test Matrix

| Test Case | Action | Expected Result |
|---|---|---|
| Normal rotation | Use R1 the first time | Issues access token and R2; R1 becomes invalid |
| Reuse old token | Resubmit R1 | Reuse detected, rejected, and token family handled per policy |
| Use current token | Use R2 | Succeeds if session/grant remains valid |
| Expired refresh token | Submit expired token | Reject |
| Revoked refresh token | Submit revoked token | Reject |
| Client mismatch | Use refresh token with another client when client-bound | Reject |
| Concurrent refresh | Two requests submit R1 nearly simultaneously | Only one rotation accepted by design; remaining outcome handled safely |
| Lost response | AS rotates R1 but response is lost; client retries R1 | Test recovery/reuse policy; do not accidentally widen replay window |
| Family revocation | Reuse R1 after R2/R3 already exist | Verify family tokens are invalidated per policy |

Watch closely for **race conditions during concurrent refreshes**. Two browser tabs or two processes might send R1 together. If the AS treats the second request as malicious reuse, it could kill a legitimate session. Clients should coordinate refreshes via single-flight/locking so only one component performs rotation. The AS needs explicit semantics for concurrency and lost responses; avoid arbitrarily re-accepting old refresh tokens for long windows, as that weakens replay detection.

## 8. Testing Business-Layer Replay and Idempotency

Token replay and request replay are separate layers. DPoP blocks a replayed proof, yet a legitimate client can still sign a fresh proof for the exact same payment command. Therefore, endpoints with non-repeatable side effects need **idempotency**.

Example request:

```http
POST /payments HTTP/1.1
Authorization: DPoP <access-token>
DPoP: <fresh-proof>
Idempotency-Key: pay-order-901-attempt-1
Content-Type: application/json

{ "orderId": "order-901", "amount": 100000, "currency": "VND" }
```

The server stores the idempotency key scoped appropriately to tenant/client/operation and binds it to a request fingerprint. Upon receiving the same key and identical payload, the server returns the stored outcome instead of charging again. With the same key yet a different payload, the server rejects the request per API contract.

Test cases:

- Send two identical requests with the same idempotency key: produce only one business side effect.
- Send the same key with a different amount or order ID: reject as conflict.
- Send two concurrent requests with the same key: only one transaction performs the side effect.
- Resend request with a new key: this is a new request; business logic must still check state to avoid double payment.
- Response lost after commit, client retries: server returns the persisted result.
- Key retention expires: retry behavior must be defined by transaction lifecycle and product policy.

An idempotency key is not a credential and does not prove identity. Token authentication and authorization must run before accessing idempotency results; keys must be scoped by tenant and actor/client so another tenant cannot retrieve responses.

## 9. Replay in Message Queues and Background Jobs

Some token security workflows are event-driven: webhooks, queue messages, scheduled jobs, or event buses. A consumer can receive a message again due to broker retries, consumer restarts, or an attacker re-injecting captured messages.

Recommended controls:

- Unique event IDs and persisted processed markers.
- Signature/message authentication and origin verification if messages cross trust boundaries.
- Tenant, subject/actor, resource, and permission binding when consumers act.
- Deduplication store with a TTL matching how long the broker can redeliver.
- Transactional inbox/outbox or atomic pairing between recording event consumption and side effects.
- Dead-letter queues, retry policies, and audits distinguishing transient failures from replays.

Do not rely solely on message timestamps. Clock skew, delayed delivery, and legitimate retries can make timestamps appear old; timestamps must combine with event IDs, signatures, and freshness policies.

## 10. Building a Replay Test Suite

### Test Fixtures

Create fixtures dedicated to the test environment:

- A sandbox Authorization Server or mock following a clear contract.
- Two test Resource Servers with distinct audiences.
- Clients with dedicated DPoP key pairs; dedicated test mTLS certificates.
- Synthetic access and refresh tokens with short TTLs for expiry/rotation testing.
- A replay cache shared across multiple instances or a test adapter capable of simulating races.
- A controllable clock (*clock abstraction*) for testing `iat`, `exp`, nonces, and clock skew.
- A database/test store for inspecting side effects and idempotency.

Never use production access tokens, refresh tokens, private keys, or certificates in tests. Never hardcode real tokens in fixtures, screenshots, or logs.

### Layering Tests

| Test Layer | Scope | What to Prove |
|---|---|---|
| Unit tests | Validators, replay cache, nonce validator, token family state | Small rules operate properly |
| Integration tests | Authorization Server ↔ Resource Server | Tokens/proofs are checked per contract |
| Multi-instance tests | Multiple API instances and shared cache | Same proof cannot pass twice across the cluster |
| Concurrency tests | Concurrent requests with same `jti`, refresh token, or idempotency key | Check-and-set is atomic |
| End-to-end tests | Client → gateway → API → database/queue | No unintended side effects occur |
| Security regression | Cases with wrong issuer/audience/signature/expiry/replay | Fixed bugs do not recur |

### DPoP Pseudo-Test Example

```text
given:
  token = valid_dpop_bound_access_token(public_key = K)
  proof = signed_dpop_proof(
      key = K,
      jti = "proof-001",
      htm = "POST",
      htu = "https://payment.example/payments/authorize",
      ath = hash(token),
      iat = fixed_test_time
  )

when:
  first = send_request(token, proof)
  second = send_request(token, proof)

then:
  first.authentication_is_accepted == true
  second.error == "invalid_dpop_proof"
  payment_side_effect_count == 1
```

This is a pseudo-test illustrating expected behavior, not a specific framework's syntax. A follow-up test should build a fresh proof with a new `jti` to confirm the new request authenticates, then reuse the same idempotency key to confirm the side effect still executes only once if representing the same transaction.

### Testing Atomicity and Distribution

For replay caches, test concurrency rather than only sequential calls:

```text
parallel_requests = N requests with identical (key_thumbprint, proof_jti)

accepted_count = submit_to_multiple_api_instances(parallel_requests)

assert accepted_count == 1
assert replay_store_contains(key_thumbprint, proof_jti)
assert business_side_effect_count <= 1
```

`accepted_count` equals one only if every request uses the same proof and policy permits each proof at most once. The system may return different errors to losing requests in the race; the key requirement is that multiple instances never simultaneously accept the proof.

Also test when the replay store is unavailable. On endpoints requiring replay protection, if replay state cannot be verified, never silently skip the check and let the request through. Design timeouts, fail-closed handling, circuit breakers, and operational alerts, weighing availability trade-offs before choosing the handling strategy.

## 11. Observability, Logging, and Error Handling

Replay detection logs should support investigation without exposing credentials:

| Should Log | Should Never Log |
|---|---|
| Request/correlation ID | Raw access token |
| Normalized issuer/client/subject identifier | Raw refresh token |
| Required audience and scope | Full DPoP proof if containing sensitive info |
| Key thumbprint or certificate fingerprint per policy | Private key / certificate private material |
| Proof `jti` or sanitized identifier hash | Verbatim Authorization header |
| Rejection reason: duplicate proof, stale proof, nonce mismatch | Payloads containing secrets or unnecessary PII |
| Policy outcome and side-effect count | Sensitive body contents outside audit needs |

Separate authentication errors from business errors:

- `401 Unauthorized`: token/proof missing, invalid, expired, revoked, or failing sender binding.
- `403 Forbidden`: authenticated token lacking permission to execute the action.
- `400 Bad Request` or specific DPoP error: protocol-invalid proof, depending on implementation.
- `409 Conflict`: may fit when an idempotency key is reused with a different payload, per API contract.

Never disclose details helping attackers bypass checks. Internally, however, logs must retain sufficiently specific reasons for operations and forensics.

## 12. Common Mistakes When Testing Replay

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Treating all bearer token reuse as an attack | Bearer access tokens are meant for multiple requests | Distinguish valid token reuse from proof/request replay |
| Testing duplicate requests against a single instance | Misses desynchronized distributed replay caches | Test through a load balancer and multiple instances |
| Checking replay cache then inserting separately | Race lets two requests pass | Use atomic operations |
| Replay entry TTL shorter than proof acceptance window | Old proofs can be replayed after entry expires | TTL must cover freshness window plus clock skew |
| Checking only `jti` while skipping `htm`/`htu`/`ath` | Proof can be reused on another request or token | Validate all DPoP bindings |
| Treating mTLS as one-time protection | Client holding the certificate can still send multiple requests | Combine with idempotency and business policies |
| Refresh rotation lacking reuse detection | Thieves holding old tokens can keep refreshing | Track token families and enforce reuse detection |
| Skipping concurrent refresh tests | Races can drop sessions or cause false positives | Client single-flight coordination, clear AS semantics |
| Testing only token validators without counting side effects | Request is rejected after side effects already ran | Assert database/event/payment effects |
| Logging tokens to debug replay | Creates another credential leak vector | Log metadata and safe fingerprints |
| Skipping checks when the replay store errors | Attackers can exploit degraded states | Fail closed on endpoints needing replay protection |

## 13. Consolidated Test Matrix

| Group | Mandatory Cases | Expected Result |
|---|---|---|
| Bearer | Token with matching issuer/audience/scope | Allow per policy |
| Bearer | Wrong-audience, expired, or revoked token | Reject |
| DPoP | First submission of valid proof | Accept |
| DPoP | Replay of same proof/`jti` | Reject |
| DPoP | Wrong `htm`, `htu`, `ath`, key, or signature | Reject |
| DPoP | Stale/future proof or wrong nonce | Reject |
| DPoP cluster | Same proof hitting two instances | Accepted at most once |
| mTLS | Matching token and certificate pair | Accept per policy |
| mTLS | Token bound to cert A, request presents cert B | Reject |
| Refresh | First use of old refresh token | Rotates successfully |
| Refresh | Reuse of old token after rotation | Reuse detected and policy applied |
| Refresh concurrency | Two concurrent requests using same token | Never creates two valid token branches outside design |
| Business request | Same idempotency key, same payload | Single side effect, consistent response |
| Business request | Same key, different payload | Reject conflict |
| Queue/event | Same event ID redelivered | Consumer does not duplicate side effects |
| Failure mode | Replay store unavailable | Checks not bypassed; handled per fail policy |

## 14. Implementation Checklist

- Identify explicitly which tokens, proofs, requests, or events require replay protection.
- Do not confuse legitimate bearer access token reuse with a replay attack.
- Ensure access tokens have proper issuer, audience, scope, and TTL, protected from logs/URLs.
- Verify DPoP checks signature, key binding, `jti`, `htm`, `htu`, `ath`, `iat`, and nonces when required.
- Use atomic replay cache operations shared across instances with adequate TTL.
- Verify mTLS-bound tokens against the presented certificate; never treat mTLS as single-use.
- Enforce reuse detection and token-family tracking in refresh token rotation.
- Coordinate concurrent client refreshes and handle lost responses per contract.
- Protect state-changing endpoints with tenant- and actor-scoped idempotency/deduplication.
- Verify event IDs, origins, and tenant context in message consumers.
- Test concurrency, multi-instance behavior, clock skew, cache outages, and revocation.
- Log sufficient metadata for diagnostics without ever writing raw tokens or private keys.
- Alert on spikes in replay detections, refresh token reuse, or rejected proofs.

## Reference Standards

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): characteristics and risks of bearer tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): per-request proofs, nonces, and sender-constrained access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): recommendations for refresh token protection and reuse detection.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token status.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): methodologies for testing authentication, sessions, and access control.

**Key Takeaway:** Replay protection must be tested at the right layer. Bearer tokens can be validly reused; DPoP proofs require anti-replay; mTLS binds tokens to certificates; refresh rotation detects reuse of retired tokens; and business side effects require idempotency and deduplication. A test truly passes only when it verifies both authentication results and the exact number of system/data side effects.
