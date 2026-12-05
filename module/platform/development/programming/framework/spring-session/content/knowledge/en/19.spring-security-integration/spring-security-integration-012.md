# Testing Login, Protected Access, and Logout Across Multiple Nodes

## Lesson Objectives

When a Spring Session application runs across multiple instances, a user can log in on node A, send the next request to node B, and then log out on node C. If the nodes share a common session store such as Redis or JDBC, authentication state must be restored consistently on every node.

A test running on only a single instance cannot prove this. You must verify the login flow, access to protected resources, Session ID rotation after authentication, logout, and invalidation of the old ID when requests are routed between nodes.

After this lesson, you will be able to:

- Explain the relationship between Spring Security, `HttpSession`, and the Spring Session repository.
- Design a test that logs in on node A and accesses a protected endpoint on node B.
- Verify `SecurityContext` is saved and restored via Redis or JDBC.
- Test the Session ID after authentication and session fixation protection behavior.
- Log out on one node and verify the session is invalidated on another node.
- Distinguish `MockMvc` tests within a single application context from real multi-instance tests.
- Handle CSRF tokens, cookies, redirects, and responses per security configuration.
- Detect errors caused by mismatched namespaces, serializers, filter orders, `DataSource`s, or repositories.

## 1. Why Test Across Multiple Nodes?

In a multi-instance architecture, a load balancer distributes requests to one of the running applications. A session cannot live only in one JVM's local memory if the next request might land on another instance.

Example where a user logs in on A and is routed to B:

~~~text
                Load balancer
                /           \
               v             v
          Application A  Application B
               |             |
               +------+------+
                      |
                      v
              Shared session store
                 Redis / JDBC
~~~

If the session is stored properly:

1. The login request arrives at A.
2. Spring Security verifies the user's credentials.
3. Session fixation protection rotates the Session ID if required.
4. Spring Session writes session state and `SecurityContext` to the shared repository.
5. The response returns the new cookie or identifier to the client.
6. The next request carries that identifier to B.
7. B reads the session from the repository and restores authentication state.
8. Upon logout on B, the repository deletes or invalidates the session.
9. Subsequent requests sending the old ID to A are no longer authenticated.

If the application only uses in-memory sessions, A can authenticate successfully while B has no idea the user logged in. This is a common error when scaling from one instance to multiple instances without configuring Spring Session properly.

### Three Behaviors to Prove

| Behavior | Required Evidence |
|---|---|
| Login | Authentication succeeds and the response carries the current session identifier |
| Protected access | Another node restores SecurityContext and permits access |
| Logout | After logging out on one node, every node sharing the repository rejects the old session |

Tests must verify server-side state, not just check that a response has status 200 or that a cookie appeared.

## 2. Where Does Spring Security Store Authentication State?

In Servlet applications, Spring Security stores authentication state in `SecurityContext`. In a typical session-based configuration, `SecurityContextRepository` coordinates with `HttpSession` to save and load `SecurityContext` across requests.

Spring Session replaces `HttpSession` management with a shared repository. Controllers and Spring Security continue using the Servlet API, while session data is persisted in Redis or JDBC.

Flow for reading authentication state:

1. The client sends a cookie containing the Session ID.
2. `SessionRepositoryFilter` reads the identifier and loads the session from the repository.
3. The Spring Security filter chain accesses the wrapped `HttpSession`.
4. `SecurityContextRepository` loads `SecurityContext` stored in the session.
5. The authorization filter checks access permissions.
6. If the user is authorized, the request proceeds to the controller.

Flow for writing state after login:

1. The authentication filter verifies credentials.
2. The session authentication strategy executes session policies, such as rotating the ID.
3. `SecurityContext` is saved according to Spring Security configuration.
4. Spring Session writes the session to the repository.
5. The resolver sends the current Session ID back to the client.

### Component Responsibilities

| Component | Responsibility |
|---|---|
| Spring Security filter chain | Authenticates and authorizes requests |
| `SecurityContext` | Holds the current Authentication |
| `SecurityContextRepository` | Saves and loads SecurityContext |
| `HttpSession` | Servlet session interface |
| `SessionRepositoryFilter` | Delegates HttpSession operations to Spring Session |
| Redis/JDBC repository | Stores shared session state |
| Session ID resolver | Reads and sends identifiers via cookie or header |

If Spring Security saves `SecurityContext` into the container's local session instead of the Spring Session-managed session, node B will fail to restore state from Redis/JDBC. Therefore, filter order and integration configuration must be verified.

## 3. Building a Standard Test Scenario

A basic scenario should have at least two independent application instances, A and B, connected to one session repository.

Sequence of actions:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Node A
    participant S as Shared Redis/JDBC
    participant B as Node B

    C->>A: GET /login
    A-->>C: Login page and CSRF token
    C->>A: POST /login
    A->>S: Save session and SecurityContext
    A-->>C: New Session ID cookie
    C->>B: GET /api/me + new cookie
    B->>S: Load session
    S-->>B: Session and SecurityContext
    B-->>C: 200 / user info
    C->>B: POST /logout + CSRF token
    B->>S: Invalidate / delete session
    B-->>C: Logout succeeded
    C->>A: GET /api/me + old ID
    A->>S: Look up old session
    S-->>A: No valid session remains
    A-->>C: 401 or redirect to login
~~~

Test in this exact order to pinpoint whether a failure lies in login, session saving, session restoration, or logout.

### Preparing Two Nodes

The two nodes must:

- Run the same application version or versions verified as compatible.
- Use the same Redis deployment or the same session database.
- Use the same Redis namespace or the same JDBC schema/tables.
- Use the same serializer and attribute format.
- Use the same cookie name, path, domain, and resolver.
- Use the same Spring Security configuration and authentication provider.
- Have CSRF configuration appropriate for the client.
- Not rely on sticky sessions so the test proves the shared session store works.

You can run two application contexts on two different ports in the same process for fast tests. For testing behavior closer to production, run two separate JVMs/containers, since they have independent memory, connection pools, and lifecycles.

## 4. Preparing Test Endpoints

The application needs an endpoint requiring authentication, such as:

~~~java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AccountController {

    @GetMapping("/api/me")
    public Map<String, String> me(Authentication authentication) {
        return Map.of(
                "username", authentication.getName(),
                "status", "authenticated"
        );
    }
}
~~~

This endpoint only returns info about the current user. It does not accept a username from the request to determine identity. Identity comes from the `Authentication` supplied by Spring Security.

Example security configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/login", "/csrf").permitAll()
                        .anyRequest().authenticated()
                )
                .formLogin(Customizer.withDefaults())
                .logout(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation -> fixation.changeSessionId())
                )
                .build();
    }
}
~~~

This is an illustrative configuration for form login. Real applications may use different authentication providers, user services, or custom login endpoints. Keep CSRF protection if clients use cookies automatically sent with requests.

The `/api/me` endpoint must be protected. If the configuration permits anonymous access, the test cannot prove authentication state was restored.

### CSRF Endpoint for HTTP Tests

For tests over real HTTP, the client needs to obtain the CSRF token according to the application's mechanism. You can create a test-environment-only endpoint returning the current token:

~~~java
import java.util.Map;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfTestController {

    @GetMapping("/csrf")
    public Map<String, String> csrf(CsrfToken token) {
        return Map.of(
                "headerName", token.getHeaderName(),
                "parameterName", token.getParameterName(),
                "token", token.getToken()
        );
    }
}
~~~

Only expose such an endpoint in tests or protected environments. Do not create a separate CSRF endpoint in production if the application already has a proper token-issuing mechanism for the frontend.

CSRF tokens can be bound to the session. Therefore, the client must preserve cookies and send the matching token on POST login or logout. Do not fetch a token from one session and reuse that same token with a different session.

## 5. Testing Login on Node A

Login verification requires checking more than whether the login endpoint returns a redirect or success response.

Points to verify:

- Valid credentials are accepted.
- Invalid credentials are rejected.
- `Authentication` is saved in `SecurityContext`.
- The Session ID is created or rotated per the session fixation strategy.
- The response sends the current cookie/identifier.
- The session is persisted to the shared repository.
- Neither credentials nor Session IDs are logged.

### Testing with MockMvc on One Node

MockMvc is suited for verifying the security filter chain and login behavior in a single application context:

~~~java
MvcResult result = mockMvc.perform(post("/login")
        .with(csrf())
        .param("username", "alice")
        .param("password", "correct-password"))
    .andReturn();

assertThat(result.getResponse().getStatus())
        .isIn(302, 303);
~~~

Exact status codes depend on the success handler and application configuration. A thorough test should verify the redirect URL or response body per the application's login contract.

MockMvc does not prove on its own that a subsequent request handled by another instance works. It tests at the filter-chain level within one context.

### Checking the Session ID After Login

If using a cookie resolver, read the cookie from the login response. A cookie might have been created by a pre-login request and then had its value replaced by session fixation protection.

Store separately:

- The pre-login cookie, if the test created an anonymous session.
- The post-login cookie.
- The CSRF token used for logout.

Do not keep the pre-login ID as the primary cookie for authenticated requests. The post-login ID is the identifier the client must use.

If the configuration uses a header resolver, replace cookie reading with reading the corresponding response header and sending that header back on subsequent requests.

## 6. Testing Protected Access on Node B

After logging in on A, keep the new Session ID and send a request to B.

Expected results:

- B loads the session from the shared repository.
- Spring Security restores `Authentication`.
- The protected endpoint returns a successful response.
- The returned username matches the logged-in user.
- No re-login is required just because the request switched nodes.

Example request:

~~~http
GET /api/me HTTP/1.1
Host: node-b.example.test
Cookie: SESSION=<session-id-after-login>
~~~

Expected result:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

Illustrative response body:

~~~json
{
  "username": "alice",
  "status": "authenticated"
}
~~~

Cookie name and response structure must match your application. Never write Session ID values into test logs; if correlation is needed, keep them in test memory or use masked reference codes.

### Checking Anonymous Requests

Send a request to B without a cookie/ID:

~~~http
GET /api/me HTTP/1.1
Host: node-b.example.test
~~~

If the endpoint requires authentication, the result is typically 401 or a redirect to the login page depending on the authentication entry point. The test should accept the configured contract, yet must never accept 200 with a fake identity or protected content.

### Checking User and Permissions

Do not merely check that `Authentication` is present. Verify:

- Username/principal is correct.
- Required roles or authorities are restored.
- Unauthorized users are rejected.
- A request with a valid Session ID but insufficient permissions still receives 403 or is handled per policy.
- Sessions are not accidentally shared between two users.

If the session holds a custom principal or authority object, the serializer and class version must be compatible on both A and B.

## 7. Testing Logout on Node B

Logout must terminate the server-side session and instruct the client to stop using the old identifier.

With Spring Security's default logout configuration, the endpoint is typically `POST /logout` when CSRF is enabled. The request must carry a valid CSRF token.

Flow:

1. Client sends the logout request to B with the current session cookie.
2. Spring Security validates the CSRF token.
3. The logout handler clears `SecurityContext`.
4. `HttpSession` is invalidated per configuration.
5. The Spring Session repository deletes or marks the session ended.
6. The response instructs the client to delete the cookie or identifier.
7. The client removes the cookie from its cookie jar.

Do not treat the response sending an expired cookie as the sole proof that logout completed. Check the repository and retry the old ID against another node.

### Why Keep a Copy of the Old ID in the Test?

Browsers typically delete the cookie after a logout response. If a test only uses an updated cookie jar, the next request sends no ID at all. In that case, the test only proves the client deleted the cookie, not that the server invalidated the session.

To verify server-side invalidation:

1. Back up the valid post-login session cookie into a separate test variable.
2. Send logout to B using that cookie.
3. Keep the copy of the old ID in test memory.
4. Send a request to A with the old ID.
5. Verify A cannot restore `Authentication`.

This copy is strictly for use inside the test and must be kept secret like a credential. Do not include it in artifacts, logs, or reports.

## 8. Verifying the Old ID Is Invalidated on Node A

After logging out on B, resend a protected request to A using the previously saved old Session ID.

Expected results:

- The repository no longer returns an authenticated session for the old ID.
- `SecurityContext` is not restored.
- The protected endpoint rejects the request or redirects to login.
- No instance continues accepting the logged-out session.

Example:

~~~text
POST http://node-b.example.test/logout
Cookie: SESSION=<authenticated-session-id>
X-CSRF-TOKEN: <valid-token>

GET http://node-a.example.test/api/me
Cookie: SESSION=<same-old-session-id>
~~~

The final request must be rejected according to the authentication entry point. If A still returns user info, investigate whether the repository is truly shared, whether logout invalidates the session, and whether `SecurityContext` was stored inside that session.

### Do Not Test Only the Node That Logged Out

A common bug is that logout clears a session in B's memory while the session in Redis/JDBC remains intact, or A uses a different repository. Therefore, tests must send the old ID to at least one other instance after logout.

If you have three or more instances, run the same assertion against each node or alternate requests through a load balancer to verify the entire cluster.

## 9. Testing with Two Application Contexts

An automated testing approach is starting two independent application contexts connected to one test Redis or database.

Model example:

~~~text
Test process
  |
  +-- ApplicationContext A : port 18081
  |       |
  |       +-- Spring Security
  |       +-- Spring Session
  |       +-- Shared Redis/JDBC
  |
  +-- ApplicationContext B : port 18082
          |
          +-- Spring Security
          +-- Spring Session
          +-- Shared Redis/JDBC
~~~

Both contexts must have:

- Equivalent security configuration.
- The same session repository backend.
- The same namespace/schema.
- The same serializer.
- The same cookie resolver.
- An authentication provider with the same user data.

You can use two random ports or two explicitly assigned ports. Do not let the test accidentally send both requests to the same port because a load balancer or test client could mask multi-node bugs.

### Test Structure Example

The following describes the verification sequence. Client methods are helpers implemented by the test suite to send HTTP requests and manage cookies/CSRF:

~~~java
@Test
void loginOnA_accessOnB_logoutOnB_invalidatesOnA() {
    LoginResult login = clientA.login("alice", "correct-password");

    String authenticatedCookie = login.sessionCookie();
    assertThat(authenticatedCookie).isNotBlank();

    ProtectedResult onB =
            clientB.getProtected(authenticatedCookie);

    assertThat(onB.status()).isEqualTo(200);
    assertThat(onB.username()).isEqualTo("alice");

    clientB.logout(
            authenticatedCookie,
            login.csrfTokenForLogout()
    );

    ProtectedResult afterLogout =
            clientA.getProtected(authenticatedCookie);

    assertThat(afterLogout.status()).isIn(401, 302);
}
~~~

This is an illustrative structure, not a runnable standalone test class. `LoginResult`, `ProtectedResult`, and the HTTP clients are project helpers. In real tests, the CSRF token for logout must belong to the active session and be obtained via the application's mechanism.

Also verify that the post-login ID differs from the pre-login ID if the application creates an anonymous session prior to authentication.

## 10. Testing with Redis

When using Redis, both instances must use the same Redis deployment and namespace.

Points to verify:

- Session key is written after login.
- B loads the session using the ID from A's response.
- Logout deletes or invalidates the session.
- A cannot reload the old session after logout.
- TTL matches the session timeout.
- Serializers match between both instances.
- Redis connection and namespace are not configured differently per profile.

You can use Testcontainers to start a dedicated Redis instance for tests. If the test creates two application contexts, both must point to the same container and same database/namespace.

Do not mock Redis if the goal is verifying the real repository. Mocks help unit test logic, yet cannot test serialization, TTL, key namespaces, or Redis repository behavior.

### Checking TTL

Session timeout and Redis TTL are related but not strictly synonymous. A test can inspect the TTL of a specific session key with a Redis client or `redis-cli`, provided it knows the exact key pattern for your Spring Session version.

Do not rely on hardcoded internal key names in long-lived tests if the repository schema can change across versions. Prefer verifying sessions through the repository API and use key/TTL inspection only as a supplementary assertion.

## 11. Testing with JDBC

When using Spring Session JDBC, both instances must use the same database, schema, table names, and `DataSource` with proper permissions.

Points to verify:

- Login creates or updates the session row.
- Attributes and `SecurityContext` are stored in the attributes table.
- B can load the session by Session ID.
- Logout invalidates the session in the database.
- A cannot restore `Authentication` from the old ID.
- Expiration cleanup runs as configured.
- Transactions and connection pools are sufficient for two instances.

Use a test database matching your production engine or Testcontainers. H2 can be useful for fast tests, yet does not fully represent BLOB types, transactions, locking, and JDBC drivers of PostgreSQL, MySQL, SQL Server, or Oracle.

Do not manually delete session rows with SQL in a test to simulate logout. Call the logout endpoint and observe the result through the application; SQL should only be used to inspect test data if needed.

## 12. CSRF, Cookies, and Test Clients

With cookie-based authentication, browsers automatically send cookies according to domain/path scope and `SameSite` policy. Therefore, POST login, logout, or state-changing requests may need a CSRF token.

Tests must distinguish:

- Session cookie: identifies the session.
- CSRF token: proves a state-changing request carries a valid token.
- Authentication: verified identity.
- Authorization: whether that identity has permission to perform the action.

A valid Session ID does not replace a CSRF token. A valid CSRF token likewise does not prove the user is authenticated.

### Testing Cookies

Verify appropriate attributes:

- Cookie name is consistent across instances.
- Path and Domain are correct.
- `Secure` is enabled in HTTPS production.
- `HttpOnly` is enabled if the frontend does not need to read the cookie.
- `SameSite` fits navigation and cross-site flows.
- Login response updates the ID after session fixation protection.
- Logout response instructs deleting the cookie.

In local HTTP tests, `Secure` cookies might not be sent by some clients. You can use a separate test configuration, yet still test over HTTPS or inspect production configuration to ensure `Secure` is not accidentally disabled.

### Testing Header Resolvers

If the application uses a header resolver instead of cookies:

1. Read the Session ID from the response header after login.
2. Send that header to node B.
3. Send logout to B.
4. Resend the same old ID to A.
5. Verify the request is rejected.

Do not assume a test client will manage headers automatically the way browsers manage cookies. The test must explicitly store and resend the header value per the application protocol.

## 13. Testing Session Fixation and Logout Together

Session fixation protection and logout should be tested in the same flow because both directly involve the identifier.

A complete scenario:

1. Visit the login page on A to create an anonymous session if the app behaves that way.
2. Save the pre-login Session ID.
3. Perform a valid login on A.
4. Verify the post-login Session ID differs from the pre-login ID when an ID-rotation strategy applies.
5. Use the new ID to access a protected endpoint on B.
6. Log out on B.
7. Reuse the test-saved new ID to access A.
8. Verify the request no longer has `Authentication`.
9. Try the pre-login ID and verify it also cannot access the authenticated session.

Do not only check that the cookie changed while ignoring access checks. What must be proved is that the new identifier represents the authenticated session while old identifiers can no longer be used to hijack it.

## 14. Testing Error Cases and Edge Scenarios

| Scenario | Expected Result |
|---|---|
| Wrong password on A | No valid Authentication created |
| No cookie sent to B | Protected request rejected |
| Non-existent ID sent | Session is not restored |
| Session expires before request reaches B | B requires re-authentication |
| Logout with wrong CSRF token | Logout rejected per CSRF policy |
| Logout twice | Second call does not resurrect the session |
| Request to A after logout on B | Old ID is no longer authenticated |
| Redis/JDBC temporarily unavailable | Session request handles error per policy, does not fall back to local session |
| Incompatible serializer | Error detected, does not return a wrong identity |
| Different cookie name between A and B | Test detects B cannot restore the session |

### Repeated Logout

A logout request may be resent due to client retries or lost network responses. Verify behavior when the session has already been invalidated. The application must not restore a session merely because logout was invoked a second time.

### Redis or Database Outages

If the session store is unavailable, the application cannot verify shared session state. Do not silently fall back to local sessions because that creates inconsistent behavior across nodes.

Tests must verify the application returns an appropriate error, records metrics, and never grants access based on unverifiable stale state.

## 15. Running Tests Without Relying on Sticky Sessions

Sticky sessions can route every request from one client to the same instance. That helps in certain architectures, but does not prove Spring Session is sharing state across nodes.

To test properly:

- Call the direct address/port of A and B in the test.
- Or configure a test load balancer that forces alternating requests.
- Verify post-login requests genuinely hit a different node.
- Record a node identifier in test responses, never the Session ID.
- Do not rely on load balancer cookie affinity to keep the client on A.

A header such as `X-Test-Node` should only be enabled in tests to confirm requests reached the intended instance. Do not expose internal topology details in production responses unnecessarily.

## 16. Common Errors and Investigation

**Login succeeds on A, but B redirects to login.**  
Check whether B uses the same Redis/JDBC repository, namespace/schema, serializer, Session ID resolver, and cookie name. Verify `SecurityContext` was saved in the shared session.

**B reads the session, but the username is wrong.**  
Check custom principals, serializers, authentication providers, and user data across instances. Do not merely check that a session ID exists.

**Logged out on B, yet A still accepts the old ID.**  
Check whether logout truly invalidates the session, clears `SecurityContext`, and whether the repository is shared. Verify the logout request sent a valid CSRF token and the handler ran.

**New cookie is not saved after login.**  
Check the session fixation strategy, resolver, `Set-Cookie`, cookie path/domain, `Secure`, and client cookie jar.

**MockMvc test passes, yet multi-node test fails.**  
MockMvc runs in a single application context and may use mock sessions. Run tests with two instances and a real repository to catch distributed configuration issues.

**Test passes only when sticky sessions are enabled.**  
One node may be using in-memory local sessions or another node lacks the same repository. Force requests through another node to check.

**Logout returns 403.**  
Check the CSRF token and how the client sends it. Never disable CSRF in production just to make a test pass.

**Old ID is still sent after logout.**  
The client may not have deleted the cookie yet. Even if the old ID is resent, the server must reject the invalidated session.

**Nodes A and B use different configurations.**  
Compare profiles, environment variables, secrets, namespaces, serializers, cookie resolvers, and dependency versions.

## 17. Checklist for CI and Staging

A multi-node session test pipeline should include:

- Unit tests for authentication and authorization rules.
- MockMvc tests for login, protected endpoints, logout, and CSRF.
- Integration tests with a real Redis or JDBC repository.
- Two application instances or two independent application contexts.
- Test login on A, access on B.
- Test logout on B, old ID rejection on A.
- Test session fixation IDs before/after login.
- Test cookie/header resolvers.
- Test TTL and session expiration.
- Test serializer compatibility across instances.
- Test missing ID, invalid ID, and expired session requests.
- Test Redis/database unavailability.
- Test with sticky sessions disabled in multi-node scenarios.
- Clean up test data after each run using dedicated namespaces or schemas.

Have a smoke test run before release and a full integration test suite in CI. If the system uses rolling deployments, add a test where old and new versions access the repository concurrently to verify data compatibility.

## 18. Self-Check

1. Why does a login test on a single instance not prove sessions are shared?
2. Where does Spring Security store authentication state in a standard session-based configuration?
3. What is the role of `SessionRepositoryFilter` in the request flow?
4. After logging in on A, what must be verified when accessing a protected endpoint on B?
5. Why keep a copy of the Session ID before logout in a test?
6. What outcome must logout on B produce when the old ID is resent to A?
7. Why are a CSRF token and a Session ID two different values?
8. Why is testing with MockMvc alone insufficient for multi-node verification?
9. Which configurations must match across instances?
10. What bug can sticky sessions hide?
11. What should you check if login succeeds yet B fails to restore `SecurityContext`?
12. Why should you not fall back to local sessions when Redis/JDBC is temporarily unavailable?

### Suggested Answers

1. Because the login request and subsequent request may execute in the same JVM, failing to prove another instance can read from a shared repository.
2. Typically `SecurityContextRepository` stores `SecurityContext` in `HttpSession`.
3. The filter reads the Session ID, loads the session, and wraps the request/response so the Servlet API uses the Spring Session repository.
4. B must restore the right `Authentication`, username, and permissions, and permit the endpoint per policy.
5. Because the client jar may delete the cookie after logout; keeping a copy tests that the server actually invalidated the old ID.
6. A must fail to restore `Authentication` and reject access to the protected endpoint.
7. The Session ID identifies the session; the CSRF token protects state-changing requests against forged requests.
8. MockMvc typically runs inside one application context and may use mock sessions, rather than simulating two independent nodes.
9. Repository endpoint, namespace/schema, serializer, cookie/header resolver, security config, and compatible versions.
10. Sticky sessions can route every request to the same node, hiding the fact that sessions are not shared.
11. Check the repository, namespace, serializer, `SecurityContext` persistence, filter order, and cookies.
12. Because local sessions are not shared across nodes and can produce inconsistent authentication state.

## Conclusion

Testing Spring Security across multiple nodes must prove a session created on A can be restored on B and is invalidated across all nodes after logout. Spring Security stores `Authentication` in `SecurityContext`; Spring Session integrates `HttpSession` with Redis or JDBC so this state is shared. `SessionRepositoryFilter`, `SecurityContextRepository`, resolvers, and the repository must be configured compatibly.

The most important scenario is logging in on A, using the new cookie or header to access a protected endpoint on B, logging out on B, and then resending the old ID to A to verify rejection. Use a real repository, two independent instances, valid CSRF tokens, and do not rely on sticky sessions. MockMvc is useful for single-context filter-chain checks, yet only multi-node integration tests prove session-sharing behavior in a distributed environment.
