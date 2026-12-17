# Audience, lifetime, and replay prevention for client assertions

When an OAuth 2.0 client needs to prove its identity to an authorization server, it can use a JWT as a **client assertion**. With `private_key_jwt`, the client signs the assertion using a registered private key; the authorization server verifies the signature using the corresponding public key. This assertion serves as proof of client authentication in a specific request—it is neither an access token nor an ID token.

Three properties determine whether an assertion can be accepted: **an audience (`aud`) identifying the exact authorization server**, **a sufficiently short lifetime (`exp`)**, and **an anti-replay mechanism** ensuring an assertion cannot be used repeatedly. If any of these constraints is missing, the assertion could be forwarded to the wrong server, used past its intended window, or replayed by an attacker to impersonate the client.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, client authentication is part of protecting the boundary between the client and the authorization server. The content below applies to web apps, mobile apps, workloads, and services in general; it is not tied to Java, Spring, or any specific framework.

## What is a client assertion in OAuth 2.0?

A JWT client assertion is a JWT created by the client to prove the client's own identity to the authorization server. In `private_key_jwt`, the client uses its private key to sign the JWT; the private key must be protected on the client side, while the public key is registered or associated with the client at the authorization server.

The client typically sends the assertion to the token endpoint using two parameters:

| Parameter | Value |
| --- | --- |
| `client_assertion_type` | `urn:ietf:params:oauth:client-assertion-type:jwt-bearer` |
| `client_assertion` | Signed JWT assertion containing claims that identify the client, authorization server, and expiration. |

Example token request body:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=inventory.read&
client_id=inventory-worker&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=eyJhbGciOiJSUzI1NiIsImtpZCI6ImNsaWVudC1rZXktMDIifQ...
```

This is an illustrative example for Client Credentials. `private_key_jwt` can also be used to authenticate the client on other token requests if supported by the authorization server and client registration. The assertion proves the client possesses the corresponding private key; granted permissions still depend on the grant, scope, resource, and authorization server policy.

JWT client assertions are defined in RFC 7523. When used for client authentication, the `iss`, `sub`, `aud`, and `exp` claims play core roles. `jti` can be used as a unique identifier to detect replayed assertions.

## Four claims to understand clearly

An illustrative payload:

```json
{
  "iss": "inventory-worker",
  "sub": "inventory-worker",
  "aud": "https://id.example.com/token",
  "iat": 1796385000,
  "exp": 1796385060,
  "jti": "7f3b0f9a-7b64-4e9d-9b2e-41f1a7c6d230"
}
```

The values are illustrative only. Their meanings:

| Claim | Meaning in a client assertion | Authorization server-side check |
| --- | --- | --- |
| `iss` | Issuer of the assertion. For JWTs used for client authentication under RFC 7523, the value is the client's `client_id`. | Must match the registered client and the client identified in the request. |
| `sub` | Subject represented by the assertion. For client authentication, the value is also `client_id`. | Must match the authenticating client; do not accept a user or another client as the subject. |
| `aud` | Audience receiving the assertion, i.e., the authorization server expected to process it. | Must identify the exact authorization server; typically the token endpoint URL per provider configuration. |
| `exp` | Expiration timestamp of the assertion, in Unix time. | Must still be valid at verification time; expired assertions must be rejected. |
| `jti` | Unique identifier of the assertion. | If the server applies replay detection, it must reject a `jti` already used within the verification scope. |
| `iat` | Timestamp when the assertion was created. | Can be used to verify freshness and detect anomalous timestamps; clock skew must be specified. |
| `nbf` | Timestamp before which the assertion is not valid, if used. | Do not accept before this timestamp, accounting for small clock skew per policy. |

`iss` and `sub` are typically both `client_id` in JWT client authentication under RFC 7523. Do not confuse these two claims with the user subject in an ID token. A client assertion authenticates the application/workload; it does not prove that a specific user has logged in.

## Audience must identify the exact authorization server

`aud` restricts where the assertion is allowed to be used. For a client assertion, the audience must identify the authorization server as the intended party to process the assertion. In many implementations, the configured value is the token endpoint URL, such as `https://id.example.com/token`. Some providers document a different audience convention, such as the issuer or authorization server identifier. The client must use the exact registered/agreed value; never guess or alter it arbitrarily.

Audience helps prevent an assertion from being misused at a different authorization server. Suppose a client signs an assertion intended for `https://id.example.com/token`, and an attacker forwards that assertion to `https://login.attacker.example/token`. The second authorization server must reject it because the audience does not match itself, even though the JWT signature is valid.

Distinguish client assertion audience from access token audience:

| Credential | Who is `aud` aimed at? | Purpose |
| --- | --- | --- |
| JWT client assertion | Authorization server/token endpoint | Authenticate the client at the token endpoint. |
| Access token | Resource server/API | Allow the client to access APIs per the granted authorization. |
| ID token | OIDC client (`client_id`) | Convey identity authentication results to the client. |

Do not put the API's audience into the client assertion merely because the token request asks for scopes for that API. The client assertion is sent to the authorization server; the access token issued afterward is bound to the resource server via the system's audience/resource mechanism.

The authorization server needs to compare the audience against the list of allowed values for the exact issuer, tenant, and endpoint. Do not use substring checks such as `aud.includes("example.com")`, do not ignore scheme/host/path, and do not accept a generic broad audience if it allows the assertion to be used on unintended servers.

## Lifetime `exp` and assertion freshness

`exp` is the time after which the assertion is no longer accepted. A JWT client assertion must have an expiration, and the authorization server must reject expired assertions. The lifetime should be short, just enough to complete a normal token request. RFC does not prescribe a single TTL suitable for every system; providers may impose a maximum limit, and clients must abide by that limit.

Example of an assertion living for roughly 60 seconds:

```json
{
  "iat": 1796385000,
  "exp": 1796385060
}
```

This is only an example of an interval, not a mandatory default. Systems can use shorter lifetimes depending on network latency and clock synchronization. Do not set TTLs lasting hours just to avoid generating a new assertion per request; an assertion is a client authentication credential and should have a short usage window.

`iat` indicates creation time and can be used to reject assertions issued too far in the past or in the future beyond an allowed threshold. `nbf`, if present, specifies when validity starts. These checks must align with the clock skew policy between the client and authorization server.

### Clock skew and time synchronization

Client and authorization server clocks may drift by a few seconds. If time checks are too strict, valid requests may be rejected; if relaxed too much, the assertion usage window widens.

Operational principles:

- Synchronize server clocks using a reliable time source.
- Allow only a small, clearly bounded, consistently configured clock skew.
- Never use clock skew to compensate for long TTLs or severely skewed system clocks.
- Verify `exp` on the server side; do not rely on the client clock to decide whether an assertion is still valid.
- Log clock-skew errors using an error code/correlation ID; do not log the full assertion.

## Anti-replay using `jti`

A valid signature does not prevent a JWT from being replayed. If an attacker captures a client assertion before it expires, they can attempt to replay the assertion to the token endpoint. `jti` provides a unique identifier so the authorization server can detect that the same assertion has appeared before.

For replay detection to be effective, simply adding a `jti` claim to the JWT is insufficient. The authorization server must store or track used `jti` values and reject subsequent appearances within the window where the assertion could be accepted.

A typical workflow:

1. The client generates a new, unpredictable, unique `jti` for the current assertion.
2. The client signs the JWT, setting a short `exp` and the exact authorization server `aud`.
3. The authorization server verifies the signature, issuer, subject, audience, and lifetime.
4. The server checks `jti` within the corresponding client/issuer scope.
5. The server atomically records the previously unseen `jti`. If `jti` already exists, reject the assertion.
6. The server proceeds with client authentication and processes the token request per grant/policy.
7. The replay record is kept at least until the assertion is guaranteed to be past its acceptance window, including configured clock skew.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant R as Replay store
    C->>C: Create JWT with iss, sub, aud, exp, jti
    C->>AS: Token request with client_assertion
    AS->>AS: Verify signature and algorithm
    AS->>AS: Validate iss, sub, aud, exp
    AS->>R: Consume (client_id, jti) once
    alt jti already exists
        R-->>AS: Replay detected
        AS-->>C: Reject client authentication
    else new jti
        R-->>AS: Recorded successfully
        AS->>AS: Process grant and policy
        AS-->>C: Token response or grant error
    end
```

`jti` must be unique within the scope checked by the authorization server. A practical lookup key can combine issuer/client ID with `jti`, such as `(client_id, jti)`, to avoid collisions between independent clients. Specific naming and storage details depend on the architecture, but checking and recording must be an atomic operation.

## Why must the replay store be atomic and shared?

Suppose two identical requests arrive at two authorization server instances almost simultaneously. If each instance performs two separate steps—"check `jti` does not exist" then "write `jti`"—both may read the non-existent state and both accept the assertion. This is a race condition.

The replay store must support a consume-if-absent operation or an equivalent uniqueness constraint. Only one request is permitted to create the record; competing requests must receive an already-exists result and be rejected. In multi-instance or multi-region systems, the replay store must be shared or synchronized in a way that ensures the consistency required for replay detection.

Implementation options:

- A data store with a unique constraint on `(client_id, jti)` and an atomic insert operation.
- A distributed cache supporting a write-if-absent command (`set-if-absent`) with TTL.
- A replay service exposing a single-consume API that guarantees consistency across nodes.

The record's TTL should extend past `exp` plus the maximum clock skew accepted by the server. If records are evicted too early, an assertion still within its validity window can be replayed. If kept too long, the replay store bloats; appropriate TTLs and rate limits are needed. You do not need to store the raw JWT; storing the `jti`, client identifier, and expiration timestamp is usually sufficient for this goal.

## Every request needs a fresh assertion

Clients should generate a fresh assertion for every client authentication attempt, with a new `jti` and short lifetime. Do not cache and reuse one assertion across multiple token requests. Once the server has recorded `jti`, the next use must be treated as a replay.

When a request times out, the client cannot always know whether the authorization server received and processed the assertion. If it retries with the exact same assertion, the new request may be rejected as a replay; that is the expected protective behavior. The client must build a fresh assertion for the retry, while still carefully handling the state of the previous grant/request. For example, if the request was exchanging an authorization code, do not infer that generating a fresh assertion and resending the old code is safe; authorization codes also have their own single-use rules.

Never reuse a `jti` when creating a new assertion, even if all other claims are identical. If correlation across retries is needed, use a separate internal request ID rather than reusing the anti-replay identifier.

## Authorization server-side verification workflow

The authorization server needs to verify the client assertion in the proper order and client registration context. A reference workflow:

1. Identify the client from the token request and look up the registered client configuration.
2. Accept only the registered client authentication method, e.g., `private_key_jwt`.
3. Parse the JWT strictly; enforce size limits and header/payload structure checks.
4. Allow only signing algorithms configured for the client; reject `alg=none` and disallowed algorithms.
5. Select the public key belonging to the exact client from trusted registration/JWKS; check `kid`, key type, and key usage.
6. Verify the signature before trusting the claims.
7. Verify that `iss` and `sub` both match `client_id` per the JWT client authentication profile.
8. Verify that `aud` matches the authorization server/token endpoint processing the request.
9. Verify `exp`, `iat`, and `nbf` if present, within the configured small clock skew.
10. Check `jti` and consume it once via an atomic operation if replay detection is enforced.
11. Confirm the signing key is still active, unrevoked, and belongs to the authenticating client.
12. Only after client authentication succeeds should you process the grant, scope, resource, and token issuance policy.

Detailed ordering can be optimized to reduce load, but unverified claims must never be used to grant permissions or fetch keys from untrusted sources. Never issue an access token if the client assertion fails any mandatory check.

## Key selection, `kid`, and key rotation

With `private_key_jwt`, the client signs assertions using a private key; the authorization server verifies using the registered public key. `kid` in the JWT header helps select the right key when a client has multiple active keys or is rotating keys.

Key management principles:

- Private keys must reside only in a protected environment such as an HSM, KMS, or access-controlled secret store.
- Never embed private keys into source code, container images, public config files, or logs.
- Public keys must be bound to the exact `client_id` through a verified registration process.
- `kid` is only a hint for picking a key from an already trusted key set; never download public keys from arbitrary URLs supplied in a JWT header.
- Use strong signing algorithms and an explicit allowlist per client configuration.
- When rotating, publish the new key before using it if required by provider procedures; keep the old key during a controlled transition window.
- When a private key is suspected of compromise, revoke the corresponding public key in the client registration, stop issuing assertions with that key, and investigate recent authentications.

An assertion with a valid signature still has to pass `aud`, `exp`, `jti`, and other claim checks. The right key cannot compensate for a wrong audience or a replayed assertion.

## Attack scenarios and defenses

| Scenario | Consequence | Primary control |
| --- | --- | --- |
| Assertion forwarded to another authorization server | Client is impersonated at an unintended server if that server accepts the wrong audience. | Validate exact `aud` against the configured authorization server. |
| Assertion captured and replayed | A client authentication request can be resent within the validity window. | Unique `jti`, atomic replay store, short TTL, and TLS. |
| Expired assertion still accepted | Old credentials can continue to be used. | Strict `exp` check, small clock skew, and time synchronization. |
| `jti` generated from predictable counter or reused | Hard to detect replay or causes identifier collisions. | Sufficiently strong CSPRNG/UUID and a fresh assertion per request. |
| Two instances accept the same `jti` | Replay detection bypassed due to race condition. | Consume-if-absent/unique constraint and shared replay store. |
| Key fetched from untrusted `jku` | Attacker can make the server verify using their own key. | Only use keys bound to the client registration or trusted JWKS. |
| Algorithm downgraded or confused | Weak or unverified signatures may be accepted. | Algorithm allowlist and key type/purpose checks. |
| Private key compromised | Attacker can sign new assertions as the real client. | HSM/KMS, access controls, rotation, revocation, and anomaly monitoring. |

## Error handling and responses

If an assertion is invalid, the authorization server typically rejects client authentication, e.g., returning `invalid_client` in the token endpoint context. Avoid revealing excessive details to callers if doing so aids probing configuration, keys, or replay state.

Clients should distinguish configuration errors from transient errors:

- **Wrong audience:** verify issuer/token endpoint and provider config; do not probe arbitrary audiences in sequence.
- **Expired assertion:** generate a fresh assertion with valid timestamps; check system clocks if errors recur.
- **Replay detected:** generate a fresh assertion for a new request; investigate whether automatic retries, duplicate callbacks, or credential leakage occurred.
- **Invalid signature or unrecognized `kid`:** check key registration and rotation status; never disable signature verification as a temporary workaround.
- **Replay store unavailable:** if anti-replay checks cannot be guaranteed per policy, reject authentication or return a transient error; never automatically bypass the check.

Operational logs should record client ID, issuer alias, timestamp, error category, `kid`, and correlation ID if these fields are non-sensitive. Never write raw client assertions, private keys, tokens, or authentication secrets into logs.

## Applying to web, mobile, and workloads

`private_key_jwt` works best when the client can protect its private key. How keys are protected varies by client type:

| Client type | How it applies | Points of attention |
| --- | --- | --- |
| Web backend/confidential client | Backend signs assertions using keys managed via KMS/HSM or secret store. | Do not send private keys to the browser; generate a fresh assertion for each token request. |
| Browser-based SPA | Generally cannot protect a shared private key like a confidential client. | Do not embed private keys or client secrets in JavaScript; use a public-client model with PKCE per provider configuration. |
| Native mobile | Device keys may be protected by OS keystores, but the app remains a public client under the standard OAuth model. | Do not treat keys embedded in the binary as secrets; choose a method suited to the threat model and provider guidance. |
| Service-to-service/workload | Workloads can use dedicated private keys, short-lived keys, or managed workload identities. | Isolate keys per workload, restrict audience, TTL, and scope; monitor replay and rotation. |

Do not force `private_key_jwt` onto every application type. Public clients lack a secure place to store a shared secret; PKCE protects the authorization code, while the client authentication mechanism must be chosen according to client capability and profile. For workloads, machine identities and signing keys must be governed as high-value credentials.

## End-to-end example: inventory synchronization service

An `inventory-worker` workload calls the token endpoint to obtain an access token for the inventory API. The client is registered for `private_key_jwt` and has public key `client-key-02` in the authorization server configuration.

1. The workload builds a fresh JWT with `iss` and `sub` equal to `inventory-worker`, `aud` set to the configured token endpoint, a short `exp`, and a fresh `jti`.
2. The workload signs the JWT using a private key protected in KMS.
3. The workload sends the token request with `client_assertion_type` and `client_assertion`.
4. The authorization server looks up the client registration, selects the public key by `kid`, verifies the signature, and validates `iss`, `sub`, `aud`, and `exp`.
5. The server consumes `(client_id, jti)` in the replay store. If `jti` was already used, the request is rejected; if new, the server proceeds to check the grant and `inventory.read` scope.
6. When valid, the server issues an access token for the inventory API. The API verifies the token against its own audience and policies.
7. On the next token request, the workload creates a fresh assertion with a new `jti`; it never reuses the old assertion.

```mermaid
sequenceDiagram
    participant W as Inventory worker
    participant K as KMS / Key store
    participant AS as Authorization server
    participant RS as Replay store
    participant API as Inventory API
    W->>W: Create claims iss, sub, aud, exp, jti
    W->>K: Request JWT signing
    K-->>W: Signed JWT client assertion
    W->>AS: POST /token with client_assertion
    AS->>AS: Verify signature and client registration
    AS->>AS: Check audience and lifetime
    AS->>RS: Consume client_id + jti
    RS-->>AS: Fresh assertion or replayed
    AS-->>W: Access token or client auth error
    W->>API: Call API with access token
    API->>API: Verify access token and resource policy
    API-->>W: Permitted result
```

If the workload resends the same assertion due to automatic HTTP retries, the replay store will reject the second attempt. Therefore, disable blind retries on token requests or configure retries to build a fresh assertion, while separately handling the single-use semantics of authorization codes/grants if the request is exchanging a code.

## Implementation checklist

| Group | Questions to confirm |
| --- | --- |
| Client registration | Is the client registered for `private_key_jwt` with the corresponding public key? |
| Issuer/subject | Do `iss` and `sub` match `client_id` exactly per RFC 7523? |
| Audience | Does `aud` identify the exact authorization server/token endpoint per provider documentation? |
| Lifetime | Is `exp` mandatory, short, and within server-accepted bounds? |
| Time | Are system clocks synchronized with a small clock skew limit? |
| Replay | Is `jti` fresh per assertion and consumed atomically? |
| Replay storage | Is the replay store shared across instances and does it retain records past `exp` plus skew? |
| Signature | Is the algorithm on an allowlist, is the key bound to the right client, and is `kid` handled safely? |
| Rotation | Are procedures in place to publish, transition, and revoke keys on suspected exposure? |
| Retries | Do clients, proxies, and service meshes avoid resending the exact same assertion? |
| Logging | Do logs omit assertions, private keys, tokens, and authentication secrets? |
| Resource API | Does the issued access token carry the right audience and scopes for the target API? |

## Common implementation mistakes

- **Using the API's audience for the client assertion.** The assertion goes to the authorization server; the audience must identify the server processing the assertion, not the resource server receiving the access token.
- **Using an overly broad `aud`.** Generic values allow the assertion to be accepted outside its intended target. Use the exact audience from provider configuration.
- **Setting `exp` too far in the future.** A leaked assertion gains a long window of usability. Keep TTLs short and adhere to authorization server limits.
- **Adding `jti` without persisting used state.** The claim does not prevent replay on its own; the server must record and reject duplicate `jti` values.
- **Checking and recording `jti` in two separate operations.** Two concurrent requests can both be accepted. Use an atomic consume operation.
- **Keeping the replay store only in per-instance memory.** Requests can hit other nodes and miss replay detection. Use a shared store or appropriate consistency mechanism.
- **Reusing assertions across multiple requests.** Every client authentication needs a fresh assertion with a new `jti`.
- **Trusting `kid` or key URLs supplied by the token.** Only use public keys bound to the client registration/trusted JWKS.
- **Skipping verification when the replay store or JWKS errors out.** If verification cannot be guaranteed per policy, reject or return a transient error; never fail open.
- **Putting private keys in public apps.** Never embed secret keys into SPAs or mobile binaries and treat them as confidential clients.

A client assertion is only secure when bound to the exact authorization server, given a short lifetime, and protected against replay. `aud` limits where the assertion is used; `exp` limits when; and `jti` combined with an atomic replay store ensures the assertion is consumed only once within its validity window. When these checks are combined with signature verification, securely managed client keys, and authorization policies, the authorization server can reliably authenticate workloads before issuing tokens.
