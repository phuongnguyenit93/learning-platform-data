# HTTPS, Protected Cookies, and Preventing Exposure via URLs or Logs

A Session ID is a bearer credential: anyone who possesses a valid ID can attempt to use it to continue a user's session. Therefore, Spring Session must be deployed alongside TLS, cookies with appropriate security attributes, and strict log-handling rules. Storing sessions in Redis or JDBC alone does not make the ID safe if it leaks through URLs, header logs, proxies, traces, or the browser.

This lesson focuses on the path of the session ID from server to browser and back: HTTPS protects data in transit; Secure, HttpOnly, and SameSite cookie attributes restrict how the browser sends and accesses the cookie; proxy configuration helps the application accurately detect HTTPS after TLS termination at the ingress; and disabling URL rewriting plus masking log data prevent ID leaks via side channels. These measures must work together with session fixation protection, CSRF, XSS defense, and session store protection.

## 1. Session ID Is Sensitive Authentication Data

After a user logs in, the server typically creates or rotates a session ID and sends it to the browser in Set-Cookie. On subsequent requests, the browser sends that cookie in the Cookie header. Spring Session uses the ID to look up session data in a repository such as Redis or JDBC.

Basic flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse Proxy
    participant A as Spring Application
    participant R as Spring Session Repository
    B->>P: HTTPS request
    P->>A: Forward request to application
    A->>R: Find or save session
    R-->>A: Session data
    A-->>P: Response + Set-Cookie
    P-->>B: HTTPS response
    B->>P: Subsequent request + Cookie: SESSION
~~~

Characteristics of a session ID:

- It typically carries no human-readable business meaning, yet it holds authentication value.
- Anyone possessing the ID can impersonate the corresponding session if the server accepts that ID.
- The ID can be copied from cookies, logs, URLs, traces, or monitoring tools.
- Renaming the cookie does not make the ID less sensitive.
- Encrypting session data in Redis/JDBC does not protect cookies traveling over the network.

Never write real session IDs into logs for debugging. Never send IDs in JSON payloads, URLs, or error messages. Use a dedicated request correlation ID to link logs for a request without exposing credentials.

## 2. HTTPS Protects Cookies in Transit

TLS encrypts requests and responses between the browser and the HTTPS endpoint. When a session cookie has the Secure attribute, the browser sends the cookie only over secure connections according to browser rules.

In production:

- Route all user traffic over HTTPS.
- Do not expose login or session endpoints over unencrypted HTTP.
- Redirect HTTP to HTTPS at the edge proxy or application under a clear policy.
- Enable Secure for session cookies.
- Use TLS on internal hops as well if the network between proxy, application, and data store is not fully trusted.
- Verify certificates, hostnames, expiration dates, and renewal processes.
- Never downgrade to HTTP when a TLS handshake fails.

If TLS terminates at a load balancer or ingress, the browser still connects via HTTPS to the proxy, while the proxy may forward internal requests over HTTP. That can be acceptable inside an isolated internal network, but must be evaluated against the threat model. In multi-tenant environments, shared networks, or strict compliance regimes, use TLS/mTLS between the proxy and the application as well as TLS to Redis/database.

HTTPS does not prevent XSS from reading data accessible to JavaScript, does not prevent the server from issuing misconfigured cookies, and does not protect logs containing cookies. It is a transport-layer defense, not a replacement for the remaining controls.

## 3. Configuring Session Cookies in Spring Session

Spring Session Servlet typically uses CookieHttpSessionIdResolver to read the session ID from request cookies and write the ID into response cookies. CookieSerializer determines the cookie name and emitted attributes. You can provide a CookieSerializer bean for explicit configuration.

Production example using a host-only cookie:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer =
                new DefaultCookieSerializer();

        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");

        // Do not set Domain: the cookie stays scoped to the current host.
        return serializer;
    }
}
~~~

This example targets a production application served exclusively over HTTPS. Cookies with the __Host- prefix must satisfy browser rules: Secure set, Path=/, and no Domain attribute. If cookies need to be shared across multiple subdomains, do not use this prefix; instead, re-evaluate cookie scope and trust boundaries across subdomains.

Default cookie names and configuration APIs may vary by version or project setup. Verify that your CookieSerializer is actually used by CookieHttpSessionIdResolver in the application. If the application declares its own resolver, ensure that resolver receives the proper serializer.

### Key Attributes

| Attribute | Purpose | Typical Recommendation |
|---|---|---|
| Secure | Send cookie only over secure connections | Enable in HTTPS production |
| HttpOnly | Prevent JavaScript from reading the cookie via document.cookie | Enable for session cookies |
| SameSite | Restrict cookies sent in cross-site contexts | Lax is a common starting point; evaluate Strict/None per flow |
| Path | Limit request paths that send the cookie | Use / if the session serves the entire application |
| Domain | Specify hosts/subdomains receiving the cookie | Omit for host-only unless sharing is required |
| Max-Age/Expires | Cookie lifetime in the browser | Set persistent cookies only when explicitly required |

Secure, HttpOnly, and SameSite do not substitute for one another. Each attribute addresses a different threat.

## 4. Secure Cookies and Configuration Behind a Reverse Proxy

When TLS terminates at a proxy, the application may receive internal requests over HTTP, and request.isSecure() can return false if proxy headers are not processed. If CookieSerializer infers Secure from the request, cookies could be issued without Secure.

For production session cookies, the clear approach is configuring Secure=true as shown in the CookieSerializer example above. At the same time, configure the application to honor forwarded headers properly so redirects, absolute URLs, and request metadata are accurate.

Spring Boot example:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

Specific values depend on Spring Boot and the container. framework uses Spring's forwarded header handling; native delegates to the container; none ignores those headers. Choose one appropriate mechanism and avoid registering multiple filters that process the same forwarded headers.

### Trust Forwarded Headers Only from Trusted Proxies

Headers such as Forwarded or X-Forwarded-Proto can be spoofed by clients if the proxy fails to strip incoming values and overwrite them with its own determined values. Therefore:

- Allow the application to receive traffic only from known proxies/load balancers.
- Configure the proxy to strip client-supplied forwarded headers and set accurate values.
- Do not expose the application's internal port publicly if unnecessary.
- Never trust X-Forwarded-Proto from arbitrary source addresses.
- Verify the scheme, host, and port observed by the application in integration tests.
- Never use forwarded headers as sole proof of client identity.

If using end-to-end TLS all the way to the application, requests are directly secure and rely less on scheme inference. If TLS terminates at the ingress, strictly control the ingress trust boundary.

## 5. HSTS and HTTPS Redirects

HTTP Strict Transport Security (HSTS) instructs browsers to use HTTPS for subsequent visits during the specified duration. Header format:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

You can append includeSubDomains if all subdomains are HTTPS-ready:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Spring Security supports HSTS in security header configuration. Example:

~~~java
http.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .maxAgeInSeconds(31536000)
        .includeSubDomains(true)
    )
);
~~~

Enable includeSubDomains only when every relevant subdomain has migrated to HTTPS and maintains valid certificates. HSTS preload carries additional requirements and long-term impact; do not enable it merely for a stronger-looking header.

HSTS takes effect only when the response is delivered over HTTPS. Do not rely on HSTS to protect the very first HTTP visit before the browser receives the policy, unless the domain is already on the preload list. You still must redirect HTTP to HTTPS and never transmit session cookies over HTTP.

## 6. SameSite: Lax, Strict, and None

SameSite controls whether browsers send cookies on cross-site requests. It provides a layer of CSRF risk reduction, but must be chosen according to actual login, payment, and SSO flows.

| Value | General Behavior | Typical Scenarios |
|---|---|---|
| Strict | Blocks cookies in cross-site navigation/requests | Internal applications needing no return flows from external sites |
| Lax | Allows certain safe top-level navigations; blocks many cross-site requests | Common starting point for web applications |
| None | Allows cookies in cross-site contexts per browser policy | SSO/iframe/cross-site flows that genuinely require cookies |

If using SameSite=None, browsers require Secure. Do not issue SameSite=None on an insecure cookie and expect the browser to send it.

Strict can drop the session cookie when users return from an identity provider or external website. Lax is usually more compatible with top-level navigation flows, though real callbacks still need testing. None may be required for iframes or certain SSO flows, but expands CSRF surface and depends on browser third-party cookie policies.

Configuration in the example:

~~~java
serializer.setSameSite("Lax");
~~~

SameSite is not complete CSRF protection. Keep CSRF tokens and Origin/Referer checks appropriate to the application model. Do not disable CSRF simply because the session cookie uses SameSite=Lax.

## 7. HttpOnly Reduces Cookie Readability from JavaScript

HttpOnly prevents browser JavaScript from reading the cookie via document.cookie. This is a vital attribute for session IDs:

~~~http
Set-Cookie: __Host-SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

However, HttpOnly does not stop malicious JavaScript from sending requests from the browser. If a page suffers from XSS, scripts can still perform actions using the session cookie because the browser automatically attaches cookies to matching requests.

Therefore, HttpOnly must be combined with:

- Output encoding and keeping untrusted data out of HTML/JavaScript.
- An appropriate Content Security Policy.
- Avoiding unnecessary inline scripts.
- Auditing JavaScript dependencies and third-party scripts.
- CSRF protection for state-changing operations.
- Server-side authorization checks on every endpoint.

Do not disable HttpOnly so JavaScript can read the session ID and manually attach it to headers. When the frontend calls APIs, the browser sends cookies automatically according to cookie policy; JavaScript has no need to know the session ID value.

## 8. Domain and Path: Narrowing Cookie Scope

If Domain is omitted, the cookie is normally host-only and sent solely to the host that issued it. This is generally safer than setting a broad Domain covering the entire root domain.

For example, a host-only cookie for app.example.com is not automatically sent to admin.example.com. If Domain is set to .example.com, multiple subdomains can receive the cookie. One weak or compromised subdomain can increase the risk of cookie theft or overwriting.

Set Domain only when the application truly needs to share sessions across subdomains and those subdomains share the same trust level. Never use broad wildcard domains arbitrarily.

Path limits the request paths for which the browser sends the cookie. However, Path is not a reliable security boundary between applications on the same host. Applications sharing a host can interact in complex ways; do not rely on Path to isolate two applications with different trust levels.

With the __Host- cookie prefix, Path=/ and no Domain are mandatory. This prefix helps browsers reject weak cookie configurations, though it does not replace subdomain access controls and TLS.

## 9. Avoiding Session IDs in URLs and URL Rewriting

Never place session IDs in query strings or paths. Unsafe examples:

~~~text
https://app.example.com/account?sessionId=abc123
https://app.example.com/account;jsessionid=abc123
~~~

A session ID in a URL can be exposed via:

- Browser history and bookmarks.
- Copying and pasting URLs into chat or email.
- HTTP Referer headers when navigating to other sites.
- Access logs of reverse proxies, CDNs, WAFs, and web servers.
- Analytics, monitoring, and error tracking.
- Cache keys, screenshots, or user support tools.
- Links sent by email or stored in ticketing systems.

Servlet containers may support URL rewriting to append ;jsessionid=... when cookies are unavailable. For applications using session cookies, restrict the session tracking mode to COOKIE.

Spring Boot example:

~~~yaml
server:
  servlet:
    session:
      tracking-modes: cookie
~~~

In manually configured Servlet applications, you can set tracking modes via ServletContext before servlet initialization:

~~~java
servletContext.setSessionTrackingModes(
    EnumSet.of(SessionTrackingMode.COOKIE)
);
~~~

Exact property names and configuration hooks depend on the Spring Boot/container version. Inspect runtime configuration and test responses to confirm URLs do not contain ;jsessionid.

Spring Session typically uses CookieHttpSessionIdResolver for Servlet sessions. If the application uses a custom resolver or header resolver, still ensure the session ID is never appended to URLs by other code or libraries.

Do not use response.encodeURL() to construct links containing session IDs. When frameworks/templates invoke encodeURL, tracking mode COOKIE prevents the container from performing URL rewriting, yet you should still verify the final rendered URLs.

## 10. Do Not Pass Session IDs via Query, Fragment, or Redirect

Query parameters are routinely logged and saved in history. Fragments are not sent to the server in standard HTTP requests, yet can still be read by JavaScript, analytics, or browser extensions. Never use fragments as a storage location for session credentials.

Redirects must uphold the same rules:

- Never append the session ID to the Location header.
- Never put the ID into returnUrl or continue parameters.
- Never copy the entire query string from a failed request into the login URL.
- Never put the ID into deep links or callback URLs.
- Never generate links with IDs to "preserve a session" when a browser rejects cookies.

If cookies fail to work, fix cookie policy, domain, TLS, or browser compatibility. Never fall back to URL session IDs.

## 11. Header Resolvers for Clients Without Browser Cookies

Spring Session can use HeaderHttpSessionIdResolver for certain API clients. In that setup, the session ID is transmitted in an HTTP header instead of a cookie. It remains a bearer credential.

When using a header resolver:

- Transmit only over HTTPS.
- Never place the ID in URLs.
- Configure reverse proxies, gateways, and APMs not to log the ID-bearing header.
- Never place the header into trace baggage or error reports.
- Enforce proper authentication and CORS controls.
- Do not expose the session ID header to JavaScript or unnecessary third-party scripts.
- Ensure clients store the ID securely and clear it on logout.

A header is not automatically safer than a cookie. Cookies provide Secure, HttpOnly, and SameSite flags; custom headers require equivalent safeguards on the client and infrastructure.

For REST APIs, consider OAuth2 bearer access tokens rather than repurposing session IDs as custom tokens. Regardless of mechanism, never log credentials.

## 12. Session Fixation and Rotating IDs After Authentication

If an attacker knows a browser's session ID beforehand and the victim logs into that same session, session fixation can allow the attacker to reuse that ID. Spring Security provides session fixation protection to change the session ID after successful authentication.

Explicit configuration example:

~~~java
http.sessionManagement(session -> session
    .sessionFixation(fixation -> fixation.changeSessionId())
);
~~~

The default policy and exact mechanism may vary across Servlet versions and Spring Security configurations. Verify behavior for your version. With Spring Session, ID rotation must be reflected in the repository and a new cookie must be issued to the browser.

Testing:

1. Create a session before login.
2. Record the ID inside the test harness without printing it to logs.
3. Log in successfully.
4. Confirm the ID changed.
5. Confirm the old ID is no longer accepted per policy.
6. Confirm the response issues a new cookie with the same security attributes.
7. Verify subsequent requests use the new ID.

Do not manually generate session IDs via UUID in controllers. Let Spring Security and Spring Session manage ID rotation.

## 13. Logout Must Delete the Server Session and Browser Cookie

Logout must perform two distinct actions:

- Invalidate the session in the repository so the old ID no longer points to a valid session.
- Send an expired Set-Cookie so the browser stops sending the current cookie.

Example:

~~~java
http.logout(logout -> logout
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("__Host-SESSION")
);
~~~

The deleted cookie must match the name, Domain, and Path of the issued cookie. With __Host-SESSION, use Path=/ and no Domain. If the serializer uses a different cookie, update logout configuration accordingly.

Deleting only the browser cookie without invalidating the session leaves stolen copies of the cookie active. Invalidating only the session without deleting the cookie causes the browser to keep sending the old ID, resulting in lookup misses and potential error experiences.

With CSRF protection enabled, logout is typically POST and requires a CSRF token. Do not change logout to GET merely for convenience; GET requests should never trigger state-changing actions.

## 14. Preventing Cookie Exposure in Application Logs

The Cookie request header contains the session ID. The Set-Cookie response header may also contain a new ID. Consequently, the following logging patterns are dangerous:

- Logging all request/response headers.
- Logging HttpServletRequest or ServerHttpRequest objects with uncontrolled toString calls.
- Logging exceptions bundled with the full request.
- Writing access logs containing Cookie or Authorization headers.
- Writing Set-Cookie into debug logs.
- Logging query strings when the application previously used URL rewriting.
- Forwarding all headers to APM, distributed tracing, or error tracking.

Instead:

- Log only method, route template, status, latency, and request correlation ID.
- Configure proxy access logs to strip Cookie, Set-Cookie, and Authorization.
- Redact sensitive headers at the gateway/APM before data leaves the process.
- Never add session IDs to MDC.
- Never use session IDs as metric labels.
- Never log SecurityContext contents or session attributes.
- Audit logs at INFO, DEBUG, and TRACE levels alike.

Safer logging example:

~~~java
log.info(
    "Request completed: method={}, route={}, status={}, requestId={}",
    method,
    routeTemplate,
    status,
    requestId
);
~~~

Avoid logging raw URLs if URLs can contain sensitive query strings. Use route templates such as /orders/{orderId} instead of full concrete URLs.

### Can a Fingerprint Be Used for Correlation?

When tracing a session across multiple logs is needed, it is better to use a request ID or correlation ID. In mandatory cases where a session fingerprint is required, generate only an HMAC value using a protected monitoring key, limit retention time, and never log the raw ID. A fingerprint can still link a user's activity, so it requires its own access and retention policy. Never create a fingerprint by simply hashing the ID and treating it as anonymous.

## 15. Reverse Proxies and Access Logs

Proxies, ingresses, CDNs, and WAFs commonly record access logs in front of the application. Review log formats and capture rules:

- Do not log the Cookie request header.
- Do not log the Set-Cookie response header.
- Do not log the Authorization header.
- Do not log full query strings if they may contain credentials or personal data.
- Do not capture login or refresh token request bodies.
- Do not forward raw headers to tracing backends.
- Never enable full HTTP traffic debug capture in production.

When troubleshooting cookie issues, log cookie attributes such as Secure, HttpOnly, SameSite, Path, and Domain without logging the cookie value. You can verify the cookie name and header presence without outputting the value.

Log retention, log backups, and log access permissions must also be controlled. Even an expired session ID can aid an attacker if logs are accessed while the session is still active or if other tokens leak in the same log.

## 16. Protected Cookies Do Not Replace CSRF and XSS Defenses

Cookie attributes solve different problems:

- Secure protects against the browser sending cookies over insecure transport.
- HttpOnly prevents JavaScript from reading the cookie value.
- SameSite restricts certain cross-site requests.
- CSRF tokens verify that state-changing requests originate from a legitimate flow.
- XSS defense stops untrusted scripts from executing in the application origin.

When an application uses cookies for authentication, the browser sends cookies automatically per domain/path/samesite rules. Thus, state-changing requests require proper CSRF protection. SameSite is defense-in-depth, not a default excuse to disable CSRF.

HttpOnly also does not stop XSS from performing actions on the user's behalf. Malicious scripts can call fetch against the application and the browser attaches cookies automatically. Therefore, output encoding, CSP, dependency controls, and server-side authorization checks remain essential.

CORS does not replace CSRF. CORS primarily governs whether JavaScript can read cross-origin responses; it does not prevent all cross-site requests from being sent.

## 17. Protecting the Session Store and Backup Data

The session ID in the cookie is only part of the sensitive data. The repository may store SecurityContext, principals, authorities, and application attributes. Protect the entire store:

- Allow only the application and administrative accounts to access Redis/JDBC.
- Use TLS to Redis and the database whenever network eavesdropping is possible.
- Enable authentication and least-privilege ACLs on Redis.
- Use a dedicated database account with restricted permissions on session tables.
- Encrypt volumes, backups, and snapshots per organizational policy.
- Do not run Redis MONITOR or arbitrary query dumps in production.
- Do not export session payloads into tickets or support files.
- Set appropriate retention and verify cleanup of expired sessions.
- Protect connection secrets with a secret manager.
- Maintain credential rotation and incident response procedures for suspected session leaks.

Spring Session does not automatically encrypt all session attributes at the application layer merely because the repository is Redis or JDBC. Verify infrastructure encryption at rest and payload protection requirements. If application-layer attribute encryption is required, design key management, rotation, and backward-compatible reading before deployment.

## 18. Testing Cookies and HTTPS

An integration test suite should verify the actual Set-Cookie header, not just bean configuration.

Assertions to confirm for a production cookie:

~~~http
Set-Cookie: __Host-SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The ID value must be masked in test reports and logs. Assertions should verify:

- Correct cookie name.
- Secure is present.
- HttpOnly is present.
- Correct SameSite value.
- Path=/ when using the __Host- prefix.
- No Domain attribute when using the __Host- prefix.
- Cookie is sent back on subsequent HTTPS requests.
- Cookie is not sent by the browser over HTTP.
- Logout issues an expired cookie with matching name and scope.
- Login rotates the session ID when session fixation protection is enabled.

If using __Host-SESSION, tests must confirm there is no Domain attribute. If tests run locally over HTTP, browsers may reject Secure cookies or the __Host- prefix; use an HTTPS test server or a separate profile with a different development cookie name. Never weaken production configuration just to make local testing easier.

## 19. Testing URL Rewriting and Log Leaks

Test cases:

| Test Case | Action | Expected Result |
|---|---|---|
| Cookie tracking mode | Call endpoint that creates a session | URL/Location contains no ;jsessionid |
| Redirect | Log in and redirect to target page | No session ID in Location |
| Query string | Send request with simulated sensitive query | Logs record only route template or redacted query |
| Request logging | Send Cookie with test value | Logs do not contain the cookie value |
| Response logging | Create new session | Logs do not contain Set-Cookie value |
| Proxy access log | Route through ingress | Cookie/Authorization stripped from logs |
| Tracing | Enable instrumentation | Does not capture session ID or raw Cookie header |
| Error handling | Trigger controlled error | Error report contains no sensitive request headers |
| Logout | Invalidate session | Repository removes session and cookie is expired |

Use a synthetic sentinel string such as test-session-secret-DO-NOT-LOG in tests to scan log output. Never use real user session IDs to test redaction.

When logs span multiple systems, test or audit configuration at every layer: reverse proxy, application logger, APM agent, tracing collector, and error reporting. Masking logs inside the application does not automatically scrub ingress access logs.

## 20. Testing Proxy Headers and TLS Termination

In staging environments, test both legitimate requests and spoofed headers:

1. Send an HTTPS request through the ingress.
2. Verify the application observes the configured scheme/secure state accurately.
3. Verify Set-Cookie includes Secure.
4. Send an HTTP request to a public endpoint and verify redirect/non-session behavior per policy.
5. Send a spoofed X-Forwarded-Proto directly from a client if a test path exists.
6. Verify the proxy strips the spoofed header and sets the true value.
7. Verify the application rejects forwarded headers from untrusted sources.
8. Verify redirects never generate HTTP URLs or client-spoofed hosts.

Never expose internal application ports to the Internet to test forwarded headers. Perform tests within a controlled staging network.

## 21. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Production cookie missing Secure | App receives internal HTTP and serializer infers from request | Configure Secure=true and check TLS/proxy |
| Browser does not store __Host- cookie | Missing Secure, Path not /, or Domain present | Fix cookie attributes |
| SSO callback loses session | SameSite=Strict or incompatible cookie policy | Test flow and select appropriate SameSite |
| Cookie sent to unintended subdomains | Domain set too broadly | Use host-only cookies whenever possible |
| Session ID appears in URL | URL rewriting or custom code appending ID | Restrict tracking mode to COOKIE and remove custom code |
| Cookie persists after logout | Deletion uses wrong Path/Domain/name | Align cookie deletion scope |
| Logs contain session ID | Full headers or raw URLs logged | Redact across app, proxy, APM, and traces |
| HttpOnly enabled yet unauthorized actions occur | XSS still sends requests with automatic cookies | Fix XSS, enforce CSRF and authorization |
| SameSite=None yet browser drops cookie | Missing Secure or browser policy | Use HTTPS and test in real browsers |
| App trusts spoofed X-Forwarded-Proto | Proxy fails to strip inbound header or app trusts any source | Trust only controlled proxies |
| Session hijacked after login | ID not rotated after authentication | Enable and test session fixation protection |

## 22. Secure Deployment Checklist

Before releasing Spring Session:

- All login and session flows use HTTPS.
- Session cookies have Secure and HttpOnly.
- SameSite is selected per application flow; None is always paired with Secure.
- Domain is omitted unless subdomain sharing is required.
- Cookie Path and cookie name match across issuance and logout.
- If using __Host-, cookie has Secure, Path=/, and no Domain.
- Proxies accept/set forwarded headers only from trusted sources.
- Internal TLS and TLS to Redis/JDBC are evaluated against the threat model.
- HSTS is enabled only with appropriate max-age and includeSubDomains.
- Servlet tracking mode is restricted to COOKIE.
- No session IDs appear in URLs, query strings, redirects, or fragments.
- Session fixation protection is enabled and tested.
- Logout invalidates the session in the repository and expires the cookie with matching scope.
- CSRF remains protected when authenticating via cookies.
- XSS defenses do not rely solely on HttpOnly.
- Cookie, Authorization, and Set-Cookie are redacted in application logs, proxies, APM, and tracing.
- Metrics contain no session IDs or identifying principals.
- Redis/JDBC, backups, and snapshots have appropriate access controls and encryption.
- Integration tests cover HTTPS, cookie flags, proxy headers, URL rewriting, and log redaction.

## 23. Protocol When Session ID Exposure Is Suspected

If a session ID is discovered in URLs, logs, or third-party systems, treat it as a potentially compromised credential:

1. Determine the scope of logs, URLs, traces, and the duration of exposure.
2. Determine whether the affected sessions are still active or already expired.
3. Revoke affected sessions in the repository.
4. Purge or restrict access to logs containing IDs per retention policies.
5. Audit for anomalous access and requests using the affected sessions.
6. Rotate related credentials or refresh tokens if there is risk they were exposed alongside the session.
7. Fix redaction/URL configuration before reopening the flow.
8. Record the incident following organizational security procedures.

Do not merely rename the cookie or clear browser history and consider the incident closed. If the session remains valid, copies of the ID in logs or external systems can still be exploited.

HTTPS, cookie attributes, and log redaction form a connected chain of defense. TLS protects transport; Secure, HttpOnly, and SameSite govern browser handling; host-only scoping reduces unnecessary sharing; COOKIE tracking mode stops session IDs from being appended to URLs; and redaction keeps credentials out of logs, traces, and APM. Combining these layers with CSRF, XSS defenses, session fixation protection, and repository access control makes Spring Session safer when running behind proxies and across multiple instances.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — CookieSerializer API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieSerializer.html)
- [Spring Session — DefaultCookieSerializer API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Boot — Forwarded Headers](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
