# Building a User Preferences Application with HttpSession

In this hands-on practice, we build a small Spring MVC application that allows users to choose a theme, locale, time zone, and compact display mode. The application stores these preferences in `HttpSession` so subsequent requests can read them back without resending all choices on every request. Spring Session manages sessions through a repository; with Redis, multiple application instances can restore the same session even if requests are routed to another JVM.

The goal is to understand the full lifecycle: creating a session when a user saves preferences, reading the session back on subsequent requests, updating or deleting preferences, expiring via TTL, and logging out. This is temporary personal state tied to a browser session. If preferences need to persist long-term, sync across devices, or carry business value, store the user profile in a database; the session can hold temporary overrides or a reference to that profile.

## 1. Expected Outcomes

Once completed, the application exhibits the following behaviors:

1. A GET request without a session returns default preferences and does not create an unnecessary session.
2. A PUT request accepts valid preferences, creates a session if none exists, and stores a small DTO in `HttpSession`.
3. A subsequent GET request uses the same session cookie to read back the exact preferences.
4. A DELETE request removes preferences from the session without necessarily logging the user out.
5. Once the session expires, temporary preferences are no longer restored.
6. Multiple application instances using the same Spring Session repository can read the same session.
7. Logout invalidates the session on the server side; the old cookie cannot restore the revoked session.

Overall flow:

~~~mermaid
flowchart TD
    B[Browser] -->|GET /api/preferences| A[Spring MVC application]
    A --> F[SessionRepositoryFilter]
    F --> R[Spring Session repository]
    R --> D[(Redis)]
    D --> R
    R --> F
    F --> A
    A -->|JSON preferences| B
    B -->|PUT preferences + session cookie| A
    A -->|setAttribute| F
    F -->|save session| R
    R --> D
~~~

The browser holds a cookie containing the session ID. The cookie does not contain all the preferences; session attributes are stored in the repository. When the next request sends the cookie, Spring Session looks up the session by ID and provides the `HttpSession` to the controller.

## 2. Technology Stack and Project Structure

The example uses Spring Boot 3, Spring MVC, Spring Session Redis, and Bean Validation. A JDBC repository can be used instead of Redis if the application already has a suitable database.

Main Maven dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Use Spring Boot dependency management to select compatible versions; do not manually pin a Spring Session version different from the Spring Boot BOM without checking the compatibility matrix.

A simple source structure:

~~~text
src/main/java/com/example/preferences/
    PreferencesApplication.java
    config/SessionConfiguration.java
    web/PreferencesController.java
    web/UpdatePreferencesRequest.java
    domain/UserPreferences.java
src/main/resources/
    application.yml
src/test/java/com/example/preferences/
    PreferencesControllerTest.java
~~~

## 3. Configuring Spring Session Redis

Example `application.yml` for a local environment:

~~~yaml
server:
  port: 8080

spring:
  data:
    redis:
      host: localhost
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: preferences-app:sessions
      flush-mode: on-save
      save-mode: on-set-attribute
~~~

Specific properties may vary by Spring Boot version. Check the configuration metadata of the dependency in use. The namespace separates the application's sessions from the keyspace of other applications sharing the same Redis instance. When running multiple instances of the same application, all instances must use the same Redis endpoint, namespace, serializer, and session policy.

`FlushMode.ON_SAVE` typically persists changes during the session save completion step; `SaveMode.ON_SET_ATTRIBUTE` restricts saving to attributes that were explicitly set. These two modes affect when and how much data is written, and do not replace business transactions or locking mechanisms when multiple concurrent requests update the same session.

In real-world environments, retrieve host, port, username/password, and TLS settings from secret/configuration management. Never commit passwords to source control. If using Redis Sentinel or Cluster, configure the corresponding discovery/topology and test failover separately.

## 4. Configuring the Session Cookie

Cookies must be protected because the session ID is a bearer credential: anyone holding a valid ID can attempt to use the corresponding session. For Servlet applications, you can configure `CookieHttpSessionIdResolver` and `DefaultCookieSerializer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class SessionConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        CookieHttpSessionIdResolver resolver =
                new CookieHttpSessionIdResolver();

        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");

        resolver.setCookieSerializer(serializer);
        return resolver;
    }
}
~~~

The example above assumes production runs over HTTPS. In local HTTP development, a `Secure` cookie might not be sent by the browser; use a local profile with an appropriate configuration, but keep `Secure` enabled in production. If TLS terminates at a reverse proxy, configure forwarded headers from trusted proxies or set an explicit secure policy.

Do not set a broader `Domain` than necessary. If only a single host serves the application, a host-only cookie generally reduces credential exposure. `HttpOnly` prevents JavaScript from reading the cookie directly; `Secure` restricts transmission to HTTPS; `SameSite=Lax` mitigates certain cross-site requests but does not replace CSRF protection.

Only register a custom resolver once you have verified that the Spring Session filter uses that bean. Do not simultaneously register multiple session-managing resolvers or filters.

## 5. Designing User Preferences Data

Store only small, stable data that is necessary for requests. Example:

~~~java
package com.example.preferences.domain;

public enum Theme {
    LIGHT,
    DARK,
    SYSTEM
}
~~~

~~~java
package com.example.preferences.domain;

public record UserPreferences(
        Theme theme,
        String locale,
        String timeZone,
        boolean compactMode
) implements java.io.Serializable {
    public static UserPreferences defaults() {
        return new UserPreferences(
                Theme.SYSTEM,
                "vi",
                "Asia/Ho_Chi_Minh",
                false
        );
    }
}
~~~

Separate the request DTO to validate input:

~~~java
package com.example.preferences.web;

import com.example.preferences.domain.Theme;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record UpdatePreferencesRequest(
        @NotNull Theme theme,
        @NotBlank
        @Pattern(regexp = "[a-z]{2}(-[A-Z]{2})?")
        String locale,
        @NotBlank String timeZone,
        boolean compactMode
) {
}
~~~

The locale is constrained according to the example's simple contract. A real application can use a list of supported locales or `Locale.forLanguageTag` and verify the result. The time zone must be validated using `ZoneId.of` because arbitrary strings are not valid time zones.

Do not store passwords, long-lived access tokens, payment information, or full ORM entities in the session. For large data, store a reference ID and load the content from a service or database.

## 6. Creating Endpoints to Read and Update Preferences

The controller uses `HttpServletRequest` to access `HttpSession`. The key point is that `GET` uses `getSession(false)` so it does not create a new session merely because a user opens the page; `PUT` uses `getSession(true)` because saving preferences requires somewhere to hold state.

~~~java
package com.example.preferences.web;

import java.time.DateTimeException;
import java.time.ZoneId;

import com.example.preferences.domain.UserPreferences;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/preferences")
class PreferencesController {

    private static final String ATTRIBUTE =
            "com.example.preferences.v1";

    @GetMapping
    ResponseEntity<UserPreferences> get(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.ok(UserPreferences.defaults());
        }

        Object value = session.getAttribute(ATTRIBUTE);
        if (value instanceof UserPreferences preferences) {
            return ResponseEntity.ok(preferences);
        }

        return ResponseEntity.ok(UserPreferences.defaults());
    }

    @PutMapping
    ResponseEntity<UserPreferences> update(
            @Valid @RequestBody UpdatePreferencesRequest input,
            HttpServletRequest request) {

        try {
            ZoneId.of(input.timeZone());
        }
        catch (DateTimeException ex) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid time zone");
        }

        UserPreferences preferences = new UserPreferences(
                input.theme(),
                input.locale(),
                input.timeZone(),
                input.compactMode()
        );

        HttpSession session = request.getSession(true);
        session.setAttribute(ATTRIBUTE, preferences);

        return ResponseEntity.ok(preferences);
    }

    @DeleteMapping
    ResponseEntity<Void> reset(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.removeAttribute(ATTRIBUTE);
        }
        return ResponseEntity.noContent().build();
    }
}
~~~

The `Map` import was kept so the response can be expanded with metadata, though it can be removed if the IDE flags it as unused. In a real project, time zone validation can be moved into a dedicated validator or service, and a shared exception handler can be used to standardize 400 errors.

The attribute name includes a namespace and version to reduce collisions with other applications or libraries. Versioning the DTO key enables planned contract changes. If an attribute exists but fails to deserialize after a rolling deployment, handle the error with observability and require recreating preferences; do not continue using an object of the wrong type.

## 7. Why Does GET Not Create a New Session?

If the controller calls `getSession()` on every GET, every visitor opening the preferences page could create a new session just to view defaults. That increases the number of sessions, Redis keys or database rows, cookie responses, and cleanup load.

The difference:

| API | Behavior |
| --- | --- |
| getSession(false) | Returns the existing session or null; does not create a new one |
| getSession() / getSession(true) | Returns the existing session or creates a new session |
| session.getAttribute(key) | Reads an attribute; does not create a new session |
| session.removeAttribute(key) | Removes an attribute without invalidating the entire session |
| session.invalidate() | Destroys the current session |

A GET without a session returns default preferences without needing to write defaults into the session. A session should only be created when the user actively saves choices or the application has a reason to retain them.

## 8. Running the Application and Testing via HTTP

Start local Redis, then run Spring Boot. You can test with curl:

~~~bash
# Read defaults; request has no session yet
curl -i http://localhost:8080/api/preferences

# Save preferences and store cookie in cookie jar
curl -i -c prefs-cookies.txt -b prefs-cookies.txt \
  -X PUT http://localhost:8080/api/preferences \
  -H "Content-Type: application/json" \
  -d '{"theme":"DARK","locale":"vi","timeZone":"Asia/Ho_Chi_Minh","compactMode":true}'

# Read back using the same cookie
curl -i -b prefs-cookies.txt http://localhost:8080/api/preferences

# Delete preferences while keeping the session
curl -i -b prefs-cookies.txt \
  -X DELETE http://localhost:8080/api/preferences

# Read back; result returns to defaults
curl -i -b prefs-cookies.txt http://localhost:8080/api/preferences
~~~

The cookie jar is only for local/test machines. Do not commit this file or attach it to tickets; it contains a session credential. If the `Secure` cookie flag is enabled, use HTTPS in the test environment or configure a separate local profile.

Expected results:

- The first GET returns theme `SYSTEM`, locale `vi`, timeZone `Asia/Ho_Chi_Minh`, and compactMode `false`.
- PUT returns the new preferences and `Set-Cookie` when the session is created.
- The next GET returns the exact saved values.
- DELETE returns 204 and removes only the preferences attribute.
- GET after DELETE returns defaults; any existing login session (if present) can remain intact.

## 9. Testing Validation

Invalid inputs must be rejected before writing to the session:

| Input | Result |
| --- | --- |
| theme not in enum | HTTP 400 |
| blank locale | HTTP 400 |
| locale fails pattern | HTTP 400 |
| nonexistent timeZone | HTTP 400 |
| JSON missing required field | HTTP 400 |
| payload too large | Rejected according to application request body limits |

Never write unvalidated input into the session and validate it later. A session may be shared across multiple nodes; a malformed attribute will cause errors on every node that reads it.

## 10. Writing an Integration Test for Session Round-Trip

Tests should pass through the Spring Session filter to verify cookies and the repository, rather than invoking the controller directly. With `MockMvc`, ensure the filter is registered in the test context; for Redis integration, use Testcontainers or a dedicated Redis test instance.

Example round-trip test using `MockMvc`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PreferencesControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void preferencesAreAvailableOnTheNextRequest() throws Exception {
        MvcResult saved = mockMvc.perform(put("/api/preferences")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "theme": "DARK",
                                  "locale": "vi",
                                  "timeZone": "Asia/Ho_Chi_Minh",
                                  "compactMode": true
                                }
                                """))
                .andExpect(status().isOk())
                .andReturn();

        Cookie sessionCookie = saved.getResponse().getCookie("SESSION");
        assertThat(sessionCookie).isNotNull();

        mockMvc.perform(get("/api/preferences").cookie(sessionCookie))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.theme").value("DARK"))
                .andExpect(jsonPath("$.compactMode").value(true));
    }
}
~~~

The example assumes the cookie name is `SESSION` and the filter is in the `MockMvc` chain. If using a different resolver or cookie name, adjust the test accordingly. With Spring Session Redis, configure a Redis test backend and verify the session is actually stored in the repository; passing `MockHttpSession` directly does not prove a round-trip through Redis.

Recommended additional tests:

- GET without a session returns defaults and does not issue a session-creation cookie.
- Valid PUT creates a session.
- Invalid PUT returns 400 and does not save any values.
- DELETE removes only the preferences attribute.
- An old cookie after logout does not restore the session.
- An expired session no longer returns old preferences.

## 11. Testing TTL and Session Expiration

With a 30-minute timeout, a session can expire after 30 minutes of inactivity. When testing, use a short timeout in a test profile, such as a few seconds, but do not assert that the backend deletes keys at an exact millisecond boundary.

Distinguish between:

- Logical expiration: Spring Session must not restore an expired session.
- Physical cleanup: Redis TTL or a database job deletes the physical data.

Logical tests should verify that a request with an old cookie cannot read saved preferences after the session expires. Backend tests can poll the key or record up to a dedicated deadline. Redis TTL has execution latency; database cleanup can run in batches. The temporary physical presence of data does not mean the repository is allowed to return an expired session.

Do not use Reactor virtual time to conclude that the Redis server has finished counting down TTL. Servlet applications also need real time or an injected `Clock` in custom logic; backend timers do not advance automatically with a JVM test clock.

## 12. Testing Multiple Application Instances

To prove preferences do not depend on a single JVM:

1. Start nodes A and B with the same Redis endpoint and namespace.
2. PUT preferences through A and keep the cookie.
3. GET through B using the same cookie.
4. Verify B reads the exact preferences.
5. Update through B, then GET again through A.
6. Stop A and verify B can still read the session.

If a load balancer enables sticky sessions, requests may always return to the same node and invalidate the test. In testing, call each node directly or disable affinity in a controlled manner. Sticky sessions are not required for Spring Session to share data; the shared repository is what holds session state.

## 13. Concurrent Updates and Lost Updates

`HttpSession` is not a database transaction and does not automatically merge two requests reading the same snapshot. For example, two tabs both load preferences, tab A changes `locale`, tab B changes `theme`, and both write a new DTO. The second write can overwrite the first request's change if each request builds the DTO from the stale snapshot.

For simple preferences, last-write-wins may be acceptable if documented clearly. If lost updates must be avoided:

- Design endpoints to update individual fields instead of replacing the entire DTO.
- Read the current state and merge submitted fields, within limits that avoid races.
- Use versioning or optimistic locking in the business data store if high consistency is required.
- Persist long-term preferences in a database with a version column and conditional updates.

A session write may re-serialize the entire object; do not assume two requests updating independent attributes are always merged atomically. A Redis/JDBC shared repository allows multiple nodes to access the session, but does not automatically resolve concurrent lost updates.

## 14. Distinguishing Resetting Preferences from Logout

Resetting preferences should only call `removeAttribute` on the preferences key. Logout needs to invalidate the session and is typically handled via a Spring Security logout handler or a protected logout API.

| Action | Result |
| --- | --- |
| removeAttribute(preferencesKey) | Removes preferences, keeps the rest of the session |
| invalidate() | Destroys the entire current session |
| Spring Security logout | Typically clears SecurityContext, invalidates the session, and handles cookies per configuration |
| Session timeout | The repository no longer restores the session after the idle timeout |

Do not call `invalidate()` for a “Reset preferences” button if the session also contains authentication, CSRF state, or other temporary data. Conversely, do not merely call `removeAttribute` on preferences when the user clicks logout; revoke the entire session per security policy.

If the application uses Spring Security, enable CSRF protection for state-changing requests and configure logout appropriately for your version. Do not create GET endpoints for logout or reset, as GET requests can be triggered unintentionally.

## 15. Securing Session Data

UI preferences are usually low-sensitivity, but the session repository may hold authentication and other attributes. Apply these principles:

- Transmit cookies only over HTTPS in production.
- Enable `HttpOnly` and `Secure`; choose an appropriate `SameSite` policy.
- Keep cookie domain and path as narrow as possible.
- Never log session IDs, cookies, or full session attributes.
- Do not store secrets, passwords, or long-lived access tokens in the session unnecessarily.
- Check authorization before reading or writing an authenticated user's preferences.
- Use CSRF protection when authentication is cookie-based.
- Limit request size and the count/size of session attributes.

Session preferences are not a source of truth for access permissions. For instance, locale or theme must never determine whether a user is allowed to view another tenant's data.

## 16. Where Should Long-Term Preferences Be Stored?

`HttpSession` is suitable when preferences only need to last for a session or an idle timeout window. When the session expires, Redis may delete the data and the user reverts to defaults. This makes sense for temporary views, short wizards, or unauthenticated preferences.

If users expect theme or locale to persist across days, multiple devices, or after logout, store the authoritative copy in a user profile database. After authentication, the application can load the profile and place a small cached copy in the session. When the user changes preferences:

1. Authenticate the user.
2. Update the profile database within a transaction.
3. Update the session cache if needed.
4. Subsequent requests read from the cache or profile according to policy.

Do not treat Redis sessions as a backup of user profiles. TTL, eviction, logout, and failover can discard sessions; data that needs long-term persistence must have proper persistence and backups.

## 17. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| PUT succeeds but GET does not see preferences | Cookie not sent back or session not saved | Check Set-Cookie, cookie path/domain, repository logs |
| Every request creates a new session | Cookie blocked, wrong resolver, or proxy strips cookie | Inspect browser devtools and cookie serializer |
| Node B cannot see session created by A | Different Redis namespace/endpoint or serializer | Compare configurations of both nodes |
| Session lost early | Short timeout, requests not refreshing, misconfigured TTL | Check last access, timeout, and backend TTL |
| Session persists long after expiry | Slow cleanup or leftover secondary keys | Verify logical lookup separately from physical cleanup |
| Deserialization error after deploy | Incompatible DTO/class/serializer | Check classpath and old/new version format |
| Two tabs overwrite preferences | Concurrent lost update | Define last-write-wins or use a versioned profile store |
| Reset logs the user out | Code calls invalidate instead of removeAttribute | Separate preference reset from logout |

When investigating, do not wipe the entire Redis namespace to “clean up”, as that may log out all users. Use dedicated test sessions, correlation IDs, and repository metrics; do not write session IDs into logs.

## 18. Extending to a JDBC Repository

If Redis is not used, you can use Spring Session JDBC and the schema matching your version. The application requires:

- The appropriate Spring Session JDBC dependency.
- A `DataSource` and transaction manager.
- Session and attribute tables created via migrations.
- A runtime DB user with the required `SELECT`, `INSERT`, `UPDATE`, and `DELETE` privileges.
- Expired session cleanup and proper indexes.

Multiple nodes can share the same database, schema, and tables. You need to size total connection pools across all nodes and test for duplicate keys, lock contention, schema migrations, permissions, and connection exhaustion. Do not enable automatic schema initialization on every production node when migrations are managed separately.

## 19. Extension Exercises

1. Add a font size preference using an enum or list of valid values.
2. Add a PATCH endpoint to update only `locale` to reduce overwriting other fields.
3. Add a test profile with a short timeout and test session expiration.
4. Run two application instances and verify session round-trip across nodes.
5. Enable Spring Security, secure the endpoints, and verify CSRF protection.
6. Persist preferences long-term in a database for logged-in users, using the session as a cache.
7. Add metrics counting session creation, lookup misses, save errors, and expirations.
8. Test a rolling deployment when the preferences DTO changes version.

## 20. Completion Checklist

- [ ] The application uses Spring MVC and a configured Spring Session repository.
- [ ] The session cookie has appropriate name, path, and security attributes.
- [ ] GET does not create a session if none exists and returns default values.
- [ ] PUT validates input and stores a small DTO in `HttpSession`.
- [ ] Subsequent GET requests with the same cookie read back the exact preferences.
- [ ] DELETE removes only the preferences attribute.
- [ ] Logout invalidates the entire session according to security policy.
- [ ] Expired sessions no longer restore old preferences.
- [ ] Two application nodes using the same repository can read the same session.
- [ ] Concurrent update behavior is defined and tested.
- [ ] Session IDs are not logged or exposed.
- [ ] Data requiring long-term persistence is stored in the profile database, not solely in the session.

## 21. Conclusion

The user preferences application demonstrates how `HttpSession` preserves small state across multiple HTTP requests. The controller uses `getSession(false)` when only reading, `getSession(true)` when the user saves preferences, `setAttribute` to store the DTO, and `removeAttribute` to reset only the preferences. Spring Session replaces the default storage with a repository such as Redis or JDBC, allowing multiple application nodes to restore the same session.

To deploy safely, protect cookies, validate data before storing it, test round-trips through the filter and repository, understand TTL and logout, and define how concurrent update requests are handled. Sessions fit temporary state; user profiles that must persist long-term should be stored in a business database and cached in the session only when there is a clear benefit.
