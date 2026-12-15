# What Is a Security Token and What Problems Does It Solve?

## 1. From the Login Problem to the Need for Tokens

Suppose a sales system has a web application, a mobile application, and order management APIs. An employee logs in once, then continuously views the order list, updates delivery statuses, and downloads reports. Every HTTP request needs to answer two questions:

1. **Who or which application is making the request?** This is the part related to **authentication**.
2. **Is that principal allowed to perform this action on this specific resource?** This is **authorization**.

If the API required resending the password on every call, the password would pass through many components, it would be difficult to restrict permissions, and it would be hard to invalidate a single access session. If the API simply trusted a `userId` value sent by the browser, an attacker could modify `userId` to impersonate someone else. What is needed is a form of proof that the API can verify according to an agreed trust rule, with a clear permission scope and expiration time.

A **security token** in a software system context is a value or data structure used as an issued **security credential** for the recipient to make access decisions. A token is typically issued after an authentication, authorization, or delegation step; the recipient does not need to receive the user's password again on every request. A token can be a random string, a structured string containing claims, or a value bound to a cryptographic key.

> **Intuitive example:** A password is like the information used to prove identity when applying for an access badge. An access token is like a keycard with an expiration time and a scope of use: only designated doors or services accept it. This analogy only helps visualize the concept; a copied *bearer token* can be reused by someone else if there are no additional protection mechanisms.

A token does not by itself prove that a person is "good" or that a request is "safe". Trustworthiness depends on **who issued it**, **how the recipient verifies it**, **where the token is allowed to be used**, **whether the token is still valid**, and **whether the access permissions match the requested resource**.

## 2. What Problems Does a Token Solve?

| Problem | Role of the token | What the token does not solve on its own |
| --- | --- | --- |
| Do not want to resend the password to every API | The application sends an issued credential, such as an access token | Still requires a secure initial login process or authorization mechanism |
| Multiple services need access control | APIs verify the token under a shared trust relationship with the issuer | Each API must still check permissions on its own data |
| Need to restrict permissions for an application or user | A token can carry `scope`, `audience`, expiration, and other constraints | A broad `scope` or flawed verification still leads to data exposure |
| Want to reduce impact when credentials are leaked | Short-lived tokens, targeted only at the destination API, with revocation/renewal mechanisms | A still-valid bearer token can still be used unauthorizedly |
| Need to maintain user experience after login | Access token for current requests; refresh token can request a new access token | Requires secure management of refresh tokens, sessions, and logout policies |

Therefore, a security token is **one component of an authentication and authorization system**, not a replacement for the entirety of login, access control, secure transport, or session management.

## 3. Participating Parties and Trust Boundaries

In a typical OAuth 2.0/OIDC system, the following roles must be distinguished:

- **Resource owner:** the entity capable of granting access to a resource; usually a user, though not every OAuth flow involves an interactive user.
- **Client:** the application requesting access, such as a web or mobile application.
- **Authorization server (AS):** the server that authenticates/authorizes and issues tokens according to policy.
- **Resource server (API):** the component that holds the data and accepts valid access tokens for the corresponding API.
- **Identity provider (IdP):** the component providing login/identity information; in practice, it may be deployed together with the authorization server.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Application (Client)
    participant AS as Authorization Server
    participant API as Resource Server (API)
    U->>C: Requests to use the application
    C->>AS: Initiates login/authorization (e.g., OAuth + PKCE)
    AS->>U: Authenticates and obtains consent if needed
    AS-->>C: Authorization flow result; issues access token
    C->>API: GET /orders + Authorization: Bearer <token>
    API->>API: Verifies token, audience, permissions, and data
    API-->>C: Returns data or denies access
```

The diagram only illustrates the concept. In **Authorization Code + PKCE**, the initial redirect result is an *authorization code*; the client exchanges the code for tokens via the token endpoint as required by the flow. If the system uses a backend-for-frontend (BFF) architecture, the backend may hold the tokens while the browser only holds a session cookie. OAuth 2.0 specifies an **authorization** mechanism; **OpenID Connect (OIDC)** adds an **identity authentication** layer, which includes the ID token.

The most important trust boundary is: **an API must not trust a token simply because the client sent it**. The API must trust the legitimate issuer through cryptographic verification or by checking with an authoritative server, and it must still enforce the API's own authorization policy.

## 4. Three Axes to Distinguish: Purpose, Format, and Usage Mechanism

A common misconception is calling every token a "JWT". In reality, **intended purpose**, **format**, and **token presentation mechanism** are three distinct characteristics.

### 4.1. Classification by Purpose

| Type | What is it used for? | Correct recipient | Key points to remember |
| --- | --- | --- | --- |
| **Access token** | Grants the client access to one or a group of APIs within the granted scope | Designated resource server/API | Used in API requests; typically short-lived |
| **Refresh token** | Allows the client to obtain a new access token when the access token expires or needs renewal | Authorization server/token endpoint | Do not send refresh tokens to business APIs; must be strictly protected |
| **ID token (OIDC)** | Conveys information about the authentication event and user identity to the client | Designated OIDC client | Do not use an ID token in place of an access token to call an API |
| **Session token/session ID** | Associates requests with a server-managed application session | Session/application server | Often placed in a cookie; the session model may differ from OAuth |

An access token does not necessarily represent a user: in the **client credentials** flow, a token can represent an application or workload. Therefore, one cannot assume `sub` is always a user ID when checking permissions.

### 4.2. Classification by Format

| Characteristic | JWT (*JSON Web Token*) | Opaque token |
| --- | --- | --- |
| Structure | Structured string; usually `header.payload.signature` when it is a signed JWT (JWS) | String carrying no self-interpretable content for the client/API |
| Permission/expiration info | Can contain claims such as `iss`, `aud`, `exp`, `scope` | Typically looked up or verified via the issuing system/introspection |
| How the API verifies it | Verifies signature and claims against trusted configuration; may combine with status checks | Calls introspection or performs a secure lookup at an authoritative source |
| Common advantages | API can verify locally, reducing lookup dependency on each request | Easier to keep token details server-side; revocation status can be checked centrally |
| Trade-offs | Difficult to revoke immediately if the API only verifies signature and expiration | Depends on the verification/status service or cache; must account for latency/outages |

**JWT is not synonymous with access token**: JWT is a **format** that can be used for an access token, an ID token, or other purposes. Conversely, an access token or refresh token can have an opaque format. Opaque is not automatically more secure than JWT, and JWT is not automatically stronger than opaque.

### 4.3. Classification by Presentation Mechanism

With a **bearer token**, whoever *holds* a valid token can present it to request access. For example:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
```

This is why a bearer token must be treated as a secret. **Sender-constrained token** mechanisms such as mTLS or DPoP can bind a token to proof of possession of a cryptographic key, making simply copying the token value insufficient to reuse it. Implementations must verify both the token and the binding proof according to the protocol.

## 5. What Does a JWT Contain, and What Does the API Check?

A common signed JWT consists of three parts encoded with **Base64url**:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

- **Header:** processing metadata, such as the signing algorithm (`alg`) and key identifier (`kid`).
- **Payload:** a set of *claims* (assertions) about the subject, issuer, recipient, validity period, and permission scope.
- **Signature:** signature allowing the recipient to verify integrity and authenticity using the corresponding trusted key.

Illustrative example of a JWT access token **payload** (not a complete usable token):

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800003600,
  "scope": "orders:read",
  "jti": "example-token-identifier"
}
```

| Claim | Meaning | Verification question |
| --- | --- | --- |
| `iss` (*issuer*) | Who issued the token? | Is it the authorization server trusted by the API? |
| `sub` (*subject*) | Subject of the token | Who is this subject, and in what context does the system interpret `sub`? |
| `aud` (*audience*) | Intended recipient of the token | Is the current API among the allowed audiences? |
| `iat` (*issued at*) | Time of issuance | Is it reasonable according to policy and system clocks? |
| `nbf` (*not before*) | Earliest time it can be used | Has the token become valid yet? |
| `exp` (*expiration*) | Expiration time | Is the token still within its validity window? |
| `scope` | Granted permissions, per authorization server/API convention | Does the requested action fall within the allowed scope? |
| `jti` | Token identifier when provided by the issuer | Is it needed for logging, revocation, or reuse detection by design? |

The timestamps above are illustrative Unix timestamp values. Not every token type has all of these claims; the API must enforce the **configured token profile and contract**. For example, `scope` in OAuth 2.0 is typically a space-delimited string, though how permissions are represented can vary by system.

**Base64url is only data encoding, not encryption.** Anyone holding a standard signed JWT can decode and read its header and payload. The signature helps detect tampering and verify the issuing source; it **does not hide the contents**. If payload confidentiality is required, the design can use tokens without sensitive data, opaque tokens, or an appropriate encryption mechanism such as JWE.

A JWT access token verification workflow at an API typically includes the following steps:

1. Accept tokens only over a secure transport channel (typically HTTPS/TLS) and in an allowed location, such as the `Authorization` header.
2. Identify the **expected token type** and configure the trusted issuer, algorithms, and keys; do not allow unverified header data to dictate the verification policy.
3. Verify the signature with a valid key while restricting allowed algorithms. Do not accept `alg: none` or allow symmetric/asymmetric key confusion outside the design.
4. Verify required claims such as `iss`, `aud`, `exp`, `nbf`, and time, token type, client, or subject constraints if required by the profile.
5. Check `scope`/permissions and **permissions on the specific resource** according to business policy. Also check revocation status when required by the architecture.

For opaque tokens, the API does not infer permissions from the string appearance. The API relies on an authoritative component to confirm that the token is active, which API it is intended for, and what attributes it carries—for example, via **token introspection**.

> **Trust boundary warning:** `kid`, `jku`, or other fields in the JWT header are sender-supplied data. Use only keys from pre-configured trusted key sets and endpoints; do not dynamically fetch keys from arbitrary URLs embedded inside the token. When rotating signing keys, the resource server must update keys through a controlled process.

## 6. Token Lifecycle: Issuance, Usage, Expiration, Renewal, and Revocation

```mermaid
flowchart LR
    A[Login or authorization] --> B[Issue access token]
    B --> C[Client stores securely]
    C --> D[Present token to API]
    D --> E{Token and permissions valid?}
    E -- Yes --> F[Allow based on resource]
    E -- No --> G[Deny request]
    F --> H{Expired or needs renewal?}
    H -- Not yet --> D
    H -- Yes --> I[Request new access token if allowed]
    I --> C
    B --> J[Revoke/logout per policy]
    J --> G
```

In practice, "revocation" does not automatically invalidate every issued JWT immediately: if an API only verifies signature and `exp` locally, the token may continue to be accepted until it expires. To respond quickly to logout events, account lockouts, or token leaks, the system needs a corresponding **state management mechanism**, such as introspection, a denylist, token versioning, or short access token lifetimes combined with server-side policies. Each approach has its own costs and limitations.

A common design is to issue **short-lived access tokens** and allow eligible client types to use a **refresh token** to obtain new tokens. Refresh tokens usually have longer-lived privileges and therefore require strong protections: storage appropriate for the client type, binding to the client or a key where possible, **refresh token rotation** with reuse detection, and the ability to revoke on suspected compromise. Not every client or OAuth flow is issued a refresh token.

### How Does a Denied API Call Happen?

Suppose an application sends an access token that only has `orders:read` to modify order `42`:

```http
PATCH /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token_chi_co_orders_read>
Content-Type: application/json

{"status":"SHIPPED"}
```

Even if the signature is valid, `aud` is correct, and the token has not expired, the API must still **deny the write operation** due to missing permission, such as `orders:write`. Even if the token has write permission, the API must still check whether the user or application is allowed to modify **order 42** under business rules.

In HTTP, **401 Unauthorized** generally indicates that the request lacks valid authentication credentials; **403 Forbidden** generally indicates that the credentials were understood but lack sufficient permissions for the operation. The API must return status codes and error details according to the protocol in use, avoiding leaking sensitive data.

## 7. End-to-End Scenario: An Order System with Three APIs

A company uses one authorization server `https://auth.example.com` and three APIs: orders, payments, and reporting. Employee An logs in through the management app. The app is issued an access token with `aud = https://orders-api.example.com` and `scope = orders:read`.

1. **Calling the Orders API:** The Orders API verifies the issuer, audience, token signature or status, expiration, and `orders:read`. It then checks whether An is allowed to view the requested order.
2. **Attempting to call the Payments API:** The Payments API must reject a token intended for the Orders API due to an **audience mismatch**, even though both APIs share the same authorization server.
3. **Attempting to modify an order:** The Orders API must reject the request if `orders:write` is missing. A cryptographically valid token does not mean every action is permitted.
4. **Access token expires:** The client can execute the flow to request a new token if it has valid renewal permissions and mechanisms; otherwise, the user must re-authenticate/re-authorize according to policy.
5. **Device lost or token leak detected:** The system must revoke the session/refresh token and apply a strategy to limit or block still-valid access tokens. Simply deleting the token on the client does not guarantee that a copied token will stop working.

This example demonstrates three distinct layers of defense: **the token is issued from a trusted source**, **the token is intended for the right API and permissions**, and finally **permissions on each individual resource**. The third layer cannot be skipped just because the token has a `sub` or `scope` claim.

## 8. Common Risks and Mitigations

| Risk | Why does it happen? | Mitigation direction |
| --- | --- | --- |
| **Bearer token theft** | XSS, malware, logs, debuggers, URLs/queries, compromised devices | HTTPS, avoid placing tokens in URLs/logs, restrict lifetime and audience, minimize where tokens appear, client-side protection |
| **Token replay** | Attacker resends a captured token or request while the token is still valid | Sender-constrained tokens (DPoP/mTLS) when appropriate; nonces, `jti`, and reuse detection for protocols/operations requiring replay protection |
| **Accepting forged or wrong-purpose tokens** | Missing signature verification, wrong algorithm, ignoring `iss`/`aud`, using ID tokens as access tokens | Verify against an explicit profile, trusted key set, correct issuer, audience, token type, and algorithm |
| **Overly broad permissions** | Non-minimal scopes or API checks only `scope` and skips resource-level checks | Principle of least privilege, appropriate audience, object-level checks, and business policies |
| **Refresh token exposure** | Stored in easily readable locations or shared long-term | Secure storage, rotation and reuse detection, revocation, client/key binding when appropriate |
| **Delayed invalidation** | API verifies JWTs independently and is unaware of revocation events | Short-lived access tokens, introspection/denylist/session state depending on response requirements |
| **Session cookie abuse** | Browsers automatically send cookies on certain cross-site requests, leading to CSRF | Appropriate `Secure`, `HttpOnly`, `SameSite` cookies; CSRF tokens and Origin/Referer checks when needed |

**Regarding token storage:** no single choice fits every application. For web applications, a **BFF architecture keeping tokens on the server while the browser uses an `HttpOnly; Secure` session cookie** generally helps reduce direct token reading by JavaScript; CSRF, XSS, and session protection must still be considered. If an application holds access tokens directly in the browser, keeping them short-lived in memory can limit persistence, though it does not eliminate XSS risk. Avoid storing sensitive tokens—especially refresh tokens—in `localStorage` by default because JavaScript running in the same origin can read it. Mobile applications should use platform-provided secret storage and apply policies specific to public clients.

Tokens **do not replace TLS**. Signature mechanisms do not prevent others from reading a token in transit when transmitted over an insecure channel; an exposed bearer token can still be replayed. Similarly, detecting a copied token is not the same as detecting every fraudulent request originating from a compromised device.

## 9. Misconceptions to Avoid

1. **"If a JWT is signed, the data inside is encrypted."** False: the payload of a standard signed JWT is readable by anyone holding the token string; a signature primarily protects integrity and issuing source.
2. **"Having `scope = orders:read` means you can view every order."** False: scope only expresses permissions at a coarse scope level; the API must check access rights to the specific order.
3. **"Once logged out, all old JWTs become invalid immediately."** Not true by default if the API only verifies signature and expiration without checking revocation status.
4. **"An ID token can be used to call APIs just like an access token."** False: an ID token serves the client in OIDC; a resource server requires an access token with the expected audience and profile.
5. **"OAuth 2.0 requires using JWTs."** False: OAuth 2.0 does not require access tokens to be in JWT format; tokens can be opaque.
6. **"Just hiding the token in the browser makes it safe."** Insufficient: you must account for XSS, CSRF, token privileges, lifetime, transport channel, logging, and revocation capability.

## 10. Takeaways Before Diving Deeper into Token Security

When designing or evaluating a token-based flow, ask in order:

- **Origin:** Who is permitted to issue tokens and how does the API establish trust in the issuer?
- **Purpose:** Is this an access token, refresh token, ID token, or session token? Which party should receive it?
- **Boundaries:** Which audience is the token for, what permissions does it carry, and when does it expire?
- **Verification:** Does the API verify signatures/keys or use introspection, and which claims does it check?
- **Authorization:** Beyond scope, does the API check permissions on the specific data?
- **Lifecycle protection:** How is the token stored, transmitted, renewed, rotated, revoked, and monitored?
- **Incident response:** If a token is stolen or replayed, what mechanisms reduce the impact and exploitation window?

**Conclusion:** A security token is a way of turning an authentication/authorization decision into a verifiable and bounded credential for individual requests. A token's value lies in the **trust model** and **lifecycle controls** surrounding it. Understanding the differences between JWT and opaque tokens, access and refresh tokens, and bearer versus sender-constrained tokens forms the foundation for learning OAuth 2.0/OIDC mechanisms, claim validation, storage, revocation, and theft/replay defenses in subsequent lessons.
