# Session Identifiers Are Secrets and Must Be Unpredictable

A Session ID is the identifier that a browser sends in every request so the server can locate the active session. When an application uses Spring Session, this ID is typically sent in a cookie, while session data resides in a shared repository such as Redis or JDBC. Anyone who obtains a valid session ID may be able to use that user's session without knowing their password. Therefore, a session ID must be treated as a **bearer secret**: unpredictable, difficult to steal, never exposed through logs or URLs, and invalidated when the session ends.

A secure session ID needs cryptographic randomness, sufficient entropy, no personal information, and cannot be derived from another session's ID. Cookies protect the transmission of the ID, but they do not make a predictable ID safe. Similarly, storing sessions in Redis/JDBC does not protect the cookie if the application transmits the ID over unencrypted HTTP or accidentally logs the cookie.

## 1. Session ID Is a Bearer Secret

In the session-based authentication model, the browser does not resend the username and password on every request. Instead, the browser sends the session ID; the server uses that ID to look up the session and restore the authentication state.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring application
    participant R as Spring Session repository
    B->>A: Request + session cookie
    A->>R: Find session by ID
    R-->>A: Session + SecurityContext
    A-->>B: Response based on user permissions
```

If an attacker obtains the cookie of an authenticated session, they can send the same ID from another device. If the server accepts that ID and lacks additional detection measures, the request may be processed as if it came from the session owner. This is session hijacking.

A session ID therefore carries a sensitivity level similar to a short-lived access token. Do not treat it as harmless data simply because it does not contain a username or password. Anyone holding a valid ID can exercise the privileges attached to that session.

### Session ID Is Not Public Identifying Information

The ID should not contain:

- Username, email, phone number, or internal user ID.
- Role, tenant, access permissions, or authentication status.
- Login timestamp, IP address, or device information.
- A token segment that can be derived from another ID.

Use an opaque string (carrying no business meaning). The server only uses it as a lookup key; user information and permissions reside in session data or the server-side identity system.

## 2. Required Properties of a Session ID

A suitable ID must meet the following requirements:

1. **Unpredictable:** outsiders cannot deduce the next ID from previously observed IDs.
2. **Sufficient entropy:** the value space is large enough that random guessing is infeasible while the session remains valid.
3. **Non-sequential:** does not increment based on a counter, timestamp, database sequence, or session creation order.
4. **No intentional reuse:** old IDs are not reissued to another session in standard implementations.
5. **Opaque:** do not encode usernames or business data into the ID and treat that string as a secret.
6. **Transmitted securely:** sent only over HTTPS channels and through appropriate cookie/header mechanisms.
7. **Revocable:** the server can invalidate the session and reject the old ID.

A common design target is at least 128 bits of random entropy from a cryptographically secure pseudorandom number generator (CSPRNG); for custom-designed IDs, 256 bits can be used for a wide safety margin. Display string length does not equal entropy: a 40-character string generated from a timestamp and a counter is still more predictable than a shorter string generated from a cryptographic random source.

## 3. Why Sequential or Time-Based IDs Are Unsafe

The following ID generation approaches are unsuitable for session credentials:

```java
// Unsafe: sequential ID
String sessionId = "session-" + counter.incrementAndGet();

// Unsafe: time-based only
String sessionId = Long.toString(System.currentTimeMillis());

// Unsafe: standard random generator
String sessionId = Integer.toHexString(new java.util.Random().nextInt());
```

The examples above may produce distinct strings, but they do not guarantee unpredictability. A counter can be deduced from a previous ID; a timestamp narrows the search space; `java.util.Random` is not designed for generating cryptographic secrets.

Do not use transformations such as:

- `hash(username + timestamp)` when the inputs are predictable.
- Base64-encoding a user ID or timestamp and calling it a token.
- Custom UUIDs generated from sequential data or an insecure PRNG.
- Short IDs truncated from a larger value without analyzing entropy and collisions.

Let Spring Session and the security platform manage IDs through supported mechanisms. If you must implement a custom generator, use a CSPRNG and integrate it through the extension point documented for your exact version; do not replace the ID generator with a standalone helper that the repository does not use.

## 4. Example of Generating a Cryptographically Random String

The following snippet illustrates the principle of generating an opaque random value using `SecureRandom`. It is an algorithmic example, not a drop-in bean replacement for Spring Session's generator:

```java
import java.security.SecureRandom;
import java.util.Base64;

final class OpaqueIdFactory {
    private static final SecureRandom RANDOM = new SecureRandom();

    String nextValue() {
        byte[] randomBytes = new byte[32]; // 256 bits
        RANDOM.nextBytes(randomBytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
    }
}
```

32 random bytes correspond to 256 bits of entropy before encoding. URL-safe Base64 without padding produces a string suitable for URL-safe contexts, though the encoding itself adds no entropy; unpredictability comes from `SecureRandom` and the number of random bytes.

If customizing the session ID generator, verify that:

- You know which extension point your Spring Session version provides and how to register it.
- Every node uses a compatible generator.
- No truncation step excessively reduces entropy.
- The repository handles ID collisions safely.
- The new ID is used consistently in both cookies and the repository.

There is no need to write a custom generator just to "increase security" if the default generator in your version already meets requirements. Before making changes, check the documentation and implementation for your exact release train.

## 5. Session IDs and Cookies in Spring Session

In the Servlet stack, Spring Session uses `HttpSessionIdResolver` to read the ID from requests and issue or expire the ID in responses. Cookie configuration is the standard approach for browsers. `DefaultCookieSerializer` lets you configure the cookie name and security attributes.

Example cookie serializer configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

This is an illustrative configuration for a Servlet session cookie. The cookie name can be customized; do not assume every application uses `JSESSIONID` or `SESSION`. In production, `Secure` should be enabled when the application is served over HTTPS. If TLS terminates at a reverse proxy, explicitly configure the Secure attribute and trust forwarded headers only from controlled proxies.

### `HttpOnly`

`HttpOnly` prevents browser-side JavaScript from directly reading the cookie via APIs such as `document.cookie`. It reduces the risk of scripts stealing the session ID through an XSS vulnerability, though it does not stop malicious scripts from sending authenticated requests from the victim's browser. Therefore, you must still defend against XSS using output encoding, appropriate CSP, and content controls.

### `Secure`

`Secure` instructs the browser to send the cookie only over HTTPS. If a session cookie is transmitted over unencrypted HTTP, an eavesdropper on the wire can capture the ID. Use HTTPS across the entire transport path, including the connection between the proxy and the application if your topology requires end-to-end security.

### `SameSite`

`SameSite=Lax` or `Strict` can reduce certain cross-site requests from automatically carrying cookies. `SameSite=None` allows cookies in cross-site contexts and requires `Secure` under modern browser rules. SameSite is a defense-in-depth layer and does not replace CSRF tokens and origin checks for state-changing operations.

### Path and Domain

Restricting `Path` and avoiding setting a broader `Domain` than needed helps limit the scope in which the cookie is sent. If multiple applications share a domain, use appropriate cookie names and paths to avoid conflicts. Do not use a broad parent domain if subdomains do not share the same trust level.

## 6. Do Not Put Session IDs in URLs

Session IDs should not appear in query strings or paths. URLs can be stored in:

- Browser history and bookmarks.
- Reverse proxy, CDN, and web server access logs.
- Analytics, monitoring, and error-reporting systems.
- The `Referer` header when the browser navigates to another page.
- Screenshots, shared links, or chat messages.

If a URL contains a session ID, anyone who receives the link can use the link owner's session. URLs are also easy to copy and store unintentionally.

Do not use URL rewriting to pass session IDs when cookies can be used. With Servlet containers, configure the tracking mode to use cookies only where appropriate. Spring Session's cookie resolver transmits the ID in a cookie; avoid writing custom filters that append the ID to URLs.

## 7. Do Not Log Session IDs in Logs, Traces, or Metrics

Session IDs can appear in `Cookie`, `Set-Cookie`, custom headers, or repository keys. If access logs or tracing record raw request headers, this secret can end up in logging systems accessible to more people than the session store itself.

Do not log:

- Entire `Cookie` or `Set-Cookie` headers.
- The raw session ID value.
- Remember-Me tokens or bearer tokens.
- Redis keys that directly contain the session ID if the key can be used to hijack the session.
- All session attributes during debugging.

When event correlation is needed, use a dedicated request ID or a fingerprint value generated via HMAC with a telemetry-only key. Do not use session IDs as metric labels due to high cardinality and potential exposure of sensitive information.

Example of masking values in logs:

```java
String safeReference = hmacForTelemetry(sessionId);
log.info("Session operation completed, reference={}", safeReference);
```

`hmacForTelemetry` is an internal helper that must use a separate protected key, not an unkeyed hash function. Do not log the input or the HMAC key. For most applications, a request correlation ID is sufficient and there is no need to generate a fingerprint from the session ID.

## 8. Protecting Session IDs Stored in Redis or JDBC

Spring Session stores the session ID to look up data. The Redis repository may use the ID in its key/index structure; JDBC stores the ID in a session column. Because the ID can act as a bearer secret, access to the data store must be restricted.

Measures to apply:

- Use TLS for connections from the application to Redis/database when the environment requires network protection.
- Enable dedicated ACLs/credentials for the application and restrict permissions to the exact database, schema, or key namespace.
- Do not share administrative database/Redis accounts across all nodes when least privilege can be used.
- Protect backups, snapshots, dumps, and replicas of session data as sensitive data.
- Do not allow application users to arbitrarily query other users' sessions.
- Restrict direct read access to session keys/tables in operational tooling.
- Delete or expire sessions properly upon logout, revocation, or TTL expiration.

Encrypting data at rest can reduce risk if storage media is accessed without authorization, but it does not replace access control and transport security. If the database is compromised to the level of reading session IDs and session data, an attacker may have enough information to impersonate sessions.

## 9. Session Fixation and Rotating IDs After Authentication

Session fixation occurs when an attacker tricks a victim into using a session ID that the attacker already knows. If that ID is retained after the victim logs in, the attacker can reuse the ID to access the authenticated session.

A key safeguard is changing the session ID when a session's privileges are elevated, especially after login. Spring Security provides session fixation protection; with modern Servlet containers, the strategy can typically change the current ID rather than keeping the pre-authentication ID.

Explicit configuration example in Spring Security:

```java
http.sessionManagement(session -> session
        .sessionFixation(fixation -> fixation.changeSessionId()));
```

The default strategy and API may depend on the Spring Security/Servlet container version. Check the documentation for your version and test thoroughly with Spring Session. Do not disable session fixation protection to keep the same ID across login.

After authentication:

1. The old ID can no longer be used to access the authenticated session.
2. The new ID is sent back to the client via a response cookie.
3. Attributes that need to be preserved are migrated according to the chosen protection strategy.
4. The repository and other nodes accept only the new ID for the authenticated session.

Consider rotating the ID again when a user completes MFA/step-up authentication or undergoes significant privilege changes, depending on your threat model. Rotating the ID does not replace re-authentication for sensitive actions.

## 10. Revoking Sessions and Invalidating Old IDs

When logging out or revoking a session, the application must invalidate the data in the repository and instruct the client to delete the cookie. Deleting only the browser cookie without deleting the server-side session leaves the old ID usable if exposed. Deleting only the server session without deleting the cookie causes the browser to keep sending the old ID and generate unnecessary requests.

Logout configuration example in Spring Security:

```java
http.logout(logout -> logout
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("APPSESSION"));
```

The cookie name must match the actual `DefaultCookieSerializer`. Cookie deletion must also match the original `Path` and `Domain`; if custom scoping is needed, configure a corresponding logout handler or cookie resolver.

With Spring Session backed by Redis/JDBC, invalidation must be reflected in the shared repository so other nodes also reject the old ID. Do not rely on users closing a tab or browser as a reliable logout operation.

## 11. TTL Limits the Exposure Window of a Compromised ID

Session IDs should have a limited validity period. Spring Session supports idle timeout; the repository removes or treats a session as expired when the maximum inactivity interval is exceeded. Shorter timeouts reduce the window during which a stolen ID can be abused, though they must be balanced against user experience.

Idle timeout is not an absolute lifetime. If a user sends requests regularly, the session can be extended. For sensitive systems, add an absolute authentication lifetime limit and require re-authentication once exceeded.

Do not set an infinite TTL for regular authenticated sessions. Also, do not rely on cookie `Max-Age` as the sole mechanism for revoking an ID; the server must verify that the session still exists and is valid in the repository.

## 12. Reducing Session ID Guessing Risks

High-entropy IDs make random guessing practically infeasible, yet additional protective layers should still be in place:

- Rate limit requests to authentication endpoints and endpoints that accept session IDs.
- Monitor abnormal rates of nonexistent session IDs.
- Return uniform errors to avoid leaking details about which IDs are valid or which user they belong to.
- Limit header/cookie sizes and formats to prevent oversized inputs from consuming resources.
- Do not expose an endpoint for checking arbitrary session IDs as a public oracle.
- Protect administrative session lookup endpoints with explicit authorization.

Rate limiting does not replace entropy. If an ID has only a few million possibilities, a large system can still be brute-forced at high enough speed. Conversely, a high-entropy ID can still be stolen via XSS, malware, logs, or compromised devices; therefore, creation, transmission, storage, and revocation must all be protected.

## 13. Session IDs vs. Other Token Types

Session IDs, CSRF tokens, Remember-Me tokens, and access tokens serve different roles:

| Value | Purpose | Lifecycle/Verification |
|---|---|---|
| Session ID | Look up server-side session | Repository, timeout, invalidation, and rotation |
| CSRF token | Prove state-changing request matches session/trusted origin | CSRF repository and token validation mechanism |
| Remember-Me token | Re-authenticate user after session expiration | Remember-Me service, token validity, and revocation |
| Access token | Token-based request authentication | Signature/introspection, issuer, audience, expiry, and revocation policy |

Do not use a session ID as a CSRF token or access token. Do not allow a Remember-Me cookie to bypass session revocation workflows when policy requires complete logout.

## 14. Cookies and CSRF

Session cookies are automatically sent by browsers based on domain/path and SameSite policies. This creates a CSRF surface: another website could try to cause the browser to send requests to the authenticated application.

`SameSite=Lax` or `Strict` mitigates some cross-site cookie transmission cases, but does not replace CSRF protection in all applications. With Spring Security, keep CSRF protection enabled for browser applications using cookie authentication. If using `CookieCsrfTokenRepository`, separate the CSRF cookie from the session cookie and configure cookie readability appropriately for the frontend.

`HttpOnly` should remain enabled for the session cookie. If the frontend needs to read the CSRF token, use a dedicated CSRF cookie per Spring Security guidance; never disable HttpOnly on the session cookie just so JavaScript can read the session ID.

## 15. Multi-Node Deployments

In a multi-instance cluster, every node must accept session IDs created by other nodes because they share a repository. A node must not generate IDs from a local counter that could collide or become predictable on another node.

Key requirements:

- Each node uses a secure CSPRNG from the runtime/operating system.
- The shared repository is protected with TLS and least-privilege access.
- Cookie name, path, domain, Secure, HttpOnly, and SameSite settings are consistent across nodes.
- Nodes share the same namespace/schema configuration and compatible serialization.
- Do not rely on sticky sessions as a security requirement; sticky routing is only an infrastructure optimization if needed.
- When invalidated on node A, node B must no longer find the old session.
- When the ID is rotated after login on node A, subsequent requests to node B must use the new ID.

Do not use a node's IP or hostname to construct part of the ID. IPs can change, nodes can be recreated, and those values provide no secure entropy. IDs must be independent of deployment topology.

## 16. Testing Session ID Security

A test suite should verify these critical properties:

1. Log in and verify the session ID is sent in a cookie and does not appear in the URL.
2. Verify the cookie has appropriate `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes.
3. Confirm the post-login ID differs from the pre-login ID according to the session fixation strategy.
4. Log out and confirm the session is removed from the repository and the cookie is expired.
5. Resend the old ID after logout and confirm the identity cannot be restored.
6. Send the same ID from another node before logout to verify shared sessions; resend it after logout to confirm rejection.
7. Verify the ID does not appear in access logs, traces, exception logs, or metric labels.
8. Verify that requests with random nonexistent IDs do not leak session owner information.
9. Verify Remember-Me or standalone tokens behave properly when the session expires.
10. Verify TTL and absolute lifetime against policy.

Do not evaluate generator quality merely by generating a few IDs and checking if they look random. Inspect the ID generation source and framework configuration; small statistical checks do not prove cryptographic security. If compliance requirements apply, conduct a specialized security review of the generator and the entire session flow.

## 17. Incident Response Checklist for Session ID Exposure

If a session ID is suspected of being exposed:

1. Determine the scope of affected sessions and users from protected audit data.
2. Revoke the sessions in the shared repository so all nodes reject the old IDs.
3. Expire client cookies where possible; notify affected users to log in again.
4. If Remember-Me or access tokens may also be exposed, revoke the corresponding credentials.
5. Delete or restrict access to logs/traces containing cookies; handle according to retention and incident response policies.
6. Identify the leak source: URL, referrer, access logs, proxy, XSS, browser extension, screenshot, or device.
7. Fix the root cause, add redaction, and add regression tests.
8. Monitor for requests using old IDs or anomalous login behavior.

Do not merely rename the cookie or restart the application to handle an incident. If old IDs remain in the repository and are still accepted, they can continue to be abused.

## 18. Common Mistakes

| Mistake | Risk | Proper Approach |
|---|---|---|
| Generating IDs from timestamps or counters | Easy to predict and guess | Use a cryptographically secure generator |
| Using `java.util.Random` | No guarantee against prediction | Use `SecureRandom` if generating secrets manually |
| Putting IDs in URLs | Exposed via history, logs, and Referer | Transmit via protected cookies or headers |
| Disabling `HttpOnly` on session cookies | JavaScript can read the ID | Keep HttpOnly; use a separate cookie for CSRF if needed |
| Not enabling `Secure` | Cookie may be sent over HTTP | HTTPS and Secure cookies |
| Not rotating IDs after login | Risk of session fixation | Use Spring Security's session fixation protection |
| Deleting only the cookie on logout | Server session may remain valid | Invalidate the repository and expire the cookie |
| Logging full request headers | Session IDs can leak into logs | Redact Cookie/Set-Cookie and token headers |
| Using the ID as a CSRF token | Mixes two distinct protection mechanisms | Use a separate CSRF token |
| Treating TTL as absolute lifetime | Continuous activity can extend the session | Add an absolute authentication lifetime if needed |

## 19. Design Principles

- Treat the session ID as a bearer secret that can allow session hijacking.
- Use an opaque ID generated from a cryptographic random source; a common design target is at least 128 bits of entropy.
- Do not encode personal information, timestamps, or counters into the ID.
- Keep session IDs in protected cookies/headers; never put them in URLs.
- Enable `Secure`, `HttpOnly`, and appropriate SameSite attributes; use HTTPS end-to-end.
- Protect Redis/JDBC, backups, and read access to session data.
- Never log cookies or session IDs in logs, traces, or metrics.
- Use session fixation protection to rotate the ID upon successful authentication.
- Invalidate the session in the repository and delete the cookie with the matching scope on logout.
- Combine idle timeout with absolute lifetime based on sensitivity.
- Test rotation, revocation, cookie attributes, and multi-node behavior.

The session ID is the lookup key for an authenticated session, so it must be protected like a credential. Spring Session provides session management and resolvers, but the application must still ensure IDs are unpredictable, cookies are transmitted securely, the backing store has restricted access, and old IDs are invalidated after logout or rotation. Treating the ID as a secret from creation to revocation significantly reduces the risk of session fixation, session hijacking, and credential leakage through operational infrastructure.
