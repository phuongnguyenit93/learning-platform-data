# Checking Attributes, Changing Identifiers, Invalidating, and Invalid Cookies

## Lesson Objectives

Spring Session changes how `HttpSession` is stored so sessions can exist outside the memory of a single Spring instance, such as in Redis or JDBC. When testing Servlet sessions, you need to verify that attribute data is saved and restored properly, that the session identifier is rotated at the right time, that invalidation renders the session unusable, and that invalid cookies cannot restore authenticated state.

A test that only checks for a successful response is not enough. You must track the Session ID across requests, resend the cookie from the client, verify state after an ID change or invalidation, and confirm the behavior when a client sends a non-existent or expired ID.

After this lesson, you will be able to:

- Test session creation and reading, updating, listing, and removing attributes.
- Verify attributes remain intact on the next request and after changing the Session ID.
- Distinguish changing the ID via the Servlet API from invalidating and creating a new session.
- Test Spring Security session fixation protection in the login flow.
- Verify the old ID can no longer load the session after identifier rotation.
- Test invalidation, expired cookies, and ensuring no active session remains in the repository.
- Test missing cookies, non-existent IDs, expired IDs, and malformed cookie values.
- Distinguish the behaviors of the Servlet container, Spring Session, and Spring Security.
- Write integration tests using MockMvc with a real filter chain and a Redis/JDBC repository.
- Avoid logging Session IDs, cookies, or sensitive attributes in tests and CI.

## 1. Layers to test

A Servlet request passes through multiple components before a controller receives `HttpSession`:

1. The client sends a cookie or header containing the Session ID.
2. The Spring Session filter resolves the identifier and loads the session from the repository.
3. The request wrapper provides the `HttpSession` interface to the application.
4. Spring Security may load the `SecurityContext` from the session.
5. The controller or service reads and modifies attributes.
6. When the request finishes, Spring Session saves changes and updates the cookie if needed.

Diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant R as Redis/JDBC Repository
    participant S as Spring Security
    participant A as Servlet Controller

    C->>F: Request + SESSION cookie
    F->>R: Find session by ID
    R-->>F: Session or not found
    F->>S: Wrapped request with HttpSession
    S->>A: Forward request
    A->>A: Read/set/remove attributes
    A-->>S: Response
    S-->>F: Complete filter chain
    F->>R: Save or delete session
    F-->>C: Response + Set-Cookie if needed
~~~

Each layer can produce different failures:

| Layer | What to verify |
|---|---|
| Servlet API | Behavior of `getSession`, `getAttribute`, `setAttribute`, `removeAttribute`, `changeSessionId`, `invalidate` |
| Spring Session | Repository reads/writes, ID updates, session deletion, expiration |
| Spring Security | Restoring `SecurityContext`, session fixation protection, logout |
| Cookie resolver | Cookie name, value, `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite` |
| Client/test harness | Retaining cookies across requests and resending the latest cookie |

Good tests know which layer they are verifying. For example, a cookie rejected by a browser because of `Secure` is different from the server rejecting a non-existent Session ID.

## 2. Preparing the Servlet testing environment

To test Spring Session integration, use an application context with the real Servlet filter configuration. With Spring Boot, a common setup is:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class SessionServletIntegrationTests {
    // Tests use the real application filter chain.
}
~~~

**@SpringBootTest** loads the full application context. **@AutoConfigureMockMvc** creates MockMvc with the filters registered in the application, including Spring Session and Spring Security if configured.

If you use **@WebMvcTest**, repository or filter auto-configuration may be incomplete. In that case, the test may accidentally run with a mock session instead of the Spring Session repository. Check the actual filter chain and dependencies.

You should not use **MockMvcBuilders.standaloneSetup** for tests intended to verify Spring Session unless you register the proper filters. Standalone setup does not automatically guarantee all application filters are loaded.

### Use a real repository when testing persistence

You can use a Redis test instance or Testcontainers for Redis; for JDBC, use a database with the same DBMS as production or Testcontainers. Both approaches let tests verify real serialization, expiration, and repository operations.

A test with a mocked repository only proves mock logic. It does not prove Spring Session Redis/JDBC actually saves attributes, changes IDs, or deletes sessions properly.

## 3. Creating a session and checking attributes

The Servlet API lets you create a session on demand via **request.getSession(true)** or **request.getSession()**. Then, the application can set attributes:

~~~java
HttpSession session = request.getSession(true);

session.setAttribute("theme", "dark");
session.setAttribute("locale", "vi");
session.setAttribute("cartCount", 3);
~~~

A test should verify:

- A session is created when the request asks to create one.
- The response emits a Session ID cookie according to the configured resolver.
- Attributes have the expected names and values.
- Attributes can be read on the next request.
- The Session ID is not changed unintentionally.
- Attributes do not leak into another session.

For example, when using Spring Session Servlet's default cookie resolver, the cookie is typically named **SESSION**. However, an application can configure another name. Tests should use the cookie name configured in the application rather than hardcoding the default in multiple places.

### Testing attribute reads

On the next request, resend the cookie received from the session-creating response:

~~~http
GET /test/session/attributes HTTP/1.1
Host: localhost
Cookie: SESSION=<session-id>
~~~

The controller reads attributes from the current session. The test verifies **theme=dark**, **locale=vi**, and **cartCount=3**. If the request does not send the cookie, the server will not restore that session.

### Distinguishing getSession and getSession(false)

- **getSession()** is equivalent to asking for the current session or creating a new one if none exists.
- **getSession(true)** allows creating a new session if none exists.
- **getSession(false)** only returns the current session if it already exists; it does not create a new one.

When testing invalid cookies or invalidated sessions, use **getSession(false)** to observe whether the server loads a session. If the controller calls **getSession()**, it may create a new session and mislead the test into thinking the old cookie is still valid.

## 4. Testing setAttribute, removeAttribute, and attribute names

Attribute operations should be tested independently:

~~~java
session.setAttribute("theme", "dark");
session.setAttribute("cartCount", 3);

Object theme = session.getAttribute("theme");

session.removeAttribute("theme");
~~~

After the request completes, the next request must see that **cartCount** still exists and **theme** has been removed.

Several rules to keep in mind:

- Attribute names match the exact string keys used by the application.
- **getAttribute(name)** returns null if the attribute is absent.
- **removeAttribute(name)** removes the attribute from the session.
- Under the Servlet API, setting an attribute with a null value has the effect of removing the attribute.
- **getAttributeNames()** lists the attribute names currently present.

You should not check the object only within the same request, because the data could still reside in the in-memory request object without being persisted properly by the repository.

### Testing across independent requests

An end-to-end style test:

1. Send a request to create a session and set several attributes.
2. Extract the cookie from the response.
3. Send a second request with that cookie to read the attributes.
4. Send a third request to remove one attribute.
5. Send a fourth request to verify the removed attribute is gone and the others remain.

Each request must complete before sending the next request in a sequential test. When testing concurrency, use a separate test with parallel requests and controlled execution ordering.

## 5. Testing that attributes are serializable

Spring Session Redis/JDBC typically needs to convert session attributes into a storable form. Objects incompatible with the serializer can cause requests to fail when saving or when loading back from the repository.

With JDK serialization, objects generally need to implement **Serializable** and nested objects must also be compatible:

~~~java
public class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private final int itemCount;

    public CartSnapshot(int itemCount) {
        this.itemCount = itemCount;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Example storing the attribute:

~~~java
session.setAttribute("cart", new CartSnapshot(3));
~~~

Not every application uses JDK serialization. Redis may be configured with a different serializer; the JDBC repository also has data conversion mechanisms depending on the version. Tests must use the same serializer as production.

Include cases such as:

- Simple values like String, Integer, Boolean.
- Application DTOs supported by the serializer.
- Nested objects.
- Unserializable values.
- Legacy session data created by a previous application version.

If serialization fails, the test must catch the error clearly and verify the application does not silently treat unsaved data as saved.

Do not store passwords, raw access tokens, payment details, or unnecessarily large objects in the session.

## 6. Testing identifier rotation with the Servlet API

The Servlet API provides **HttpServletRequest.changeSessionId()** to change the current session's Session ID without creating a new session object.

Example:

~~~java
HttpSession session = request.getSession(false);

if (session == null) {
    throw new IllegalStateException("No active session");
}

String oldId = session.getId();
String newId = request.changeSessionId();
~~~

With Spring Session Servlet, the request wrapper forwards the ID change to the repository. The response resolver issues the new identifier according to cookie/header configuration.

A test should verify:

1. Create a session and store attributes.
2. Record the old Session ID.
3. Call **changeSessionId()**.
4. Verify the new ID differs from the old ID.
5. Extract the new cookie from the response.
6. Send the next request using the new cookie.
7. Verify the old attributes are preserved.
8. Send a new request using the old ID.
9. Verify the old ID can no longer load the rotated session.

### Changing the ID preserves session attributes

**changeSessionId()** changes the identifier of the current session. It does not mean invalidating and creating an entirely new session.

Existing session attributes are generally retained. Therefore, after rotating the ID, a new request with the new cookie can still read **theme**, **locale**, or previously stored valid session data.

Tests must verify both facts: the ID changed and the attributes that should remain are still there.

### Old cookie after changing the ID

After the ID changes, the client must use the new cookie. If the client keeps sending the old ID in a new request, the repository should not restore the authenticated session under that ID.

A request that already started and loaded the session before the ID change is a different situation: an in-flight request may still hold the snapshot it loaded. Tests for the old ID must send a new request after the ID change operation has finished, rather than using an in-flight request as proof.

## 7. Testing session fixation protection during login

In an application using Spring Security, session fixation protection is usually applied after successful authentication. The **changeSessionId** strategy rotates the current session's identifier using the Servlet API.

The test flow should simulate:

1. The client visits the login page or an endpoint that creates an anonymous session.
2. Record the pre-authentication cookie if a session was created.
3. Submit valid credentials.
4. Extract the cookie from the login response.
5. Verify the new Session ID differs from the pre-login ID when an ID rotation strategy is active.
6. Use the new cookie to access an endpoint requiring authentication.
7. Use the old cookie to send a new request and verify it cannot access the authenticated session.

If the application uses **migrateSession** or **newSession**, session object and attribute behavior may differ. Tests must match the configured strategy.

Do not assume every login flow creates a session before login. Some configurations only create a session when needed. If there is no pre-login cookie, the test cannot compare old/new IDs; in that case, verify that the post-login session is created and saved properly.

### Distinguishing ID rotation from creating a new session

| Behavior | Identifier | Attributes |
|---|---|---|
| `changeSessionId` | Changes the ID of the current session | Keeps existing attributes |
| `migrateSession` | Creates a new session and migrates attributes per strategy | Transfers old attributes |
| `newSession` | Creates a new session | Does not transfer old application attributes per strategy behavior |
| `invalidate` then `getSession(true)` | Destroys the old session, then creates a new session if needed | New session starts with a fresh attribute set |

Tests must explicitly note which strategy is being tested so valid behavior is not mistaken for a bug.

## 8. Testing invalidation

The Servlet API **HttpSession.invalidate()** terminates the current session. After invalidation:

- The session can no longer be used for new requests.
- Session attributes are discarded.
- Subsequent operations on the invalidated session object may throw **IllegalStateException**.
- The Spring Session repository must delete or mark the session invalid depending on the implementation.
- The cookie resolver may emit a Set-Cookie to clear the cookie on the client side.

Example:

~~~java
HttpSession session = request.getSession(false);

if (session != null) {
    session.invalidate();
}
~~~

Do not call **invalidate()** and then continue reading attributes from that session object as if the session were still active.

### Checking the repository after invalidation

A test should:

1. Create a session and store attributes.
2. Record the Session ID cookie.
3. Send an invalidate request with that cookie.
4. Verify the response instructs clearing the cookie.
5. Send a new request with the old ID.
6. Verify the session can no longer be loaded.
7. Verify a protected endpoint does not restore Authentication.

If a test only checks that the cookie was cleared on the client, it has not proven that server-side data was invalidated. Keep a copy of the old ID in a test variable to resend after logout/invalidation.

The copy of the ID lives only in test memory; do not write it to logs or reports.

### Checking the session object after invalidation

In a controlled unit or controller test, you can verify that operations on an invalidated session object throw **IllegalStateException** per the Servlet API. Do not use this as the sole assertion for the Spring Session repository, because it does not prove a subsequent request cannot reload the session.

## 9. Testing invalid cookies

A session cookie carries a server-issued identifier. The server must never trust that every value sent by a client represents a valid session.

Cases to test:

| Case | Meaning |
|---|---|
| Missing cookie | The request supplies no Session ID |
| Cookie with a random non-existent ID | Syntactically valid ID, but not found by the repository |
| Cookie containing an expired ID | The session is no longer valid under the expiration policy |
| Old cookie after `changeSessionId` | The old identifier no longer points to the active session |
| Old cookie after `invalidate` | The session has been destroyed |
| Malformed cookie | The container, proxy, or resolver may reject it before repository lookup |
| Tampered cookie signature | Applies only if the application uses a custom signed-cookie resolver/mechanism |

The most reliable way to test is to send a random ID that has valid cookie syntax and definitely does not exist in the repository. Do not rely on all Servlet containers handling the same malformed string identically.

### An unknown ID must not produce an authenticated session

If a request sends a cookie with a non-existent ID, **getSession(false)** must return null. If the controller calls **getSession(true)**, the Servlet API may create a new session; that does not mean the old ID was accepted.

Therefore, a probe endpoint in tests should observe the session without creating a new one:

~~~java
HttpSession session = request.getSession(false);

if (session == null) {
    return Map.of("exists", false);
}

return Map.of(
        "exists", true,
        "theme", String.valueOf(session.getAttribute("theme"))
);
~~~

For endpoints protected by Spring Security, a request using a non-existent ID must be treated as unauthenticated: typically returning 401 for APIs or redirecting to login for web forms, depending on entry point configuration.

Never accept a 200 containing data from a previous user.

## 10. Malformed cookies and Servlet container differences

There are two different failure modes:

1. The cookie value parses successfully but corresponds to no session.
2. The Cookie header has invalid syntax or illegal characters, causing the proxy/container to reject the request.

The first type is suitable for testing Spring Session logic. The second type can produce different outcomes across Tomcat, Jetty, Undertow, reverse proxies, and HTTP stack versions.

Do not write a blanket assertion that every cookie containing special characters must return 401. Some containers reject the request with 400 before the Spring Session filter even runs.

If you need to test parser behavior:

- Run the test on the exact production Servlet container.
- Send a raw Cookie header via an appropriate HTTP client.
- Verify whether the request reaches the application or is blocked by the proxy/container.
- Inspect logs and response status at the ingress layer.
- Avoid control characters or parser-breaking payloads outside a safe testing scope.

For repository testing, prefer a syntactically valid unknown ID.

## 11. Cookie attributes and Set-Cookie

Spring Session can configure cookies via **CookieSerializer**, such as **DefaultCookieSerializer**.

Example configuration:

~~~java
@Bean
CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
~~~

The cookie name and attributes must match application policy. Setting **Secure=true** fits HTTPS production; local HTTP tests may not transmit Secure cookies the way real browsers do. You can assert the Set-Cookie header separately and run an HTTPS test to verify client behavior.

Attributes typically worth verifying:

- **Name**: matches the name expected by the resolver.
- **Path**: cookie is sent only within the required path scope.
- **Domain**: set only when sharing cookies across appropriate hosts.
- **Secure**: sent only over HTTPS.
- **HttpOnly**: prevents JavaScript from reading the cookie via standard cookie APIs.
- **SameSite**: controls certain cross-site cookie-sending contexts.
- **Max-Age/Expires**: cookie lifetime policy if configured.

Avoid asserting the header with an overly brittle exact string if attribute ordering or formatting differs across Servlet containers. Parse Set-Cookie or assert each required attribute individually.

### Cookie on ID rotation

After **changeSessionId()**, the response must supply the new identifier. Tests verify:

- The new cookie has the right name.
- Its value differs from the old ID.
- Path/Domain/Secure/HttpOnly/SameSite still match configuration.
- The client sends the new cookie on the next request.

If the Set-Cookie header does not appear as expected, check the resolver and when the response is committed. Do not assume the new cookie always appears immediately on the line calling `changeSessionId`; Spring Session may write the cookie during response commit.

### Cookie on invalidation

When a session is invalidated, the resolver normally sends an expired cookie with the same name and cookie scope. Tests can check **Max-Age=0** or an Expires date in the past depending on the resolver format.

The deletion cookie's scope must match the cookie that was created. If the original cookie had a different Path or Domain, a deletion Set-Cookie with a mismatched scope may fail to clear the cookie in the browser.

Even if a client-side cookie persists due to a dropped response, the server must still reject the invalidated ID once the repository no longer holds a valid session.

## 12. Example test-only fixture

A test-only controller can create, read, change ID, and invalidate sessions. Do not expose this diagnostic endpoint in production.

~~~java
@RestController
@RequestMapping("/__test/session")
@Profile("test")
class SessionProbeController {

    @PostMapping("/attributes")
    Map<String, Object> create(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("theme", "dark");
        session.setAttribute("locale", "vi");
        session.setAttribute("cartCount", 3);

        return Map.of(
                "exists", true,
                "id", session.getId()
        );
    }

    @GetMapping("/attributes")
    Map<String, Object> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);

        if (session == null) {
            return Map.of("exists", false);
        }

        return Map.of(
                "exists", true,
                "theme", String.valueOf(session.getAttribute("theme")),
                "locale", String.valueOf(session.getAttribute("locale")),
                "cartCount", session.getAttribute("cartCount")
        );
    }

    @PostMapping("/change-id")
    Map<String, String> changeId(HttpServletRequest request) {
        HttpSession session = request.getSession(false);

        if (session == null) {
            throw new IllegalStateException("No active session");
        }

        String oldId = session.getId();
        String newId = request.changeSessionId();

        return Map.of("oldId", oldId, "newId", newId);
    }

    @PostMapping("/invalidate")
    Map<String, Boolean> invalidate(HttpServletRequest request) {
        HttpSession session = request.getSession(false);

        if (session == null) {
            return Map.of("invalidated", false);
        }

        session.invalidate();
        return Map.of("invalidated", true);
    }
}
~~~

The fixture above illustrates Servlet API operations. In a real application:

- Enable the controller only under the test profile.
- Never return the Session ID in production endpoints.
- Permit the test route in the test profile's security configuration if needed.
- If CSRF is enabled, test POSTs must send a valid CSRF token.
- The cookie name must come from the application configuration.
- Do not use this fixture as a substitute for real Spring Security login tests.

## 13. MockMvc example testing attributes and ID rotation

With MockMvc configured with the Spring Session filter:

~~~java
@Test
void attributesSurviveSessionIdChange() throws Exception {
    MvcResult created = mockMvc.perform(
            post("/__test/session/attributes").with(csrf())
        )
        .andExpect(status().isOk())
        .andReturn();

    Cookie oldCookie = created.getResponse().getCookie("SESSION");
    assertThat(oldCookie).isNotNull();

    MvcResult changed = mockMvc.perform(
            post("/__test/session/change-id")
                .cookie(oldCookie)
                .with(csrf())
        )
        .andExpect(status().isOk())
        .andReturn();

    Cookie newCookie = changed.getResponse().getCookie("SESSION");
    assertThat(newCookie).isNotNull();
    assertThat(newCookie.getValue()).isNotEqualTo(oldCookie.getValue());

    mockMvc.perform(
            get("/__test/session/attributes").cookie(newCookie)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.exists").value(true))
        .andExpect(jsonPath("$.theme").value("dark"))
        .andExpect(jsonPath("$.locale").value("vi"))
        .andExpect(jsonPath("$.cartCount").value(3));
}
~~~

The example assumes the cookie is named `SESSION` and the response issues a new cookie on creation/rotation. If the application uses another name or a header resolver, adjust the helper to match that configuration.

Not every test setup automatically forwards cookies like a browser. Tests must explicitly extract cookies from responses and attach them to subsequent requests.

### Verifying the old ID stops working

After changing the ID, send a new request with the old cookie:

~~~java
mockMvc.perform(
        get("/__test/session/attributes").cookie(oldCookie)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.exists").value(false));
~~~

The probe endpoint uses **getSession(false)** so it does not create a new session when the old ID is no longer valid. If a test uses an endpoint that calls **getSession()**, it may create a new session and the assertion must distinguish a new session from the old one.

## 14. MockMvc example testing invalidation

Test flow:

1. Create a session.
2. Keep the valid session cookie.
3. Send a POST invalidate request with a CSRF token if required.
4. Check the expired response cookie.
5. Send a subsequent request with the saved copy of the old cookie.
6. Verify the server does not reload the session.

~~~java
@Test
void invalidatedSessionCannotBeLoadedAgain() throws Exception {
    MvcResult created = mockMvc.perform(
            post("/__test/session/attributes").with(csrf())
        )
        .andExpect(status().isOk())
        .andReturn();

    Cookie oldCookie = created.getResponse().getCookie("SESSION");
    assertThat(oldCookie).isNotNull();

    MvcResult invalidated = mockMvc.perform(
            post("/__test/session/invalidate")
                .cookie(oldCookie)
                .with(csrf())
        )
        .andExpect(status().isOk())
        .andReturn();

    String setCookie = invalidated.getResponse()
            .getHeader("Set-Cookie");

    assertThat(setCookie).contains("Max-Age=0");

    mockMvc.perform(
            get("/__test/session/attributes").cookie(oldCookie)
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.exists").value(false));
}
~~~

This is an illustrative skeleton. Cookie serializers or containers may format expiration differently; in a complete test, parse the header and verify the cookie with matching name/path is expired instead of relying verbatim on one string if implementations differ.

What matters is that a new request using the old ID cannot load the session. Cookie expiration is only a signal for the client to delete the cookie; repository invalidation is what the server must guarantee.

## 15. Testing missing cookies and non-existent IDs

Missing cookie test:

~~~java
mockMvc.perform(get("/__test/session/attributes"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.exists").value(false));
~~~

Unknown ID test:

~~~java
Cookie unknown = new Cookie("SESSION", "unknown-session-id-123");

mockMvc.perform(
        get("/__test/session/attributes").cookie(unknown)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.exists").value(false));
~~~

The value **unknown-session-id-123** is only an example with normal cookie syntax that was never created in the test repository. In real tests, generate a random string guaranteed not to exist.

Never use another session's ID as an unknown ID, because it could be a valid session and cause cross-test contamination.

### Testing a protected endpoint

If you have an API requiring authentication, send the unknown ID to that API:

~~~java
mockMvc.perform(
        get("/api/me").cookie(unknown)
    )
    .andExpect(status().isUnauthorized());
~~~

The 401 assertion fits an API using an unauthorized authentication entry point. A form-login application may redirect with 302 to the login page. Verify the exact policy of your security chain.

Do not disable authorization just to make a test endpoint return 200. An invalid cookie must be treated as an unauthenticated request.

## 16. Testing expired sessions

A session can expire due to idle timeout or repository TTL. Once expired, new requests using the old cookie must not restore the expired session state.

For reliable testing:

- Configure a short timeout in the test profile.
- Create a session and store a marker attribute.
- Wait for expiration using a controlled test mechanism or use clock/test support if the implementation supports it.
- Send a new request with the old cookie.
- Verify **getSession(false)** does not return an active session.
- For protected endpoints, verify the request requires re-authentication.

Avoid arbitrary long sleeps in CI whenever possible. Actual TTLs and cleanup schedulers may run asynchronously. A repository may check expiration on load even if the physical key has not yet been cleaned up.

Do not confuse a cookie still existing on the client with a session still valid on the server. The cookie only carries an identifier; the server/repository decides whether that identifier still maps to a valid session.

## 17. Testing attributes across multiple requests and multiple instances

When using Redis/JDBC, tests should verify attributes after requests hit a different instance:

1. Create a session and set attributes on instance A.
2. Extract the cookie from A's response.
3. Send a request to instance B with that cookie.
4. Read and verify the attributes.
5. Update attributes on B.
6. Send a new request to A and verify the values according to save/flush mode semantics.
7. Rotate the ID or invalidate on one node.
8. Send the old ID to the remaining node and verify state.

In multi-node tests, do not let sticky sessions automatically pin all requests to A. Target each port directly or record a node identifier in the test fixture to prove requests actually hit the intended instance.

Sharing the same Session ID does not mean two requests share the same Java object. Each request may load a separate snapshot; concurrent update tests must address race conditions separately.

## 18. Common testing pitfalls

**Using MockHttpSession and concluding Redis/JDBC persisted the data.**  
`MockHttpSession` does not by itself prove the Spring Session repository was called. Use a real application context and filter with a test repository.

**Not sending cookies between requests.**  
Every request without a cookie may create a new session or become an anonymous request. Save the cookie from the response and resend it explicitly.

**Using getSession() in an invalid-ID probe endpoint.**  
This call can create a new session, misleading the test into thinking the old ID is still valid. Use `getSession(false)`.

**Checking only that the cookie was cleared after invalidation.**  
A client-side cleared cookie does not prove the repository deleted the session. Resend a copy of the old ID to verify the server rejects it.

**Checking the new ID but forgetting the attributes.**  
ID rotation must be verified for both the identifier and the data that should be preserved. Read attributes on the next request using the new cookie.

**Checking the old ID within the still-running request.**  
A request that loaded the session before the ID changed may still hold a snapshot. Send a new request after the ID rotation completes.

**Assuming every malformed cookie returns 401.**  
The container or proxy may return 400 before Spring Session runs. Use a syntactically valid unknown ID for repository tests.

**Using the default cookie name in every test.**  
The application may rename the cookie. Read it from configuration or use a centralized helper.

**Running tests only with a mocked repository.**  
Mocks do not verify serialization, TTL, key namespaces, or real invalidation. Add integration tests with Redis/JDBC.

**Logging cookies or Session IDs for debugging.**  
These are data that can be used to access a session. Log only status and masked correlation IDs.

## 19. Pre-release testing checklist

### Attributes

- Create a session with an appropriate request.
- Read attributes back in a new request.
- Test `set`, `remove`, and listing attribute names.
- Test serializable objects.
- Test that serializer-incompatible objects are detected.
- Test attributes after ID rotation.
- Test that attributes do not leak to another session.

### Identifiers and invalidation

- Rotate the ID via the Servlet API.
- Verify the new ID differs from the old ID.
- Verify the new cookie/header is emitted.
- Verify preserved attributes still exist.
- Verify the old ID cannot load the session in a new request.
- Invalidate the session.
- Verify the cookie expires per the resolver.
- Verify the repository no longer returns a valid session.
- Verify logout and security context are no longer active.

### Cookies

- Missing cookie.
- Unknown Session ID.
- Expired ID.
- Old ID after ID rotation.
- Old ID after invalidation.
- Cookie name, `Path`, `Domain`, and `SameSite`.
- `Secure` and `HttpOnly`.
- Malformed cookies on the exact production Servlet container.
- Custom signed/encrypted cookies if used by the application.

### Environment

- Spring Session filter is loaded in tests.
- Spring Security filter chain is loaded.
- Real Redis/JDBC repository is used for integration tests.
- Tests run across multiple instances in multi-node deployments.
- No unintended reliance on sticky sessions.
- No Session IDs or cookies written to logs/CI artifacts.

## 20. Self-check

1. Why do attribute tests need to send cookies across multiple requests?
2. What is the difference between `getSession()` and `getSession(false)`?
3. Why should invalid cookie tests use a syntactically valid unknown ID?
4. What does `changeSessionId()` preserve and what does it change?
5. Why should attributes be checked after rotating the ID?
6. Why must a new request using the old ID be rejected after ID rotation?
7. What does `invalidate()` mean for the session repository?
8. Why does clearing a cookie on the client not prove the session was invalidated on the server?
9. How is session fixation protection tested in a login flow?
10. Why is `MockHttpSession` insufficient to prove Redis/JDBC persistence?
11. What difference can a `Secure` cookie cause between HTTP tests and HTTPS production?
12. Why can a syntactically invalid cookie produce a 400 instead of a 401?
13. How do you test session expiration without relying on long sleeps?
14. Why must Session IDs or cookies never be logged in CI?

### Suggested answers

1. Because each request loads the session separately; the cookie is how the client identifies which session to restore.
2. `getSession()` creates a session if none exists; `getSession(false)` returns only the existing session without creating a new one.
3. Because parser behavior for malformed cookies varies across containers/proxies; a valid unknown ID tests the repository more reliably.
4. It changes the Session ID of the current session while keeping existing attributes per Servlet/Spring Session semantics.
5. To prove that preserved data is still loaded through the repository under the new identifier.
6. Because the old identifier no longer represents the rotated session; new requests must not restore the old state.
7. The session is terminated, attributes are no longer used, and the repository must make that ID no longer loadable as a valid session.
8. A client may clear the cookie while the server still holds the session; you must resend a copy of the old ID and verify the repository does not restore it.
9. Create a pre-login session if applicable, log in, verify the new ID, access with the new ID, and reject the old ID.
10. `MockHttpSession` can bypass `SessionRepositoryFilter` and the real repository.
11. Clients/browsers typically do not send `Secure` cookies over HTTP; check `Set-Cookie` attributes and run appropriate HTTPS tests.
12. The Servlet container or reverse proxy may reject the header before Spring Session processes it.
13. Use short timeouts, clock/test support if available, and verify the repository on load; avoid relying on physical cleanup completing instantaneously.
14. Because a Session ID can act as a bearer credential for an active session.

## Conclusion

Testing Spring Session Servlet requires verifying data, identifiers, and the cookie lifecycle. Attributes must be saved and read back on a new request; `changeSessionId` must produce a new identifier while preserving required data; `invalidate` must make the session unloadable and expire the cookie per the resolver. Missing cookies, unknown IDs, expired IDs, or old IDs after rotation/invalidation must be handled as invalid sessions.

Use MockMvc with a real application context and filter chain for Servlet tests, then add integration tests with a real Redis/JDBC repository. Always use `getSession(false)` when observing non-existent sessions, keep a copy of the old ID in test memory to verify server-side invalidation, and distinguish container parser errors from IDs absent in the repository. Never log Session IDs or cookies. These assertions catch bugs that tests checking only status codes or response cookies will miss.
