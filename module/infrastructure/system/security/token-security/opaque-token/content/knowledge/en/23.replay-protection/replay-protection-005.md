# Nonces

> **Chapter:** Replay protection  
> **Lesson:** Nonce  
> **Context:** OAuth 2.0 using opaque access tokens; the Authorization Server (AS) issues tokens and the Resource Server (RS) can verify via introspection per RFC 7662. Anti-replay mechanisms must be added when the threat model requires proving the presenter of the credential or the freshness of a request.  
> **Objective:** Understand what a nonce is, distinguish nonces from `jti`, `iat`, PKCE, `state`, and ID Token nonces; know how to design challenge-response, DPoP nonces per RFC 9449, replay caches, expirations, AS/RS boundaries, and safely handle errors, retries, and multi-region setups.

## 1. What is a nonce?

A **nonce** is a value used in a protocol context to represent **freshness** or bind a message to a challenge. The name is often explained as *number used once*, yet **single-use versus multi-use semantics depend on the specific protocol**.

A challenge-response protocol might operate as follows:

```text
Server tạo nonce N, gửi cho client.
Client tạo thông điệp/proof gắn N, ký bằng khóa riêng.
Server xác minh proof, rằng N đúng và còn trong cửa sổ được chấp nhận.
Server áp dụng thêm quy tắc chống phát lại theo giao thức.
```

A nonce is useful because a signed proof or message **relates to a fresh challenge chosen by the server**; an attacker cannot easily take a proof prepared long beforehand and use it at an arbitrary later time.

However, **a nonce does not itself prove identity or access rights**. A random string in a header is not proof of key possession. It only has security value when **cryptographically bound** into a verified proof and checked in the right context.

For **ordinary opaque bearer access tokens**, RFC 6750 **does not require clients to send a nonce on every request**. If an attacker steals a still-valid bearer token, adding an arbitrary nonce at a gateway is insufficient to stop the attacker from re-presenting the token. To bind to the presenter, a proper sender-constrained protocol such as DPoP or mTLS must be used and the proof fully verified.

## 2. What is a replay attack?

A **replay attack** occurs when a previously used message, credential, or proof is copied and resent to achieve an unintended effect under the protocol.

Simple example:

```text
Lần 1:
  Client -> Orders API: "Authorization: Bearer T"
  RS chấp nhận T nếu còn active và đủ quyền.

Lần 2:
  Attacker -> Orders API: "Authorization: Bearer T"
  Nếu T là bearer token bị lộ và còn hiệu lực:
    RS có thể chấp nhận lần 2.
```

Three replay layers to distinguish:

| Type | What is replayed | Risk | Appropriate defense |
| --- | --- | --- | --- |
| **Bearer token replay** | Raw opaque access token | Anyone holding the token can impersonate the presenter | TLS, leak prevention, TTL, revocation, audience, sender-constrained tokens |
| **DPoP proof replay** | A JWT proof signed for a request | Proof can be resent to the same endpoint | `jti` replay detection, time window, nonce when required, key binding |
| **Business request replay/duplicate** | Payment/order-creation `POST` | Operation executes repeatedly, even when new proofs are valid | Idempotency key, transaction uniqueness, and business authorization |

A nonce only solves the **part of replay where the protocol places it**. It does not replace token validity, database transactions, or business idempotency.

## 3. Why do opaque token systems still need to understand nonces?

Opaque tokens have two properties that easily cause confusion:

- The token string is usually a **secret reference** containing no readable claims.
- The AS can manage token state and the RS can check `active` via introspection.

Those two properties **do not prevent bearer replay**. If an attacker has the exact raw opaque access token T, the AS may return `active:true` for T because the token is still valid; the RS does not automatically know who is presenting T.

```mermaid
flowchart LR
    C[OAuth Client giữ opaque token T] -->|Bearer T| RS[Orders Resource Server]
    A[Attacker sao chép T] -.->|Bearer T| RS
    RS -->|Introspect T| AS[Authorization Server]
    AS -->|active=true, aud, scope| RS
```

To reduce risk, **DPoP-bound opaque access tokens** can be used:

1. The client has an asymmetric key pair.
2. The AS binds the access token to the client's **public key thumbprint**.
3. The client presents the token **and a DPoP proof** signed with the private key per request.
4. The RS checks the proof, key binding, token hash, URI/method, time, and anti-replay rules.
5. When the RS needs server-controlled freshness, it additionally issues a **DPoP nonce**.

In this model, **the access token can still be opaque**; it is the **DPoP proof** that is a JWT signed per request. The proof's JWT format **does not turn the opaque access token into a JWT access token**.

## 4. Similar-looking names that are not equivalent

| Value | Issuer | Purpose | Is it a DPoP nonce? |
| --- | --- | --- | --- |
| **Server-provided DPoP nonce** | AS or RS | Limits proof freshness/lifetime and prevents pre-generation | **Yes** |
| **`jti` in DPoP proof** | Client | Unique identifier of **one proof**, helps block proof replay | **No** |
| **`iat` in DPoP proof** | Client | Proof creation timestamp; server evaluates time window | No |
| **`ath` in DPoP proof** | Client computes from access token | Binds proof to the presented access token | No |
| **OIDC ID Token `nonce`** | RP/client generated in authentication request | Binds ID Token to OIDC authentication session | **No** |
| **OAuth `state`** | Client/RP | Binds authorization response to request and prevents CSRF when applied properly | No |
| **PKCE `code_verifier`/`code_challenge`** | Client | Binds authorization code exchange to the initiating client | No |
| **Idempotency-Key** | Client per business API | Prevents duplicate payments/orders on retries | No |
| **Opaque access token** | AS | Credential to access RS; can be sender-constrained | No |

Do not name every random value `nonce` and share one storage mechanism. Each value has a different **meaning, issuer, receiver, lifetime, and verification method**.

## 5. Must a nonce always be single-use?

**No.** This is a particularly important point when studying RFC 9449.

In a custom challenge-response protocol, the server **may** require a nonce to be accepted strictly once, then mark it `consumed`. Yet RFC 9449 explicitly states that for a **DPoP server-provided nonce**, the client **may reuse the same nonce** across multiple proofs for a period of time; the server may also accept the same nonce multiple times.

Why is replay still prevented?

- Each DPoP proof must have its own **`jti`**.
- The server can store seen `jti` values within the accepted proof window to reject reused proofs.
- The nonce helps ensure proofs use a **sufficiently fresh server-issued challenge**, curbing proofs pre-generated too far in advance.
- `htm`, `htu`, signature, and `ath`/key binding stop proofs from being used against the wrong target or attached to another token.

```text
DPoP nonce N (server cấp) còn trong cửa sổ:
  Proof P1: nonce=N, jti=J1, signed -> có thể được chấp nhận.
  Proof P2: nonce=N, jti=J2, signed -> có thể được chấp nhận.
  Phát lại P1: nonce=N, jti=J1, signed -> từ chối nếu J1 đã được ghi nhận.

Sai:
  P1 thành công => đánh dấu N consumed toàn cục => mọi request hợp lệ sau đó dùng N bị chặn.
```

Single-use enforcement for **`jti`** is an effective measure, though storing state across replicas must be designed; RFC 9449 also discusses practical limitations when multiple servers do not share state. Do not document that "RFC 9449 mandates single-use nonces," because that misrepresents the standard.

## 6. What does a nonce contribute to DPoP?

DPoP uses a client-signed proof to prove key possession for an HTTP request. Conceptually, the proof contains:

```json
{
  "jti": "unique-proof-identifier",
  "htm": "GET",
  "htu": "https://api.example.com/orders/123",
  "iat": 1893492000,
  "nonce": "server-issued-nonce-if-required",
  "ath": "base64url-sha256-access-token"
}
```

This is an **illustrative payload**. A DPoP proof must be a JWT **properly signed per JOSE/JWK/algorithm** under RFC 9449, not plain JSON; `ath` uses the exact formula, not a literal string as in the example.

When the server requires a nonce, the proof must carry a `nonce` matching what the server issued. The server verifies:

1. Signature is valid using the public key in the proof header per DPoP rules.
2. `typ`, signing algorithm, and header/payload structure are valid.
3. `htm` matches the HTTP method.
4. `htu` matches the HTTP target URI per RFC 9449 rules.
5. `iat` and/or server time associated with the nonce fall within the acceptance window.
6. `jti` is sufficiently unique, with replay handled per policy.
7. `nonce` belongs to the server and is still valid if the server required one.
8. When an access token is present, `ath` is the Base64URL-encoded SHA-256 of the presented **access token value**.
9. The proof's public key matches **the key bound to the token**, such as `cnf.jkt` from introspection.

**A nonce does not replace the signature and does not replace key binding.** If an RS only checks that `nonce` matches without checking key binding, an attacker with a bearer token who copies the nonce could bypass a poorly designed mechanism.

## 7. Three protection property groups in DPoP

Think of it as:

| Group | Data | Question solved |
| --- | --- | --- |
| **Request target** | `htm` + `htu` | Was the proof created for this method/URI? |
| **Credential binding** | `ath` + public key / `cnf.jkt` | Is the proof for this token and signed by the token owner's key? |
| **Freshness and anti-replay** | `iat`, `nonce`, `jti` | Is the proof still fresh and has it already been used? |

No group is sufficient on its own. For example:

- Checking only `jti` without signature: an attacker can invent arbitrary new IDs.
- Checking only `iat` without recording `jti`: a signed proof can be resent repeatedly within the window.
- Checking only `nonce` without `jti`: a signed DPoP proof can still be replayed while the nonce remains valid.
- Checking only `ath` without audience/scope: the token gets used at the wrong RS or with wrong permissions.
- Checking only signature without `htu`/`htm`: a proof from another request gets reused.

Proper design means **verifying a set of conditions**, not hunting for a magic "anti-replay" header.

## 8. Nonce challenge flow issued by Authorization Server

Per RFC 9449, the AS **may** require DPoP proofs at the token endpoint to carry an AS-issued nonce. When the AS requires a nonce that the client did not send, the AS may return **HTTP 400** with `use_dpop_nonce` and the `DPoP-Nonce` header.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant NS as Nonce / Proof State

    C->>AS: POST /oauth/token + DPoP proof chưa có nonce
    AS->>NS: Nonce cần thiết?
    NS-->>AS: Cần challenge N1
    AS-->>C: HTTP 400 + error=use_dpop_nonce + DPoP-Nonce: N1
    C->>C: Lưu N1 của AS; tạo proof MỚI jti=J2, nonce=N1
    C->>AS: POST /oauth/token + proof ký mới
    AS->>AS: Verify signature, htm, htu, jti, nonce, iat, client/grant
    AS-->>C: OAuth response thành công nếu đủ điều kiện
```

Example response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: n-AS-opaque-random-example
Cache-Control: no-store

{"error":"use_dpop_nonce"}
```

The client **does not need to understand the nonce's contents**; the nonce is an opaque string to the client. It must create **a new DPoP proof** containing the received value and a new `jti` when retrying. Do not edit an already-signed JWT payload and resend the old signature.

The AS may also issue a fresh nonce inside a **successful response** via the `DPoP-Nonce` header. The client should use the new nonce for subsequent token requests to the AS until the AS provides another nonce.

There is no requirement that every DPoP request to every AS **must** use a nonce; it is a policy-driven mechanism under RFC 9449. When an AS **has required a nonce**, the client must not omit it to force the server to "downgrade" to a nonceless proof.

## 9. Nonce challenge flow issued by Resource Server

The RS may also require a nonce for DPoP proofs on resource requests. When missing a nonce, the RS uses **HTTP 401** with `WWW-Authenticate: DPoP` and `DPoP-Nonce`.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: n-RS-opaque-random-example
Cache-Control: no-store
```

The client receives the challenge and creates a freshly signed proof for **that HTTP request to the RS**:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <opaque-dpop-bound-access-token>
DPoP: <fresh-signed-proof-with-RS-nonce>
```

This is an illustrative request, not a full proof JWT. The `Authorization: DPoP` field is used when the token is issued under DPoP; do not equate it with the `Bearer` scheme of ordinary bearer tokens.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders API
    participant AS as Authorization Server

    C->>RS: GET /orders/123 + DPoP-bound T + proof thiếu nonce
    RS-->>C: 401 use_dpop_nonce + DPoP-Nonce: N-RS
    C->>C: Tạo proof mới, jti=J2, nonce=N-RS, ath=hash(T)
    C->>RS: GET /orders/123 + DPoP T + proof mới
    RS->>AS: Introspect opaque T nếu cần
    AS-->>RS: active=true, cnf.jkt, aud, scope, exp
    RS->>RS: Kiểm chữ ký, nonce, jti, ath, key binding và quyền
    RS-->>C: Dữ liệu Orders nếu tất cả hợp lệ
```

**AS nonces and RS nonces are two values issued independently by two parties.** An AS nonce must not be reused automatically at the Orders API; a nonce issued by the Orders API is not automatically valid at the AS token endpoint.

## 10. Storing nonces by issuer/receiver

A client may connect to multiple ASs and RSs:

```text
https://auth.example.com/token       -> nonce AS: N-AS-1
https://api.example.com/orders       -> nonce RS Orders: N-ORDERS-1
https://api.example.com/payments     -> nonce RS Payments: N-PAY-1
```

Do not write all of them into a single global `currentNonce` variable because a response from Payments could overwrite Orders' nonce, causing subsequent requests to use the wrong challenge.

Client design should store nonces per trusted **receiver/issuer context**, such as keyed by registered AS or origin and resource server group per contract. If an RS has multiple endpoints sharing one nonce policy, every URL path need not be a separate store; however, two untrusted issuers must never be mixed.

Safety points:

- Do not accept challenges from arbitrary attacker-controlled URLs to replace the main AS's nonce.
- Do not expose the DPoP private key while updating nonces.
- Nonces can be stored short-term on the client, yet are not client secrets or bearer tokens.
- Only read nonces from response headers of trusted parties per TLS/endpoint configuration.
- If multiple requests run in parallel and the server issues a new nonce, handle versioning/response ordering to avoid continually reverting to an older nonce.
- When switching issuers/environments, clear old nonce caches per policy.

**Do not embed nonces inside raw opaque access tokens** for the RS to read directly, unless it is an entirely different modeled token design. With DPoP, the nonce belongs to the **request proof**, while the key-bound access token is managed by the AS.

## 11. `jti` is the identifier of each individual DPoP proof

`jti` in a DPoP proof must have negligible collision probability within the context/usage window. RFC 9449 notes using at least **96 bits of appropriately encoded pseudorandom data** or a UUID version 4.

```javascript
import { randomBytes } from "node:crypto";

function newDpopProofId() {
  // 16 random bytes = 128 bit; đạt biên an toàn lớn hơn ví dụ 96 bit.
  return randomBytes(16).toString("base64url");
}
```

Each **new proof JWT** must have a fresh `jti`. A nonce may stay the same:

```text
N-RS vẫn hợp lệ:
  GET /orders/1 -> jti=J1, nonce=N-RS
  GET /orders/2 -> jti=J2, nonce=N-RS
  POST /orders  -> jti=J3, nonce=N-RS

Kẻ phát lại proof J2 lần nữa:
  -> RS có thể phát hiện J2 đã được sử dụng.
```

Do not generate `jti` solely from a timestamp, user ID, or a counter that resets after restarts without an equivalent uniqueness guarantee. Never reuse `jti` across proofs just because they share one nonce.

`jti` contains no secrets and must not be used as an access token. It remains sensitive data for traffic correlation; if stored, use a fingerprint/hash or a key that avoids disclosing unnecessary details.

## 12. How nonces prevent proof pre-generation

An attacker controlling a client/runtime or able to extract pre-signed proofs might try to generate proofs at time T0 for use far in the future at T1. If the server only trusts client-chosen `iat` without a suitable time mechanism, pre-generated proofs become a risk.

When using **server-provided nonces**:

1. The server only issues nonces valid for a current window.
2. Clients must obtain a recent nonce to sign accepted proofs.
3. Proofs signed before the new nonce was issued cannot contain the unpredictable new nonce.
4. The server rotates nonces per policy and rejects proofs using overly old nonces.

```text
T0: Attacker ký 100 proof chứa iat tương lai, không biết nonce N-future.
T1: RS yêu cầu nonce N-future vừa được cấp.
T1: Những proof cũ thiếu N-future -> bị từ chối.
```

**A nonce does not create liveness proof if the server only checks a predictable string**. Nonces must be unpredictable and bound to time/receiver. Proof signatures must still be valid and linked to token/key.

Even so, if an attacker still controls **the private key and runtime at T1**, they can sign fresh proofs containing the valid nonce. Nonces defend against one form of pre-generation/replay; they cannot protect a system whose entire signing key is compromised.

## 13. Generating nonces with a CSPRNG

For server-issued random nonces, use a **cryptographically secure random number generator (CSPRNG)**.

Node.js example:

```javascript
import { randomBytes } from "node:crypto";

function createOpaqueNonce() {
  return randomBytes(24).toString("base64url"); // 192 random bits.
}
```

The 24-byte length here is a **design choice** for high entropy, not a requirement that every OAuth nonce be exactly 24 bytes. RFC 9449 requires DPoP nonces to be **unpredictable**; the standard does not mandate using this exact Node function.

Avoid values like:

```text
BAD: nonce = "12345"
BAD: nonce = currentTimestamp.toString()
BAD: nonce = userId + ":" + minute
BAD: nonce = Math.random().toString()
BAD: nonce = sequentialDatabaseId
BAD: nonce = publicHash(clientId)
```

A timestamp can help manage expiration if placed **inside an authenticated value**, yet a standalone timestamp is **predictable** and insufficient as a secret nonce. Hashing a public value does not create entropy.

### Do not mix nonces with token secrets

Nonces generally do not need to be kept secret from the client receiving the challenge. Bearer tokens **must be protected as credentials**; a nonce is not a credential for calling APIs.

However, a nonce may relate to a session/receiver and leak metadata if designed to embed clear user IDs/tenants/timestamps. Keep values opaque to clients and avoid embedding private data in nonces unnecessarily.

## 14. Stateful nonces vs stateless authenticated nonces

Two design families:

| Approach | Issuance and verification | Pros | Limitations |
| --- | --- | --- | --- |
| **Stateful random nonce** | Generated randomly, stored with expiry, receiver/scope; client presents back | Clear management and revocation | Requires storage/distributed cache |
| **Authenticated data-bearing nonce** | Encodes version/time/context/random + MAC/AEAD, server verifies without separate record | Reduces nonce state lookups | Without storing `jti`/consumed state, **does not** automatically detect proof replay |
| **Dedicated one-time challenge nonce** | State has `consumed_at`, only one response accepted | Fits protocols genuinely requiring one-time use | Easily collides on concurrent requests; must not be wrongly forced onto DPoP |
| **Windowed DPoP nonce** | Server issues fresh nonce per policy, allows multiple proofs using the same nonce | Fits RFC 9449, reduces challenge count | Still requires checking `jti` and lifetime/proof constraints |

**A stateless nonce with a valid MAC does not prevent replaying the nonce itself**. An attacker can send the same string multiple times while the nonce remains valid. Proof protection still requires signature, request context, timestamps, and `jti` replay detection per policy.

With DPoP, the server **does not need to mark a nonce consumed after one request**. To prevent resending the **same proof**, record seen `jti` values within the window; that is separate state.

## 15. Designing tables for nonces and replay markers

An **illustrative** PostgreSQL model:

```sql
CREATE TABLE dpop_nonce_windows (
  nonce_hash     BYTEA PRIMARY KEY,
  receiver_id    TEXT NOT NULL,
  issued_at      TIMESTAMPTZ NOT NULL,
  expires_at     TIMESTAMPTZ NOT NULL,
  key_version    SMALLINT NULL,
  CHECK (expires_at > issued_at)
);

CREATE INDEX dpop_nonce_expiry_idx
  ON dpop_nonce_windows (expires_at);

CREATE TABLE dpop_seen_proofs (
  receiver_id      TEXT NOT NULL,
  proof_key_jkt    TEXT NOT NULL,
  jti_hash         BYTEA NOT NULL,
  accepted_at      TIMESTAMPTZ NOT NULL,
  expires_at       TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (receiver_id, proof_key_jkt, jti_hash)
);

CREATE INDEX dpop_seen_proofs_expiry_idx
  ON dpop_seen_proofs (expires_at);
```

This is a learning schema, not a mandatory RFC schema. Production can choose Redis, a KV store with atomic insert/TTL, or another distributed mechanism. If the same receiver accepts proofs across multiple hosts/pods, **replay state must be shared and updated atomically** within the defined protection scope.

Values like `nonce_hash` or `jti_hash` are not bearer tokens; hashing limits storing client-submitted strings. Hashing should have domain separation; if using HMAC, protect the key.

### Key data distinctions

- **Nonce windows:** answers "is the nonce issued by this receiver still accepted?".
- **Seen proofs:** answers "has a proof with this `jti` in this key/context already been used?".
- **Access-token introspection:** answers "is the opaque token active, with matching audience, scope, and binding?".
- **Business idempotency state:** answers "has the payment/order with this idempotency key already executed?".

Do not collapse four questions into one `valid=true` flag and skip permission checks.

## 16. Atomic replay cache: blocking two concurrent requests

If the RS only does:

```text
GET seen(J1) -> false
GET seen(J1) -> false (replica khác)
SET seen(J1) = true
SET seen(J1) = true
=> cả hai request cùng được chấp nhận (race).
```

The system needs an **atomic first-writer-wins** operation, such as an `INSERT ... ON CONFLICT DO NOTHING` with a unique constraint:

```sql
INSERT INTO dpop_seen_proofs (
  receiver_id,
  proof_key_jkt,
  jti_hash,
  accepted_at,
  expires_at
) VALUES (
  :receiver_id,
  :proof_key_jkt,
  :jti_hash,
  :now_utc,
  :replay_record_expiry
)
ON CONFLICT DO NOTHING
RETURNING jti_hash;
```

Explanation:

- Row returned: this request was the first to record the marker within the uniqueness scope.
- No row returned: marker already exists, so **reject duplicate proof**.
- Unique constraint guarantees only one transaction wins even across multiple replicas.
- Before inserting, the server must verify the proof qualifies: signature, method/URI, freshness, nonce if required, key binding, and schema.
- **Never delete the old marker and retry the insert thinking it was a cache error.**

The marker's `expires_at` must last **at least until the proof can no longer be accepted by the server**, including allowed windows and clock skew. If cleanup removes the marker early while the proof is still inside the window, an attacker can replay after the marker disappears.

If using Redis, the equivalent operation must be **`SET key value NX EX...`** with a properly computed TTL. Do not use separate `GET` then `SET` commands.

### What if the replay store has an outage?

Never automatically "allow" due to inability to record a marker if security policy requires single-use proofs. Return an infrastructure/temporary disruption error or apply a defined safe mode. Falling back to a local replay cache inside each pod can break cluster-wide anti-replay guarantees.

## 17. Calculating nonce lifetime and `jti` retention

There are at least two time windows:

1. **Nonce acceptance window:** the server still accepts a nonce it issued.
2. **Proof validity window:** a DPoP proof can still be accepted based on `iat` or server time tracked via the nonce.

Illustrative policy example:

```text
Nonce N1: accepted from 10:00:00 until 10:05:00.
Proof creation window: 30 seconds + bounded skew.
Seen jti J1: retained at least through the last instant
             that J1 could still be accepted.
```

There is no single standard lifetime applicable to all implementations. The **5 minutes, 30 seconds** figures above are discussion examples, not lifetimes mandated by RFC 9449.

Ensure:

- When a nonce expires, proofs relying solely on that nonce do not become valid again.
- A proof marked seen is not re-accepted during **any** window where it remains valid.
- If the server allows clock skew, replay marker retention includes that skew margin.
- A slow cleanup job must not make expired nonces valid; the server must check `now < expires_at`.
- If AS/RS changes time-window policies, ensure existing markers are not purged earlier than the actual window.
- Do not reset nonce expiration to "5 minutes from the client's last use" if the policy is absolute expiry.

Document acceptance intervals, replay cache TTLs, clock tolerance, and canonical time sources explicitly in implementation contracts.

## 18. Should the server issue a nonce before or after token verification?

A server may need to challenge a client that does not yet have a nonce. However, **issuing a nonce does not mean granting authorization**.

Example:

```text
Request #1: thiếu nonce
  -> 401 challenge chứa nonce N-RS.

Request #2: proof mới, nonce=N-RS
  -> RS vẫn phải:
      verify signature/jti/htu/htm/ath/key binding
      introspect access token (nếu opaque)
      kiểm active/issuer/aud/scope/exp/nbf
      kiểm tenant/owner/ACL.
```

The AS is similar: when a client retries the token endpoint after a challenge, it must still verify grant, client authentication, refresh token validity, code replay, scope/resource, and sender binding.

If nonce-issuing endpoints are public, prevent abuse:

- Appropriate rate limiting/throttling by identity, source, and context.
- Do not issue nonces containing clear user IDs/sessions/PII.
- Limit nonce sizes and request inputs.
- Prevent attackers from using challenges to create millions of unpurged expired records.
- Do not allow nonces from other tenants/issuers to be accepted.
- Do not let clients choose nonces not issued by the server.

However, **do not enforce a rule "must authenticate bearer token before issuing a nonce"** if doing so creates an impossible chicken-and-egg loop for clients trying to fetch a nonce to send a proof. Separate **challenge issuance** from **authorization decision**.

## 19. A DPoP proof of an opaque access token at the Resource Server

Suppose the Orders API receives:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <opaque-access-token-T>
DPoP: <signed-proof-JWT-P>
```

The RS checks opaque token T via the AS using introspection:

```json
{
  "active": true,
  "client_id": "storefront-bff",
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "token_type": "DPoP",
  "exp": 1893495600,
  "cnf": {
    "jkt": "example-jwk-thumbprint"
  }
}
```

The response is an **illustrative contract**. `cnf.jkt` is confirmation metadata that introspection may return under a DPoP/RFC 9449 profile; it is not a required field in every RFC 7662 response. If the RS **mandates sender binding** and the AS omits key-binding data, the RS must **fail closed** per its contract.

Then the RS must:

1. Check token active, time, issuer per trust config, and Orders audience.
2. Check scope `orders:read` and owner/tenant permissions.
3. Check the proof JWT has a valid signature, appropriate alg/typ/JWK.
4. Check the proof's public key thumbprint **matches `cnf.jkt`**.
5. Check `ath` matches the hash of **the raw opaque access token T value**.
6. Check `htm=GET`, `htu` matches the request URL per RFC 9449 rules.
7. Check `iat`/nonce are recent and `jti` has not been used within the acceptance context.
8. Only after all conditions succeed should the handler execute.

**The RS must not blindly trust a `cnf` field sent by the client in the request**. It must come from the token or a suitably trusted AS. The proof JWT itself contains the client's public key; an attacker can self-sign a proof with another key, so the binding must be matched against the access token.

## 20. RS pseudocode: checking nonce, replay, and token binding

The code example below intentionally separates JOSE verification from replay logic to avoid illustrating a fake "verify" function that might be copied straight into production.

```javascript
const EXPECTED_AUDIENCE = "https://api.example.com/orders";

async function authorizeDpopOrdersRequest(req, deps) {
  const rawAccessToken = deps.extractDpopAccessToken(req);
  const rawProofJwt = deps.extractDpopProofHeader(req);

  if (!rawAccessToken || !rawProofJwt) {
    return { allowed: false, status: 401, error: "invalid_token" };
  }

  // 1. Adapter trả về introspection đã xác minh qua AS tin cậy.
  //    Lỗi mạng/credential RS sai phải throw lỗi hạ tầng, không fail open.
  const info = await deps.introspectAccessToken(rawAccessToken);
  if (
    info?.active !== true ||
    !deps.tokenAudienceMatches(info.aud, EXPECTED_AUDIENCE) ||
    !deps.tokenTimeIsValid(info) ||
    info.token_type !== "DPoP" ||
    typeof info.cnf?.jkt !== "string"
  ) {
    return { allowed: false, status: 401, error: "invalid_token" };
  }

  // 2. Thư viện JOSE/DPoP đã được kiểm toán xác minh signature,
  //    typ, alg, JWK, htm, htu, iat, ath và trả thumbprint.
  const proof = await deps.verifyDpopProofWithVettedLibrary({
    proofJwt: rawProofJwt,
    request: req,
    accessToken: rawAccessToken
  });

  if (proof.jwkThumbprint !== info.cnf.jkt) {
    return { allowed: false, status: 401, error: "invalid_dpop_proof" };
  }

  // 3. Nonce đúng receiver, chưa hết hạn nếu RS yêu cầu.
  if (deps.nonceRequiredFor(req)) {
    if (!(await deps.isRecentNonceFromThisRS(proof.nonce))) {
      return await deps.newDpopNonceChallenge(req);
    }
  }

  // 4. Chỉ nhận một lần theo receiver/key/jti. Hàm này PHẢI ATOMIC
  //    trên mọi replica và giữ marker hết cửa sổ proof có thể hợp lệ.
  const firstUse = await deps.proofReplayStore.tryInsertOnce({
    receiverId: deps.receiverId,
    proofKeyJkt: proof.jwkThumbprint,
    jti: proof.jti,
    acceptedAt: deps.now(),
    expiresAt: deps.endOfProofAcceptanceWindow(proof)
  });

  if (!firstUse) {
    return { allowed: false, status: 401, error: "invalid_dpop_proof" };
  }

  if (!deps.scopeAllows(info.scope, "orders:read")) {
    return { allowed: false, status: 403, error: "insufficient_scope" };
  }

  // Handler phải kiểm owner/tenant/ACL với đơn hàng thực tế.
  return { allowed: true, subject: info.sub ?? null };
}
```

Limitations to read before applying:

- This is **pseudocode**, not complete middleware; `deps.verifyDpopProofWithVettedLibrary` and the adapters are components you must implement or choose from vetted libraries.
- DPoP proof verification must **prevent algorithm confusion** and properly handle `htu` behind reverse proxies; never parse a JWT yourself and trust its payload.
- `newDpopNonceChallenge` must construct an RFC 9449 response with `WWW-Authenticate: DPoP error="use_dpop_nonce"` and `DPoP-Nonce` at the RS.
- If the replay store cannot write due to an outage, **never** allow the request as if `firstUse=true`.
- Grant/scope/owner/tenant must be verified per policy; the example does not enforce service-specific checks.
- Avoid logging raw proofs or raw access tokens in diagnostics.

## 21. AS and RS have separate replay stores

The AS checks DPoP at the **token endpoint**; the RS checks DPoP at the **protected resource endpoint**. Nonce and replay state must be separated by **receiver**.

```text
AS https://auth.example.com
  nonce window: N-AS-v3
  seen jti:     proof IDs dùng tại token endpoint

RS Orders https://api.example.com/orders
  nonce window: N-ORD-v7
  seen jti:     proof IDs dùng tại Orders

RS Payments https://api.example.com/payments
  nonce window: N-PAY-v2
  seen jti:     proof IDs dùng tại Payments
```

Do not let a `nonce` issued by Payments pass the nonce check of Orders. If services share an ingress/gateway, configure clear **logical receiver** boundaries so tokens/grants and proofs are never accepted for the wrong audience.

They can share storage technology while **separating namespaces and access permissions**. An RS should not be permitted to alter the nonce window of the AS token endpoint without a protected architectural reason.

### Is a shared store always mandatory?

For strict single-use replay detection on a logical RS running multiple replicas, replicas need **shared state/a linearization point** or an equivalent mechanism. Otherwise, the same proof could be accepted on two different instances.

RFC 9449 acknowledges that in practice not every deployment maintains shared state for `jti`. Systems must evaluate trade-offs and alternative defenses (short proof lifetimes, nonces, rate limiting, sender binding, blast-radius reduction), and **must not claim strict replay prevention** if state is insufficiently consistent.

## 22. Nonce and clocks: handling `iat`, skew, and expiry

Client-claimed `iat` in a proof can be wrong due to skewed clocks or attacker control. The server must bound proof lifetime per policy.

Example:

```text
RS now: 10:00:00 UTC
Proof iat: 09:59:50 UTC
Allowed lifetime: 60 seconds
=> Có thể nằm trong cửa sổ nếu các điều kiện khác đạt.

Proof iat: 09:30:00 UTC
=> Từ chối vì quá cũ.

Proof iat: 10:30:00 UTC
=> Từ chối vì tương lai quá xa theo policy.
```

DPoP nonces can reduce reliance on client clocks: the server uses the **time bound to its issued nonce** to bound proof validity, instead of trusting `iat` alone. This is a major reason for server-provided nonces.

Ensure:

- AS/RS use reliable server time sources, monitoring NTP and time drift.
- Never accept arbitrarily far-future `iat` values simply because the proof has a signature.
- Nonces are never created from predictable, unauthenticated timestamps.
- When a server clock steps backward, nonces/replay markers must not inadvertently have their validity extended.
- Negative cases for missing/wrong-type/too-old/future `iat` must be tested.

Do not treat `iat`, `nbf`, and `exp` of an opaque token as the same kind of field. Proof `iat` describes proof creation; token `nbf`/`exp` describe token validity; nonces have their **own** window.

## 23. Nonces through gateways, load balancers, and reverse proxies

When a server sits behind a proxy, `htu` in a DPoP proof is the **public-facing target URI** per RFC. If the backend checks the internal URL instead of the URI signed by the client, it may falsely reject:

```text
Client ký:
  htu = https://api.example.com/orders/123

Backend thực nhận:
  http://orders-service.namespace.svc:8080/orders/123

Nếu backend so đúng chuỗi internal URL:
  -> mismatch dù client hợp lệ.
```

The fix is not **skipping `htu` validation**. There must be a trustworthy canonical URI reconstruction:

- Gateway sets origin metadata (scheme/host) along an authenticated path.
- Strips/overwrites `Forwarded`/`X-Forwarded-*` headers sent by Internet clients.
- Backend configures trust strictly for authorized proxies.
- Compares URIs using RFC 9449 normalization rules, **never** substring/prefix matching.
- Binds replay state to an explicit logical receiver.
- Disallows public backend paths that bypass the gateway and skip proof validation.

**DPoP `htu` does not include query/fragment** per RFC 9449. Therefore, if requests differ mainly in query parameters or body, a DPoP proof does not itself protect all business data; TLS, authorization, and application-layer idempotency/validation remain necessary.

## 24. Nonces and HTTP retries: handling challenges properly

A nonce challenge adds a round-trip. A client may need to retry when receiving `use_dpop_nonce`, yet must do so conditionally:

1. Confirm the response came from a **trusted configured AS/RS**.
2. Read `DPoP-Nonce` from the appropriate response.
3. Update the nonce cache **for the exact receiver**.
4. Generate a **fresh proof JWT** with the new nonce, new `jti`, and matching time/URI/method.
5. Retry within a **bound** rather than looping infinitely.
6. For business requests with side effects, consider **idempotency** if the request could already have been processed.

### Do not reuse old JWT proofs

```text
Sai:
  P1 = JWT đã ký với nonce cũ
  nhận 401 use_dpop_nonce
  đổi một field của JSON payload nhưng giữ chữ ký cũ
  gửi lại P1

Đúng:
  nhận nonce N2
  tạo payload mới, jti J2
  ký lại toàn bộ proof bằng private key đúng
  gửi request với proof mới
```

### DPoP retries differ from refresh token retries

A DPoP challenge for a missing nonce is typically emitted **before the request is processed successfully** per contract. However, do not generalize this into "every `POST /token` can be retried infinitely and safely."

If **refresh token rotation** already committed and the response was lost due to a timeout, re-sending the same refresh token can trigger reuse detection. Clients must distinguish **structured challenges** from **timeouts/unknown outcomes**.

## 25. Replay cache and fault tolerance

An RS may place its replay cache in shared Redis or a database. The system must handle:

| Scenario | Risk | Expected behavior |
| --- | --- | --- |
| Atomic insert succeeds | Fresh proof is marked used | Proceed to authorization if all other conditions pass |
| Insert sees duplicate key | Proof may be a replay | Reject proof |
| Store timeout | Unknown whether proof was recorded | Fail closed or handle safely per policy; never default to allow |
| RS replicas do not share store | Same proof can be accepted on two pods | Unify state/receiver or explicitly disclose limitation |
| Marker TTL too short | Old proof reused while still within acceptance | Increase retention to cover proof window |
| Marker TTL too long | Consumes capacity, risk of denial-of-service | Bound `jti` length, quotas, proper cleanup |
| Old nonce window lost on restart | Requests using old N are rejected | Challenge with new nonce and bounded retry |
| Cache data restore rollback | Previously used `jti` forgotten | Do not claim strict single-use; reconcile/invalidate or block cohort |
| Multi-region split-brain | Two regions both treat proof as unseen | Fencing/writer or appropriate consistency |
| Redis evicts due to memory pressure | Seen marker deleted early | Monitor and choose storage modes that preserve guarantees |

**DoS via replay state** is also an issue. An attacker could send countless proofs with long `jti` strings to fill the cache. RFC 9449 mentions bounding `jti` sizes or storing hashes. Servers also need rate limiting and schema checks before creating records.

Do not use raw bearer tokens as cache keys visible in logs or dashboards. HMAC fingerprints for tokens and context-scoped proof identifiers with short retention may be used.

## 26. Nonces and revocation/expiry of opaque tokens

Suppose an attacker holds an old valid DPoP proof and opaque access token T:

```text
Token T:
  active tại 10:00
  aud = Orders
  exp = 10:15

DPoP nonce N:
  có thể dùng tới 10:05

10:03 AS revoke T.
10:04 client có thể tạo proof mới với nonce N còn hạn.
```

**A valid proof with an unexpired nonce does not reactivate access token T.** The RS must check T via introspection/cache per policy and reject when inactive. Conversely, an active right-audience token T must not skip DPoP proof verification if the token requires sender binding.

Independent lifetimes:

- **Nonce expiry:** challenge/proof condition.
- **`jti` retention:** prevents the same proof within the accepted interval.
- **Token `exp`/`nbf`:** access token time conditions.
- **Grant/family revocation:** authorization state at the AS.
- **RS introspection cache TTL:** latency for reflecting token status updates from the AS.

A system can have a **fresh nonce with a revoked token**, or an **active token with an old proof nonce**. Both cases must be handled by their own policies without failing open.

## 27. Nonce differs from OIDC ID Token nonce

In OpenID Connect (OIDC), the client/Relying Party may send a `nonce` parameter in the **authentication request**. Upon receiving the ID Token, the RP must verify the `nonce` claim per OIDC rules to bind the ID Token to the initiated request/session.

This is **not a DPoP nonce**:

```text
OIDC:
  RP tạo nonce N-Login.
  RP gửi N-Login trong authentication request.
  ID Token trả về có nonce N-Login.
  RP kiểm login response với phiên đã khởi tạo.

DPoP:
  AS hoặc RS cấp nonce N-DPoP.
  Client tạo DPoP proof có claim nonce N-DPoP.
  Server kiểm proof, key, htm, htu, jti, iat/nonce và token binding.
```

Do not use an ID Token nonce as a DPoP nonce at an RS. Do not use the `DPoP-Nonce` header as a substitute for `state`/`nonce` checks in OIDC flows.

### Nonce differs from OAuth `state` and PKCE

- **`state`** links an authorization response to the client's request and is used in CSRF defense per the OAuth model.
- **PKCE** binds an authorization code to the client's `code_verifier`, mitigating certain authorization-code interception attacks.
- **DPoP nonce** binds a request proof to a fresh server challenge, helping prevent pre-generation.

An application may need **`state`, PKCE, OIDC nonce, and DPoP nonce** depending on deployed protocols. They do not replace one another.

## 28. Does a nonce prevent double payments or duplicate orders?

Not automatically. A client can generate **two different valid DPoP proofs** for the exact same payment command:

```text
POST /payments, amount=100, proof P1, jti=J1 -> hợp lệ.
POST /payments, amount=100, proof P2, jti=J2 -> cũng hợp lệ.
```

The nonce/replay cache does not know whether those two requests share the same **payment intent**. To prevent double charges, the Payments API needs dedicated measures:

- **Idempotency-Key** bound to the business operation.
- Unique constraint/atomic transaction on the ledger/payment record.
- Binding the idempotency key to user/tenant/merchant/body hash per policy.
- Never re-executing an already-committed transaction when the client retries.
- Comprehensive auditing of pending/success/failure payment states.

Do not use DPoP `jti` as an **idempotency key** because clients must generate a fresh `jti` for each new proof. Proof uniqueness does not carry the same semantics as business-request uniqueness.

**Credential replay protection and transaction idempotency are two complementary, non-interchangeable layers.**

## 29. Common nonce implementation mistakes

| Mistake | Why it is wrong | Proper design |
| --- | --- | --- |
| Treating DPoP nonces as strictly single-use | RFC 9449 allows one nonce across multiple proofs within a window | Check recent nonce, use `jti` to detect proof replay |
| Nonce only, no signature verification | Attacker can just copy the nonce | Verify signature and key binding |
| Checking only `iat`, skipping `jti` | Proofs can be replayed within the window | Use atomic replay markers when strict replay protection is required |
| Generating nonces from timestamp/`Math.random` | Predictable or insufficient entropy | Use CSPRNG or authenticated nonces with adequate entropy |
| Using AS nonce at RS | Different issuer and context | Separate AS/RS nonces |
| Client edits JWT payload keeping signature | Signature becomes invalid | Sign fresh proof with fresh `jti` |
| Taking `htu` from arbitrary client-supplied header | URI can be spoofed to bypass checks | Trust configured proxy metadata, normalize properly |
| Comparing URIs with substring/prefix | Proofs for other endpoints accepted | Verify standard method and target URI |
| Skipping `ath` or `cnf.jkt` | Proof might not bind to the right token | Verify token hash and public-key binding |
| Local per-pod replay cache only | Same proof passes across two pods | Shared atomic state or equivalent design |
| Purging `jti` earlier than proof validity | Reopens replay window | Marker TTL sufficiently long |
| Allowing requests when store outages occur | Loses replay protection guarantees | Fail closed per policy |
| Using a nonce as an access token | Nonce proves no permissions | Tokens must be AS-issued and RS-verified |
| Assuming DPoP protects the entire body | `htu` excludes query/body | TLS, validation, business idempotency |
| Treating DPoP as client authentication | DPoP proves key possession, not full client auth | Use proper registered client authentication |
| Treating OIDC `nonce` as DPoP nonce | Two protocols with different trust boundaries | Separate namespaces/verification |
| Revoking token yet accepting due to fresh nonce | Two independent conditions | Verify active token and proof simultaneously |
| Retrying refresh token after timeout with unknown commit | Can trigger rotation reuse detection | Handle unknown outcomes separately |
| Server issuing overly long nonces in responses/logs | Increases DoS/privacy risk | Bound length, avoid logging raw secrets/proofs |

## 30. Complete scenario: Orders API with opaque DPoP-bound token

Suppose:

```text
AS issuer:        https://auth.example.com
RS:               https://api.example.com/orders
Client:           storefront-bff
Token T:          opaque, token_type=DPoP
Audience:         Orders API
Scope:            orders:read
Binding:          cnf.jkt = thumbprint(key K)
RS nonce window:  N-Orders-7
Proof JTI store:  shared across Orders replicas
```

### Step 1 — AS issues token

The client uses a valid grant and proves possession of key K with a DPoP proof. The AS evaluates client/grant/resource per policy and issues opaque access token T bound to K's `cnf.jkt`. If the AS requires a nonce at the token endpoint, it issues **N-AS**, not N-Orders.

### Step 2 — Client calls Orders

Client sends:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <T>
DPoP: <signed-proof-with-jti-J1-and-maybe-nonce>
```

### Step 3 — RS issues challenge

If Orders requires a nonce and the proof lacks one or has an expired one, the RS returns `401 use_dpop_nonce` with `DPoP-Nonce: N-Orders-7`. The client creates a fresh proof with `jti=J2`, nonce N-Orders-7, and retries.

### Step 4 — RS verifies

The RS introspects T via the AS and receives token metadata, including `active`, `aud`, `scope`, `exp`, and `cnf.jkt` per the DPoP contract. The RS checks the proof:

- Signature from key K.
- `htm=GET`, `htu=https://api.example.com/orders/123`.
- `ath` matches T.
- `jti=J2` unseen in context.
- `nonce=N-Orders-7` still accepted.
- Orders audience, scope, timestamps, and owner/tenant valid.

### Step 5 — Proof replay

An attacker resends **the exact proof J2**. Orders looks up replay marker J2 and rejects it as already seen. If the attacker only holds token T and an old proof without key K to create fresh proofs, the risk of presenting a plain stolen bearer credential drops substantially.

### Step 6 — Another request using the same nonce

The legitimate client sends `GET /orders/124` with **a fresh proof J3** yet the same still-valid nonce N-Orders-7. The RS **may** accept per RFC 9449 if all conditions hold. It must not reject solely because N-Orders-7 appeared in prior proof J2.

### Step 7 — AS revokes T

The AS revokes T; the RS stops accepting it once the new status is observed per cache policy. Even with a valid proof J4 and fresh nonce, inactive token T is rejected.

| Scenario | Expectation |
| --- | --- |
| T active, fresh J2, valid nonce, valid binding | Passes token/proof verification, then checks permissions |
| Exact proof J2 replayed | Rejected if strict `jti` check |
| Fresh proof J3, same unexpired nonce | May be accepted |
| Proof using AS nonce at Orders | Rejected/challenged for Orders nonce |
| Proof signed with key differing from `cnf.jkt` | Rejected |
| `ath` mismatches T | Rejected |
| Token T revoked, fresh proof valid | Access token rejected |
| Different query/body while proof `htm`/`htu` still match | DPoP does not guarantee idempotency; check permissions and business logic |
| Replay state Redis outage | Must not auto-allow if policy demands strict replay |

## 31. Test matrix for nonces and replay protection

| Test case | Expected result |
| --- | --- |
| Generate 100,000 nonces with CSPRNG | Does not use timestamp/`Math.random`; verifies format and validity |
| Client-invented nonce never issued by AS/RS | Rejected when nonce is required |
| Right-receiver nonce already expired | Rejected/challenged for new nonce |
| AS nonce used at RS | Rejected |
| Payments nonce used at Orders | Rejected |
| Nonce N used for proof J1, then distinct J2 | May be accepted within DPoP window |
| Proof J1 resent verbatim | Rejected when replay detection is strict |
| Duplicate JTI across two concurrent requests to two replicas | Only one atomic insert wins |
| Replay store returns timeout | Must not let request through when policy demands seen markers |
| Replay store early eviction | Test detects TTL fails guarantee |
| Extremely long JTI string | Validation/size limit or hashed storage prevents DoS |
| `iat` too old | Rejected |
| Future `iat` past skew | Rejected |
| Client clock skew while server nonce valid | Handled per defined nonce/time policy |
| Invalid DPoP JWT signature | Rejected |
| Wrong `typ` or algorithm | Rejected |
| `htm` differs from actual method | Rejected |
| `htu` mismatches public target URI | Rejected |
| Client forges `Forwarded` to alter `htu` | Proxy/backend distrusts client-supplied data |
| `ath` differs from actual opaque access token hash | Rejected |
| Introspection `cnf.jkt` differs from proof key | Rejected |
| Access token `active:false` | Rejected even with valid nonce/proof |
| Active token with different audience | Rejected |
| Active token with insufficient scope | `403 insufficient_scope` when appropriate |
| Client receives AS `400 use_dpop_nonce` | Saves AS nonce properly and signs fresh proof |
| Client receives RS `401 use_dpop_nonce` | Saves RS nonce properly and signs fresh proof |
| AS issues fresh nonce in successful response | Client uses new nonce for next request |
| Multiple nonce responses arrive out of order | Client updates state per policy without infinite loops |
| Client retries old proof without re-signing | Rejected |
| Refresh token rotation response lost after commit | Does not blindly retry old refresh token |
| Two RS regions do not share replay state | Test highlights strict single-use limitation |
| Restore old cache state | Does not resurrect already-seen proofs per security policy |
| DPoP key exposed along with token | Recognizes nonces cannot fully protect against runtime compromise |
| Payment POST with two distinct JTI proofs | Business idempotency still blocks double charge |
| Logs/traces/metrics | No raw tokens/proofs/private keys recorded; sensitive metadata restricted |

Tests should use fake clocks, concurrent threads, proxies, and real storage in test environments. Testing only "nonce matches once" is insufficient to evaluate production DPoP replay protection.

## 32. Production checklist

### Authorization Server

- [ ] If deploying DPoP nonces at the token endpoint, use `use_dpop_nonce` and `DPoP-Nonce` per RFC 9449.
- [ ] Generate unpredictable nonces using a CSPRNG or authenticated mechanism with adequate entropy.
- [ ] Define nonce issuance, validity windows, and rotation policies.
- [ ] Never confuse DPoP nonces with `jti` or OIDC nonces.
- [ ] Verify proof signature, `htm`, `htu`, `iat`/nonce, `jti`, and client/grant per contract.
- [ ] Bind DPoP access tokens to public keys; never issue tokens from invalid proofs.
- [ ] Have explicit replay-store semantics if strict single-use proofs are required.
- [ ] Never write raw tokens, private keys, refresh tokens, or proofs to logs.
- [ ] Never downgrade to accepting nonceless proofs once nonces are required.

### Resource Server

- [ ] Never accept exposed opaque bearer tokens solely via client-asserted nonces.
- [ ] If `token_type` is DPoP, check `Authorization: DPoP` with properly formatted proof JWT.
- [ ] Introspect opaque tokens via trusted AS, verifying `active`/issuer/audience/scope/`exp`.
- [ ] Verify `cnf.jkt` from token metadata against proof key.
- [ ] Verify `ath` hash of the raw opaque token.
- [ ] Verify `htm`/`htu` match request, resolving original URI via trusted proxy.
- [ ] If RS nonce is required, return `401 use_dpop_nonce` + `DPoP-Nonce`.
- [ ] Allow multiple proofs with distinct `jti` values to use the same unexpired DPoP nonce.
- [ ] If strict replay prevention is needed, use an atomic shared `jti` store with sufficient TTL.
- [ ] Fail closed when evidence proving token/proof validity is missing.
- [ ] Independently check owner/tenant/ACL permissions and business idempotency.

### Client and operations

- [ ] Keep DPoP private keys safe; never log or transmit them to RS/AS.
- [ ] Nonce cache separates AS/RS and receivers; never one global variable for all endpoints.
- [ ] After a challenge, sign a fresh proof with the right nonce and a new `jti`.
- [ ] Have retry budgets and handle concurrent nonce updates.
- [ ] Distinguish `use_dpop_nonce` challenges from timeouts with unknown refresh rotation outcomes.
- [ ] Monitor challenge rates, nonce mismatches, replay rejections, store latency/eviction.
- [ ] Test proxy/public URIs, multi-region setups, and replay races.
- [ ] Define retention for nonce windows, seen-`jti` markers, and audit data.
- [ ] Never treat DPoP nonces as idempotency keys for payments/orders.
- [ ] Have a recovery plan when store state is lost without falsely claiming strict replay prevention.

## 33. Self-check questions

**1. What is a nonce?**  
A value used to bind a message/proof to a challenge and help verify freshness. Single-use or multi-use semantics depend on the protocol.

**2. Is a server-provided DPoP nonce in RFC 9449 required to be single-use?**  
No. The server may accept the same nonce across multiple fresh proofs, each with its own `jti`, within the valid nonce window.

**3. What is the role of `jti`?**  
Unique identification for each individual DPoP proof, helping the server detect replayed proofs within the acceptance window.

**4. If proof P1 has a valid nonce yet its `jti` was already seen, should it be accepted?**  
No when the system enforces strict `jti` replay detection. A valid nonce does not override anti-replay rules.

**5. Do ordinary opaque bearer tokens automatically resist replay by being unpredictable?**  
No. Unpredictability reduces guessing risk; if a token is stolen, an attacker can present the still-valid bearer token.

**6. Does the DPoP proof being a JWT turn an opaque access token into a JWT access token?**  
No. The proof is signed at the request layer, while the access token can still be an opaque reference token.

**7. Why must `ath` be checked?**  
To bind the DPoP proof to the presented **access token value**, preventing reuse of a valid proof from another token.

**8. What does `cnf.jkt` do?**  
Links the access token to a public key; the RS must verify that the proof's key thumbprint matches that binding.

**9. Can AS and RS share a newly issued nonce?**  
Not automatically. RFC 9449 specifies that AS and RS nonces are separate per issuer and must not be conflated.

**10. What error does an AS requiring a nonce in a token request return?**  
Typically `HTTP 400` with `error=use_dpop_nonce` and header `DPoP-Nonce` per RFC 9449.

**11. What error does an RS requiring a nonce for a protected resource return?**  
`HTTP 401` with `WWW-Authenticate: DPoP error="use_dpop_nonce"` and header `DPoP-Nonce`.

**12. Why isn't `GET seen -> SET seen` sufficient to block replay in a cluster?**  
Two replicas can both read unseen and both accept. An atomic insert-if-absent operation is required.

**13. Is a nonce containing a clear timestamp without randomness/authentication good?**  
No. The value is predictable, allowing attackers to pre-construct proofs. Use a CSPRNG or an authenticated nonce mechanism with sufficient entropy.

**14. Does a fresh nonce make a revoked token active again?**  
No. Token validity and proof freshness are two separate conditions.

**15. Can `jti` be used as an idempotency key for payments?**  
No. `jti` is fresh for every proof, whereas an idempotency key represents **the same business intent** across retries.

**16. If the RS replay cache has an outage, can all proofs pass to preserve uptime?**  
No if policy requires strict proof replay prevention. Fail closed or use an evaluated fallback mode with disclosed limitations.

**17. Do OIDC ID Token nonces and DPoP nonces share the same issuer?**  
No. ID Token nonces are used by the RP/client to bind authentication flows; DPoP nonces are issued by AS/RS for request proofs.

**18. If an attacker compromises both the DPoP private key and runtime, can nonces stop them completely?**  
No. The attacker can generate new proofs with valid nonces; key protection, workload security, revocation, monitoring, and least privilege remain necessary.

## 34. References

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): primary source for `jti`, `htm`, `htu`, `iat`, `ath`, `nonce`, `DPoP-Nonce`, and replay protection; see especially Sections 4–9 and 11.1–11.3.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, and verifying opaque access tokens at the RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): nature of bearer tokens and risks when credentials are stolen.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): protecting access/refresh tokens, replay, sender binding, and best practices.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grants, access/refresh tokens, and token endpoint.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): sender-constraint solution based on TLS/certificates.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): `jti`, `iat` claims, and timestamp semantics in JWTs.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): distinguishing code verifier/challenge from DPoP proof nonces.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): rendering tokens/grants invalid before expiry.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token `nonce` parameter/claim, distinct from DPoP nonces.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): implementing OAuth with trust boundaries, PKCE, and token protection recommendations.

> **Remember:** Nonces help the server verify the **freshness of a proof** in a cryptographically bound protocol; they do not automatically turn an opaque bearer token into a replay-proof token. With DPoP per RFC 9449, **AS/RS-issued nonces can be used across multiple fresh proofs within a window**, whereas **`jti` must be fresh for every proof** and can be stored by the RS/AS to detect replayed proofs. Signatures, `htm`/`htu`, `ath`, `cnf.jkt`, timestamps, introspection, audience/scope, and business authorization must all be verified together. Accurate replay protection requires **receiver-specific nonces, an atomic replay store, appropriate TTLs, no downgrades when state fails, and multi-replica testing**.
