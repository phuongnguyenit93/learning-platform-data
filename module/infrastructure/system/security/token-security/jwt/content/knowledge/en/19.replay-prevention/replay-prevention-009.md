# Distinguishing One-Time JWTs from Reusable Access Tokens

## 1. Why Must These Two Token Types Be Distinguished?

JWT is a format carrying claims protected by signatures/MACs or encryption per JOSE profiles. JWT itself does not dictate whether a token can be used only once or multiple times. Usage semantics depend on the credential type, protocol, and application policy.

Two common cases have distinct objectives:

- **One-time JWT:** issued for a specific action, such as password reset, email confirmation, magic link login, or approving a transaction. After the first valid use, the token must be marked consumed and never reused.
- **Reusable access token:** represents permission to access a resource for a period of time. The client can send the same access token across multiple valid requests until it expires, is revoked, or ceases to satisfy policy.

The difference does not lie in whether both can be signed JWTs. The difference lies in **consumption policy and usage state**. A signature verifies the token was issued by a trusted source and its content was not altered; the signature does not remember whether the token was used before.

A one-time JWT requires server-side state to record consumption. A standard access token is designed for reuse within its granted lifetime and scope; the resource server must not mark the entire token as used just because one request succeeded.

This lesson falls within general JWT/JOSE and application security, independent of Java, Spring Security, or any specific framework.

## 2. Definitions and Usage Examples

### One-Time JWT

A one-time JWT carries an authorization or action that can be executed at most once. Typical cases:

- Password reset link.
- Email address verification link.
- Magic link to complete a single login.
- Token confirming an initiated sensitive action, such as transaction approval.
- Assertion sent to an endpoint and accepted strictly once, if the profile requires replay detection.

The token must be bound to the proper subject, purpose, recipient, and action. After verifying signature and claims, the server must consume the token via an atomic operation so two concurrent requests cannot both succeed.

### Reusable Access Token

An access token represents permission to access a designated resource server or group of resources. Example:

- Client sends an access token to the Orders API to list orders.
- Client continues using that token to read order details.
- Client sends the token across many other requests within its validity window, as long as audience, scopes, and policies remain satisfied.

This is normal behavior. An access token is not a one-time code. Carrying a unique `jti` claim does not make it a one-time token either.

### Comparison Table

| Criterion | One-Time JWT | Reusable Access Token |
| --- | --- | --- |
| Purpose | A single action or one-time privilege exchange | Accessing resources during a granted period |
| Usage count | At most one successful use per policy | Multiple requests until expiration/revocation |
| Usage state | Must record `consumed`/`redeemed` state | Typically does not record token as used after each request |
| `jti` | Identifier to track consumption state and detect replay | Token identifier supporting logs/denylists; does not mean one-time |
| `exp` | Limits usage window | Limits access duration |
| Audience | Specific endpoint or service executing the action | Resource servers authorized to accept the access token |
| Replaying same token | Second use must be rejected | Can be a valid request if token is unexpired and request is allowed |
| Examples | Password reset, email verification, magic link | OAuth access token for APIs |

## 3. A Signed JWT Does Not Automatically Create One-Time Semantics

Suppose a server issues a JWT containing:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-4821",
  "aud": "https://identity.example/password-reset",
  "jti": "reset-7c19e3",
  "purpose": "password_reset",
  "iat": 1893450000,
  "exp": 1893450600
}
~~~

If the token is validly signed, the server can verify:

- The token was signed by the key matching the trusted issuer.
- The payload was not modified after signing.
- The token was issued for the password reset endpoint.
- The token has purpose `password_reset` and is not expired.

Yet the signature does not answer the question: has this token already been used successfully?

If the server only validates signature, audience, purpose, and `exp`, the exact same token can still be submitted multiple times within its lifetime. To guarantee single use, the server must store consumption traces, typically keyed by issuer and `jti`.

### jti Does Not Automatically Prevent Replay

RFC 7519 defines `jti` as JWT ID, a unique identifier for a JWT. This value can be used to prevent replay, but merely placing `jti` in the payload does not create a replay prevention mechanism.

The server must:

1. Generate a sufficiently unpredictable `jti` with uniqueness across the required scope.
2. Verify the signature before trusting `jti`.
3. Store usage state in an authoritative data store.
4. Ensure transitioning state from unused to used is atomic.
5. Reject any subsequent uses within the one-time policy scope.

Without storing and checking state, `jti` is merely an identifier claim.

## 4. Designing Claims for One-Time JWTs

A one-time token should contain sufficient claims to constrain the exact action:

| Claim/Attribute | Purpose |
| --- | --- |
| `iss` | Identifies the issuer that minted the token |
| `sub` | Subject to which the action applies |
| `aud` | Single endpoint/service or recipient profile permitted to process it |
| `jti` | Unique identifier to store consumption state |
| `iat` | Issuance timestamp |
| `exp` | Expiration timestamp |
| `nbf` | Start time of token validity, if needed |
| `purpose` or `token_use` | Profile-specific claim distinguishing password reset, email verification, or other actions |
| `action`/`resource` | Binds the token to a specific action type or resource if needed |
| Transaction binding | Binds to a specific transaction, e.g., transaction ID or digest of normalized attributes |

`purpose`, `token_use`, `action`, and transaction binding in these examples are application-profile-defined claims, not mandatory standard JWT claims.

Example email verification token:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-4821",
  "aud": "https://identity.example/email-verification",
  "jti": "verify-4a91d2",
  "purpose": "email_verification",
  "iat": 1893450000,
  "exp": 1893453600
}
~~~

Example transaction approval token needing content binding:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-4821",
  "aud": "https://payments.example/approve",
  "jti": "approval-91b4e2",
  "purpose": "payment_approval",
  "transaction_id": "txn-72831",
  "amount": 1250000,
  "currency": "VND",
  "iat": 1893450000,
  "exp": 1893450300
}
~~~

If a token approves a transaction, the server must verify that current transaction data matches what the user confirmed. Do not check only `transaction_id` if amount, recipient, or action type could change after token issuance.

Do not place unnecessary personal data or secrets inside JWTs. Payloads are readable when using JWS alone; signing does not encrypt content.

## 5. Safe Consumption Flow for One-Time Tokens

Basic workflow:

1. Receive the token at the exact endpoint dedicated to that purpose.
2. Validate size, format, and parse per profile.
3. Verify signature/MAC, algorithm allowlist, issuer, and audience.
4. Check `exp`, `nbf`, `purpose`, `subject`, transaction binding, and business conditions.
5. Extract `jti` from verified claims.
6. Execute an atomic consume operation: only one request transitions `jti` from unused to consumed.
7. Execute the business action tied to token consumption.
8. Commit consumption state and business result within a consistent transaction boundary.
9. Return the result; resending the token must be rejected or return the stored result per idempotency policy without executing the action again.

~~~mermaid
flowchart TD
    A["Receive one-time JWT"] --> B["Parse and verify signature"]
    B --> C{"Issuer, audience, exp, and purpose valid?"}
    C -- No --> X["Reject"]
    C -- Yes --> D["Read jti from verified claims"]
    D --> E["Atomic consume jti"]
    E --> F{"Token never consumed before?"}
    F -- No --> X
    F -- Yes --> G["Execute business action"]
    G --> H{"Action and consume commit successfully?"}
    H -- No --> I["Rollback or handle retry state per transaction policy"]
    H -- Yes --> J["Return result"]
~~~

Never mark a token as used based solely on an unverified `jti`. An attacker could send a forged token carrying a real token's `jti` to deliberately burn the genuine token prematurely. Always verify the signature and purpose/audience bindings before running the consume step.

## 6. Atomic Consume: Preventing Two Requests from Using the Same Token Concurrently

A naive read-then-write check is insufficient:

~~~text
if not isConsumed(jti):
    performAction()
    markConsumed(jti)
~~~

Two concurrent requests can both observe an unused state before either writes `consumed`. Both execute the action, leading to double redemption.

### Using a Unique Constraint or Compare-and-Set

One approach is creating a consumption table with a unique key:

~~~sql
CREATE TABLE consumed_jwt (
    issuer       VARCHAR(512) NOT NULL,
    jti          VARCHAR(256) NOT NULL,
    purpose      VARCHAR(64) NOT NULL,
    consumed_at  TIMESTAMP NOT NULL,
    expires_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (issuer, jti)
);
~~~

Within a transaction:

~~~sql
INSERT INTO consumed_jwt (issuer, jti, purpose, consumed_at, expires_at)
VALUES (:issuer, :jti, :purpose, CURRENT_TIMESTAMP, :expires_at);
~~~

If the insert succeeds, the request has won the right to consume the token. If a unique constraint violation occurs, the token was already consumed, and the request must be rejected or handled per idempotency policy.

Another option is an atomic compare-and-set or create-if-absent operation (such as `SET NX` in a key-value store with appropriate semantics). Ensure the operation is genuinely atomic across all relevant nodes/regions.

### Identifier Keys Should Be Namespaced

Do not use `jti` alone as a global key if multiple issuers or token types share the consumption store. A safe lookup key usually includes:

~~~text
replay_key = issuer + ":" + purpose + ":" + jti
~~~

Tenant or recipient can be added if required by the profile. Use the verified issuer and validated purpose; never rely on values from an unverified token to make trust decisions.

## 7. Coupling Consumption with Business Actions

A harder problem is what happens if the token was marked consumed yet the business action failed, or the action succeeded yet the server crashed before recording consumption.

### Consume First, Action Second

If the server commits `consumed` first and then executes the action in another system, the process might crash after consumption but before the action. The user cannot retry the token even though the action never occurred.

### Action First, Consume Second

If the action finishes first and then the server writes `consumed`, the process might crash in between. A re-sent request could execute the action a second time.

### Shared Transaction or Idempotent Operations

If consumption state and business actions reside in the same database, wrap both in a single transaction so both commit or roll back together.

If the action calls an external system:

- Record consumption state and an outbox command within the same transaction.
- A worker processes the outbox using a stable idempotency key.
- The downstream service must store and return the result for the same idempotency key rather than repeating side effects.
- Track `pending`, `completed`, and `failed` states to recover after crashes.

**Do not promise exactly-once solely because a token is one-time.** Distributed systems usually must combine atomic state, idempotency, and recovery to achieve effectively-once business outcomes.

## 8. Expiration and Cleanup of Replay State Data

Consumed records must be kept long enough to prevent valid tokens from being replayed. Retention must not be shorter than the period during which the token can still be accepted.

Typically:

- Retain consumed records at least until `exp` plus the verifier's clock-skew leeway.
- If multiple verifiers have different clock skews, use the largest bound permitted by policy.
- If a token can be accepted after `exp` under a specific grace rule, the record must remain throughout that grace window.
- Delete records only after the token is certain never to be accepted in any node/region.
- Use TTL as a cleanup mechanism, never instead of checking consumed status.

If a record is deleted before the token expires, the old token can be reused. If the replay state store loses data or becomes inconsistent, the one-time guarantee can also break.

For long-lived tokens or long-term anti-replay requirements, retaining audit/consumption records beyond normal TTLs may be needed for business or investigative purposes.

## 9. Reusable Access Tokens

OAuth access tokens are commonly bearer credentials. Clients can send the same token across many requests to authorized resource servers within the token's lifetime.

Example:

~~~http
GET /orders HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>

GET /orders/123 HTTP/1.1
Host: api.example
Authorization: Bearer <same-access-token>

GET /profile HTTP/1.1
Host: api.example
Authorization: Bearer <same-access-token>
~~~

These requests can all be valid if:

- The token is unexpired and signature/introspection succeeds.
- Issuer and audience match the resource server.
- Scopes/authorization suffice for each operation.
- The token has not been revoked or disabled per policy.
- Sender-constrained requirements, if any, are satisfied.

The resource server must not add `jti` to a consumed list after the first request for standard access tokens. Doing so turns a credential built for reuse into a single-use token and causes subsequent requests to fail.

### Access Token jti Remains Useful

`jti` can support:

- Log correlation and incident investigation.
- Identifying a specific token.
- Denylisting tokens when targeted revocation is needed.
- Detecting anomalous use of the same token from multiple locations.
- Integrating with session management or risk engines.

Yet `jti` does not mean the resource server should record used state on every request. Replay policy must match token type and protocol.

## 10. How Can Bearer Access Tokens Be Replayed?

Reusable does not mean safe against replay. A bearer token can be used by anyone holding the token value. If stolen, an attacker can resend the token to the intended audience while it remains valid.

Leakage sources can include:

- XSS or malware reading tokens from browser storage.
- Logs, traces, analytics, or error reports accidentally recording the `Authorization` header.
- URLs/query strings or referrers exposing tokens.
- Compromised clients/devices.
- Improperly protected proxies, servers, or data stores.
- Tokens copied from memory or backups.

Mitigation measures:

1. Short access token lifetimes aligned with risk.
2. Narrow audiences/resources and least-privilege scopes.
3. TLS for all transport.
4. Never log tokens or place them in URLs.
5. Have revocation/introspection or denylist mechanisms ready when needed.
6. Sender-constrained tokens via DPoP or mTLS for systems needing to reduce cross-client token abuse.
7. Anomaly detection and rate limiting per subject/client/resource.

Short lifetimes shrink the replay window but do not stop replay while the token remains valid. Audience and scope limit where/what actions the token can perform; they do not prove the current sender is the original client.

## 11. DPoP and mTLS: Reducing Replay of Stolen Bearer Tokens

### DPoP

DPoP (Demonstrating Proof of Possession) binds an access token to a client's public key. The client sends a DPoP proof JWT per request; the proof contains fields like:

- `htm`: HTTP method.
- `htu`: target HTTP URI per DPoP rules.
- `iat`: proof creation timestamp.
- `jti`: unique identifier of the proof.
- `ath`: hash of the access token when the proof is used at a resource server.
- `nonce` when required by the server.

The resource server checks proof signature, key binding to the access token, method/URI, time, and nonce per profile. To detect proof replay, the server must record seen `jti` values for an appropriate duration and reject duplicate proofs.

The access token remains reusable across multiple requests, but each request needs a fresh proof matching that request. Never reuse the same DPoP proof across multiple requests when policy requires unique `jti`.

DPoP does not automatically prevent XSS running in a browser from invoking proof-signing functions exposed by the app. It reduces the ability for someone stealing only the access token in another environment to use it independently.

### Mutual TLS-Bound Access Tokens

With mTLS-bound access tokens, the AS binds the token to a client certificate. The resource server checks whether the certificate on the TLS connection matches the thumbprint bound in the token.

An attacker holding only the access token string without the corresponding private key generally cannot use the token over another TLS connection. However:

- Private keys and certificates must be properly protected.
- If an attacker controls the client or can use the key, sender constraints do not eliminate all replays.
- Requests can still be repeated from a legitimate client; mTLS does not turn an access token into a one-time token.

### Comparison

| Mechanism | Can Token Span Multiple Requests? | Additional Proof | Replay to Detect |
| --- | --- | --- | --- |
| Bearer access token | Yes | None beyond the token | Stolen token can be replayed |
| DPoP-bound access token | Yes | Per-request proof signed by client's private key | Duplicate proof `jti`, mismatched method/URI/time/nonce |
| mTLS-bound access token | Yes | Client certificate/private key in TLS | Token used from client lacking key binding; repeated requests from valid client still require business policies |
| One-time JWT | No, after one successful consume | Server-side consumed state | Re-submission of consumed `jti`/nonce |

## 12. Distinguishing One-Time JWTs from Idempotency Keys

One-time tokens and idempotency keys often appear in the same API yet solve two different problems:

- One-time tokens govern credentials/permissions consumed at most once.
- Idempotency keys allow the same business request to be re-sent without creating duplicate side effects; the server can return the saved result.

Example: a client sends a one-time transaction approval token alongside an idempotency key. The server consumes the token and processes the transaction. If the response is lost, the client resends the same request:

- The server sees the token was already consumed.
- The server looks up the idempotency record.
- If request and subject match, the server can return the completed result without running the transaction again.
- If the token is paired with a different payload or different idempotency key, the server rejects.

An idempotency key is not authentication proof and does not replace JWT signatures. An attacker cannot gain authorization merely by knowing an idempotency key.

## 13. Refresh Tokens and Assertions Have Their Own Usage Rules

Do not lump all token types into one rule:

- **Access token:** typically reusable within its granted lifetime and scope.
- **Refresh token:** used to request new access tokens; with refresh token rotation, old tokens are invalidated upon successful exchange and reuse can signal compromise.
- **JWT bearer assertion:** in OAuth profiles like RFC 7523, assertions may be required to be accepted strictly once within a short lifetime; the AS can use `jti`/replay caches to reject seen assertions.
- **One-time action token:** password reset or transaction approval tokens must be consumed via application state.
- **DPoP proof:** proofs are created per request with `jti` for proof replay detection; the paired access token remains reusable.

Refresh token rotation is a usage policy for refresh credentials; it does not mean access tokens issued from refresh tokens can only run a single request.

## 14. Common Implementation Pitfalls

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| Thinking a JWT signature makes a token one-time | The same token can be verified multiple times | Store consume state and check atomically |
| Thinking merely having `jti` prevents replay | `jti` is only an identifier without a state check | Use `jti` as a key in a replay/consumption store |
| Marking an access token consumed after the first request | Subsequent valid requests are rejected | Distinguish reusable access tokens from one-time credentials |
| Using a one-time token across multiple endpoints/purposes | Token can be shifted to another context | Bind `aud`, `purpose`, `subject`, and `action` |
| Consuming `jti` before verifying signature | Forged tokens can burn real tokens' `jti` | Verify token before trusting `jti` and consuming |
| Checking unused then writing consumed in two separate ops | Two concurrent requests both succeed | Unique constraint, atomic `SET NX`, or compare-and-set |
| Retaining consumed records too briefly | Unexpired tokens can be replayed after record deletion | Keep records at least until `exp` + leeway/grace |
| Failing to namespace `jti` by issuer/purpose | Collisions or mixed state across token types | Use `issuer` + `purpose` + `jti` |
| Consuming without recovery when side effect fails | Token lost despite incomplete action | Shared transaction, outbox, and idempotency |
| Side effect finishes without recording consumed | Retries can execute action twice | Atomic transaction or idempotent downstream |
| Treating idempotency keys as credentials | Knowing a key could be mistaken for authorization | Authenticate token and subject independently |
| Using long-lived bearer access tokens without replay controls | Stolen tokens remain usable for long periods | Short lifetimes, narrow scopes/audiences, revocation, and sender constraints |
| Reusing a DPoP proof across multiple requests | Proofs can be replayed | Generate fresh proofs per request and check `jti`/nonce |
| Thinking mTLS turns access tokens into one-time tokens | Same legitimate client can still send multiple requests | Keep reusable policy and control replay at request/business layer |

## 15. Test Case Suite

Suppose a system has a password reset endpoint using one-time JWTs and an Orders API using reusable access tokens.

| Scenario | Expected Outcome |
| --- | --- |
| Valid one-time JWT, right purpose/audience, unconsumed | **Accept once** |
| Re-sending same one-time JWT after successful consumption | **Reject** |
| Two concurrent requests sending the same one-time JWT | Only one request consumes successfully |
| One-time JWT with invalid signature sharing a real token's `jti` | **Reject**, do not consume real `jti` |
| One-time JWT with valid signature but wrong purpose | **Reject** |
| One-time JWT with right purpose but wrong audience | **Reject** |
| Expired one-time JWT | **Reject** |
| One-time JWT used with transaction amount/recipient differing from confirmed details | **Reject** |
| Consumed record TTL expires before `exp` | Test must catch replayability; storage config must be fixed |
| Side effect fails inside shared transaction | Consume and side effect roll back or recover per policy |
| Response lost after side effect finishes; client retries with same idempotency key | Return stored result; do not execute side effect twice |
| Same idempotency key with different payload | **Reject conflict** |
| Valid reusable access token sent across multiple requests with matching audience/scopes | **Accept** each request |
| Expired or revoked reusable access token | **Reject** |
| Access token with valid signature but wrong audience | **Reject** |
| Stolen access token replayed as bearer token | May be accepted if valid; verify replay mitigations per threat model |
| DPoP access token used with fresh valid proof per request | **Accept** |
| Same DPoP proof `jti` replayed | **Reject proof replay** |
| DPoP proof with wrong `htm`/`htu` or `ath` | **Reject** |
| mTLS-bound token sent by client lacking matching certificate/key | **Reject** |
| Old refresh token reused after rotation | Apply reuse detection and revoke family per policy |

Concurrency tests must run simultaneously across multiple workers/nodes sharing the replay store. Sequential tests do not prove atomic consumption. For financial operations or critical data changes, also test crashes/retries at transaction boundaries.

## 16. Takeaways

- JWT does not dictate whether a token is one-time or reusable; semantics come from the token profile and protocol.
- One-time JWTs require `jti`/nonces plus server-side consumed state; signatures and `exp` do not automatically stop resends.
- Verify signature, issuer, audience, purpose, and lifetime before consuming.
- Consumption must be atomic so only one concurrent request succeeds; unique constraints or compare-and-set are common implementations.
- Couple consumption with business actions via shared transactions, outboxes, or idempotency to handle crashes/retries.
- Retain consumed records at least until the token can no longer be accepted.
- Standard access tokens are reusable across multiple requests within their granted lifetime and audience/scopes; never mark their `jti` consumed after the first request.
- Bearer access tokens can still be replayed if stolen; short lifetimes, narrow audiences, minimal scopes, revocation, DPoP, and mTLS mitigate this risk.
- DPoP proofs must be generated per request with replay detection applied to proofs; that does not turn the access token into a one-time token.
- Refresh token rotation, JWT assertion replay prevention, one-time action tokens, and idempotency keys have distinct semantics and must never be conflated.

### Standard References

- [RFC 7519 — JSON Web Token (JWT), Section 4.1.7](https://www.rfc-editor.org/rfc/rfc7519): `jti` claim and its use in preventing replay.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT bearer assertions and replay control.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token traits and risks of exposed tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to client certificates.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession, `jti`, nonces, and replay detection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens and refresh token rotation.
