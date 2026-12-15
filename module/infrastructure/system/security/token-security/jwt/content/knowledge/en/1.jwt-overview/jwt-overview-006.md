# Distinguishing JWT from Reference Tokens and Session Identifiers

## 1. Three Values That May Look Similar Yet Carry Different Meanings

When a client sends a string to a server to prove authorization, that string may be:

- **JWT (JSON Web Token):** a token carrying a set of claims represented in a standardized format; the recipient can verify its signature or decrypt it according to a configured mechanism.
- **Reference token / opaque token:** an unpredictable value that does not reveal business information on its own; the server uses it as a lookup key for state or permissions stored elsewhere.
- **Session identifier / session ID:** a value used to identify a login session or interactive session created and managed by the server.

All three can be transmitted as character strings and sent over HTTP. Therefore, looking at a string like `eyJ...` or a random string is not enough to know which type it is. **One must identify the role and how the recipient processes that value.**

An easy point of confusion: reference tokens and session IDs are often both opaque values used to look up server-side data. They can have similar technical forms, and may even both be stored in cookies or headers. However, **a reference token typically represents a credential/access right**, whereas **a session ID identifies a session state**. The two concepts can be combined in an architecture, yet should not automatically be treated as synonymous.

This content falls under the **Security - JSON Web Token (JWT)** domain from a general security perspective, independent of programming languages and frameworks.

## 2. Distinguishing by Nature

| Criterion | JWT | Reference / opaque token | Session identifier |
| --- | --- | --- | --- |
| Nature | Token format containing claims | Reference value pointing to server-side state/credentials | Identifier of a session |
| Self-describing content | Typically has claims readable after decoding (if JWS) | Carries no self-interpretable claims per contract; requires lookup | The ID itself does not necessarily contain session information |
| Verification method | Verify signature/MAC or decrypt, then check claims and policy | Query data store or call introspection service per design | Look up session record and check status, expiration, and subject |
| Primary state | Can be carried in claims; system may still hold additional state | Typically resides server-side | Resides in session store or session management service |
| Revocation | No universal immediate revocation built into the JWT string; requires additional design | Reference can be invalidated on the server | Session record can be terminated/invalidated |
| Exposed data | JWS payload is typically readable; JWE can encrypt | Value does not reveal claims on its own, yet remains a sensitive credential | ID should not contain personal data; session record is kept server-side |
| Common uses | Self-contained access token, ID token in OIDC, assertion | Opaque access token or reference credential | Session cookie of a web application |

Not every JWT is an access token; not every access token is a JWT; and not every session ID is an access token. These concepts belong to different layers: **JWT is about format**, **reference token is about lookup indirection**, and **session ID is about the state object being identified**.

## 3. JWT: Self-Contained Token Carrying Protected Claims

JWT is specified in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519). A JWT carries a JSON claims set, for example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "exp": 1893456900,
  "scope": "orders:read"
}
```

In the example:

- `iss` identifies the asserted issuer.
- `sub` is the subject referred to by the token.
- `aud` identifies the intended recipient.
- `iat` and `exp` are issuance and expiration times in NumericDate, typically measured in seconds since the Unix epoch.
- `scope` is a claim per usage convention/profile, not a mandatory core JWT registered claim.

### 3.1. How the Recipient Validates

A compact JWS-formatted JWT typically has three parts:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

The recipient can read the header and payload after Base64url decoding, but must verify the signature/MAC using a key from a trusted source before using the claims. Base64url is **not confidential encryption**.

Typical validation flow:

1. Parse the token in a supported format and enforce input size limits.
2. Identify the configured issuer and trust policy.
3. Accept only allowed algorithms; select the key from a trusted source.
4. Verify the signature/MAC or decrypt the JWE strictly per policy.
5. Check issuer, audience, token type, time, and required claims.
6. Apply permission policy to the operation and resource.

**Never trust claims merely because parsing succeeded.** Even a JWT with a valid signature is not necessarily permitted for use at the API receiving it.

### 3.2. State Inside JWT and State Outside JWT

JWT is often called *self-contained* because it carries enough claims for the recipient to evaluate many conditions without querying a data store on every request. However, that does not mean the system has no state:

- The issuer still manages keys and issuance policy.
- The verifier may maintain a denylist or revocation state.
- The system may check account or session status.
- The token may carry `jti` to support identification, yet `jti` by itself does not create revocation capability.

If permissions change after a JWT is issued, claims inside the token do not update automatically. If immediate revocation is needed, the system must add a mechanism for verifiers to know the token or session has been invalidated.

## 4. Reference Token: Value Referencing Server-Side State

### 4.1. Nature of a Reference Token

A reference token (often called an **opaque token**) is a string generated with sufficient unpredictability for the client to present to the server. This string does not carry a set of claims that the resource server can trust simply by decoding. Instead, it acts as a **lookup key**:

```text
Client sends reference token
          |
          v
Resource server / inspection service
          |
          v
Look up token in data store
          |
          v
Read status, subject, audience, scope, expiration
          |
          v
Accept or reject per policy
```

The token value may be a random string containing no readable user ID, scope, or expiration time. The server maintains the corresponding information in a database or token management service.

### 4.2. Reference Access Token Validation Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Resource server
    participant AS as Authorization server / Token store
    C->>API: API request + opaque access token
    API->>AS: Lookup / token introspection
    AS->>AS: Check status, expiration, permissions
    AS-->>API: active + metadata per policy
    alt Token active and authorized
        API-->>C: Return permitted result
    else Token inactive or unauthorized
        API-->>C: Reject
    end
```

In OAuth 2.0, **Token Introspection** is standardized in [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). The resource server can ask the authorization server about a token's status via the introspection endpoint when supported by the system. RFC 7662 defines a response with an `active` field and optional metadata such as scope, client, subject, audience, issuer, or expiration depending on policy.

Not every reference token is required to use RFC 7662. An internal system may query its data store directly or use a custom protocol. What matters is that **the recipient needs an authoritative data source to know whether the token is still active and permitted for use**.

### 4.3. Advantages and Trade-Offs

| Advantage | Trade-off |
| --- | --- |
| Can be revoked centrally by invalidating the record | Resource server needs access to the data store or inspection service |
| Updated permissions and status can be reflected quickly via lookup | Increases latency and dependency on availability of the state service |
| Token string does not reveal claims on its own | Server must protect the token store and metadata |
| Token is usually shorter than a JWT with many claims | Requires managing mapping from token to subject, audience, scope, and expiration |
| Easier to enforce centralized policies | Caching status can delay revocation awareness if not carefully designed |

Opaque does not mean non-sensitive. If the token is stolen, an attacker can still use it according to its granted permissions. Reference values must have high entropy, be transmitted over secure channels, and be protected during storage.

## 5. Session Identifier: Identifier of a Session

### 5.1. What Does a Session ID Identify?

A session identifier (session ID) is a value used by the server to recognize a **specific session record** across subsequent requests. After a user authenticates successfully, the server can create a session and generate a random session ID. The client holds this ID, usually in a cookie, and sends it back when accessing the application.

Example:

```http
Set-Cookie: session_id=<random-session-id>; Secure; HttpOnly; SameSite=Lax; Path=/
```

The cookie carries only a reference identifier. The server looks up the corresponding session record, which may contain:

- Authenticated subject or account.
- Session creation time and last activity time.
- Idle timeout and absolute timeout.
- Authentication level or multi-factor authentication status.
- Client/device and risk attributes per policy.
- Active, locked, or terminated status.
- Links to related permissions or credentials if the architecture requires.

A session ID **is not a user identity** and should not directly contain personal information or permissions in readable form. It is a secret value capable of referencing session state.

### 5.2. Server-Side Session Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / Client
    participant A as Application
    participant S as Session Store
    U->>B: Complete login flow
    B->>A: Submit authentication result
    A->>S: Create session record + new session ID
    S-->>A: Created session record
    A-->>B: Set-Cookie with session ID
    B->>A: Subsequent request + cookie
    A->>S: Look up session ID
    S-->>A: Session status
    A->>A: Check session and access policy
    A-->>B: Result
```

A session can be terminated by invalidating the record server-side. From the moment state-checking components observe the change, the old session ID no longer represents an active session.

### 5.3. Session ID Is a Sensitive Credential

In a typical session cookie model, anyone who obtains the session ID can attempt to impersonate the corresponding session. Therefore:

- Generate IDs using a cryptographic random source with sufficient entropy and unpredictability.
- Use HTTPS/TLS; set appropriate cookie flags such as `Secure`, `HttpOnly`, and `SameSite`.
- Do not place session IDs in URLs, logs, or error messages.
- Regenerate a new ID after login and upon privilege escalation to prevent session fixation.
- Destroy or invalidate the session server-side on logout, expiration, or detected compromise.
- Implement anti-CSRF protections if browsers automatically send cookies in cross-site requests; `SameSite` is helpful, though not always sufficient on its own.

A session ID does not protect against XSS or CSRF by itself. `HttpOnly` restricts reading cookies from scripts, yet malicious code running within the origin can still perform actions on behalf of the user. Application-level defenses remain necessary.

## 6. Reference Token and Session ID: Similar in Form, Different in Semantics

This is the most easily confused area because both can be random strings and both require server-side lookups.

| Question | Reference token | Session ID |
| --- | --- | --- |
| What does it reference? | A credential/token record and access permission metadata | A login/interactive session record |
| Typical recipient | Resource server or authorization server depending on flow | Application or session management service |
| Looked-up state | Token active/revoked, subject, client, scope, audience, expiry | Session active/ended, subject, idle/absolute timeout, authentication level |
| Primary purpose | Prove the client holds a credential issued to access resources | Link requests to the same authenticated session |
| Revocation | Invalidate token record or revoke per protocol | End/invalidate session record |
| Scope | Can target one resource server or multiple audiences per policy | Usually bound to a specific application, device, or session |

### 6.1. Can a Session ID Be Used as an Opaque Credential?

Technically, a session ID is usually an opaque value. If a server receives it and looks up state, it resembles a reference token in form. However, the business semantics differ:

- If the value is used to restore an application's logged-in state, it is serving as a **session identifier**.
- If the value is issued as an access credential for a resource server to look up access permissions, it is serving as a **reference access token**.
- An architecture may link a token record to a session record or share an identifier, but must clearly define the policy and scope of each role.

One should not assume a session cookie can be sent to every API as an access token, or that an opaque access token can fully replace an application's session management process.

### 6.2. Why Not Use One String for Every Purpose?

If the same value acts as session ID, access token for multiple APIs, and refresh credential, leaking a single copy expands the blast radius. Different purposes typically require:

- Different audiences and permissions.
- Different lifetimes and revocation mechanisms.
- Different storage locations and transport channels.
- Different rotation, status-check, and monitoring policies.

Separating credentials by purpose enables tighter permission scoping and more precise revocation. If a system intentionally unifies them, it must carefully evaluate the risks and apply equivalent controls.

## 7. How the Three Models Operate in the Same Architecture

Suppose an organization has a web browser, an identity service, and an orders API. Different models can be implemented:

### Model A — JWT Access Token

1. The user logs in through the identity service.
2. The service issues a JWT access token with `aud: "orders-api"`, appropriate scope, and short `exp`.
3. The browser or an authorized client component holds the token.
4. The orders API verifies the signature using a trusted key and checks issuer, audience, time, and permissions.
5. If early revocation is needed, the system adds state or other verification policies.

### Model B — Opaque Reference Access Token

1. The user logs in and is issued a random access token.
2. The client sends the token to the orders API.
3. The API looks up the token or calls introspection.
4. The authoritative service returns active status, audience, scope, and expiration.
5. When the token is revoked, the record is invalidated; subsequent checks receive an inactive status subject to data/cache freshness.

### Model C — Session ID for a Web Application

1. The user logs in to the application.
2. The application creates a session record and sends a session ID via a secure cookie.
3. Subsequent requests carry the cookie; the application looks up the session record.
4. Upon idle timeout, absolute timeout, or logout, the application invalidates the session.
5. If the application needs to call separate APIs, it can use other API-appropriate credentials rather than automatically using the session ID as an access token.

The three models are not mutually exclusive. An application can use a session ID between the browser and the web app, and then use separate access tokens between the backend and APIs. Those access tokens can be JWT or opaque depending on the architecture.

## 8. Operational Comparison: State, Revocation, and Availability

| Aspect | Self-contained JWT | Reference token | Session ID |
| --- | --- | --- | --- |
| Initial decision source | Claims protected by the issuer | Token record in authoritative store/service | Session record in session store |
| Per-request processing | Can be local after verification | Usually requires lookup or cached result | Usually requires lookup or cached session state |
| Reflecting permission changes | Old claims may remain valid until `exp` without extra checks | Token/scope status can be updated at the store | Session status can be updated, though resource permissions may still need separate checks |
| Early revocation | Requires denylist, introspection, status checks, or another strategy | Invalidate record; immediacy depends on cache/sync | Terminate session record |
| Network dependency on verification | Can be low if keys are cached and no lookup is needed | Usually higher due to central state requirement | Usually requires available session store |
| Management overhead | Keys, issuer, algorithms, lifetimes, and policy | Token generation, storage, lookup, revocation, and store protection | ID generation, state storage, timeouts, rotation, and cookie protection |
| Client-held data | Token can be long and contain readable claims | Reference string is usually short | Session ID is usually short, contains no state |

### Caching Changes the Immediacy of Revocation

Even with reference tokens or session IDs, storing state server-side does not guarantee everywhere knows about changes instantaneously. If a resource server caches introspection results for 5 minutes, a freshly revoked token may still be accepted while the cache remains valid. Cache durations must be chosen according to security requirements and load capacity.

With JWT, public key caches also need update policies when a key is distrusted. Caching must not turn stale data or unverified sources into trusted authorities.

## 9. Example Choices by Need

| Need | Potentially suitable model | Reason |
| --- | --- | --- |
| Multiple APIs need local claims verification, reducing central lookups | JWT access token | Can verify with trusted keys and check audience/claims |
| Need centralized revocation and reflecting latest token status | Reference access token | Has a state record that can be invalidated and looked up |
| Web app needs to maintain login state and server-side logout | Session ID | Sessions have records, timeouts, and centralized termination |
| Browser calls web app, backend calls multiple APIs | Session ID at browser boundary; separate access tokens at service boundary | Separates credentials by purpose and audience |
| Offline verification required, yet emergency revocation still needed | JWT combined with status check/denylist mechanism | Retains local verification while adding a revocation path |

No single option is always better. Evaluate the number of resource servers, revocation requirements, availability, latency, data sensitivity, key management capability, and threat model.

## 10. Common Design Mistakes

1. **Calling every credential string a JWT:** opaque tokens and session IDs do not become JWTs merely by being sent in headers or cookies.
2. **Assuming JWT is always stateless:** the system may still need revocation state, sessions, accounts, and permissions.
3. **Assuming opaque tokens are safe because they are unreadable:** a leaked token can still be used as a bearer credential.
4. **Using session IDs as access tokens for all APIs:** session IDs usually have application-session scope; APIs need appropriate credentials and audiences.
5. **Using access tokens as refresh tokens:** the two types have different purposes, recipients, and policies.
6. **Trusting a long-lived session ID:** needs rotation after authentication/privilege elevation, timeouts, and invalidation when the session ends.
7. **Assuming server-side revocation is always instantaneous:** caches and synchronization can create a window accepting revoked tokens.
8. **Putting sensitive data into JWS JWTs:** the payload can be read; signing is not encryption.
9. **Failing to verify audience and scope:** a credential valid at one API is not automatically valid at another API or for another operation.
10. **Only deleting cookies on logout:** if the session or refresh credential remains active server-side, corresponding state must be handled.

## 11. Checklist When Analyzing a Credential

When encountering a value called a "token" or "session", ask:

1. Is this value a **JWT format**, a **reference credential**, or a **session identifier**?
2. Does it represent access rights, session state, or merely an object identifier?
3. Does the recipient verify via signature/key or where does it look up state?
4. Which audience, client, device, or service is the credential intended for?
5. What is its lifetime and what conditions render it inactive?
6. Through what mechanism does revocation take effect? How much delay do caching and synchronization introduce?
7. Is it stored and transmitted via cookie, header, or which channel? Are there CSRF, XSS, or replay risks?
8. Is it reused across multiple purposes? Can credentials be separated to reduce blast radius?

## 12. Conclusion

JWT, reference tokens, and session IDs may all be character strings sent by a client to a server, yet **they do not share the same meaning**:

- **JWT** carries claims in a standardized format and can be protected by signature/MAC or encryption.
- **Reference token** is a value referencing a credential and state managed server-side.
- **Session ID** identifies a login or interactive session managed server-side.

Reference tokens and session IDs can both use lookup mechanisms, yet one typically represents token access rights while the other represents session state. Secure design requires clearly defining the purpose, audience, storage location, verification method, lifecycle, and revocation mechanism for each value.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): integrity protection and signatures.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting token status at the authorization server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation in OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage and risks.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookies and HTTP state management mechanisms.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): practices for protecting session IDs and login sessions.
