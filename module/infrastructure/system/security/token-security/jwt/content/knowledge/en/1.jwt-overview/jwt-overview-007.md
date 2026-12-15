# Self-Containment and Limitations of the Stateless Model

## 1. Why Is JWT Often Called "Self-Contained" and "Stateless"?

In a system with multiple APIs or multiple servers processing requests, each request needs to be associated with an appropriate subject and permission set. A traditional approach is issuing a **session ID** to the client; each time the client sends a request, the server looks up the session record to know who is logged in and whether the session is still active.

Another approach is using a **self-contained JWT**. The token carries the necessary claims, protected by the issuer via signature/MAC or encryption. If the verifier already has trusted keys and policies, it can validate the token locally without looking up a central session record on every request.

This is often described as *stateless* validation — no need to read shared session state for every request. However, two concepts must be distinguished:

- **Self-contained** describes a token carrying information/claims for the recipient to interpret after verification.
- **Stateless validation** describes how the verifier checks the token without looking up session/token state in a central store on every request.

JWT can support validation without session lookups, yet **does not turn the entire system stateless**. Key management, token revocation, account status, changing permissions, replay protection, rate limiting, and business data may still require state.

This content falls under the **Security - JSON Web Token (JWT)** domain from a general security perspective, independent of programming languages or frameworks.

## 2. What Does a JWT Self-Contain?

JWT is defined in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519) as a way to represent a JSON claims set as a token. Example payload:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "jwt-7f31",
  "scope": "orders:read"
}
```

Meaning of the illustrative fields:

- `iss`: issuer — asserted issuing party.
- `sub`: subject — subject referred to by the claims.
- `aud`: audience — intended recipient.
- `iat`: issuance time.
- `nbf`: validity start time.
- `exp`: expiration time.
- `jti`: JWT identifier.
- `scope`: claim per application contract or token profile; not a mandatory core JWT registered claim.

The `iat`, `nbf`, and `exp` times use the **NumericDate** type, typically represented as seconds since the Unix epoch. The example above has a span from `iat` to `exp` of 15 minutes.

With a compact JWS-formatted JWT, the token typically has three parts:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The signature/MAC enables the verifier to verify integrity and origin according to a trusted key. Base64url is only a data representation method, **not confidential encryption**; a JWS payload can generally be read by anyone holding the token. JWE can protect content confidentiality, yet does not by itself resolve the state and revocation limitations presented below.

### 2.1. Why Do Self-Contained Claims Help Local Verification?

Suppose the orders API already has:

- Configured trusted issuers.
- Verification key set matching the issuer.
- List of allowed algorithms.
- Audience, time, and required claims policies.
- Authorization rules for operations and resources.

Upon receiving a JWT, the API can verify the signature and check `iss`, `aud`, `exp`, `nbf`, and required claims right at the API. If all conditions pass, the API can use the claims as inputs to access decisions without querying the identity service for a session record on every call.

```mermaid
sequenceDiagram
    participant I as Issuer
    participant C as Client
    participant A as API / Verifier
    I-->>C: Signed JWT with claims
    C->>A: Request + JWT
    A->>A: Verify signature using trusted key
    A->>A: Check issuer, audience, time, claims
    A->>A: Apply local policy
    A-->>C: Accept or reject
```

This flow eliminates a central session lookup **in the token validation path**. It does not eliminate the API reading order data, checking resource permissions, or recording business activity.

### 2.2. Comparison with Session ID or Reference Token

| Characteristic | Self-contained JWT | Session ID / reference token |
| --- | --- | --- |
| Info needed to check | Claims in token, keys, and trust policy | Reference value and server-side state record |
| Per request | Can verify locally | Usually requires lookup or state cache |
| Permission updates | Issued claims can become stale | Record can be updated at the managing source |
| Early revocation | Requires additional mechanism | Can invalidate the reference record |
| Central dependency | Can be reduced in the verification path | Usually depends on session/token store or introspection service |
| Data freshness | Depends on issuance time and extra checks | Depends on looked-up data and caching policy |

JWT is suitable when verifiable claims need to be transferred across multiple parties with established trust relationships. Session IDs or reference tokens are suitable when the system needs centralized state management and wants decisions based on current records. Both approaches can be combined in the same architecture.

## 3. What Does "Stateless" Actually Mean?

A system called stateless in the context of JWT validation usually means **the verifier does not need to query shared session or token state on every request**. Each request carries the token; the verifier validates the token using existing trust info and decides based on claims plus policy.

It does not mean:

- No state exists in any component.
- No need to store or distribute keys.
- No need to know whether an account is still active.
- Permissions in the token update automatically when an administrator changes permissions.
- A leaked token can invalidate itself.
- When a user logs out, all issued tokens are automatically revoked.
- No data stores, caches, logs, counters, or business state are needed.

### 3.1. States That Still Exist

| Component | State that may still need management |
| --- | --- |
| Issuer | Signing keys, issuance history, login sessions, refresh tokens, grant policies |
| Verifier | Cached public keys, issuer/audience policies, denylist or status cache if used |
| Identity management | Account status, authentication methods, account locks, current permissions |
| Business API | Per-resource permissions, order data, transactions, usage limits |
| Operations | Security logs, alerts, rate limits, anomaly tracking |

Therefore, a more accurate statement is: **JWT can help validate tokens without requiring a central session lookup on every request**, rather than "JWT makes the entire system stateless."

### 3.2. Stateless Does Not Mean No Network Communication

The verifier may still need to:

- Fetch or refresh public key sets from a trusted distribution source.
- Query revocation status when business requirements demand immediate effect.
- Check current account or permission status.
- Access business data to determine whether the subject has permissions on the resource.

The difference is that **these lookups do not necessarily have to occur on every JWT verification request**. The architecture can choose caching, event synchronization, or centralized checks depending on requirements.

## 4. Benefits of JWT Verification Without Central Session Lookup

### 4.1. Reducing Dependency on a Shared State Service

When every API must query a session service on every request, that service can become an availability bottleneck. If JWT is verified locally, the API can continue validating tokens within the bounds of cached keys and policies even if the identity service is temporarily unavailable for session lookup requests.

This holds true only when the API still has sufficient trust information and **policy permits offline processing**. If the key source's trust lifetime has expired, a key is revoked, or the system mandates a current status check that cannot be performed, the API must follow a safe policy, typically rejecting.

### 4.2. Supporting Multiple APIs and Multiple Instances

In an architecture with multiple APIs, each verifier can verify JWTs using public keys and shared configuration. There is no need to synchronize a session record across all instances just to verify signatures.

Example:

```mermaid
flowchart TD
    I["Issuer<br/>Signs JWT with private key"] --> C["Client"]
    I -.-> K["Trusted key source<br/>Public keys / metadata"]
    C --> A1["orders-api<br/>Verifier"]
    C --> A2["profile-api<br/>Verifier"]
    C --> A3["reports-api<br/>Verifier"]
    K -.-> A1
    K -.-> A2
    K -.-> A3
```

Each API must still check its own audience and policy. Trusting the same issuer does not mean every API should accept the same token.

### 4.3. Reducing Lookup Latency in the Verification Path

Without having to call an introspection service or session store on every request, the system can eliminate a network round-trip and reduce load on the state service. Actual gains depend on token size, cryptographic verification cost, additional lookups, and key management.

### 4.4. Decoupling the Issuer from Token-Consuming APIs

The issuer can issue tokens and publish verification keys; token-consuming APIs can verify independently. This supports separation of responsibilities between where identity/permissions are issued and where resources are served.

However, decoupling is safe only when APIs establish proper trust relationships and verify audience, algorithms, token type, and claims. **Sharing keys or sharing an issuer does not replace per-API policies.**

## 5. Limitation 1 — Token Revocation Before Expiration

### 5.1. Why Is Immediate JWT Revocation Hard with Local-Only Verification?

Suppose the issuer issues a JWT with a 30-minute lifetime. After 5 minutes, the user reports the token stolen. If the verifier only:

1. Verifies the signature.
2. Checks issuer and audience.
3. Checks `exp`.

then the token can continue passing those checks for the remaining 25 minutes. The issuer learning that the token was leaked **does not automatically propagate that event into the already-issued JWT**.

JWT has no universal immediate revocation mechanism embedded in the string. The `jti` claim is merely a token identifier; it does not create storage for a revocation list or inform verifiers that a token has been invalidated.

### 5.2. Mitigation Approaches

| Approach | Mechanism | Trade-offs |
| --- | --- | --- |
| **Short-lived access tokens** | Shrinks the window an old token remains usable | Does not revoke immediately; token remains usable until expiration |
| **Denylist by `jti` or token fingerprint** | Verifier checks whether token is in the blocked list | Must store state and query it; requires synchronization across verifiers |
| **Introspection** | Queries authorization server for current status | Increases network dependency, latency, and availability requirements |
| **Session/account status check** | Checks against an authoritative status source | No longer purely offline; must define frequency and caching policy |
| **Distrusting the signing key** | Rejects tokens signed with the removed key | Can impact many valid tokens sharing the key; requires key transition management |

If using a denylist, the verifier must have a way to identify the token. `jti` together with the issuer or another securely designed identifier can be used. **Merely adding `jti` to the payload without storing and checking the list provides no revocation effect.**

### 5.3. Choosing Lifetime Length Based on Risk

Short lifetimes narrow the risk window but increase token renewal demand. Long lifetimes reduce refresh frequency but extend how long a leaked token can be used.

There is no single TTL suitable for every system. Consider:

- Sensitivity of resources and operations.
- Ability to protect client-side token storage.
- Revocation requirements and speed of reflecting permission changes.
- Availability of the issuer and refresh flow.
- Disruption risk if a token expires and the client cannot obtain a new one.

## 6. Limitation 2 — Claims Can Be Stale Compared to Current State

### 6.1. A JWT Is a Snapshot at Issuance Time

A permission claim in a JWT reflects what the issuer put into the token when issuing it. It does not automatically change when:

- An administrator removes a user's permissions.
- An account is locked or deleted.
- A user leaves an organization.
- Resource ownership changes.
- A transaction or business state is updated.

Example:

| Time | Event | What the JWT still indicates |
| --- | --- | --- |
| 09:00 | Issuer issues token with `scope: "orders:read"` | Claims reflect permissions at issuance time |
| 09:05 | Administrator removes read-orders permission | Old JWT still contains `orders:read` |
| 09:06 | Client presents old token | Signature and time may still be valid |

If the API relies solely on signed claims, it may continue permitting requests until the token expires. If business requirements dictate that revoked permissions take effect immediately, the API must consult current status or an appropriate synchronization mechanism.

### 6.2. Distinguishing Static vs. Dynamic Permissions

- **Relatively stable permissions:** may be suitable to place in a short- or moderate-lived JWT, if a delay when permissions change is acceptable.
- **Frequently changing permissions or immediate enforcement:** consider querying current policy/status at usage time, using reference tokens, or combining JWT with additional checks.
- **Resource-specific permissions:** usually require checking business data. The claim `orders:read` does not prove a user is permitted to view every order.

An architecture can put baseline permissions into the JWT while still checking ownership relationships, resource status, and business conditions at the API.

## 7. Limitation 3 — Key Management and Trust Distribution

JWT verification without session lookups still requires the verifier to have trusted verification keys. With asymmetric signatures, the issuer keeps the private key for signing and distributes the public key to verifiers. Verifiers can retrieve the key set from an authenticated source and cache it per policy.

### 7.1. Key Caches Have Trust Bounds

If a verifier caches public keys, it needs to know:

- Which issuer/source the cache comes from and how it is authenticated.
- Cache lifetime and refresh strategy.
- How to handle an unfound `kid`.
- How to handle new keys when the issuer rotates keys.
- How to stop trusting old or compromised keys.

The `kid` header is only a key-selection hint. The verifier must select from keys within the established trust set, never fetching keys arbitrarily from URLs or token-controlled data.

### 7.2. Key Rotation

A typical rotation process might:

1. Publish the new public key via a trusted source.
2. Wait for verifiers to fetch or update the new key per procedure.
3. Issuer begins signing new tokens with the new key.
4. Retain the old key for the period needed to verify old tokens still in their validity window.
5. Stop trusting the old key when no longer needed, or sooner during an incident.

If a private key is compromised, an attacker can create JWTs with valid-looking signatures. In that case, relying only on `exp` is insufficient; incident response, distrusting the compromised key, assessing affected tokens, and re-issuing credentials per policy are required.

### 7.3. Key Source Temporarily Unavailable

A verifier can continue using cached keys if policy permits and the keys remain within their trust window. If encountering a new `kid` without being able to fetch the key, the verifier must not bypass signature checking or trust an unverified key. Handling depends on availability and security policy; the safe default is rejecting when lacking sufficient proof.

## 8. Limitation 4 — Token Replay and Bearer Credential Theft

A JWT with a valid signature does not prevent someone from copying the token and resending it. With a **bearer token**, whoever obtains the token string can generally use it within the granted scope and lifetime.

Mitigations:

- Transmit tokens over HTTPS/TLS.
- Do not log raw tokens or place them in URLs or analytics data.
- Store tokens in locations suited to the threat model and restrict access.
- Use short lifetimes and least privilege.
- Consider sender-constrained tokens when needing proof that the presenter controls an associated key or channel.
- For sensitive operations, consider nonces, idempotency keys, or anti-replay mechanisms suited to the protocol and business logic.

The `jti` claim provides only an identifier. It does not guarantee a token can be used only once. To prevent replay via `jti`, the system must store used markers and check them, thereby bringing state back into the processing flow.

## 9. Limitation 5 — Token Size and Transmission Cost

Because a JWT carries claims, the token can grow large when containing many attributes, permission lists, or metadata. Tokens are typically sent on every request, so size can affect:

- HTTP header capacity and limits of proxies/gateways/servers.
- Bandwidth and repeated transmission overhead.
- Memory, logs, and observability systems.
- Risk of rejection due to input size limits.
- Risk of inadvertently exposing excessive personal data across many intermediary components.

Do not turn JWT into storage for an entire user profile or an oversized list of permissions. Include only claims necessary for the specific purpose and audience. Large or frequently changing data should be queried from an authoritative source.

## 10. Limitation 6 — Privacy and Claim Readability

With compact JWS, the header and payload can generally be decoded without a key. The signature protects integrity, not secrecy of content. Therefore:

- Do not put passwords, secret keys, or other credentials into the payload.
- Minimize personal information and sensitive business data.
- Do not treat Base64url as encryption.
- Use JWE if content confidentiality is genuinely needed and an appropriate key management model exists.
- Even when using JWE, still protect the token against theft and verify usage rights.

An encrypted token does not automatically become revocable, does not prove the holder is the subject, and does not ensure claims are fresh.

## 11. Limitation 7 — Audience, Scope, and Confusion Between Token Types

A JWT carrying self-contained claims does not mean every API should accept it. Each verifier must check:

- Is the issuer in the trusted source set?
- Does the audience include the receiving API itself?
- Is the token of the right type and for the right purpose?
- Do the algorithm and key comply with policy?
- Do required claims, time, and scope pass?

An access token intended for `orders-api` is not automatically usable at `payments-api`. Nor is an ID token intended for a client under OpenID Connect automatically an access token for a resource server.

**A valid signature is only one condition in the verification process.** Never skip audience, token type, and per-API policies simply because APIs trust the same issuer.

## 12. Hybrid Architecture: Combining JWT with Controlled State

In many systems, the practical choice is not "purely stateless" versus "central lookup on every request." JWT can be used for local verification while looking up state only where necessary.

Example of a hybrid architecture:

```mermaid
flowchart TD
    I["Issuer"] -->|"Short-lived JWT"| C["Client"]
    C -->|"Request + JWT"| V["API / Verifier"]
    K["Cached trusted keys"] --> V
    V -->|"Local verification"| D{"Does token pass checks?"}
    D -->|"No"| R["Reject"]
    D -->|"Yes"| Q{"Operation needs fresh state check?"}
    Q -->|"No"| P["Apply local policy"]
    Q -->|"Yes"| S["Look up session / revocation / permission state"]
    S --> P
    P --> A["Access decision"]
```

Several hybrid strategies:

1. **Short-lived JWT + stateful refresh token:** access token is verified locally; refresh token is centrally managed and revoked.
2. **JWT + denylist:** verify signature locally, check blocked list only when needed.
3. **JWT + selective introspection:** check central status only for sensitive operations or high-risk tokens.
4. **JWT + resource permission check:** token confirms baseline identity/scope; API still checks permissions against current data.
5. **JWT + revocation events:** issuer emits events for verifiers to update caches or denylists; requires designing reliability, ordering, and recovery from missed events.

Hybrid models allow balancing latency, availability, and revocation needs. However, they require clearly specifying which data is cached, cache duration, synchronization method, and behavior when the state service is unavailable.

## 13. Choosing Self-Contained JWT or Reference Model?

| Need / condition | Self-contained JWT | Reference token / session lookup |
| --- | --- | --- |
| Multiple APIs need local verification | Suitable if issuer/keys/audience and policies are properly set | Requires cache or available lookup service |
| Need immediate revocation | Requires adding denylist/introspection/status | More advantageous if records are queried directly without long caches |
| Permissions change frequently | Risk of stale claims; requires extra checks | Easier to reflect updates via state source |
| Requirement to reduce central dependency | Can reduce per-request lookups | Usually depends on token/session store |
| Claims need to pass across multiple trusted parties | JWT supports packaging and verification | Requires lookup flow or metadata exchange |
| Sensitive data should not be exposed to client | JWS does not hide; JWE adds key management | Reference token reveals less data on its own |
| Per-resource permissions change continuously | Still requires querying current data/policy | Can fetch central state, yet still needs resource checks |

Do not choose JWT merely because you heard it is "faster" or "stateless." Measure actual load and examine which part incurs cost: cryptographic verification, session lookups, fetching keys, accessing business data, or state synchronization. Likewise, reference tokens are not automatically better if the state store becomes a bottleneck or single point of failure.

## 14. Design Checklist for a System Using JWT

Before deploying JWT verification without per-request session lookups, answer:

1. **Which claims are truly needed?** Can unnecessary data or rarely used permissions be omitted?
2. **Who issues and who verifies?** Are issuer, key, algorithm, and audience relationships explicitly configured?
3. **How long does the token live?** Does TTL match risk and refresh capability?
4. **How are permission changes reflected?** Are stale claims acceptable until expiration?
5. **How is early revocation handled?** Is there a denylist, introspection, session state, or event mechanism?
6. **How are keys rotated and revoked?** How long do verifiers cache keys and how are compromised keys handled?
7. **Can tokens be replayed?** Are storage, transport channel, and sender-constraint mechanisms appropriate?
8. **Size and privacy?** Is the token too large or carrying unnecessary sensitive data?
9. **Does the API check resource permissions?** Are claims mistakenly treated as absolute access passes?
10. **What happens when verification fails?** Is there an explicitly evaluated fail-closed policy or exception rule?

## 15. Conclusion

JWT self-contains claims and can enable verifiers to validate tokens without a central session lookup on every request. This is a significant benefit for distributed architectures: reducing dependency on a state service, supporting independent verification across multiple APIs, and eliminating some lookups in the request path.

However, **stateless describes only part of the validation process**. JWT does not by itself solve early revocation, changing permissions, account status, key rotation, token replay, sensitive data exposure, or per-resource authorization. Those requirements may necessitate additional state or a hybrid architecture.

Good design explicitly chooses **which information can be trusted from signed claims, which must be freshly checked, when state lookups are needed, and how the system behaves when verification cannot complete**.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and integrity protection.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWT content encryption.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices when using JWT.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): looking up token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation in OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token usage and risks.
