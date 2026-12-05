# Session Headers Differ from JWT or OAuth Access Tokens

Spring Session can send a session ID via an HTTP header instead of a cookie. This approach is often useful for mobile apps, desktop clients, or API clients that manage session information themselves. However, putting a session ID in a header does not automatically turn that ID into a JWT or an OAuth access token. All three values may be sent in an HTTP request, yet they represent different mechanisms.

To design properly, you must distinguish **an identifier for a server-side session**, **a token format capable of carrying claims**, and **a credential granting access to resources**. Spring Session manages sessions; JWT defines a token format; an OAuth access token represents authorization issued by an authorization server. A JWT can be used as an OAuth access token, but not every JWT is an access token, and a Spring Session ID is not a JWT.

## 1. What Is a Spring Session Header?

In a Servlet application, Spring Session commonly uses cookies to exchange session IDs. For clients that prefer not to use cookies, you can configure `HeaderHttpSessionIdResolver` to read the ID from an HTTP header. The `xAuthToken()` factory method uses the `X-Auth-Token` header.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class SessionHeaderConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
```

Once the resolver is configured, the client sends the session ID in the header:

```http
GET /api/profile HTTP/1.1
Host: api.example.test
X-Auth-Token: 9f7a...opaque-session-id
```

When the application creates a new session, Spring Session can return the session ID in the corresponding response header. The client must store this value securely and send it back on later requests. The ID is just a lookup key; session data remains stored on the server side via `SessionRepository`, such as Redis or JDBC.

Overall processing flow:

```mermaid
sequenceDiagram
    participant C as API client
    participant F as SessionRepositoryFilter
    participant I as HeaderHttpSessionIdResolver
    participant R as SessionRepository
    participant D as Redis/JDBC
    participant A as Application
    C->>F: Request with X-Auth-Token
    F->>I: Read session ID from header
    I-->>F: Session ID
    F->>R: Find session by ID
    R->>D: Read session data
    D-->>R: Session attributes
    R-->>F: Session
    F->>A: Wrapped HttpSession
    A-->>F: Process request
    F-->>C: Response, possibly with new ID
```

The resolver only decides **where to read and send the session ID**. It does not authenticate users, verify token signatures, or decide API access permissions. Looking up session data belongs to the repository; authentication and authorization belong to the application's security layer.

## 2. A Session ID Is a Server-Side Reference Identifier

A Spring Session ID is typically an opaque string (carrying no directly readable business meaning). When the client sends the ID, the application uses that ID to locate the session in the repository. Attributes, last-accessed timestamps, and inactivity timeouts live in the server-side session data.

Characteristics of a session ID:

- **References server-side state:** If the repository has no matching session, the ID cannot restore any state.
- **Does not self-describe identity or permissions:** The ID does not contain claims such as user ID, roles, scopes, or audience for a client or resource server to interpret on its own.
- **Revocable on the server side:** Invalidating or deleting the session in the repository stops the old ID from restoring the session.
- **Depends on the storage backend:** Multiple instances can accept the same ID if they share access to the repository and compatible namespaces.
- **Is a bearer secret:** Anyone who obtains an active ID can use the corresponding session, so it must be protected like a credential.

Never embed user details, roles, or sensitive data into a session ID. Nor should you construct IDs by concatenating usernames, timestamps, or sequential numbers. Let Spring Session generate random IDs using the framework's mechanism.

## 3. JWT Is a Token Format, Not Another Name for a Session ID

JWT (JSON Web Token) is a format for representing claims as JSON, typically digitally signed or protected with appropriate cryptography. A compact JWT normally has three dot-separated parts:

```text
header.payload.signature
```

The header describes the token type and algorithm; the payload contains claims; the signature lets the recipient verify integrity and issuer using a trusted key. Signed JWT payloads are normally only Base64URL-encoded, not automatically encrypted. Anyone holding the token can decode and read the payload, so never place passwords or sensitive secrets inside claims.

A JWT can include standard claims such as:

| Claim | Meaning |
|---|---|
| `iss` | Issuer — who issued the token |
| `sub` | Subject — whom the token refers to |
| `aud` | Audience — intended recipients of the token |
| `exp` | Expiration time |
| `nbf` | Time before which the token is not yet accepted |
| `iat` | Time when the token was issued |
| `jti` | Unique identifier of the token |

When verifying a JWT, a resource server must validate the signature with a trusted key and check conditions such as issuer, audience, expiration, and allowed algorithms. Merely decoding the payload or reading `sub` does not prove the token is valid.

A JWT can be verified locally without looking up a session record on every request if the system uses a self-contained token model and the resource server already holds the keys and verification policy. This differs from a session ID: a session ID must be looked up in a repository to restore session state; a JWT carries issuer-signed claims, though it still must be verified before being trusted.

## 4. An OAuth Access Token Represents Authorization

OAuth 2.0 is an authorization framework. An access token is a credential sent by a client to a resource server to request access to resources under granted permissions. The authorization server issues the token following an appropriate grant flow; the resource server validates the token according to the system's format and policy.

An access token can be:

- **Opaque token:** A string containing no directly readable claims. The resource server typically calls an introspection endpoint or equivalent lookup mechanism to check whether the token is valid and what permissions were granted.
- **JWT access token:** A token formatted as a JWT carrying claims about issuer, subject, audience, scopes or authorities, and lifetime. The resource server verifies the signature and claims according to the system's profile.

Thus, an OAuth access token is a credential's role/meaning within an authorization protocol; JWT is a format that can be used to represent that credential. The two concepts are not synonymous.

A typical OAuth Bearer request looks like:

```http
GET /api/orders HTTP/1.1
Host: resource.example.test
Authorization: Bearer eyJhbGciOi...access-token
```

The resource server processes the access token according to its OAuth2 Resource Server security configuration. It checks validity and required permissions, such as scope `orders.read`. Simply having Spring Session present in the application does not cause a resource server to accept or verify an access token.

A refresh token serves a different role from an access token. Clients use refresh tokens with the authorization server to obtain new access tokens under grant rules; never send a refresh token to a resource API as if it were an access token.

## 5. Comparing the Three Value Types

| Criterion | Spring Session ID in Header | JWT | OAuth Access Token |
|---|---|---|---|
| Nature | Server-side session identifier | Token format containing claims | Credential granting access to resources |
| Example transport | `X-Auth-Token: <session-id>` | Often `Authorization: Bearer <jwt>` when used as a credential | Usually `Authorization: Bearer <access-token>` |
| Identity/permission data | Usually stored inside the server-side session | Can carry subject/permission claims | Permissions granted to client/resource; token can be opaque or JWT |
| Verification | Look up session via `SessionRepository` | Verify signature and claims per policy | Verify JWT or introspect opaque token per OAuth configuration |
| Revocation | Invalidate/delete session on the server | Often hard to revoke immediately if verified offline only; requires denylist, introspection, or equivalent | Per authorization server mechanisms: introspection, revocation, short lifetime, or other policies |
| Server-side state | Stateful session | Can avoid per-request session state | Depends on token type and deployment |
| Managing component | Spring Session and repository | Issuer, key infrastructure, and verifier | Authorization server and resource server |

Do not classify a token solely because it is a long string or sent in a header. Check who issued it, what it represents, who verifies it, and how revocation works.

## 6. The X-Auth-Token Header Does Not Mean Authorization: Bearer

By default, Spring Session's `HeaderHttpSessionIdResolver.xAuthToken()` reads the `X-Auth-Token` header. OAuth access tokens are typically sent in the `Authorization` header with the `Bearer` scheme. These two headers carry different semantics.

```http
# Session ID managed by Spring Session
X-Auth-Token: 9f7a...opaque-session-id

# OAuth access token
Authorization: Bearer eyJhbGciOi...access-token
```

If you send a session ID in `Authorization: Bearer`, OAuth2 Resource Server components may treat it as an access token and attempt to validate it with a JWT decoder or introspection. Conversely, sending a JWT access token in `X-Auth-Token` does not make Spring Session verify a JWT signature; the framework treats that value as a session ID and looks it up in the repository.

You can configure `HeaderHttpSessionIdResolver` with another header name, but choose a name that clearly signals its purpose, such as `X-Session-Id` or `X-Auth-Token`, and document the API contract. Avoid using `Authorization` for session IDs if the application also uses OAuth Bearer authentication.

## 7. How Do Spring Security and Session Headers Work Together?

Spring Session manages where sessions are stored and how session IDs are resolved. Spring Security performs authentication and authorization. In a Servlet application using session-based authentication, Spring Security can store the `SecurityContext` in `HttpSession`. When `SessionRepositoryFilter` restores the session, security components can retrieve the context from the session according to Spring Security's configuration.

With a header resolver, the client sends the session ID in a header; the Spring Session filter restores `HttpSession`; then Spring Security uses the application's security configuration to determine the principal and authorities. The header resolver by itself does not prove that a user is logged in.

```mermaid
flowchart TD
    C[Client sends X-Auth-Token] --> F[SessionRepositoryFilter]
    F --> R[SessionRepository: restore HttpSession]
    R --> S[HttpSession / SecurityContext]
    S --> A[Spring Security authenticates context]
    A --> P{Access permitted?}
    P -- Yes --> E[Controller / API]
    P -- No --> D[401 or 403 depending on scenario]
```

On login, the application must create or update the session and let the security layer save the context as configured. On logout, the session must be invalidated so the repository revokes state. After successful authentication, apply appropriate session ID rotation to mitigate session fixation risks. These behaviors are the responsibility of the Spring Security and Spring Session integration, not of the header resolver alone.

An application can also use both OAuth2 Resource Server and Spring Session for separate purposes, but it must clearly define which flows authenticate via access tokens and which use sessions. Avoid letting one endpoint accept both a session ID and a bearer token without explicit precedence and authorization rules.

## 8. Lifecycle and Revocation: Key Differences

### Spring Session ID

A session ID references a session record in the repository. When the user logs out and the application calls `HttpSession.invalidate()`, Spring Session deletes or invalidates the corresponding session. Subsequent requests carrying the old ID will fail to restore the revoked session.

### JWT

Signed JWTs are typically verified offline using a public key. As long as the token has not expired and the signature and claims remain valid, resource servers may keep accepting it. To revoke before `exp`, systems need additional mechanisms such as a `jti` denylist, introspection, key rotation, or short token lifetimes paired with re-issuance flows. Simply deleting a session record in Redis does not invalidate an already-issued JWT.

### OAuth Access Token

Revocation capability depends on token type and authorization/resource server design. Opaque tokens can be introspected to check current status. JWT access tokens are often verified offline, though systems can still apply denylists, introspection, or custom revocation policies. An OAuth token revocation endpoint lets clients request token revocation under authorization server rules; resource servers must actively check status or use appropriate lifetimes for revocation to take effect.

Never trigger a single logout action assuming it automatically revokes every kind of credential. If an application uses both sessions and OAuth tokens, specify whether logout deletes the session, revokes access/refresh tokens, clears client-side tokens, or combines those steps.

## 9. Protecting Session IDs and Tokens in Headers

A session ID sent in a header remains a bearer authentication secret. Any party that obtains an active value can attempt to use the session. Therefore:

- Transmit only over HTTPS; never place session IDs in query strings or URL paths.
- Never log raw header values in access logs, distributed traces, error reports, or analytics.
- Store the ID on the client in platform-appropriate storage; restrict access permissions and storage duration.
- Configure appropriate session timeouts and revoke sessions on logout or detected risk.
- Keep session IDs unpredictable; never construct IDs from user details.
- Never reuse the same value for session ID, access token, and refresh token.

A custom header does not encrypt its contents. HTTPS protects the header in transit; it does not stop misconfigured endpoints, proxies, or internal logs from leaking the value. Audit header logging across reverse proxies, API gateways, and observability systems.

## 10. CORS and CSRF When Clients Send Session IDs via Headers

A browser application calling an API on a different origin may need to send `X-Auth-Token`. Because this is a custom request header, the browser usually sends a CORS `OPTIONS` preflight; the server must allow the specific origin and that header in `Access-Control-Allow-Headers`. Do not indiscriminately enable `*` for origins allowed to access sensitive data.

Unlike cookies, custom headers generally must be added explicitly by JavaScript or the client. This can alter the CSRF surface because browsers do not automatically attach `X-Auth-Token` to every cross-site request. However, do not rely on custom headers as the sole defense. If the API still accepts cookies, or other endpoints rely on automatically sent credentials, you still need an appropriate CSRF policy. CORS is a policy governing which cross-origin requests/responses JavaScript may send or read; it does not replace authentication, authorization, or origin checks for every client type.

Example of a web client sending the header:

```javascript
const response = await fetch("https://api.example.test/profile", {
  method: "GET",
  headers: {
    "X-Auth-Token": sessionId
  }
});
```

The `sessionId` value must come from the application's secure storage. Avoid storing it in locations easily readable by third-party JavaScript if the application's threat model forbids it. For web apps exposed to XSS risks, any credential accessible to JavaScript requires extra protection.

## 11. Example Testing Header Sessions

Suppose an API creates a session when the client calls an initialization endpoint. The response may return `X-Auth-Token`; the client saves the ID and sends it back:

```bash
# First request: the application creates a session if the endpoint requires one
curl -i -X POST https://api.example.test/session/start

# Follow-up request: send back the ID received from the response header
curl -i https://api.example.test/profile \
  -H "X-Auth-Token: <session-id-from-response>"
```

This illustrates the HTTP flow; the session-initialization endpoint must be designed consistently with the application's authentication model. Never expose a public endpoint that lets arbitrary clients obtain an authenticated session without logging in.

Tests should cover:

1. Request without header: application handles it as having no session; endpoints may create a new session if logic requires.
2. Request with valid ID: Spring Session restores saved attributes.
3. Request with non-existent or expired ID: application must not treat it as an authenticated session.
4. Request after logout with old ID: repository does not restore the revoked session.
5. Request to another instance: shared repository restores the same session.
6. Header stripped or overwritten by proxy: observe failure and configure proper header forwarding.
7. CORS preflight: only required origins and headers are allowed.
8. Logs and traces: session ID values are masked or omitted from records.

## 12. When to Use Session Headers, JWTs, or OAuth Access Tokens?

| Need | Typically Suitable Mechanism | Reason |
|---|---|---|
| API client needs server-side state such as a shopping cart or multi-step workflow | Spring Session via headers | Sessions are stored centrally and can be revoked server-side |
| Multiple independent APIs must verify credentials without a per-request session lookup | JWT issued and verified under a clear trust model | Claims can be verified via signature and issuer/audience/expiry policies |
| Client is granted access to a resource server's resources via OAuth | OAuth access token | Token binds to authorization grant, audience, and system scopes/permissions |
| System wants opaque tokens and centralized state verification | Opaque OAuth access token with introspection | Resource server checks status through the authorization server |

No single choice fits every application. Session headers fit when the application needs server-side session state and accepts repository lookups. JWTs help when self-contained tokens with signature and claim verification are needed. OAuth access tokens fit delegation between client, authorization server, and resource server. You can use a JWT-formatted OAuth access token, though that does not make "access token" and "JWT" interchangeable terms.

## 13. Common Design Mistakes

- **Sending a JWT in `X-Auth-Token` and expecting Spring Session to verify the signature:** The resolver treats the value as a session ID and queries the repository; no automatic JWT verification occurs.
- **Sending a session ID in `Authorization: Bearer` and expecting OAuth Resource Server to restore the session:** The resource server processes it using its configured token mechanism and will not look up Spring Session automatically.
- **Assuming the session ID contains permissions:** The ID only references the session; authentication and authorization must rely on `SecurityContext` or the corresponding security mechanism.
- **Only deleting the ID on the client at logout:** The server-side session may remain active; you must invalidate the session in the repository.
- **Assuming session logout invalidates a JWT:** Already-issued JWTs require their own revocation mechanism or policy-driven expiration.
- **Logging headers:** Logs can become a credential leak vector; redact sensitive headers.
- **Allowing all origins to send custom headers:** Overly broad CORS configuration opens unnecessary access surface.

When designing an API, explicitly specify which header carries the session ID, which header carries an access token, which component verifies each credential, and where state is managed. That separation allows Spring Session, Spring Security, and OAuth2 Resource Server to fulfill their exact roles without confusing a session identifier with an authorization token.
