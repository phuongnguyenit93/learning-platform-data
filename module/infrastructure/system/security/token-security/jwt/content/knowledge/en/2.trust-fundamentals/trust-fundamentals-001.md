# Distinguishing Authentication, Authorization, and Data Integrity

In security systems using JSON Web Tokens (JWT), the three concepts of **authentication**, **authorization**, and **data integrity** often appear within the same processing flow. Although related, they answer different questions and must be verified independently. This forms the trust foundation for designing and evaluating JWT security mechanisms for web applications, APIs, services, and distributed systems in any programming language.

## 1. Three Distinct Security Questions

| Concept | Question to Answer | Common Evidence or Mechanism | If Verification Is Missing |
| --- | --- | --- | --- |
| **Authentication** | Who is the interacting party confirmed to be, or which entity are they representing? | Password combined with MFA, security keys, certificates, login sessions, or credentials issued by a trusted issuer | Requests may be attributed to the wrong entity or accepted without a trustworthy identity |
| **Authorization** | Which **actions** is that entity allowed to perform on which **resources**, under which **conditions**? | Access policies, permissions, scopes, roles, ownership, resource attributes, and context | Legitimate users may read or modify data beyond their permitted privileges |
| **Data integrity** | Has the content been modified without authorization within the protected scope? | Digital signatures, Message Authentication Codes (MAC), integrity mechanisms in authenticated encryption, TLS in transit | Tampered content may be used as valid data |

Two related properties must also be distinguished:

- **Origin authenticity:** who or which party issued/asserted the content? A signature or MAC can help verify the issuing source when keys are properly managed and bound to a trusted party.
- **Confidentiality:** can an unauthorized party read the content? Encryption and access control address this; a digital signature by itself does not conceal content.

Example: Alice successfully logs into an invoicing service. The server can authenticate that the request uses Alice's credentials, yet it must still check whether Alice is authorized to view **invoice #42**. If an attacker alters the token content from Alice to administrator, signature verification will detect the modification when the token is properly signed and verified. All three checks are simultaneously necessary.

## 2. Authentication: "Who Is Interacting?"

**Identity** is how a system recognizes an entity: a user, service, device, or application. An identifier like `user-42` is merely a name/key for identification. **Authentication** is the process of verifying evidence to establish trust that the interacting entity matches the claimed identity or possesses the appropriate credentials.

A common flow:

1. The user proves their identity to the authentication system, for instance via a password and an additional authentication factor.
2. The token issuer, after checking necessary conditions, issues a token containing *claims* about the subject, intended use, and validity period.
3. The API receives the token in a subsequent request and verifies that the token was issued by a trusted source, is intended for this API, and is still valid.
4. The API establishes the **principal context** for the request; only then does it decide whether that principal is allowed to perform the operation.

JWT does not perform the initial login step by itself. JWT is a **format carrying claims**. A validly signed JWT can help the recipient trust that the claims were not altered after being issued by the holder of the signing key. However, the recipient still needs to know **whether the issuer is trusted**, whether the token is used for the right purpose, and whether conditions are met to accept the current request.

### Identity in a JWT Does Not Equal User Presence

The `sub` (*subject*) claim may identify a user, an application, or another principal. Reading the `sub` string from the payload proves nothing on its own: a payload can be crafted or arbitrarily altered before the token is verified. Even after verifying the token, `sub` indicates **the subject asserted by the issuer**, and does not necessarily prove that the person themselves is actively operating at the moment of the request.

In particular, with a **bearer token**, whoever possesses a valid token typically has the ability to use that token. If the token is stolen, the signature remains valid even though the request sender may be an attacker. Measures such as TLS, protecting token storage, short lifetimes, detecting or revoking exposed tokens, and sender-constrained tokens (where appropriate) address these additional risks.

## 3. Authorization: "What Can Be Done on Which Resource?"

Successful authentication is an **input** to an authorization decision, not the authorization decision itself. The complete question usually takes the form:

> Is principal **S** allowed to perform action **A** on resource **R**, within context **C**?

For example, an API receives `GET /invoices/42` with a valid token containing `sub=user-42` and `scope=invoice:read`. Subsequent checks may include:

1. Is this token granted permission to invoke the invoice-reading function?
2. Does invoice 42 belong to an account, organization, or data partition that `user-42` is permitted to access?
3. Are there additional policies such as restrictions on invoice status, time, device, or approval level?

Only when the required policies are satisfied does the API provide the data. A general scope like `invoice:read` does **not automatically** grant permission to read every invoice in the system.

Common models:

| Model | How Decisions Are Made | Points to Note |
| --- | --- | --- |
| RBAC (*Role-Based Access Control*) | Roles, e.g. `auditor`, are bound to sets of permissions | Roles are one input; resource limits and organizational boundaries are still required |
| ABAC (*Attribute-Based Access Control*) | Attributes of the subject, resource, action, and environment | Suited for rules based on organization, data sensitivity, status, and time |
| Relationship-based or ownership permissions | Relationship between subject and resource, e.g. owner, shared recipient | Relationships must be read from a trusted data source; do not infer from IDs in URLs |
| Scope/permission in an access token | Permissions/scopes granted or delegated by the issuer | Must match the API's policy; scope is typically only a boundary, not a substitute for object-level permission checks |

Claims such as `role`, `permissions`, or `scope` can support authorization decisions **after the token has been verified and its claims validated**. However, they may become stale if a user's permissions change before the token expires. For sensitive permissions or immediate revocation needs, the API may need to look up current policy, use short-lived tokens, or use a revocation/invalidation detection mechanism.

**Practical principle:** enforce authorization where the operation is executed; never assume that because the UI hid a button or the client checked permissions, the API is allowed to skip them.

## 4. Data Integrity: "Has the Content Been Tampered With?"

Integrity aims to detect unauthorized modifications to **the specific data covered by the protection mechanism**.

- **Hash functions** produce a fingerprint of data; a hash by itself does not prove who created the data if an attacker can replace both the data and the hash.
- **MAC/HMAC** verifies integrity and origin authenticity among parties that share the same secret key.
- **Asymmetric digital signatures** use a private key to sign and the corresponding public key to verify; they provide trust only when the verification key is genuinely bound to the intended issuer.
- **Authenticated encryption** can simultaneously provide confidentiality and integrity verification of the encrypted message.
- **TLS** protects the connection in transit, but does not by itself replace authorization checks or the correctness of stored data.

### What Does a JWT Signature Protect?

JWTs are commonly issued in **JWS Compact Serialization** consisting of three dot-separated parts:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

Example of a **decoded header and payload for illustration**, not a complete token.

Header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT"
}
~~~

Payload:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "exp": 2000000000,
  "scope": "invoice:read",
  "tenant_id": "org-7"
}
~~~

In JWS, the signature/MAC is computed over the **Base64url-encoded representation of the header and payload according to the JWS format**. If `sub` is changed from `user-42` to `admin`, the scope is altered, or the header is modified without being able to regenerate a valid signature, verification must fail. However:

- Base64url is only a **representation encoding**, not encryption for confidentiality: anyone who sees a JWS can read the header and payload.
- A valid signature does not assert that the claims reflect the current state of the database, does not prove that the token holder is the real subject, and does not mean all operations are permitted.
- A token signature does not automatically protect the body of an HTTP request, data stored in a database, or returned responses. Each part requires protection mechanisms at its appropriate scope.
- JWTs can also be protected as **JWE** (encrypted; Compact Serialization typically has five components), or have unsigned representations. Therefore, never assume every JWT string is signed just because it is called a JWT.

**HS256** is an example of a MAC algorithm using a shared secret key; **RS256** is an example of an asymmetric signature using a private/public key pair. The choice must follow the system's trust configuration; never allow a token to unilaterally specify an algorithm or key source outside the allowed policy.

## 5. How Does JWT Fit Into a Decision Chain?

~~~mermaid
flowchart TD
    A["Request arrives at API with access token"] --> B{"Token provided and well-formed?"}
    B -- "No" --> X["Reject: no valid authentication credentials"]
    B -- "Yes" --> C{"Cryptographic verification with trusted key and allowed algorithm?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Validate claims: issuer, audience, expiration, purpose?"}
    D -- "No" --> X
    D -- "Yes" --> E["Establish principal context and relevant permissions"]
    E --> F{"Does policy allow this action on this resource?"}
    F -- "No" --> Y["Reject due to insufficient permissions"]
    F -- "Yes" --> G["Execute and return result"]
~~~

The diagram illustrates a case where an API uses a signed JWT access token. In HTTP APIs, missing/malformed/invalid authentication credentials typically correspond to **401 Unauthorized** (with an appropriate authentication challenge); an accepted identity lacking sufficient permissions typically corresponds to **403 Forbidden**. Specific response codes also depend on the API contract and policies to avoid disclosing resource existence.

### Why Must Both the Signature and Claims Be Verified?

Suppose the system receives a token with a cryptographically valid signature. That is still **not enough** to accept it:

| Check | Meaning | Example Failure Even With a Valid Signature |
| --- | --- | --- |
| Trusted key and algorithm | Verify using a key bound to an issuer trusted by the system; accept only allowed algorithms | Token from an unknown source or misconfigured algorithm |
| `iss` (*issuer*) | Token was issued by an accepted issuer and matches the verification key set | Token issued by another provider |
| `aud` (*audience*) | Token is intended for this specific receiving API/service | Valid token for service A sent to service B |
| `exp` (*expiration time*) | Not expired per policy, potentially accounting for small clock skew | Previously valid token that has expired |
| `nbf` (*not before*) | Not used before the allowed time, if this claim is present | Token issued for a future time |
| `iat` (*issued at*) | Issuance timestamp, if present; can be used in token age policies | Token too old per custom policy even before `exp` |
| Token type and purpose | Correct credential type for the flow; can be enforced via `typ` header and specific rules | Client-intended ID token used as an API access token |
| Claims and access context | Subject, scope/permissions, organization, resource, and current state all match | Invoice-read scope used to access another organization's invoice |

These fields are not mandatory in **every** JWT per the standard: the application must specify exactly which claims are required for each token type and reject tokens that do not satisfy that contract. Simply decoding the payload, reading `role`, or comparing `exp` alone must never be considered complete token verification.

## 6. Five Easily Confused Scenarios

### Scenario A — Modifying a Claim to Escalate Privileges

A client obtains a token with `scope=invoice:read`, edits the payload to `scope=invoice:write`, and sends it to the API. If the API verifies the signature and algorithm properly, the modified token must be rejected. This is an **integrity control**, occurring before the authorization step.

### Scenario B — Valid Token, but the User Is Not Allowed to View the Resource

Alice holds a verified token with invoice-read scope, yet calls `GET /invoices/42` while invoice 42 belongs to Bob. The signature, expiration, and identity may all be valid; the API must still reject the request based on **resource-level authorization**.

### Scenario C — Valid Token Intended for Another Service

An access token signed by a trusted issuer with `aud=service-A` is sent to `service-B`. Although the signature can be verified, `service-B` must reject it due to an **audience mismatch**. This checks that the token is used by the intended recipient, not whether the user has permissions on a particular resource.

### Scenario D — Stolen Token

An attacker copies Alice's still-valid bearer token. The token is unmodified, the signature remains valid, and the claims still represent Alice. This shows that **token integrity does not prevent token theft/misuse**. Transport and storage protection, reduced lifetimes, session/revocation management when needed, and sender-constrained token mechanisms must be considered.

### Scenario E — Permissions Changed After Issuance

Alice has her admin role revoked, yet a previously issued access token still contains `role=admin` and has not expired. The signature proves the token has not been modified, **not that the admin permission is still currently valid**. The system must choose a policy accepting the delay window, reducing TTL, looking up permissions at request time, or implementing token invalidation when permissions change.

## 7. Distinguishing ID Token, Access Token, and JWT

JWT is a **format** for representing claims; **ID token** and **access token** describe **intended usage**. They are not interchangeable:

| Component | Primary Role | Intended Recipient | Notes |
| --- | --- | --- | --- |
| JWT | Way of packaging claims; may be signed or encrypted | Depends on the contract between issuer and recipient | Does not automatically mean "logged in" or "authorized to call API" |
| ID token in OpenID Connect | Conveys information about the authentication event and subject to the client application | Client application with matching audience | Do not use in place of an access token to authorize API calls |
| OAuth 2.0 access token | Represents access granted to a client within specific scopes and conditions | Designated resource server/API | May be a JWT or an opaque string; the API must verify it using the corresponding mechanism |
| Refresh token | Requests new access tokens according to authorization server policy | Token issuer | Not evidence authorizing an API to directly return resource data |

For example, a validly signed and unexpired ID token can still be **invalid for the billing API**, because its audience is typically the client application rather than the billing API. Conversely, an access token issued for machine-to-machine tasks may represent an **application/service** with no logged-in end user.

## 8. Design Principles and Practical Verification

1. **Define trust boundaries:** which issuers the API accepts tokens from, which trusted key set it uses, and for which audience and token type.
2. **Verify before using claims:** check the signature/MAC or corresponding token protection mechanism, enforce an allowlist of permitted algorithms, and verify the key source. Do not rely on an untrusted `alg` or `kid` to trust an arbitrary key pointed to by the token.
3. **Validate expiration and purpose:** require claims appropriate for the token type; check `iss`, `aud`, `exp`, `nbf` when applicable, and system-specific rules for `iat`, `typ`, or additional claims.
4. **Authorize by action and resource:** scope/role are only inputs. Always evaluate ownership, organization/tenant, current conditions, and the principle of least privilege on the server side.
5. **Separate integrity from confidentiality:** signed tokens are generally readable; do not place passwords, secret keys, or unnecessary sensitive data in the payload. Use appropriate encryption when content confidentiality is required.
6. **Reduce the impact of token exposure:** enforce secure transport, protect storage, limit lifetimes, and apply revocation strategies or sender-constrained tokens when the threat model demands it.
7. **Distinguish errors for investigation:** record rejection reasons at an appropriate level (invalid signature, wrong audience, expired, insufficient permissions), while avoiding logging raw tokens or secrets.
8. **Test against independent scenarios:** tampered tokens, expired tokens, wrong issuer/audience, valid tokens with insufficient scope, and valid tokens with sufficient scope but no permission on a specific resource.

### Self-Check Exercise

For each scenario, identify the primary issue:

| Scenario | Primary Issue | Explanation |
| --- | --- | --- |
| Payload is modified while keeping the old signature | **Integrity** | The token must be rejected at the cryptographic verification step |
| Properly signed token but `aud` is a different API | **Token validity/context** | Tokens outside the intended recipient must not be accepted |
| Alice's valid token reads Bob's private data | **Authorization** | Authenticating Alice does not grant permission to Bob's data |
| Attacker uses a stolen valid bearer token | **Credential theft/misuse** | The token retains integrity, but the request sender may be an attacker |
| Sensitive data is exposed when someone Base64url-decodes a JWS payload | **Confidentiality** | Signing is not content encryption |

## 9. Remembering the Relationship Between the Three Concepts

**Authentication** establishes a trusted principal context for a request. **Authorization** decides what that principal can do on a specific resource. **Integrity** detects whether protected content has been modified without authorization. JWTs can carry claims and, when properly protected and verified, support issuer authenticity and claims integrity. JWT **does not by itself replace** initial authentication, per-resource permission checks, protection against token theft, or data confidentiality controls.

### Standards and References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
