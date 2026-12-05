# Issuing New Identifiers, Reading Identifiers, and Signaling Session Expiration

Spring Session typically uses cookies to pass the session ID between the browser and the server. For API applications, mobile apps, or certain SPA architectures, clients can send the session ID in an HTTP header. `HeaderHttpSessionIdResolver` provides this integration: the resolver reads the identifier from the request header, writes a new identifier to the response header, and emits an expiration signal when the session ends.

Using headers only changes how the session ID is transported. Session data remains on the server side in a `SessionRepository` such as Redis or JDBC; the application still uses `HttpSession` and `SessionRepositoryFilter`. A session ID in a header is still a bearer credential: anyone holding a valid value can be recognized as belonging to the same session. Therefore, you must protect the header, store the identifier securely on the client, and revoke the session in the repository on logout.

## 1. Role of HttpSessionIdResolver

Spring Session separates session data management from how the session ID is transported over HTTP. `HttpSessionIdResolver` defines three primary operations:

- Read one or more session IDs from the request.
- Send the session ID in the response when a session is created or the identifier changes.
- Notify the client that the identifier should be removed when the session expires or is invalidated.

`CookieHttpSessionIdResolver` performs these operations using cookies. `HeaderHttpSessionIdResolver` performs them using an HTTP header chosen by the application. When a header resolver is configured, `SessionRepositoryFilter` uses it to look up the session and send the identifier back to the client. Controllers do not need to parse headers or write session ID headers manually.

Overall flow:

```mermaid
sequenceDiagram
    participant C as API client
    participant F as SessionRepositoryFilter
    participant A as Application
    participant R as SessionRepository
    C->>F: Request without session ID
    F->>A: Provide HttpSession wrapper
    A->>A: getSession(true), set attributes
    A-->>F: Processing complete
    F->>R: Save new session
    R-->>F: Session ID generated
    F-->>C: Response header X-Auth-Token: id
    C->>F: Next request, X-Auth-Token: id
    F->>R: Find session by id
    R-->>F: Restore session
    F->>A: Request with HttpSession
    A-->>F: Processing complete
    F-->>C: Response
```

The client keeps the received session ID and sends it back in subsequent requests to the application. The repository is where session attributes are actually stored; the header merely carries the lookup key.

## 2. Configuring HeaderHttpSessionIdResolver

Spring Session provides `HeaderHttpSessionIdResolver.xAuthToken()` to use the `X-Auth-Token` header. You can declare the resolver as an `HttpSessionIdResolver` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionIdResolverConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
```

This bean instructs Spring Session to use the `X-Auth-Token` header for receiving and issuing session IDs. The application still needs to configure a Redis or JDBC repository as usual; the resolver does not create a session store and does not replace `SessionRepository`.

If you want to use a custom header name, you can create the resolver with `HeaderHttpSessionIdResolver.header("X-Session-Id")`:

```java
@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.header("X-Session-Id");
}
```

Header names are case-insensitive per HTTP rules, but you should standardize on a single casing in API documentation, clients, gateways, and CORS configuration. Avoid naming it in a way that causes confusion with the `Authorization` header or proxy-managed headers. Never pass the session ID in a URL, query string, or path.

When an `HttpSessionIdResolver` bean is declared, that resolver becomes the application's session ID transport mechanism. Do not assume Spring Session still reads old cookies at the same time. If you need to support transitioning from cookies to headers during a migration phase, you must design a dedicated compatibility resolver, clearly define precedence when both identifiers are present, and test expiring both sources. Do not allow two different identifiers to appear together without explicit rules.

## 3. Issuing a New Identifier in the Response Header

A new session ID is typically created when the application or an authentication component requests a new session. For example, a controller calls `request.getSession(true)` and stores an attribute:

```java
@PostMapping("/api/session")
public Map<String, Object> createSession(HttpServletRequest request) {
    HttpSession session = request.getSession(true);
    session.setAttribute("workflow", "checkout");

    return Map.of("created", true);
}
```

The controller does not generate the session ID itself and does not write `X-Auth-Token` manually. Spring Session creates the session via the repository, and then `HeaderHttpSessionIdResolver` writes the identifier to the response header while saving the session. The response might look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Auth-Token: opaque-session-id

{"created":true}
```

`opaque-session-id` is only an illustrative placeholder. The client must read the configured header and store the value according to the application's security policy. Do not include this value in the response body unless the API has a specific reason and has evaluated the risks; the header is the channel the resolver uses for this purpose.

Not every response will contain a session ID header. If a request does not create a new session and the session ID has not changed, the resolver typically does not need to emit a new identifier. The client should keep its current identifier when a response has no updated header, unless the response indicates the session has expired according to the API contract.

If a session is created but the response is already committed or another filter strips the header, the client will not receive the new identifier. Therefore, ensure `SessionRepositoryFilter` wraps the response in the proper order and that proxies/API gateways do not drop the header. With streaming or early response writes, complete session creation before the response commits.

## 4. Reading the Identifier from the Request Header

Once the client has a session ID, it sends it in the header of the next request:

```http
GET /api/session HTTP/1.1
Host: api.example.test
X-Auth-Token: opaque-session-id
Accept: application/json
```

`HeaderHttpSessionIdResolver` reads the header value and supplies the session ID to `SessionRepositoryFilter`. The filter asks the repository to restore the session and provides `HttpSession` to the application. The controller simply accesses the session as usual:

```java
@GetMapping("/api/session")
public Map<String, Object> readSession(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    return Map.of(
            "workflow", session.getAttribute("workflow")
    );
}
```

`getSession(false)` does not create a new session if the header is missing, the ID is invalid, or the repository cannot find the session. This is usually the right choice for endpoints that only read existing state. If `getSession(true)` is called, the application may create a new session when a request lacks a valid ID; this can mask client bugs where the session ID is not stored or sent. Only create new sessions in endpoints with an explicit purpose.

There is no need to call `request.getHeader("X-Auth-Token")` in every controller. Doing so duplicates logic and can lead to controllers checking the ID manually without using the session restored by the filter. Let the resolver handle the identifier protocol; the application works with `HttpSession`.

## 5. Reading and Sending the Identifier from a Client

Example using `curl` to create a session and then call the API again. The first command prints response headers so the client can grab the `X-Auth-Token` value:

```bash
curl -i -X POST https://api.example.test/api/session
```

Suppose the response contains:

```http
X-Auth-Token: opaque-session-id
```

The next request sends that exact value back:

```bash
curl -i https://api.example.test/api/session \
  -H 'X-Auth-Token: opaque-session-id'
```

A real client must save the session ID from the response and attach the header automatically to requests requiring authentication. Never hard-code session ID values into source code or configuration files committed to a repository. Never write that value into logs, analytics, crash reports, or diagnostic output.

For JavaScript applications running in a browser, the response header can be read if the server exposes it via CORS. For example, the CORS configuration must allow the `X-Auth-Token` request header and expose the response header of the same name. Client-side storage should be chosen based on the threat model; keeping it in memory briefly reduces lifetime but is lost on page reload, whereas local storage persists longer and can be read by malicious JavaScript if XSS occurs.

## 6. Signaling Session Expiration

When the application invalidates a session or a session expires, the client needs to know that the current identifier must no longer be used. `HeaderHttpSessionIdResolver` provides the `expireSession` method to emit an expiration signal via the response header. With a header resolver, this signal is typically represented by the identifier header with an empty value:

```http
HTTP/1.1 204 No Content
X-Auth-Token:
```

The client must interpret an empty header as an instruction to delete the stored session ID. An empty header is not a new valid session ID. The client should not retain the old value or send it in subsequent requests after receiving this signal.

With the Servlet API, end the current session using `invalidate()`:

```java
@PostMapping("/api/logout")
public ResponseEntity<Void> logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }

    return ResponseEntity.noContent().build();
}
```

When `SessionRepositoryFilter` observes invalidation, the resolver can send the expiration signal in the response. If using Spring Security, prefer the configured logout flow and `LogoutHandler` to clear `SecurityContext`, invalidate the session, and execute other logout actions. Never merely send an empty header while skipping repository deletion: clearing the token on the client does not invalidate a stolen copy of the token.

The client should process responses according to a clear set of rules:

- `X-Auth-Token` header has a value: store or replace the current identifier.
- Header is present but empty: delete the current identifier and transition the UI to an unauthenticated state.
- Header is absent: keep the current identifier, unless the status code or API contract indicates the session has expired.

These rules distinguish a response with no identifier update from a response actively requesting identifier deletion. Ensure proxies do not strip empty headers; some intermediaries normalize or drop headers with empty values. Test through the full production-like path from application to client.

## 7. Rotating the Session ID After Authentication

After a user logs in successfully, you must protect against session fixation. If the application continues using a session ID that an attacker knew before login, the attacker may try to hijack the authenticated session. Spring Security's session fixation protection typically rotates the session ID during authentication; the Servlet API also provides `changeSessionId()` on supporting Servlet containers.

When the ID changes, the resolver must emit the new identifier in the response header so the client updates it. The client must replace the old value with the new value whenever a response includes a new header. If the client keeps sending the old ID, the repository may fail to find the session or reject the rotated session.

Never generate a session ID with a UUID in a controller and overwrite the header manually. Session IDs must be managed by Spring Session and the repository to stay properly bound to the session record, ensure randomness, and follow the lifecycle. Also never copy session IDs across users or environments.

## 8. CORS When Using an Identifier Header

If an SPA runs on a different origin from the API, the browser enforces CORS. A custom header such as `X-Auth-Token` typically causes requests to require an `OPTIONS` preflight. The server must allow the header in `Access-Control-Allow-Headers` and expose the response header so JavaScript can read the new identifier:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
Access-Control-Allow-Headers: Content-Type, X-Auth-Token
Access-Control-Expose-Headers: X-Auth-Token
Vary: Origin
```

This is an example of response headers, not a complete configuration for every system. Restrict origins to a trusted allowlist; do not use wildcards indiscriminately. If the application also uses browser credentials, `Access-Control-Allow-Credentials` and origin settings must comply with the corresponding CORS rules.

Spring Security and the CORS filter must be ordered properly so preflight requests are handled before session authentication checks. If `OPTIONS` is blocked by an authentication filter, the browser will not send the actual API request. Test preflight requests from the exact origin and headers the frontend will use.

A session ID header does not automatically eliminate all CSRF risks. Browsers generally do not attach custom headers automatically to cross-site requests; however, overly permissive CORS, XSS, or client code that automatically attaches the token to every request can expose the token. Evaluate CSRF based on how the token is stored and sent, XSS defenses, and the actual CORS configuration.

## 9. Protecting the Session ID in Headers

A session ID is a bearer credential. Anyone possessing a valid ID can attempt to use that session, so:

- Transmit only over HTTPS; never send session IDs over unencrypted HTTP.
- Never write the identifier header to access logs, application logs, traces, analytics, or error reports.
- Configure gateways, reverse proxies, and monitoring systems to mask or strip the `X-Auth-Token` value.
- Never place the ID in URLs, query parameters, referrers, or shared content.
- Keep the token in client memory when appropriate; if persistent storage is required, use the platform's secure storage and evaluate risks from XSS, lost devices, or backups.
- Rotate the session ID after authentication via session fixation protection.
- Set an appropriate TTL, invalidate server-side on logout, and have a revocation process when an account is locked or a token is exposed.
- Never allow clients to choose or guess session IDs; IDs must be generated by the framework.

The `X-Auth-Token` header does not have an `HttpOnly` attribute like a cookie. JavaScript can read or send the header depending on how the client is implemented. If your requirement is a standard website and you want the browser to manage cookies automatically with `HttpOnly`, `Secure`, and `SameSite`, a cookie resolver may be more suitable. A header resolver is generally useful for API clients capable of actively storing and attaching headers.

## 10. Reverse Proxies and API Gateways

When requests pass through load balancers, ingress controllers, or API gateways, ensure the identifier header is forwarded to the application. The response header must also be returned to the client. Some gateways enforce allowlists, strip undeclared headers, or reserve the same header name for a different authentication mechanism.

Check the following points:

1. The `X-Auth-Token` request header is forwarded intact to the application.
2. New response headers are returned to the client without being overwritten by the gateway.
3. Empty headers signaling expiration are not stripped unintentionally.
4. Gateway logs mask the token value.
5. All instances share the same `SessionRepository`, namespace, and resolver configuration.
6. TLS is maintained from client to gateway and from gateway to backend per security requirements.

Never reuse a single header as both a session ID and an API key or bearer token for another system. If two credentials are required, use separate headers with clear authorization rules to prevent one component from accidentally overwriting or logging the other credential.

## 11. Handling Missing, Invalid, or Expired Identifiers

Common scenarios:

| Request | Expected Handling |
|---|---|
| No header sent | Do not restore an existing session; endpoints allowed to initialize sessions may create one when calling `getSession(true)` |
| Header contains a valid ID | Repository restores the session and the application processes according to the principal's permissions |
| Header contains a non-existent ID | `getSession(false)` returns `null`; protected endpoints requiring authentication reject the request |
| Header contains an expired ID | Session is not restored; client must log in or create a new session per application flow |
| Empty header | No useful identifier to restore; client should not send an empty header as a token |
| Logout has invalidated the session | Response emits an expiration signal; client deletes the ID and subsequent requests cannot use the old ID |

Do not automatically create a new session for every request with an invalid ID. If a protected endpoint calls `getSession(true)`, the application could create an anonymous session and proceed without an authenticated principal. Distinguish session-initializing endpoints from endpoints requiring an authenticated session.

## 12. Testing Issuing, Reading, and Expiring Headers

Tests should verify both HTTP headers and repository data:

| Test Case | Action | Expected Verification |
|---|---|---|
| Create new session | Call session-creation endpoint without a header | Response emits a non-empty `X-Auth-Token` |
| Read session | Send the received ID in the request header | Controller restores the exact session attributes |
| Missing header | Call session-requiring endpoint with `getSession(false)` | Request is handled as unauthenticated |
| Invalid ID | Send a non-existent value | No session is restored and no unintended session is created |
| Rotate session ID | Log in and trigger session fixation protection | Response emits a new ID; old ID can no longer be used per policy |
| Logout | Call logout with a valid ID | Repository deletes/invalidates session and response signals expiration |
| Repeated logout | Resend the old ID | No new session is created; termination outcome is handled consistently |
| CORS | Send preflight and actual request from frontend origin | Request header is allowed and response header is exposed |
| Multiple instances | Create ID on A, send ID to B | B restores the same session from the shared store |
| Gateway | Test through production-like path | Request, response, and empty headers are not stripped; logs do not leak IDs |

MockMvc example testing issuing and reading headers:

```java
MvcResult created = mockMvc.perform(post("/api/session"))
        .andExpect(status().isOk())
        .andReturn();

String sessionId = created.getResponse().getHeader("X-Auth-Token");
assertThat(sessionId).isNotBlank();

mockMvc.perform(get("/api/session")
        .header("X-Auth-Token", sessionId))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.workflow").value("checkout"));
```

Header names and endpoints must match the actual configuration. Logout tests should verify that the response contains the expiration signal according to the configured resolver and that a follow-up request with the old ID fails to restore the session. To prove sharing across instances, run an integration test with real Redis or JDBC in the test environment and two application contexts sharing the same repository.

## 13. Troubleshooting Common Errors

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Session-creation response lacks `X-Auth-Token` | Resolver bean not configured, session not created, response already committed, or filter misregistered | Check resolver bean, `getSession(true)`, filter order, and response commit |
| Client sends header but session is always null | Wrong header name, gateway strips header, ID absent from repository, or instances use different stores | Inspect request reaching backend, resolver, repository, and namespace |
| JavaScript cannot read response header | Missing `Access-Control-Expose-Headers` or CORS disallows origin | Check CORS response headers and preflight |
| Logout does not clear state | Only client ID was cleared without invalidating server-side session | Check logout handler and repository |
| Client keeps sending old ID after logout | Client ignores empty expiration header or gateway drops header | Inspect response through gateway and client logic |
| Login succeeds but old ID is still used | Session fixation protection did not rotate ID or client did not adopt new ID | Check Spring Security and response header after authentication |
| Token appears in logs | Proxy or access logs record all request headers | Mask or strip the header at every logging/tracing layer |
| One instance reads it, another does not | Nodes do not share the repository or have inconsistent resolver/store settings | Compare endpoints, namespaces, schemas, and node configurations |

When investigating, record the header name, presence/absence of the header, response status, instance, and request correlation ID. Never copy real session ID values into logs, tickets, or discussions.

## 14. Implementation Workflow

1. Identify the client type: browser SPA, mobile app, service-to-service, or internal tool.
2. Choose a header name and configure an `HttpSessionIdResolver` bean.
3. Keep the Redis/JDBC repository and `SessionRepositoryFilter` for session storage.
4. Design the client to store, send, replace, and delete the session ID according to response headers.
5. Configure CORS, reverse proxies, and API gateways to forward request headers, expose response headers, and mask tokens in logs.
6. Ensure session fixation protection, HTTPS, TTL, logout, and server-side revocation.
7. Test issuing identifiers, reading identifiers, ID rotation, expiration, repeated logout, and multiple instances.
8. Deploy the resolver/header name consistently across every instance in the cluster.

`HeaderHttpSessionIdResolver` provides a straightforward protocol for clients to send and receive session IDs via HTTP headers. The application still relies on Spring Session to manage session lifecycle and data on the server side. When a new ID is issued, the client stores the value; when an ID is read, the resolver restores the session; when a session ends, the server invalidates the repository entry and emits an expiration signal so the client deletes its stored value. All three steps must remain consistent from the application through the gateway to the client for sessions to work properly in a multi-instance environment.
