# Designing Clients to Store, Send, and Clear Identifiers Across the Login Lifecycle

When using Spring Session with header-based identification, the client is responsible for storing the session ID received from the server, sending the ID back in requests requiring authentication, and clearing the ID when the session ends. The server remains responsible for storing session state in a repository such as Redis or JDBC. Therefore, client lifecycle design must coordinate with server-side session creation, ID rotation after authentication, expiration, revocation, and logout.

Header session IDs typically fit REST APIs, mobile apps, or clients that do not rely on automatic browser cookies. Spring Session provides `HeaderHttpSessionIdResolver` to read the ID from a request header and return the ID in a response header. This mechanism does not turn sessions into JWTs: the header value remains a stateful server-side session identifier and must be protected as an authentication credential.

## 1. Header-Based Session Identifier Lifecycle

A typical login lifecycle consists of the following stages:

1. **Unauthenticated:** The client does not have a session ID yet, so it sends no identifier header.
2. **Login:** The client sends credentials to the authentication endpoint. The server authenticates the credentials, creates or establishes a session, and returns the session ID in a response header.
3. **Authenticated:** The client stores the ID and sends it in the header of every request that needs the session.
4. **ID Rotation:** If the server changes the session ID, such as for session fixation protection after authentication, the client must update its stored ID from the new response.
5. **Expired or Revoked:** The repository no longer accepts the old ID. The client deletes its local ID upon receiving an authentication result indicating the session is no longer valid.
6. **Logout:** The client sends the current ID to the logout endpoint. The server invalidates the session and responds with an instruction to clear the identifier; the client removes the ID from storage.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring application
    participant R as SessionRepository
    C->>S: POST /login (no session header)
    S->>R: Create/save authenticated session
    R-->>S: Session saved
    S-->>C: Response + X-Auth-Token: id-1
    Note over C: Store id-1
    C->>S: GET /profile + X-Auth-Token: id-1
    S->>R: Find id-1
    R-->>S: Valid session
    S-->>C: Response
    C->>S: POST /logout + X-Auth-Token: id-1
    S->>R: Invalidate/delete session
    R-->>S: Session deleted
    S-->>C: Response instructing to clear ID header
    Note over C: Clear local ID
```

The client only holds the identifier. The decision of whether a session is still valid is always made on the server based on the repository and security policies.

## 2. Enabling HeaderHttpSessionIdResolver in Spring Session

In a Servlet application, you can declare `HeaderHttpSessionIdResolver` as an `HttpSessionIdResolver` bean. The following example uses the `X-Auth-Token` header:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionIdConfiguration {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
```

`xAuthToken()` creates a resolver using the `X-Auth-Token` header. If you want a custom header name, you can use:

```java
@Bean
public HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.header("X-Session-Id");
}
```

Declare only one resolver for the same Servlet configuration. If the application already has a default cookie resolver or another resolver bean, clarify which mechanism is used and avoid registering two competing resolvers. Do not send the session ID via both cookies and headers simultaneously unless there is an explicit compatibility requirement and a clear handling policy.

The resolver provides three operations in the `HttpSessionIdResolver` contract:

| Operation | Role |
|---|---|
| `resolveSessionIds(request)` | Read the session ID from the request header |
| `setSessionId(request, response, sessionId)` | Set the header in the response when an ID needs to be sent |
| `expireSession(request, response)` | Set an expiration header value so the client knows to clear the ID |

With `HeaderHttpSessionIdResolver`, the response header upon expiration typically has an empty value. The client must treat an empty header as an instruction to delete the stored ID. Test the actual response on your Spring Session version to confirm the behavior of the resolver and any intermediate middleware.

## 3. Sample Requests and Responses

### 3.1. Logging In and Receiving the ID

The client sends login credentials without a session ID:

```http
POST /api/login HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"username":"linh","password":"..."}
```

After successful authentication, the application creates or saves session state. Spring Session can return the ID via a response header:

```http
HTTP/1.1 200 OK
X-Auth-Token: 4b6f...opaque-session-id...
Content-Type: application/json

{"userId":42,"displayName":"Linh"}
```

The client reads the `X-Auth-Token` header and stores the value. Do not read the ID from the body if the server has chosen headers as the identifier contract; maintaining a single source of truth avoids mismatched values.

### 3.2. Sending an Authenticated Request

The next request carries the session ID in the header:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
X-Auth-Token: 4b6f...opaque-session-id...
Accept: application/json
```

`SessionRepositoryFilter` reads the ID via the resolver and looks it up in the repository. If the session exists and is still valid, the application can access `HttpSession` and `SecurityContext` as configured. If the ID is missing, wrong, or no longer valid, the request is treated as having no valid session and the security layer determines the appropriate response.

### 3.3. Logging Out

The client sends the current ID to the logout endpoint:

```http
POST /api/logout HTTP/1.1
Host: api.example.com
X-Auth-Token: 4b6f...opaque-session-id...
```

The server must invalidate the session in the repository. The response may contain an empty `X-Auth-Token` header to indicate that the ID should be deleted:

```http
HTTP/1.1 204 No Content
X-Auth-Token:
```

The client must delete the ID locally after confirming logout succeeded or after receiving the expiration directive from the server. Deleting the ID on the client does not replace invalidation on the server: if a leaked copy of the ID is still active, someone else can keep using the session until the server revokes it or the session expires.

## 4. How Should Clients Manage the ID?

### 4.1. A Single Intentional Store

The client should have a single component managing the session ID rather than letting every screen or API call store its own copy. This component is responsible for:

- Reading the current ID when building a request.
- Attaching the properly named header to requests targeting trusted APIs.
- Updating the ID when a response returns a new ID.
- Deleting the ID when a response signals expiration or the logout flow finishes.
- Preventing post-logout requests from continuing to send the old ID.

The ID must be treated like a temporary password. Never write the ID to logs, analytics, crash reports, or error messages. Never place the ID in URLs, query strings, or fragments because URLs routinely appear in browser history, access logs, referrers, and tracking systems.

### 4.2. Storing in Application Memory

For browser SPAs, storing the ID in application memory reduces its lifetime once the tab or page is closed or reloaded. The trade-off is that reloading can lose the ID and require the user to log in again or use another recovery mechanism.

`localStorage` and `sessionStorage` outlive in-memory variables, but JavaScript on the same origin can read them. If the page suffers from XSS, malicious script can steal the session ID and exfiltrate it. Storage selection must balance UX and risk; no client-side JavaScript storage makes a session ID inherently safe against XSS.

For native mobile apps, use the platform's secure storage such as iOS Keychain or Android Keystore-backed storage, rather than writing plaintext session IDs to config files, logs, or unencrypted databases. Restrict access permissions and wipe the data on logout or when the user unlinks their account.

If a web application needs persistent sessions and wants to avoid having JavaScript handle secrets directly, a Backend-for-Frontend model with `HttpOnly` cookies may be more suitable. Header session IDs require the client to be able to read the ID in order to attach it to requests, so the XSS attack surface must be carefully assessed.

### 4.3. Never Send the ID to Untrusted Hosts

A shared HTTP client or interceptor can accidentally attach `X-Auth-Token` to every URL, including analytics, CDNs, or third-party services. Only add the header when the target request belongs to an allowed API origin. When following redirects to another host, never forward the session ID unless the destination is verified and within the trust policy.

## 5. Example of Managing Headers in a JavaScript Client

The snippet below illustrates a simple client that stores the session ID in memory and attaches it to API requests. A real application needs to add origin checks, error handling, and synchronization when multiple requests run concurrently.

```javascript
const SESSION_HEADER = "X-Auth-Token";
let sessionId = null;

async function apiFetch(url, options = {}) {
  const target = new URL(url, window.location.origin);
  if (target.origin !== "https://api.example.com") {
    throw new Error("Untrusted API origin");
  }

  const headers = new Headers(options.headers || {});
  if (sessionId) {
    headers.set(SESSION_HEADER, sessionId);
  }

  const response = await fetch(target, {
    ...options,
    headers
  });

  // The server only sends this header when the ID is created, rotated, or expired.
  const returnedId = response.headers.get(SESSION_HEADER);
  if (returnedId !== null) {
    sessionId = returnedId.trim() === "" ? null : returnedId;
  }

  if (response.status === 401) {
    sessionId = null;
  }

  return response;
}

async function logout() {
  try {
    const response = await apiFetch("https://api.example.com/api/logout", {
      method: "POST"
    });
    if (!response.ok) {
      throw new Error("Logout failed");
    }
  } finally {
    // Clear the local ID so subsequent requests do not keep sending the old ID.
    sessionId = null;
  }
}
```

This is a flow example, not a complete client library. In particular, do not clear the ID merely because of a network error or `5xx`: the server may not have processed the request, and the session may still be active. For a `401` caused by an expired session, the client can clear the ID and prompt for re-login per the application's UX. If a logout response's outcome is unknown due to a connection drop, the client can clear the local ID to stop using it, while understanding that the server-side session may persist until expiration or revocation by another action.

## 6. Updating the Identifier When the Server Rotates the Session ID

After a successful login, Spring Security can apply session fixation protection by changing the session ID. The server can return the new ID in the response header. The client must replace the old ID with the new ID so subsequent requests use the right session.

Response handling rules should be clear:

- Header absent: keep the current ID, as the server issued no change instruction.
- Header present with non-empty value: replace the current ID with the new value.
- Header present but empty: delete the current ID.

Do not overwrite the ID with a stale value from a cache or a late-arriving response. In applications sending multiple concurrent requests, a response to an older request may arrive after a response containing a new ID. If the client updates state strictly in arrival order without coordination, the stale ID can overwrite the new ID.

Several safeguards help:

1. Treat login and logout as state transitions, locking or serializing requests during the transition.
2. Use a centralized session manager so all interceptors update the same state.
3. Attach a client-side session generation counter and ignore responses belonging to an older generation after a new logout/login.
4. Avoid automatically retrying authenticated requests with an old ID after the server has rotated the ID.

If the application supports session refresh or extension, clearly define which endpoints can return a new ID and when the client must update its state.

## 7. CORS and Custom Headers

If the frontend and API are on different origins, a header like `X-Auth-Token` usually causes the browser to send a CORS `OPTIONS` preflight request. The server must allow the specific origin and required headers. Conceptual CORS configuration example:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(List.of("Content-Type", "X-Auth-Token"));
    config.setExposedHeaders(List.of("X-Auth-Token"));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

`allowedHeaders` permits the browser to send the header in requests; `exposedHeaders` permits JavaScript to read the header in responses. If `exposedHeaders` is missing, the server may return the session ID, but the frontend cannot read it due to CORS policy.

Only allow specific origins. Avoid wildcard origins when the application requires credentials or when trust policies require restricting sources. CORS is not an authentication mechanism; it is a browser policy controlling whether JavaScript can read responses and send certain cross-origin requests.

If using header-based session IDs without cookies, requests generally do not need `credentials: "include"` enabled just to send a custom header. If the application also uses cookies for another purpose, configure credentials and origins strictly as needed without loosening them arbitrarily.

## 8. Distinguishing Header Session IDs from Authorization Bearer Tokens

Both a header session ID and a bearer access token are secrets sent by the client to prove authorization. However, they follow different operational models:

| Characteristic | Header Session ID | Bearer Access Token (e.g., JWT) |
|---|---|---|
| State | Typically looks up the session in a server-side repository | Can self-contain claims and be verified by signature; may still need an introspection/revocation store |
| Revocation | Delete or invalidate the session on the server | Depends on token design, blocklist, introspection, or expiration |
| Contents | Opaque identifier; the client should not interpret it | May contain claims, though the client should not trust claims before verification |
| Renewal/Rotation | Follows session lifecycle and resolver | Follows token issuance/refresh protocol |
| Common Header | `X-Auth-Token` or a custom name | `Authorization: Bearer ...` |

Do not place a session ID in `Authorization` merely because the header is familiar if the application also uses a Spring Security resource server or bearer tokens. That can conflict with authentication filters. Choose an explicit header contract and document it for clients.

## 9. Handling Expiration, Revocation, and Network Errors

Clients must distinguish authentication state from infrastructure failures:

| Outcome | Possible Meaning | Suggested Client Action |
|---|---|---|
| `401 Unauthorized` | No valid session, expired ID, or rejected credentials | Delete the current ID and prompt for re-login if the API confirms the session is invalid |
| `403 Forbidden` | Session may be valid, but the user lacks permission or CSRF/policy rejected the call | Do not automatically delete the ID on 403 alone; show a permission error or handle per API contract |
| `5xx` | Server or repository error | Retain the ID if no revocation instruction was received; allow bounded retries depending on idempotency |
| Timeout/network drop | Client does not know whether the server processed the request | Do not assume logout/login succeeded; resynchronize state via an appropriate endpoint |
| Empty response header | Resolver instructs the client to clear the ID | Delete the current ID |

Exact status codes depend on Spring Security and the application's API exception handling. Define a consistent error contract so clients do not wipe sessions due to transient errors.

If a client sends an invalid ID, the server must never automatically grant access or reconstruct state from client-supplied claims. The server must query the repository and enforce authentication policies. When the repository is unreachable, the application must distinguish storage errors from lookup misses; do not treat a Redis/JDBC outage as an expired session.

## 10. Logout and Revocation Across Multiple Devices

Logging out on one client typically invalidates only the session ID that client is using. If a user logs in on multiple devices, each device may have its own session ID. To support "log out from all devices," the server needs a mechanism to find and revoke all sessions linked to the account, such as a user-to-session index or Spring Security's session management facilities.

A client cannot log out other devices merely by deleting the ID stored on the current device. The server must revoke the corresponding sessions. Once the server revokes them, requests from other devices carrying old IDs must be rejected; those clients should delete their IDs upon receiving the authentication error per the API contract.

For mobile apps, logout should remove the ID from secure storage after server confirmation or according to a defined offline logout policy. If a user chooses to delete their account or revoke a device, the server should complete persistent revocation before the client wipes local traces.

## 11. Security When Using Header Session IDs

A session ID is a bearer secret. Anyone who obtains the ID can attempt to use that session until the server revokes it or it expires. Follow these principles:

- Transmit session IDs only over HTTPS; never allow proxies or gateways to write sensitive headers to access logs.
- Restrict headers forwarded across reverse proxies and API gateways; strip forged headers at untrusted boundaries before attaching internal metadata.
- Never put IDs in URLs, query strings, telemetry, or error messages.
- Store IDs in memory or platform-appropriate secure storage; understand XSS risks if JavaScript can read the ID.
- Send the header only to trusted API origins; do not forward the header across redirects to another host.
- Apply session fixation protection on authentication and invalidate the session on logout.
- Enforce appropriate idle timeouts and session lifetime policies; support revocation when accounts are locked or credentials change.
- Enforce least privilege, authenticate requests on the server, and never treat header presence alone as sufficient to grant access.
- When using custom headers from browsers, configure strict CORS and still apply CSRF defenses suited to the application's overall authentication setup.

Custom headers can mitigate certain HTML form-based CSRF vectors because standard forms cannot set custom headers automatically, but this is not a reason to skip CSRF assessment across every architecture. If browsers automatically attach cookies or endpoints accept multiple authentication methods, evaluate CSRF across the entire flow.

## 12. Testing the Client and Server Lifecycle

Tests should verify both client-side ID management and server-side repository management. A baseline matrix:

| Scenario | What to Verify | Expected Result |
|---|---|---|
| Successful login | Client reads response header | New ID is stored in exactly one place |
| Failed login | Response issues no new ID | Does not accidentally overwrite a valid ID; handled per login policy |
| Authenticated request | Client attaches header to allowed API | Server restores the right session |
| ID rotation response | Server returns a new ID | Client replaces old ID before the next request |
| Empty header response | Server requests expiration | Client clears current ID |
| Successful logout | Server invalidates repository and client clears ID | Old ID cannot be reused |
| Logout timeout | Client does not know whether server processed it | Client stops using ID per policy; server session is verified/revoked by recovery mechanism |
| Session expired | Server returns defined authentication error | Client deletes ID and navigates to login |
| 403 authorization | Session may still be valid | Client does not mechanically wipe the ID |
| 5xx repository error | Server cannot verify session | No access granted; client does not treat this as confirmed logout |
| CORS | Browser sends preflight and reads response header | Header is allowed and exposed for the right origin |
| Two concurrent requests | Old response arrives after ID rotation response | State is not overwritten by an ID from an older generation |
| Multiple devices | Server-side session revocation | All revoked IDs are rejected |

Include integration tests with Redis/JDBC and at least two instances to confirm that an ID issued by instance A works on B, and that logout or revocation on B takes effect when the next request hits A.

## 13. Common Design Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Login succeeds, but next request returns 401 | Client did not read response header or did not attach request header | Check header name, CORS expose/allow, and client middleware |
| Browser cannot read response ID | Missing `Access-Control-Expose-Headers` | Expose the exact header for allowed origins |
| Old ID continues to be sent after login | Client ignored ID rotation response | Update session state when the server returns a new ID |
| Access still works after logout | Only local ID was deleted without invalidating server session | Perform server-side logout and verify the repository |
| ID leaked in logs | Gateway or tracing logs all headers | Redact `X-Auth-Token` across all logging layers |
| Request sends ID to third-party service | Interceptor attaches header to every URL | Allow-list API origins before attaching the header |
| Session lost on page reload | ID stored only in memory | Re-evaluate storage policy or require intentional re-login |
| XSS steals session ID | ID stored in JavaScript-accessible storage | Reduce XSS surface, consider BFF/`HttpOnly` cookies, and shorten session lifetime |
| Concurrent requests overwrite new ID with old ID | Responses arrive out of order | Track generations and serialize login/logout state transitions |
| 5xx logs the client out automatically | Infrastructure errors conflated with session expiration | Distinguish authentication errors from repository/network failures |

## 14. Guiding Principles

- Use `HeaderHttpSessionIdResolver` when clients need to pass session IDs via headers in a Servlet application.
- Pick a stable header name, such as `X-Auth-Token`, and document the request/response contract.
- Store the ID in one central session manager; send it only to trusted API origins.
- Update the ID when the server rotates it and delete the ID when the server signals expiration or logout succeeds.
- Distinguish `401`, `403`, `5xx` errors, network timeouts, and expiration headers.
- Configure CORS to allow the request header and expose the response header for the right origins.
- Protect the ID like a bearer secret using HTTPS, log redaction, appropriate storage, and revocation policies.
- Do not confuse a session ID with a JWT/access token; do not share the `Authorization` header if the auth contract uses it for another purpose.
- Test login, follow-up requests, ID rotation, logout, timeouts, concurrent requests, and multiple devices.

In the header-based session model, the client manages storing and sending the identifier; Spring Session and the repository manage the actual session state. When both sides follow a clear contract for creating, updating, expiring, and deleting the ID, the application can maintain consistent logins across requests and instances while retaining server-side session revocation.
