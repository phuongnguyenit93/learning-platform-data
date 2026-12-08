# Testing Sessions, Timeouts, and Concurrent Logins on Apache Tomcat

## 1. Lesson Objectives

In the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, we learn the architecture and operations of Apache Tomcat as a servlet container for Java web applications: from connectors, servlet lifecycle, classloaders, and WAR deployment to sessions and JNDI, while practicing TLS, logging, monitoring, performance, and production troubleshooting. This lesson in the **Testing** chapter focuses on a cross-cutting concern: whether an HTTP session is created, used, expired, and invalidated accurately according to the application contract, especially when the same account logs in from multiple places.

After this lesson, learners will be able to:

- Explain the relationship between the `JSESSIONID` cookie, `HttpSession`, and login state.
- Configure and verify **inactivity-based** timeouts; distinguish idle timeout from absolute lifetime.
- Design tests for session creation, reuse, logout, session fixation, and multiple clients logging in concurrently.
- Use two independent cookie jars to reproduce behavior instead of guessing from two tabs in a single browser.
- Identify faults caused by the application, Tomcat configuration, proxy, multiple nodes, or session store; observe the system without exposing session IDs in logs.

**Important limitation:** Tomcat provides the HTTP session management mechanism; the policy that "one account may have only one active login session" is usually enforced by the application or security framework. Therefore, testing must begin by defining the expected policy rather than assuming Tomcat prohibits concurrent logins by default.

## 2. Session Model to Understand Before Testing

HTTP is stateless across requests. For a servlet application running on Tomcat, the common flow is:

~~~text
Client A                            Apache Tomcat                       Application
   | GET /app ... (no cookie yet)       |                                 |
   |----------------------------------->| create/look up HttpSession      |
   |                                    |-------------------------------->|
   |<--- Set-Cookie: JSESSIONID=... -----|                                 |
   | GET /app ...; Cookie: JSESSIONID=.. |                                 |
   |----------------------------------->| find session by ID              |
   |                                    |-------------------------------->|
   |<-----------------------------------|<--------------------------------|
~~~

The `JSESSIONID` cookie usually carries only the **session identifier**, while session data is stored on the server side or in an integrated session store. The "logged-in" state is an additional condition managed by container-managed authentication, the application, or a security framework. An existing session **does not mean** the user is authenticated.

| Concept | Testing Significance |
| --- | --- |
| `request.getSession(true)` or `getSession()` | Retrieves the existing session; may create a new session. Merely calling this endpoint can generate a cookie and skew logout test results. |
| `request.getSession(false)` | Retrieves only an existing session; returns `null` if no valid session exists, without creating a new one. |
| `session.getId()` | Session identifier; sensitive information that must not be written to public logs or URLs. |
| `session.getMaxInactiveInterval()` | Inactivity threshold, measured in **seconds**. |
| `session.getLastAccessedTime()` | Timestamp when the container last recorded a client request associated with the session, in milliseconds since the epoch; not the time an attribute was read or written. |
| `session.invalidate()` | Invalidates the session on the server; all access relying on the old session must be rejected. |
| `request.changeSessionId()` | Rotates the ID of an existing session, useful when transitioning from unauthenticated to authenticated to prevent session fixation. |

A valid request can extend the session's inactivity timer. Therefore, polling endpoints, background requests, health checks carrying cookies, or even the test itself calling `/me` can keep the session from expiring as expected. Count only requests actually associated with the session under test.

Also distinguish:

- **Idle timeout:** The session expires after a period with no requests using that session. This is the standard mechanism supported by `HttpSession`.
- **Absolute timeout:** Forces re-login after a total elapsed time since login, even while active. This policy requires additional application/framework logic; setting `session-timeout` alone does not guarantee this requirement.
- **Logout:** The user actively ends the session and the application clears authentication state, typically accompanied by `invalidate()`.
- **Concurrent login:** Two independent sessions logged into the same account simultaneously; the outcome depends on the product-defined policy.

## 3. Define the Contract Before Running Tests

Development, QA, and operations teams must agree on an observable contract. For example, in a test environment:

| Behavior | Illustrative Contract |
| --- | --- |
| Accessing an authenticated endpoint while not logged in | Return HTTP `401` for APIs; web apps may redirect with `302` to the login page. |
| Successful login | The client receives an authenticated session and can access protected resources. |
| Idle timeout expired | Subsequent requests no longer carry the old session's privileges; API returns `401` or UI redirects. |
| Logout | The old session is destroyed; replaying the old cookie does not restore access. |
| Concurrent login | Clearly choose: allow multiple sessions; reject the new login; or accept the new session and revoke the old one. |
| Login on another node / restart | Define specifically by architecture: sticky sessions, replication, shared session store, and session recovery policy. |

Paths such as `/login`, `/api/me`, and `/logout` in this lesson are an **illustrative contract**. In practice, map them to the actual endpoints of your WAR. An API may return JSON, while a FORM authentication app uses redirects; verify **actual access permissions** instead of forcing every application to return the same HTTP status code.

Prepare at least two independent clients A and B (two browsers with separate profiles, a regular window and a private window, or two cookie jars). Two tabs in the same profile usually share cookies, so they are insufficient to simulate two distinct login sessions.

## 4. Timeout Configuration and an Observation Endpoint for Test Environments

### 4.1. Application-Level Configuration

For a WAR using Jakarta Servlet on Tomcat 10.1+, you can configure the timeout in `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <session-config>
        <!-- Unit: minutes; set to 1 only for test environments -->
        <session-timeout>1</session-timeout>
    </session-config>
</web-app>
~~~

The value above is **1 minute**, not 1 second. Application configuration and calling `setMaxInactiveInterval` can alter the effective session lifetime; check the actual value of the session under test. If the application does not configure it explicitly, Tomcat may use the default from the server's shared web configuration. Do not rely on the assumption that "the default is always 30 minutes" when checking a specific environment.

For fast test execution, in test environments only you can set:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(5); // 5 seconds for this session only
~~~

Negative values (and `0` per the Servlet specification) can prevent the session from expiring via idle timeout; do not use these values to test expiration. In production, set the timeout according to security policy and user experience, and do not keep ultra-short lab timeouts.

### 4.2. Session Verification Servlet

The following servlet creates a session if none exists, increments a request counter bound to that session, and prints the idle timeout threshold. Deploy it **only in learning/test environments** and remove it from release WARs.

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/lab/session")
public class SessionProbeServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);

        if ("true".equals(request.getParameter("short"))) {
            session.setMaxInactiveInterval(5);
        }

        Integer previous = (Integer) session.getAttribute("lab.count");
        int count = previous == null ? 1 : previous + 1;
        session.setAttribute("lab.count", count);

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
            "count=%d%nmaxIdleSeconds=%d%n",
            count, session.getMaxInactiveInterval()
        );
    }
}
~~~

The example uses the `jakarta.servlet.*` namespace suitable for Tomcat 10+. For applications running on Tomcat 9, the corresponding API is in `javax.servlet.*`; use the matching Servlet API dependency version and do not mix namespaces.

This endpoint proves **session liveness/expiration via the counter value**. It does not prove whether a user is still logged in; to verify authentication, call a protected application resource. A new session may be created immediately on the request after the old session expires.

## 5. Manual Scenario: Two Cookie Jars, Timeout, and Session Reuse

The PowerShell example below uses `curl.exe` (distinguished from the `curl` alias in some PowerShell versions) and TLS already trusted by the system. Replace `/myapp` with your WAR's context path:

~~~powershell
$base = "https://localhost:8443/myapp"

# Client A: create session, set idle timeout to 5 seconds in the lab.
curl.exe -sS -i -c .\tomcat-a.cookies "$base/lab/session?short=true"

# A: send cookie back, counter is expected to increment from 1 to 2.
curl.exe -sS -i -b .\tomcat-a.cookies -c .\tomcat-a.cookies "$base/lab/session"

# Client B: do NOT send A's cookie; receive an independent session.
curl.exe -sS -i -c .\tomcat-b.cookies "$base/lab/session"

# Make no other requests using A's cookie for more than 5 seconds.
Start-Sleep -Seconds 7

# A: old cookie no longer points to a valid session; counter resets to 1.
curl.exe -sS -i -b .\tomcat-a.cookies -c .\tomcat-a.cookies "$base/lab/session"
~~~

Create two fresh cookie files for each run to avoid carrying over state from previous tests. The expected observations for A are `count=1`, then `count=2`, and then `count=1` after sitting idle past the threshold. B has its own `count=1`. When reading headers, inspect `Set-Cookie` on the session-creating request and `Cookie` on subsequent requests (you can use your test tool's request inspection mode). Do not require the server to send `Set-Cookie` on **every** response.

Note: `Start-Sleep` is only for manual testing. Session cleanup timing in Tomcat may run in a background thread or occur when the session is accessed again, so tests must assert **access rights and state after the threshold**; do not conclude failure merely because a session-destruction callback or JMX metric has not updated at the exact fifth second.

### 5.1. Testing Activity-Based Session Extension

Create session A with a 5-second threshold, call the lab endpoint after 3 seconds with cookie A, and call it again 3 seconds later. If the requests belong to the same session, the counter continues to increment: the idle timeout is reset by activity. Conversely, call `Start-Sleep -Seconds 7` with no requests carrying cookie A and check again; a new session must be created.

This test helps detect background polling that unintentionally extends sessions. It is best to disable auto-refresh, WebSocket/heartbeat traffic, or automatic requests carrying the same cookie when testing the "inactivity" case.

### 5.2. Testing Logout and Old Cookies

Exercise an actual application with login functionality:

1. Log in through client A; access `/api/me` or a protected page and record successful access.
2. Save client A's test session cookie, then invoke logout using the HTTP method required by the application (typically `POST` with CSRF protection).
3. Reuse the pre-logout cookie A to send a request to the same protected resource.
4. Assert that the request is rejected according to the contract. If needed, verify that logout also deletes or expires the cookie in the browser.

**Do not treat cookie disappearance as the sole criterion.** The server might have destroyed the session while the client still holds the old cookie; conversely, the client might delete the cookie while the server-side session remains alive until explicitly destroyed or expired. The test passes when the old session no longer grants access.

## 6. Session and Timeout Test Matrix

| ID | Condition / Action | Expected Assertion |
| --- | --- | --- |
| S01 | New client sends no cookie and accesses a session-creating flow | Server creates a session as needed; client receives an identifier to return with. |
| S02 | Send multiple consecutive requests with the same cookie | State (e.g., counter) is preserved for the same session. |
| S03 | Two cookie jars A and B access concurrently | State is independent; A's data does not leak into B. |
| S04 | No requests carrying A for longer than idle timeout | A's state is no longer valid; protected resources deny access. |
| S05 | A makes valid requests before each idle threshold | Session is extended per policy; does not expire prematurely. |
| S06 | A logs out and replays the old cookie | Authenticated state cannot be regained. |
| S07 | Unauthenticated session exists before login; ID rotates after login | Pre-auth ID cannot be used to hijack the authenticated session. |
| S08 | Client sends a forged or expired `JSESSIONID` | Not attached to another user's session; may be issued a new session. |
| S09 | Application uses multiple WARs/contexts | Cookie path and session scope match design, with no cross-context state leakage. |
| S10 | Concurrent requests near expiration time | No request continues using privileges of a session invalidated contrary to the contract. |

For S07, in flows where a pre-login session exists, record the before/after IDs using controlled test tooling; **do not** include actual IDs in reports, public issues, or logs. You can verify directly that the pre-login cookie cannot access protected resources. If the framework automatically rotates the ID upon authentication, use that actual behavior as the criterion. Issuing a new ID on **every** request is not the goal: doing so can break session management.

For S09, pay special attention to the cookie `Path` attribute when multiple WARs share the same domain. Two cookies with the same name but different paths, or inconsistent load balancer route handling, often cause "sometimes stays logged in, sometimes gets logged out" bugs.

## 7. Testing Policy-Compliant Concurrent Logins

### 7.1. Define the Policy Before Running

Three common policies:

| Policy | B Logs Into the Same Account After A | Pass Criteria |
| --- | --- | --- |
| Allow multiple sessions | Both A and B continue working | Two independent sessions with isolated data; logging out A affects B only if the product specifies global sign-out. |
| Single session; reject subsequent login | B receives a rejection message or response per contract | A retains access; B does not gain authenticated access. |
| Single session; new session replaces old | B logs in successfully, A is revoked | The next request to a protected resource with cookie A is rejected; B retains access. |

No `session-timeout` setting turns Tomcat into a one-account/one-session limiter. With Spring Security or custom login logic, inspect the session registry configuration, the choice between "reject new" and "evict old," the state storage mechanism, and scope across nodes.

### 7.2. Procedure with Two Independent Clients

1. Open A and B in two separate profiles or two cookie jars. Both use the **same test account** with non-sensitive data.
2. Log in on A. Confirm that calling a protected resource from A succeeds.
3. Log in with the same account on B. Record B's result and any "logged in elsewhere" notices.
4. Access the protected resource again from **both A and B**, using their respective sessions/cookies.
5. Compare results against the exact policy in the table above. Do not infer solely from UI messages or login events.
6. If multiple sessions are allowed, log out A and check B. If a "log out all devices" feature exists, verify that both A and B are revoked.
7. Repeat with reversed login order, across different browsers/devices, and while A has a long-running request open.

Two tabs in the same profile usually send the same `JSESSIONID`; logging in on tab B may overwrite A's authentication state inside **the same session**. This is completely different from two independent sessions for the same account. Separate the two test types so you do not draw false conclusions about concurrent login limits.

### 7.3. Testing Race Conditions and Multiple Nodes

For a single-session policy, add a concurrency test:

- Prepare at least two independent unauthenticated clients using the same test account.
- Use a load tool such as JMeter to send two or more login requests nearly simultaneously; each virtual user must have its own cookie jar and never share a cookie manager across clients.
- Once all logins return, access the protected resource with **every** issued session; assert that the number of sessions that actually retain access does not exceed the configured limit.
- Repeat with requests routed through a load balancer to different Tomcat nodes. If the registry is stored locally per JVM while the policy requires a cluster-wide limit, two nodes may both allow login; a shared state store and atomic update operations are required.

Do not verify race conditions merely by reading a "last login" record in the database: two requests could have passed the check concurrently before updating the record. The ultimate criterion is **which sessions can still access protected resources**. Do not assume from request completion order that A is always revoked before B; check against the published conflict-resolution policy.

## 8. Testing Session Security

### 8.1. Session Fixation and Rotating the ID at Login

Session fixation occurs when an attacker can cause a victim to use a session ID known prior to authentication. A common mitigation is rotating the session ID after successful login:

~~~java
// Place in the login success flow after authenticating the user.
// Illustrative snippet only: integrate properly with your auth framework.
HttpSession session = request.getSession(true);
request.changeSessionId();
session.setAttribute("authenticatedUserId", userId);
~~~

This snippet does not replace password verification, MFA, security context management, or authorization checks. If Spring Security or container-managed authentication already provides fixation protection, verify its configuration and runtime behavior; avoid rotating the ID multiple times within the same flow.

Test procedure: obtain an unauthenticated session, log in, verify the pre-login ID no longer grants authenticated access, and verify the post-login ID works. If no pre-login ID exists because the app does not create one yet, adjust the test setup to establish a valid session before login.

### 8.2. Cookies, TLS, and Transport

Inspect the session `Set-Cookie` header:

- `HttpOnly` prevents page JavaScript from reading the cookie directly; XSS defenses are still required because XSS can issue requests on the user's behalf.
- `Secure` requires the cookie to be sent only over HTTPS. Test both browser HTTPS behavior and proxy/Tomcat configuration when TLS terminates at a reverse proxy.
- `SameSite` (`Lax`, `Strict`, or `None`) must match application functionality, SSO flows, and browser rules; `SameSite=None` typically requires `Secure` in modern browsers.
- `Path` and `Domain` must restrict scope appropriately; avoid inadvertently sending session cookies to other applications.
- If the application supports passing session IDs in URLs such as `;jsessionid=...`, verify policies to disable or restrict this technique because IDs can leak into browser history, `Referer` headers, and logs.

Cookie flags are typically configured at the application or Tomcat level (`web.xml`, cookie configuration, `CookieProcessor` depending on version). Verify using actual headers and live requests rather than trusting repository config files alone. During security testing, use authorized test accounts and test sessions; never copy real user cookies.

### 8.3. Timeout, Logout, and CSRF

Test additional critical boundaries:

- Send a protected request after timeout; authentication state must not be reusable via the old cookie alone.
- Logout must revoke the session and server-side authentication state; if separate remember-me or access tokens exist, test their independent revocation policies.
- If the application uses cookies for authentication, state-changing endpoints such as logout/login may require CSRF protection; test the exact HTTP method and token required by the application configuration.
- Browser caches may display stale pages after logout. Issue a live request to the protected resource to distinguish cached rendering from server-side access rights.

## 9. Automation and Avoiding Flawed Tests

A strong test suite is divided into three tiers, each answering a different question:

| Tier | Tools or Approach | What It Verifies |
| --- | --- | --- |
| Unit / component | Mock servlet request/session or session-management service tests | State transition logic, expiration calculation, per-account revocation rules. |
| Integration with real Tomcat | Test WAR + HTTP client with cookie jar | `JSESSIONID`, session validity, cookie flags, logout, container callbacks. |
| End-to-end / load | Browser automation, JMeter, k6 with independent clients | Concurrent logins, race conditions, load balancer, multi-node, UX upon session revocation. |

Mock sessions do not replace real container expiration tests. For time-dependent tests, configure a short timeout **for that test environment only** rather than faking time by changing the OS clock. Allow a small margin for network execution, and never assert session liveness or expiration using a single `sleep` without a follow-up request verifying the actual outcome.

Example integration test algorithm:

~~~text
Create client A with its own cookie jar.
GET /lab/session?short=true -> assert count=1, maxIdleSeconds=5.
GET /lab/session using A     -> assert count=2.
Send no requests with A's cookie for more than 5 seconds.
GET /lab/session using A     -> assert count=1 (new session).

Log into test account with A and B (independent cookie jars).
GET protected resource from A/B.
Assert results according to the concurrent-login policy.
Log out or revoke session; replay old cookie; assert access is denied.
~~~

If using JMeter, configure the HTTP Cookie Manager so each thread maintains isolated cookie state. For multi-account tests, supply distinct test credentials; for "same account" tests, intentionally have threads share a username while **not** sharing a cookie jar. Collect status codes, redirects, response times, and rejection rates; never save passwords or full cookie headers in report artifacts.

## 10. Observability on Tomcat and Troubleshooting

In operations, combine three layers of observability:

1. **Application layer:** Log login success/failure events, logout, session revocation, expiration reasons, and correlation IDs. Never log raw `JSESSIONID` values or secrets; if event correlation is needed, use a hashed identifier or non-sensitive internal code.
2. **Tomcat layer:** Monitor the context's session manager (for example, JMX metrics such as `activeSessions`, `sessionCounter`, `expiredSessions`, depending on Manager/version), verify the application's timeout config, and observe reload/restart behavior.
3. **Infrastructure layer:** Inspect sanitized access logs, reverse proxy behavior, sticky routing, health checks, TLS, and distributed session stores if used.

Common issues and diagnostic directions:

| Symptom | Hypothesis to Verify | Isolation Test |
| --- | --- | --- |
| Session does not expire | Background requests extend the session; effective timeout differs from expected; session set to never expire | Use `curl.exe` without polling, print `maxIdleSeconds`, wait sufficiently past the idle threshold. |
| Access lost immediately after login | `Secure` cookie not sent over HTTP; wrong path/domain; reverse proxy alters scheme; another node lacks the session | Inspect `Set-Cookie` and `Cookie`, test pinned to one node then through the load balancer. |
| Session "disappears" randomly | Deploy/reload, restart, loss of in-memory state, unstable routing | Tag responses with node identifiers and inspect behavior against session storage design. |
| Two logins both bypass limit | Local per-JVM session registry or non-atomic check-and-issue logic | Run parallel logins across multiple nodes; verify all active sessions' access rights. |
| Still accessible after logout | Client-only cookie deletion, stale cached view, or another token remains valid | Send a new request with the old cookie and verify server-side authorization. |
| Timeout test passes intermittently | Minute/second unit mismatch; sleeping right at the boundary; check request renewing session | Use `setMaxInactiveInterval` in the lab, wait past threshold with margin, verify with a final request. |

With `HttpSessionListener.sessionDestroyed`, timeout event delivery may not match the exact configured second: Tomcat may detect expired sessions during background scans or upon access. Base test conclusions on whether the old session **still grants access**, then use listener events and JMX for root-cause diagnosis.

For multi-node Tomcat clusters, determine explicitly whether session replication, sticky sessions, or a shared session store is used. A default `HttpSession` managed per context/JVM is not guaranteed to survive restarts or node failover. Do not use a single-node test to conclude that a multi-node cluster works properly.

## 11. Practical Exercise and Completion Criteria

**Context:** A WAR running on Tomcat requires a 60-second idle timeout. Product policy specifies that a new login for the same account is allowed and must revoke the old session. The application has authenticated pages and runs behind an HTTPS reverse proxy.

Execute in order:

1. Configure a 1-minute timeout in the test environment, create two independent clients A and B, and verify S01–S05.
2. Log in with A, then with B using the **same** test account; confirm B retains access and the next request from A is rejected.
3. Run two nearly simultaneous logins and confirm that after both complete, at most one session retains access.
4. Log in, log out, and replay the old cookie; confirm protected resources cannot be accessed.
5. Verify `Secure`, `HttpOnly`, `SameSite`, `Path`, post-login ID rotation, and traversal through the reverse proxy; distinguish framework behavior from Tomcat behavior.
6. Run the same suite across two nodes if the environment has multiple Tomcat instances; document the session sharing or sticky-routing mechanism.

The test report should include: Tomcat and Servlet API versions, context path, tested endpoints, effective timeout, client type and number of cookie jars, concurrent-login policy, node count, HTTP status codes or access outcomes, action timestamps, expected vs. actual results, safe correlation IDs, and reproduction steps. Do not include session IDs or passwords in screenshots or shared records.

A test run **passes** when it demonstrates independent sessions across clients, accurate idle-timeout expiration, no privilege restoration from logged-out or expired cookies, protection against session fixation, and accurate enforcement of the concurrent-login policy in the actual deployment architecture.
