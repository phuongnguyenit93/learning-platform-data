# Trust Flow from Issuance to Usage and Expiration

## 1. The Problem: When Is a JWT Trusted, by Whom, and Why?

A distributed system may use **JSON Web Token (JWT)** to transfer assertions (*claims*) from an issuing service to an API via a client application. A JWT can be signed to protect integrity and allow the recipient to verify the origin according to a trusted key. However, a token **is not trusted merely because it has three dot-separated segments, decodes as JSON, or has a signature matching an arbitrary key**.

Consider the scenario:

- An identity service issues a JWT to a shopping application.
- The application sends the token to the orders API to view data.
- The API must determine that the token was issued by a **trusted issuer**, is **intended for the API itself**, **has not expired**, and **meets the conditions** for the requested operation.
- Later, the account may be locked, permission scopes may change, the signing key may be rotated, or the token may reach expiration.

To answer "Should the API still trust this token?", we must view JWT as **a trust flow with a lifecycle**, encompassing decisions **before issuance**, **while the token is in transit**, **during verification**, **when using claims**, and **when usage authority ends**.

> **Overarching Principle:** A JWT carries a set of claims that can be protected by a cryptographic mechanism. The right to trust and use claims belongs to **the recipient's policy in a specific context**, and does not arise automatically from the token string itself.

This content falls under the **Security - JSON Web Token (JWT)** domain, focusing on general security principles across systems, independent of programming languages or frameworks.

## 2. Roles and Trust Boundaries

| Component | Lifecycle responsibility | Must not be inferred |
| --- | --- | --- |
| **Issuer** | Verify issuance conditions, decide claims, expiration, audience, and protect the JWT with an appropriate key | The issuer does not automatically force every other service to accept the token |
| **Holder** | Receive, store securely, and present the token to permitted destinations | Possessing the token does not mean the holder has the right to alter claims or self-grant permissions |
| **Verifier** | Verify cryptographic protection, issuer, audience, time, token type, and usage conditions | Reading the payload or verifying a signature alone is not enough to allow access |
| **Subject** | The entity the claims refer to, such as an account or a service identity | The subject is not necessarily the holder presenting the token |
| **Policy and state source** | Determine current permissions, account status, revocation, and business constraints | Information inside a JWT does not automatically update when this source changes |

### Two Distinct Information Flows

**The token path** is typically `issuer → holder → verifier`; the holder forwards the token to the API. **The trust establishment path** is the process by which the verifier has preconfigured permitted issuers, algorithms, keys, audiences, and verification rules.

```mermaid
flowchart LR
    I["Issuer<br/>issues JWT"] -->|"JWT"| H["Holder<br/>holds and presents token"]
    H -->|"Request + JWT"| V["Verifier<br/>API receiving token"]
    T["Trust configuration<br/>issuer, keys, algorithms, audience"] -.->|"Verification rules"| V
    P["Current policy / state"] -.->|"Permissions and constraints"| V
    V --> D{"Verification and policy pass?"}
    D -->|"Yes"| A["Allow operation"]
    D -->|"No"| R["Reject"]
```

Crucially, **the verifier must not derive trust decisions solely from data self-declared by the token**. The `iss` claim or `kid` header can help route to an approved configuration/key set, but cannot on their own grant trust to an arbitrary key source or algorithm.

## 3. Overview of a JWT's Lifecycle

The lifecycle can be divided into seven stages:

1. **Trust establishment:** define trusted issuers, keys, algorithms, intended recipients, token types, and acceptance policies.
2. **Issuance:** the issuer authenticates or evaluates grant conditions, creates claims, and signs or encrypts the token according to purpose.
3. **Delivery and storage:** the token reaches the holder over a secure channel and is stored with appropriate protection.
4. **Presentation:** the holder sends the token in a request to the intended service.
5. **Verification:** the verifier checks format, cryptographic protection, origin, audience, time, and constraints.
6. **Usage:** the verifier combines accepted claims with policy and state to decide on the operation.
7. **End of validity:** the token expires, has not yet reached its valid-from time, is revoked, is no longer accepted by policy, or no longer meets trust conditions.

```mermaid
sequenceDiagram
    autonumber
    participant T as Trust Configuration
    participant I as Issuer
    participant H as Holder
    participant V as Verifier / API
    participant P as Policy / State Source
    T-->>I: Issuance rules, keys, and lifetime
    T-->>V: Valid issuers, algorithms, key sources, and audience
    H->>I: Request token per protocol
    I->>P: Check issuance conditions (when needed)
    P-->>I: Permitted info and permissions
    I->>I: Create claims and sign JWT
    I-->>H: Issue JWT over protected channel
    H->>V: API request with JWT
    V->>V: Verify signature and token constraints
    V->>P: Check current permissions / state (if needed)
    P-->>V: Result per policy
    alt Token valid and authorized
        V-->>H: Return permitted result
    else Token invalid or unauthorized
        V-->>H: Reject
    end
```

The diagram illustrates logical responsibilities; **it does not require calling the policy source on every request**. Some systems verify JWTs and apply policies locally; systems requiring immediate revocation or up-to-date permission data may need additional state lookups or synchronization.

## 4. Stage 1 — Establishing Trust Before Issuance

A signature is meaningful only when the verifier knows **which issuer the verification key belongs to**, which algorithms are accepted, and which tokens are permitted. Therefore, trust configuration must exist beforehand, or be established through an authenticated metadata/key distribution mechanism.

Parties must agree on:

| Item | Design question | Risk if omitted |
| --- | --- | --- |
| **Trusted issuers** | Which issuers does the recipient allow? | An attacker stands up their own issuer yet still gets accepted |
| **Verification keys** | From what source are keys obtained, whom do they belong to, and how are they rotated? | Verifying with a key arbitrarily supplied by the token or attacker |
| **Algorithms** | Which algorithms are allowed per issuer/token type? | Algorithm confusion bugs or accepting unprotected modes |
| **Audience** | Which service is allowed to use the token? | A token from one API gets accepted by another API |
| **Token type and purpose** | Access token, ID token, or what message type? | Using the wrong token type for an operation |
| **Lifetime and clock skew** | What is the maximum token lifetime, and how much clock skew is tolerated? | Tokens live too long or are accepted at the wrong time |
| **Claims contract** | Which claims are required, and what are their format and meaning? | Misinterpreting identity, permissions, or context |
| **Revocation and incidents** | Who notifies of leaked keys, locked accounts, or removed permissions? | Continuing to trust tokens when actual conditions have changed |

For example, the orders API trusts only JWT access tokens issued by `https://identity.example.org`, with audience `orders-api`, and protected by an algorithm on the API's allowlist. Having the token set `iss` to this issuer is **not enough**; it must also verify against a key trust-linked to that issuer.

**JWS and JWE are not synonymous:** a **JWS**-formatted JWT provides a signature or MAC mechanism to verify integrity and origin by key; the payload of an ordinary compact JWS remains readable. A **JWE**-formatted JWT uses encryption to protect content confidentiality and integrity of the encrypted data. A system may use a nested structure if both origin verification and content confidentiality are required.

## 5. Stage 2 — Issuance: From Trust Conditions to Claims

### 5.1. Token Issuance Is a Security Decision

The issuer must not blindly sign whatever the holder requests. Before issuing, the issuer must establish the basis for the identity or permissions, validate the scope requested by the holder, and bind the token to the correct audience and expiration.

A logical flow:

1. Receive a request or result from a supported token issuance mechanism.
2. Verify evidence and issuance conditions under current policy.
3. Determine subject `sub`, issuer `iss`, recipient `aud`, permitted permissions/scope, and expiration.
4. Minimize claims to what is needed; avoid putting secrets or unnecessary sensitive data in the payload.
5. Select key and algorithm per configuration; generate the protected JWT.
6. Deliver the token to the holder over a secure channel and log issuance events when operational policy requires.

Example payload of a JWT used to read orders:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "token-7f31",
  "scope": "orders:read"
}
```

The time values are **NumericDate**, representing seconds since the Unix epoch; here the span from issuance to expiration is **900 seconds (15 minutes)**. `jti` is a token identifier that can support identification or anti-replay/revocation mechanisms if the system designs additional state storage. `scope` is a claim per token profile or protocol contract, **not a mandatory core JWT registered claim**.

If the issuer uses compact JWS, the token typically has three segments:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The signature is computed over the representation specified by the JWS standard, not merely over the parsed JSON object. Recipients must use a standards-compliant JWS verification mechanism. Base64url decoding is **not** signature verification and **does not conceal** content.

### 5.2. Meaning of Time Milestones

| Claim | Role in lifecycle | Principle |
| --- | --- | --- |
| `iat` | Issuance time | Supports calculating token age and additional constraints; does not create an expiration on its own |
| `nbf` | Earliest time the token is accepted | Before this milestone, the verifier must not accept the token |
| `exp` | Expiration time | At or after this milestone, the verifier must not accept the token; a small clock skew leeway may apply per policy |
| `jti` | Unique token identifier | `jti` alone does not make a token single-use or revocable |

Under RFC 7519, `exp`, `nbf`, and `iat` are **optional at the core standard level**. A secure API can, and usually should, require `exp` along with specific constraints in its usage contract. Accepting a token missing `exp` must not be decided arbitrarily simply because a library allows parsing it.

### 5.3. Proper Issuance Does Not Guarantee Claims Remain True Forever

Suppose at issuance time, an account has permission `orders:read`. After 5 minutes, an administrator revokes the permission. The previously signed JWT **does not mutate on its own**; its signature and `exp` may remain valid for the remaining 10 minutes.

The issuer must determine lifetimes and mechanisms to reflect permission changes based on system requirements. The verifier must understand that **claims describe an assertion at issuance time**, and do not necessarily reflect the latest state at every moment.

## 6. Stage 3 — Delivery, Storage, and Presentation of the Token

The holder receives the JWT from the issuer and uses it within the granted scope. Transit is part of the trust flow because a stolen JWT can be replayed, especially when it is a **bearer token**.

A common way to present an access token in HTTP:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

This is how a **bearer access token** is used in some protocols, not a mandatory definition of JWT; not every bearer token is a JWT, and not every JWT is an access token.

The holder needs to:

- Use **HTTPS/TLS** and send the token only to the intended endpoint; do not proactively forward it to services with a different audience.
- Restrict read access to the token using storage mechanisms suited to the platform, token lifetime, and threat model.
- Avoid exposing tokens in URLs, logs, error messages, analytics data, and unprotected channels.
- Not infer that decoding the payload on its own means the token is authenticated.
- Not modify claims of a signed JWT; any change requires an authorized re-issuance or token exchange flow.
- Stop using the token after expiration, revocation, or once the session/usage context ends per policy.

**Bearer token:** whoever possesses the token can usually present it. **Sender-constrained token:** some protocols bind the token to a presenter's key or channel, such as DPoP or mutual TLS in appropriate contexts. In that case, the verifier must also verify the binding proof. This is an additional protocol mechanism, **not a default property of JWT**.

Shortening lifetimes and protecting storage help limit risk, but do not replace checking permissions and state at the verifier when required.

## 7. Stage 4 — How Does the Verifier Verify a JWT?

In the example of an access token **signed as JWS**, the verifier performs the following steps. Exact ordering may differ by library and token profile, but **every applicable condition must pass before acceptance**:

1. **Check structure and input limits.** Accept only supported formats and token types; limit size, complexity, and parsing errors.
2. **Identify issuer against trusted configuration.** `iss` from the token is used only to match or select an approved configuration; it does not automatically make any key source trustworthy.
3. **Enforce accepted algorithms.** Do not allow the token to switch to `alg: none`, change key types, or select algorithms outside policy.
4. **Select key from trusted key set and verify signature/MAC.** `kid` can assist in locating a key, but must not be used to fetch or trust an arbitrary key.
5. **Check token context.** Match `iss`, `aud`, purpose, and token type; a token issued for API A is invalid for API B unless a corresponding issuance/exchange rule exists.
6. **Check time.** Check `nbf`, `exp`, and `iat`/token age as required. Clock skew is permitted only within a small, clearly bounded window.
7. **Check claims contract.** Ensure required claims are present, of the right type, have valid values, and do not conflict with the contract.
8. **Evaluate actual permissions and state.** Check operation, resource, subject status, sender constraints, and revocation where applicable.

Conceptual decision flow:

```text
receive request + JWT
  ├─ invalid format/token type?                      → REJECT
  ├─ issuer or key not in trust configuration?       → REJECT
  ├─ disallowed algorithm/invalid signature?         → REJECT
  ├─ wrong audience/purpose?                         → REJECT
  ├─ not yet valid or expired?                       → REJECT
  ├─ missing required claims/contract violation?     → REJECT
  ├─ revoked/insufficient resource permissions?      → REJECT
  └─ all conditions met                              → ALLOW
```

In practice, some conditions may be checked in parallel or by different components. This model emphasizes **fail-closed (deny by default)** if there is insufficient evidence to accept.

### Integrity, Confidentiality, and Validity Are Three Distinct Concepts

| Property | Mechanism / check | What must not be concluded |
| --- | --- | --- |
| **Integrity and origin by key** | JWS verification with a trusted key | Claims are current, business-accurate, or sufficient for access |
| **Content confidentiality** | JWE encryption and encrypted-data integrity check | Content was issued by a specific issuer without appropriate origin assurance |
| **Context appropriateness** | Checking issuer, audience, token type, time, and token profile | The token holder is definitely the subject |
| **Operation permissions** | Authorization policy, resource data, and current state | A valid signature equals access to all resources |

When a JWT is a JWE, the verifier must handle decryption and constraint verification according to JWE structure, and then still decide how to trust the contents per protocol requirements. Do not mechanically apply the rule "a JWT always has three parts": **compact JWS usually has three parts; compact JWE has five parts**.

## 8. Stage 5 — Using Claims to Make Access Decisions

After the token passes the necessary checks, the API can use the claims as **bounded trusted input** for the authorization decision.

For example, a JWT intended for `orders-api` contains:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "exp": 1893456900,
  "scope": "orders:read"
}
```

The API receives the request `GET /orders/987`. Having `scope: "orders:read"` can only be **one condition**. The API must still determine whether account `account-42` has permission to view **order 987**, for example based on ownership, organization, or business rules.

Two requests with the same JWT can lead to two different decisions:

| Request | JWT verification | Business check | Result |
| --- | --- | --- | --- |
| View an order belonging to the account itself | Pass | Allowed | May be accepted |
| View an order belonging to another account | Pass | Not allowed | Rejected |
| Write changes to an order when token has only `orders:read` | Pass | Insufficient scope | Rejected |
| Use orders token at payments API | Wrong `aud` | Never reaches authorization step | Rejected |

**Identity authentication**, **token validation**, and **access authorization** are conceptually distinct steps. A JWT can carry information related to a prior authentication step, but it does not perform login on its own, does not fully replace access policy, and does not grant permissions merely because the holder displays a claim.

## 9. Stage 6 — Expiration and Loss of Validity: Time, Revocation, and Trust Changes

A JWT can **cease to be acceptable** for many reasons, even when the token string has not been altered. Distinguish the following cases:

### 9.1. Expiration via `exp`

Under RFC 7519, if the current time is **no longer before** `exp`, the verifier must reject the token, aside from a small defined leeway to handle clock skew. An expired token must not continue to be used merely because the holder still possesses it.

```text
Example of a token with an intended 15-minute validity

T0                     T0 + 15 minutes
|----------------------------|
iat, nbf                      exp
^                             ^
May be accepted               Expired by time
(if all other checks pass)    (rejected)
```

`exp` **does not delete the token from the device**. The holder may still see the token string, but the verifier must reject it once the token no longer meets time conditions.

### 9.2. Not Yet Valid via `nbf`

A token with `nbf` in the future is not permitted for use before that timestamp. This is a **not-yet-valid** state, not "expired". If `nbf` exceeds `exp`, the token has no valid usage window under standard time checks.

### 9.3. Early Revocation

Revocation is the decision to stop accepting a token **before `exp` is reached**, for example when a user signs out of all devices, an account is locked, or a token compromise is detected.

A signed JWT has no universal immediate revocation mechanism built into the string. A system may apply one or a combination of approaches:

| Mechanism | How it works | Trade-offs |
| --- | --- | --- |
| **Short-lived access tokens** | Reduces how long an old token remains usable | Does not guarantee immediate revocation within the remaining window |
| **Revocation list / denylist by `jti` or token fingerprint** | Verifier checks blocked tokens | Requires storage, synchronization, cleanup, and availability guarantees |
| **Session/account/permission status checks** | Verifier checks latest state when needed | Increases dependency and lookup cost; requires policy when state source is unavailable |
| **Introspection or centralized verification** | Recipient queries an authoritative service about the token via an appropriate protocol | Reduces independence of local checks; requires latency and availability management |
| **Rotating or distrusting the signing key** | Verifier stops accepting signatures from the removed key | Can invalidate many tokens signed with the same key; primarily an incident or key lifecycle measure |

**Signing out on the holder only deletes the token where the holder controls it**; if a bearer token has been copied, local deletion does not automatically invalidate copies across all verifiers. Corresponding revocation policies or risk-reduction mechanisms are needed.

### 9.4. Permissions or Business State Change

While a JWT has not expired, permissions in the system may have changed. For example:

- `10:00`: issuer issues a token with `orders:read`, expiring at `10:15`.
- `10:05`: order-reading permission is revoked.
- `10:06`: holder presents the old JWT with signature and expiration still valid.

If the verifier **trusts only the issued permission claim and does not check updated status**, the request may continue to be accepted until `10:15`. If the business requirement is to block immediately at `10:05`, the system must have a mechanism for the verifier to learn of that change. Short lifetimes only **shorten the risk window**, they do not cause claims to self-update.

### 9.5. Signing Key Revocation or Rotation

Issuers typically rotate keys under a controlled process:

1. Provide the new verification key via a trusted source.
2. Begin signing new tokens with the new key.
3. During the transition window, verifiers may still need to verify valid tokens signed with the old key.
4. Stop trusting the old key when the planned window ends, or sooner during a security incident.

**Routine key rotation** does not necessarily invalidate all old tokens immediately. **Key compromise** is a different situation: scope of impact must be assessed, issuance with the compromised key halted, and verifiers coordinated to stop trusting that key according to urgency.

A `kid` in the header is only a **key-selection hint**, not proof that the key belongs to the issuer or remains trusted. The verifier must select from keys within the established trust set.

### 9.6. Token No Longer Matches Usage Context

A token that has not passed `exp` is still rejected if:

- It is sent to an API not included in `aud`.
- The verifier updates its policy and no longer trusts that issuer, algorithm, or token type.
- Required claims no longer satisfy the enforced contract.
- The token requires sender-binding proof, but the holder fails to prove it.

Therefore, **"loss of validity" in practice is broader than "past `exp`"**.

## 10. Token Refresh and Session Continuation: New Lifecycle, New Decision

In some systems, after an access token expires, an application can request a new access token via a **refresh token** mechanism or re-issuance flow. This is a function of **session management protocols and policies**, not a built-in capability of JWT.

```mermaid
sequenceDiagram
    participant H as Holder
    participant I as Issuer / Authorization Server
    participant V as API
    H->>V: Send expired access token
    V-->>H: Reject expired token
    H->>I: Request new token via permitted mechanism
    I->>I: Verify refresh credential and current policy
    alt Valid request
        I-->>H: New access token, new expiration and claims
        H->>V: Send new access token
        V-->>H: Result per verification and permissions
    else Invalid
        I-->>H: Deny re-issuance
    end
```

Key points to remember:

- Access tokens and refresh tokens **have different purposes**. A refresh token is not necessarily a JWT, and typically refresh tokens are not used to call resource APIs.
- A new JWT carries **new expiration, identifier, and claims** per policy at issuance time; it is not "extending the signature" on the old token.
- The issuer can deny re-issuance if the session is closed, the account is locked, or the refresh credential is invalid.
- Refresh tokens typically require strict protection because they can be used to obtain additional access tokens; rotation and reuse detection mechanisms may be appropriate depending on the model.

## 11. Lifecycle State Model

The lifecycle can be expressed as a state model to aid event analysis:

```mermaid
stateDiagram-v2
    [*] --> DuocPhatHanh: Issuer issues JWT
    state "Issued" as DuocPhatHanh
    state "Not yet valid" as ChuaHieuLuc
    state "Potentially acceptable" as CoTheChapNhan
    state "Rejected" as BiTuChoi
    DuocPhatHanh --> ChuaHieuLuc: nbf in the future
    DuocPhatHanh --> CoTheChapNhan: Time and conditions met
    ChuaHieuLuc --> CoTheChapNhan: nbf reached, conditions still met
    DuocPhatHanh --> BiTuChoi: Invalid signature / issuer / aud / policy
    ChuaHieuLuc --> BiTuChoi: Expired or revoked
    CoTheChapNhan --> BiTuChoi: Expired / revoked / trust lost
    BiTuChoi --> [*]
```

The diagram is only a **conceptual model**. A JWT does not carry a live, continuously updated status field. In practice, the verifier **re-evaluates on each use**. In particular, "potentially acceptable" does not guarantee access is granted for every resource; the decision still depends on the request and current context.

In a system lacking revocation or updated-status mechanisms, a token may continue passing local checks after an account is locked. This is a design limitation that must be addressed at the policy layer, not an automatic step of JWT.

## 12. Loss-of-Trust Scenarios and Responses

| Scenario | Indicator | Link to address |
| --- | --- | --- |
| Token payload altered after signing | Invalid signature/MAC | Verifier rejects; holder must not modify token |
| Token signed by an untrusted issuer | `iss` or key fails configuration | Verifier rejects even if signature matches another key |
| Token from service A used at service B | Mismatched `aud` | Verifier B rejects; issuer issues proper audience if allowed |
| Token still valid in time, but subject no longer has permission | Old claims differ from new policy | Verifier looks up or receives status updates if immediate effect required |
| Token exposed on user device | Holder no longer has exclusive control | Protect/wipe storage; revoke and narrow scope/lifetime per model |
| Signing key compromised | Risk of forged valid-looking tokens | Issuer rotates key; verifier stops trusting compromised key; handle related sessions/tokens |
| Key distribution system temporarily unreachable | Unable to fetch needed key | Use only cached keys still permitted by trust policy; do not trust arbitrary keys |
| Verifier clock skewed excessively | Token misjudged on `nbf` or `exp` | Synchronize time; configure small, bounded leeway |
| Access token expired | `exp` reached | Verifier rejects; holder requests new token via protocol if allowed |

### Why "Fail Closed" Matters

If a verifier cannot verify a mandatory condition — such as lacking a trusted key, an unreachable required revocation source, or inability to verify sender-constrained proof — the safe default handling is **do not grant access**. The system must explicitly define behavior when auxiliary services fail, rather than silently skipping checks.

This does not imply making network calls on every request; public keys, policy data, or lookup mechanisms can be appropriately cached. However, caches must have bounds and trusted origins.

## 13. Comparative Example: Three Requests, Same JWT

Suppose a JWT is issued at `10:00`, `nbf = 10:00`, `exp = 10:15`, audience `orders-api`, scope `orders:read`, and the issuer is trusted by the API.

| Time / request | Token status at verifier | Conclusion |
| --- | --- | --- |
| **10:02**, `GET /orders/123`, right audience and ownership permission | Signature, time, issuer, audience all pass; resource policy allows | Accepted |
| **10:06**, same JWT sent to `payments-api` | Signature and time may still pass, but audience does not match | Rejected |
| **10:16**, `GET /orders/123` at `orders-api` | Token has reached `exp` | Rejected |

A variant: permission is revoked at `10:04`, access attempted at `10:05`. If immediate blocking is needed, `orders-api` must have a mechanism to know the permission was revoked **before the JWT expires on its own**. The token cannot transmit information about new events occurring after it was issued.

## 14. Design and Operations Checklist

Before letting a JWT go from issuance to usage, the design team should answer:

1. **Issuance:** What does the issuer assert and on what basis? Are claims, scopes, audience, and TTL constrained?
2. **Trust:** How does the verifier know which issuers, key sources, algorithms, and token types are allowed?
3. **Transport:** How does the holder store and present the token? Are TLS protection, log avoidance, and replay limits in place?
4. **Validation:** Does the verifier check signature/MAC, `iss`, `aud`, `exp`, `nbf`, required claims, and `iat` policy?
5. **Authorization:** Are claims used alongside per-operation and per-resource policies, rather than treating a valid token as sufficient permission?
6. **Revocation:** If a token is leaked, an account is locked, or permissions change, how soon does the verifier know?
7. **Key lifecycle:** Is there a plan for publishing, rotating, retiring old keys, and handling key compromise?
8. **Session continuation:** When an access token expires, on what conditions is re-issuance based? How are refresh credentials protected and revoked?
9. **Failures:** When keys are missing, clocks are off, or status services are unavailable, does the verifier have a clear rejection policy?
10. **Monitoring:** Are verification errors and anomalous events logged at an appropriate level without placing raw tokens in logs?

## 15. Conclusion

**Trust in JWT is a process that is established, verified, and can terminate over time.** The issuer must issue only well-founded claims; the holder must protect the token during storage and transit; the verifier must rely on trusted keys and policies to check the token, then evaluate permissions in the context of the request.

**Expiration** via `exp` is an important mechanism, but it does not solve every case: **early revocation, changed permissions, compromised keys, and wrong audience** can all require a token to be rejected. JWT helps convey protected assertions between parties; information freshness, authorization, and session management still need explicit design.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims, validity times, and JWT representation.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature/MAC verification, protected header, and compact form.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): encryption and data protection.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices in verification, keys, and preventing token context confusion.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer tokens and associated risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint in systems using OAuth 2.0.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): mechanism to query token status in supporting systems.
