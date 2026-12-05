# Testing HeaderHttpSessionIdResolver and Cookie-Free Paths

Spring Session typically identifies an HTTP session using a cookie, but a Servlet application can also pass the session ID in an HTTP header. This approach is useful for mobile/native clients, CLIs, service clients, or frontends that explicitly manage credentials. Spring Session provides `HeaderHttpSessionIdResolver` to read the ID from a request header and write the ID to a response header.

A cookie-free path is still a stateful session. The header only carries the session ID; session data is still stored in Redis, JDBC, or another repository. To test properly, create a session on the first request, read the ID from the response header, send the ID on the next request, and verify the server restores the expected attributes without a cookie. You also need to test missing/non-existent/expired IDs, logout, session ID rotation, CORS, proxies, and bearer credential protection.

## 1. How does HeaderHttpSessionIdResolver work?

`HttpSessionIdResolver` is the Spring Session contract used to read the session ID from a request and write or remove the identifier on a response. `HeaderHttpSessionIdResolver` implements this contract using an HTTP header instead of a cookie.

Common factory methods:

- `HeaderHttpSessionIdResolver.xAuthToken()` uses the `X-Auth-Token` header.
- `HeaderHttpSessionIdResolver.headerName("X-Session-Id")` uses a custom header name.

Basic flow:

1. The client sends a request without a session cookie.
2. The controller or Spring Security creates a session via the Servlet API if needed.
3. `SessionRepositoryFilter` saves the session via the repository.
4. The resolver places the session ID in a response header.
5. The client reads the header and keeps the ID.
6. The next request sends the ID in a request header.
7. The resolver reads the ID, the repository loads the session, and the filter wraps the request so downstream code uses `HttpSession` normally.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant R as SessionRepository
    C->>F: POST /session, no cookie
    F->>R: Create and save session
    R-->>F: Session ID
    F-->>C: Response header X-Auth-Token
    Note over C: Client holds session ID
    C->>F: GET /profile, X-Auth-Token
    F->>R: Find session by ID
    R-->>F: Session attributes
    F-->>C: Profile response
~~~

The header only carries an identifier. It does not contain session attributes, does not turn the session into a JWT, and does not make the repository stateless. The server still stores the session and checks the ID on every request.

## 2. Configuring HeaderHttpSessionIdResolver

In a Servlet application, declare an `HttpSessionIdResolver` bean so Spring Session uses the header resolver:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class SessionIdResolverConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
~~~

If you want a custom header name:

~~~java
@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.headerName("X-Session-Id");
}
~~~

Choose only one resolver by design. `HeaderHttpSessionIdResolver` reads the session ID from the configured header; it does not automatically fall back to cookies. If the application needs to support both cookies and headers, configure a composite resolver intentionally and explicitly test precedence/order. Do not allow another `CookieHttpSessionIdResolver` to be registered in parallel unintentionally.

Spring Boot can auto-configure `SessionRepositoryFilter` when the appropriate dependencies and repository are present. Verify the application has only one filter managing `HttpSession` and that the resolver bean is used by that filter. Do not register a second filter just to change the resolver.

## 3. Creating a session and receiving the session ID in a response header

Example Servlet controller that creates a session and writes an attribute:

~~~java
@RestController
class SessionProbeController {

    @PostMapping("/api/session")
    Map<String, Object> create(HttpServletRequest request) {
        HttpSession session = request.getSession();
        session.setAttribute("displayName", "Lan");
        return Map.of("created", true, "sessionPresent", true);
    }

    @GetMapping("/api/profile")
    Map<String, Object> profile(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return Map.of("displayName", session.getAttribute("displayName"));
    }
}
~~~

The controller does not manually put the session ID into the response. The Spring Session filter coordinates with the resolver to emit the header when a session is created or the identifier changes. The example does not return the session ID in JSON because the ID should travel via the response header and should not appear in the body, URL, or logs.

With the default resolver, the header name is usually `X-Auth-Token`. The client must read the header from the first response. If the session already exists and the ID has not changed, subsequent responses do not necessarily re-emit the header; the client keeps sending the ID it received. When session fixation protection rotates the ID, the resolver can emit the new ID for the client to replace the old value.

## 4. Sending the next request without cookies

Example using curl:

~~~bash
# Create a session and inspect response headers
curl -i -X POST http://localhost:8080/api/session

# Use the received session ID in X-Auth-Token
curl -i -H "X-Auth-Token: <SESSION_ID>" http://localhost:8080/api/profile
~~~

`SESSION_ID` is a placeholder. In practice, read the value from the response header and keep it in client state; never record a real ID in shell history, tickets, or shared logs. Do not use a cookie jar in this test because the goal is to verify the header is the session ID source.

To prove the request does not rely on cookies, send a request with the header and no `Cookie`, then send a request with only a cookie and no header. With a header-only resolver, the first request must restore the session; the second request must not use the cookie to restore the session. If the opposite happens, check whether another resolver or default container session management is still active.

## 5. Unit testing the resolver

`HeaderHttpSessionIdResolver` can be tested independently using mock Servlet requests/responses. Behaviors to verify:

- Missing header: no session ID is resolved.
- Valid header present: resolver returns the session ID from the header.
- Custom header name: resolver reads the configured header.
- `setSessionId`: resolver writes the session ID into the response header.
- `expireSession`: resolver instructs the client to discard the identifier according to implementation semantics.

Illustrative example with Spring test mocks:

~~~java
class HeaderResolverTest {

    private final HeaderHttpSessionIdResolver resolver =
            HeaderHttpSessionIdResolver.xAuthToken();

    @Test
    void resolvesIdFromHeader() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader("X-Auth-Token", "test-session-id");

        assertThat(resolver.resolveSessionIds(request))
                .contains("test-session-id");
    }

    @Test
    void doesNotResolveIdFromCookie() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setCookies(new Cookie("SESSION", "cookie-only-id"));

        assertThat(resolver.resolveSessionIds(request)).isEmpty();
    }

    @Test
    void writesIdToResponseHeader() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        MockHttpServletResponse response = new MockHttpServletResponse();

        resolver.setSessionId(request, response, "new-session-id");

        assertThat(response.getHeader("X-Auth-Token"))
                .isEqualTo("new-session-id");
    }
}
~~~

This example follows Servlet Spring Test; add the corresponding static imports and test dependencies. If the API changes across Spring Session versions, use your project version's signature while keeping the same testing goals. Do not assert a real repository-generated session ID; use synthetic IDs in unit tests.

An `expireSession` test should verify the response header is handled according to the resolver version in use. With the common header resolver, the response marks the identifier invalid with an empty header value; the client must delete the stored ID instead of resending the old value. This is not a cookie deletion operation.

## 6. End-to-end testing through SessionRepositoryFilter

Unit testing the resolver only confirms how headers are read/written. Integration tests are needed to prove sessions are created, saved, and restored via the repository:

1. Send a POST to create a session without sending `Cookie` or a session header.
2. Verify the response contains `X-Auth-Token` or the configured header when a session ID is issued.
3. Capture the ID in test memory without logging it.
4. Send the next GET with only the ID header; send no cookie.
5. Verify the controller reads the stored attribute.
6. Send a request with only a dummy cookie and no header; verify the old session is not restored.
7. Send a request with a non-existent ID; verify the application treats it as having no session.
8. Log out the session; resend the old ID and verify it is no longer valid.

Partial assertion example with MockMvc:

~~~java
mockMvc.perform(post("/api/session"))
        .andExpect(status().isOk())
        .andExpect(header().exists("X-Auth-Token"));
~~~

This is only part of the test; extract the header from `MvcResult` and send it on the subsequent request. MockMvc must include `SessionRepositoryFilter` in its filter chain. If you build MockMvc with only the controller and skip filters, the test cannot exercise the resolver. For complex setups, use an embedded Servlet container to verify the real filter chain.

## 7. Testing a custom header

If configured with `X-Session-Id`, all request and response tests must use that exact name. Test both directions:

- `X-Session-Id` header with a value: resolves to the session ID.
- `X-Auth-Token` header with a value while `X-Session-Id` is absent: does not restore the session.
- Session-creating response: ID is emitted in `X-Session-Id`.
- Expire session: response handles the custom header per resolver semantics.

HTTP header names are case-insensitive by standard, but do not rely on proxies or test frameworks normalizing misconfigurations. Header names in CORS allow/expose, API gateways, WAFs, and logging policies must stay consistent.

Do not use header names likely to collide with proxy-managed headers such as `Host`, `Connection`, `Content-Length`, or `Forwarded`. Choose a dedicated name and document it in the API contract.

## 8. Session ID rotation and session fixation

Spring Security may change the session ID after successful authentication to reduce session fixation risk. When the resolver uses a header, the client must replace the old ID with the new ID emitted in the response header. If the client keeps sending the old ID, subsequent requests may no longer access the session.

Tests should cover:

- Creating a session before authentication.
- Logging in with that session ID header.
- Verifying the session ID is rotated per policy.
- Verifying the response carries the new ID in the header.
- Sending the next request with the new ID and verifying authentication/session works.
- Sending a request with the old ID and verifying it cannot restore the rotated session.

Do not disable session fixation protection just to avoid updating the token on the client. Update the client to receive and store the new session ID. For responses without a new header, the client keeps the current ID; for expire/logout responses, the client clears the ID.

## 9. Logout and clearing the header token on the client

Logout must invalidate the session on the server. The resolver can emit a response header signaling that the session ID is no longer usable. The client must remove the session ID from memory and stop sending it on future requests.

Client-side pseudocode example:

~~~javascript
let sessionId = null;

async function createSession() {
  const response = await fetch("/api/session", { method: "POST" });
  const issuedId = response.headers.get("X-Auth-Token");
  if (issuedId) {
    sessionId = issuedId;
  }
}

async function loadProfile() {
  const headers = sessionId ? { "X-Auth-Token": sessionId } : {};
  const response = await fetch("/api/profile", { headers });
  return response.json();
}

async function logout() {
  const headers = sessionId ? { "X-Auth-Token": sessionId } : {};
  await fetch("/logout", { method: "POST", headers });
  sessionId = null;
}
~~~

This illustrates the flow; the actual logout endpoint must comply with Spring Security and CSRF policy. If a response returns a new ID due to rotation, the client updates the ID. If a response indicates expiration/logout, the client clears the ID. Handle network failures: the server may have already invalidated the session while the response was lost, so the client should not assume the token remains valid just because no response arrived.

Logging out from one tab does not automatically clear JavaScript variables in another tab. If multiple tabs share the token via `BroadcastChannel` or storage events, synchronize token deletion and prevent stale tabs from continuing to send a revoked ID. Server-side invalidation remains the source of truth.

## 10. CORS when frontend and API have different origins

When the frontend runs on a different origin from the API, requests with custom headers such as `X-Auth-Token` typically trigger a CORS preflight `OPTIONS` request. The server must allow the specific origin, required methods, and chosen session header.

The frontend also needs to read the session ID from the response header. Browsers do not allow JavaScript to read all cross-origin response headers unless the server exposes them with `Access-Control-Expose-Headers`.

Example Spring MVC CORS configuration:

~~~java
@Bean
WebMvcConfigurer corsConfigurer() {
    return new WebMvcConfigurer() {
        @Override
        public void addCorsMappings(CorsRegistry registry) {
            registry.addMapping("/api/**")
                    .allowedOrigins("https://frontend.example.com")
                    .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
                    .allowedHeaders("Content-Type", "X-Auth-Token", "X-CSRF-TOKEN")
                    .exposedHeaders("X-Auth-Token")
                    .allowCredentials(false);
        }
    };
}
~~~

This is an example for header-based sessions without cookies. If the application also uses cookies or other browser-managed credentials, `allowCredentials` and the CORS policy must be redesigned; never use a wildcard origin with credential mode. When using Spring Security, ensure CORS is processed before authorization/CSRF and preflight requests do not require authentication.

Custom headers are not automatically immune to CSRF. Browsers normally do not attach `X-Auth-Token` to cross-site requests if the frontend is not permitted to send that header; preflight and CORS help restrict this. However, XSS on the frontend origin or a CORS misconfiguration can let malicious scripts read/steal the session ID. Retain CSRF protection on state-changing endpoints according to your threat model; do not turn off CSRF simply because the session ID lives in a header.

## 11. Protecting the session ID in the client

Unlike an `HttpOnly` cookie, a session ID in a custom header usually has to be read and sent explicitly by JavaScript. Therefore, scripts running in the frontend origin may be able to read the ID from the response header or storage variable. Header-based sessions do not automatically get the XSS protection of `HttpOnly` cookies.

Principles:

- Transmit the session ID only over HTTPS.
- Never put the ID in URLs, query strings, fragments, HTML, analytics, or error tracking.
- Never log request/response headers containing the ID in the application, reverse proxy, API gateway, or APM.
- Prefer keeping the ID in memory if UX permits; avoid long-lived storage in `localStorage` without an explicit threat model.
- Apply CSP, output encoding, and dependency hygiene to reduce XSS risk.
- Limit TTL, rotate the ID after authentication, and invalidate on logout.
- Never reuse the same session ID across multiple applications with different trust boundaries.

If login state must persist across reloads/browser restarts, weigh secure credential storage against XSS risks. No client-side storage option makes a bearer token completely safe against malicious scripts running on the same origin. For traditional browser applications, `HttpOnly` cookies may be a better fit; header resolvers are typically useful for clients capable of explicit credential management such as mobile/native or service clients.

## 12. Proxies, gateways, and header limits

The session ID header must pass intact from the client to the Servlet container. A reverse proxy, API gateway, WAF, or ingress can:

- Block headers that are not allowlisted.
- Rename or strip headers.
- Enforce total header size limits.
- Write headers to access logs.
- Route requests to an upstream with an incompatible resolver.

Check proxy configuration to permit the chosen header and redact its value in logs. Do not raise system-wide header size limits excessively just to accept abnormal tokens; session IDs should have a reasonable length per the resolver/implementation.

If an API gateway authenticates a token itself and forwards an identity header to the application, do not mistake that identity header for a session ID. Clearly distinguish headers carrying a session ID from headers carrying principal/claims. Only trust identity headers where a trusted gateway strips client-supplied values and overwrites them itself.

## 13. Testing error cases

| Case | Outcome to verify |
| --- | --- |
| Missing session header | Does not restore an old session |
| Empty header | Does not restore a session |
| Header with non-existent ID | Session miss; request follows authentication policy |
| Cookie present, no header | Header-only resolver does not restore the session from the cookie |
| Valid header stripped by proxy | Request has no session; logs/metrics help identify the proxy path |
| Wrong header name | Does not restore the session |
| Expired session | Old ID cannot restore the session |
| Logout | Repository invalidates; client clears the ID |
| Session ID rotation | Client replaces with the new ID in the response header |
| CORS preflight | `OPTIONS` and headers are properly allowed/exposed |
| Missing expose header | Browser JS cannot read the ID |
| Redis/JDBC unavailable | Repository errors are distinguished from non-existent IDs |
| Header logged | Redaction tests detect and prevent credential leaks |

Do not test only `resolveSessionIds()` and conclude the full HTTP path works. You need integration tests with `SessionRepositoryFilter`, a real repository or Testcontainers, and subsequent requests sending the received header. If the frontend runs cross-origin, add browser tests to verify CORS exposed headers.

## 14. Distinguishing header sessions from Authorization bearer tokens

`X-Auth-Token` in a `HeaderHttpSessionIdResolver` configuration is a session ID. It helps the repository look up a session. It is not by default an OAuth access token, a JWT, or a credential whose signature is verified by a resource server.

| Header credential | Meaning |
| --- | --- |
| `X-Auth-Token` used by `HeaderHttpSessionIdResolver` | Stateful session identifier in the Spring Session repository |
| `Authorization: Bearer JWT` | Access token verified by a resource server against issuer, audience, signature/claims, and policy |
| `X-User-Id` sent by a proxy | Identity metadata; trust only when controlled and written by a trusted proxy |

Do not rename the session ID to `Authorization: Bearer` and assume it automatically becomes OAuth-compatible. If you want Spring Security to validate JWTs, configure a resource server and bearer token authentication separately. When using session-based security, Spring Security restores `SecurityContext` from the session in the repository.

## 15. Considerations when using multiple applications or nodes

The header resolver does not change how sessions are stored. Multiple nodes of the same application still need a shared repository. If a client sends the same session ID to node A and then node B, both nodes must use the same Redis namespace or JDBC schema/table and compatible serializers.

If two independent applications both use the `X-Auth-Token` header but separate repositories, the same value may only be valid in one application. Never share session IDs across applications merely because the header name matches. Intentional sharing requires the same repository contract, namespace/schema, header policy, serializer, and trust boundary.

If applications A and B use different session timeouts or logout policies, one side may invalidate a session while the other still expects it to be active. Define clearly whether logout applies system-wide or within one application; if SSO across independent applications is needed, consider OpenID Connect instead of direct session sharing.

## 16. Testing and deployment checklist

- [ ] Exactly one `HttpSessionIdResolver` is used by `SessionRepositoryFilter`.
- [ ] The resolver is configured as `HeaderHttpSessionIdResolver` with a consistent header name.
- [ ] Session-creating requests require no cookies and responses emit the session ID via the header.
- [ ] Clients retain the ID and resend the header on the next request.
- [ ] Requests without the header cannot restore a session via cookies alone.
- [ ] Non-existent/expired IDs are handled as missing sessions; datastore errors are not turned into misses.
- [ ] Session ID rotation issues a new ID and the client updates its stored value.
- [ ] Logout invalidates the repository session and the client clears the ID.
- [ ] CORS allows the request header and exposes the response header to the right origin.
- [ ] CSRF policy still matches the browser threat model.
- [ ] HTTPS, XSS protection, log redaction, and header size limits are verified.
- [ ] Integration tests go through the filter/repository; browser tests verify CORS if applicable.
- [ ] Multiple nodes share the repository when the same session ID must move between nodes.

## 17. Conclusion

`HeaderHttpSessionIdResolver` lets Spring Session receive session IDs from an HTTP header and emit IDs via a response header, enabling cookie-free paths. To test properly, create a session on the first request, read the ID from the header, resend the ID on the next request, and verify the repository restores the right attributes without a cookie. Also verify non-existent IDs, expiration, logout, session fixation rotation, CORS, and proxies.

Header-based sessions remain stateful sessions, and the session ID remains a bearer credential. Because JavaScript or the client must hold and resend the ID, protect it against XSS, log leakage, and unencrypted transport. Use this path only when clients genuinely need header management; keep the repository, resolver, CORS, and lifecycle consistent so the application does not accidentally accept both cookies and headers under conflicting rules.
