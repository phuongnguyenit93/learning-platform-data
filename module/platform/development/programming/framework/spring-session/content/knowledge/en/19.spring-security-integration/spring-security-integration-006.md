# Preventing Session Fixation by Rotating the Identifier After Authentication

## Lesson Objectives

Session fixation is an attack in which an attacker knows or controls a victim's Session ID beforehand, then tries to get the victim to log in and continue using that same identifier. If the application keeps the same Session ID after authentication, the attacker can use the known ID to access the authenticated session.

Spring Security provides session fixation protection to change the session identifier upon successful authentication. When combining Spring Session with Redis or JDBC, the ID rotation must go through the Servlet API and the integrated repository so the old ID no longer represents the authenticated session and other instances also see the new state.

After this lesson, you will be able to:

- Explain how session fixation occurs before and after a user logs in.
- Describe when Spring Security applies session fixation protection.
- Configure the `changeSessionId`, `migrateSession`, `newSession`, or `none` strategy.
- Understand how Spring Session coordinates with `HttpServletRequest.changeSessionId()`.
- Distinguish rotating the Session ID from creating a new session, logging out, and invalidating a session.
- Preserve or discard session attributes according to security policy.
- Test old IDs, new IDs, and authentication state on Redis/JDBC.
- Properly handle multi-instance setups and custom authentication filters.

## 1. What Is Session Fixation?

In session-based web applications, the client typically holds a Session ID in a cookie. The server uses that ID to look up session state in the repository.

Session fixation happens when an attacker knows a Session ID before the victim logs in, and causes the victim to authenticate while the application keeps using that same ID.

A typical scenario:

1. The attacker creates or obtains an unauthenticated session with ID `S1`.
2. The attacker finds a way to make the victim's browser use ID `S1`, for example via a weakness allowing setting the session identifier or an insecure session-sharing flow.
3. The victim logs in successfully.
4. The application keeps `S1` unchanged and attaches the authenticated state to that session.
5. The attacker resends `S1` and can continue using the authenticated session.

Diagram before protection:

~~~text
Attacker knows Session ID S1
          |
          v
Victim receives / uses S1
          |
          v
Victim logs in successfully
          |
          v
Server keeps S1 and attaches Authentication
          |
          v
Attacker resends S1
          |
          v
Risk of accessing the authenticated session
~~~

The core problem is that the pre-authentication identifier is still used post-authentication. The application needs to rotate the ID at this trust boundary.

Session fixation differs from session hijacking as commonly described: hijacking usually means the attacker steals an ID already representing a valid session; fixation means the attacker fixes or knows the ID beforehand and waits for the victim to log in with that exact ID. Both can lead to session takeover.

## 2. What Does Rotating the Session ID After Authentication Solve?

After successful authentication, the application must generate a new identifier unknown to the attacker. The old Session ID must no longer access the authenticated state.

Flow after protection is enabled:

~~~text
Pre-login request
Cookie: SESSION=S1
          |
          v
Unauthenticated session S1
          |
          v
User authenticates successfully
          |
          v
Spring Security invokes SessionAuthenticationStrategy
          |
          v
Rotate identifier S1 -> S2
          |
          v
Repository saves session under the new identifier
          |
          v
Response sends cookie SESSION=S2
          |
          v
Post-login requests use S2
~~~

After rotating the ID:

- The client receives the new identifier in the response.
- The authenticated session is accessed using the new ID.
- The old ID is no longer accepted as the identifier of the authenticated session.
- Other instances sharing the repository must see the ID rotation result.

Rotating the ID generally retains the current session and necessary attributes. It does not necessarily mean the user is logged out and forced to log in again. The goal is to replace the session's identifier at authentication time.

Rotating the ID does not replace authentication, authorization, CSRF protection, or secure cookie configuration. It is a specific measure in session lifecycle management.

## 3. When Does Spring Security Apply Session Fixation Protection?

In Servlet applications, Spring Security manages the authentication process through authentication filters and session management. After authentication succeeds, `SessionAuthenticationStrategy` is invoked to perform session-related actions.

One of those actions is session fixation protection.

With Spring Security's standard form login, the authentication filter integrates the session management strategy. Other authentication mechanisms provided by the framework also coordinate with the session strategy as configured.

High-level sequence:

1. The authentication filter receives login credentials.
2. `AuthenticationManager` verifies the credentials.
3. Upon successful authentication, Spring Security invokes the session authentication strategy.
4. The session fixation strategy changes the ID or creates a new session depending on configuration.
5. `SecurityContext` is saved according to the application's configured mechanism.
6. The response is sent to the client with the new session identifier if the session resolver uses cookies or headers.

The crucial point is to change the ID after successful authentication and before continuing to use the authenticated session. If a custom filter authenticates on its own yet skips the session strategy, protection may not be applied.

### Role of SessionAuthenticationStrategy

`SessionAuthenticationStrategy` is the abstraction Spring Security uses to execute session-related actions when an authentication succeeds. Session fixation protection is one of the strategies configurable via session management.

In applications that also have concurrent session control or other session policies, Spring Security can combine multiple strategies. Do not invoke a separate strategy manually alongside the framework configuration without understanding their order and coordination, as that could rotate the ID multiple times or corrupt session state.

## 4. Session Fixation Protection Strategies

Spring Security provides the common options:

| Strategy | Behavior | When to Consider |
|---|---|---|
| `changeSessionId` | Changes the ID of the current session using the Servlet API | Suitable for Servlet 3.1+ and typically the default on modern containers |
| `migrateSession` | Creates a new session and copies attributes from the old session to the new one | When compatibility with older containers is needed or when a new session object with preserved attributes is desired |
| `newSession` | Creates a clean session without copying old application attributes; required Spring Security attributes are still retained | When you do not want pre-authentication session data carried into the authenticated session |
| `none` | Performs no session fixation protection | Only use when there is a special reason and risks have been assessed |

### changeSessionId

`changeSessionId` calls `HttpServletRequest.changeSessionId()` to replace the identifier of the current session. The session object and its attributes are preserved; only the ID changes.

This is Spring Security's default strategy on Servlet 3.1 and later in modern configurations. It works cleanly with Spring Session because the request has been wrapped by Spring Session so the ID change operation is forwarded to the repository.

### migrateSession

`migrateSession` creates a new session and copies attributes from the old session to the new one. The old session is invalidated under this strategy.

This strategy is useful when compatibility with older Servlet containers is needed or when you want to ensure a new session object is created after authentication while keeping prior data.

Note that any copied attributes could carry data that is no longer appropriate after login. Audit what is stored in the session.

### newSession

`newSession` creates a new session without transferring application attributes from the old session. Spring Security-related attributes needed for authentication continue to be maintained according to framework behavior.

This strategy is suitable when the pre-authentication session might hold untrusted data or data that should not survive login. However, temporary shopping carts, language settings, or workflow state may be lost if they resided in the old session.

### none

`none` does not change the identifier. It removes the session fixation protection layer provided by Spring Security. Do not choose it arbitrarily just to keep the Session ID or avoid updating cookies.

If a system selects `none`, there must be a clear architectural justification, risk assessment, and compensating controls. For applications using session authentication, you should normally enable an ID rotation strategy.

## 5. Configuring changeSessionId in Spring Security

With modern Spring Security using `SecurityFilterChain`, you can explicitly configure the `changeSessionId` strategy:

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
                        .requestMatchers("/login", "/assets/**").permitAll()
                        .anyRequest().authenticated()
                )
                .formLogin(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation -> fixation
                                .changeSessionId()
                        )
                )
                .build();
    }
}
~~~

The configuration above:

- Permits access to the login page and static assets.
- Requires authentication for all remaining requests.
- Enables default form login.
- Requires rotating the Session ID after successful authentication.

On Servlet 3.1+ and modern Spring Security, `changeSessionId` is usually the default. Declaring it explicitly is still helpful so readers of the configuration clearly see the security policy the application intends.

DSL syntax may differ across major Spring Security versions. When a project uses older APIs, consult the documentation for that exact version instead of copying a newer version's configuration verbatim.

### Choosing migrateSession or newSession

If you want to migrate application attributes to a new session:

~~~java
.sessionManagement(session -> session
        .sessionFixation(fixation -> fixation.migrateSession())
)
~~~

If you want to create a clean session and drop old application attributes:

~~~java
.sessionManagement(session -> session
        .sessionFixation(fixation -> fixation.newSession())
)
~~~

Do not configure `none()` in a session-based application without a dedicated security review.

## 6. How Does Spring Session Coordinate with the Servlet API?

The Servlet API provides the method:

~~~java
request.changeSessionId();
~~~

This method changes the identifier of the current session without needing to create a new session object.

When Spring Session is integrated, `SessionRepositoryFilter` wraps the request and response. The request wrapper provides the appropriate implementation for `HttpSession` and the ID rotation operation. When Spring Security calls `request.changeSessionId()`, the operation is forwarded to the session managed by Spring Session.

Integration flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring Security
    participant F as SessionRepositoryFilter
    participant R as Spring Session Repository
    participant D as Redis or JDBC

    C->>F: Request with old Session ID
    F->>S: Wrapped request
    S->>S: Authentication succeeds
    S->>F: request.changeSessionId()
    F->>R: Rotate session identifier
    R->>D: Update data / index
    D-->>R: Success
    R-->>F: New Session ID
    F-->>C: Response with new cookie or ID
~~~

Spring Session handles storage details depending on the repository. The application does not need to—and should not—manually modify Redis keys or JDBC rows to rotate the Session ID.

### Filter Order Matters

`SessionRepositoryFilter` must run before filters in Spring Security that might access `HttpSession`. That way, Spring Security operates on Spring Session's session wrapper rather than the Servlet container's local session.

Spring Boot and Spring Session auto-configuration usually register filters in the proper order. If the application registers filters manually, inspect the actual order in the Servlet filter chain.

If Spring Security runs before the Spring Session filter, rotating the ID or reading the session may not affect the shared repository as expected.

## 7. Rotating IDs When Using Redis or JDBC

Spring Session decouples the Servlet API from the backing store. Consequently, Spring Security can use the same `changeSessionId` strategy whether the repository is Redis or JDBC.

### With Redis

The Redis repository stores sessions by identifier and may maintain auxiliary structures such as indexes, expiration metadata, or data supporting session lookup.

When the ID changes, Spring Session is responsible for updating repository state so the new ID points to the current session and the old ID can no longer be used to load the authenticated session.

Do not manually run `RENAME` or `DEL` on internal Redis keys to change the ID. A single session can involve multiple keys. Renaming an individual key does not guarantee indexes, TTL, and metadata stay consistent.

### With JDBC

The JDBC repository stores session information and attributes in Spring Session tables. When the ID changes, the repository updates data according to its storage model.

Do not manually execute SQL updating the Session ID column or deleting old rows inside a controller. That can break relationships between the session table and the attribute table, bypass transactions, or bypass repository update mechanisms.

### Conditions for Multiple Instances to See the New ID

All instances must use:

- The same Redis deployment or the same database.
- The same namespace/schema and repository configuration.
- The same attribute serialization method.
- The same cookie/header resolver and identifier name.
- Compatible Spring Session versions during rolling deployments.

If instance A rotates the ID while instance B uses a different repository or different namespace, B may fail to locate the new session. That is a session-sharing configuration error, not a reason to keep the old ID.

## 8. Preserving Session Data During ID Rotation

When a user accesses the application before logging in, the session may hold some valid data:

- A temporary shopping cart.
- UI language preference.
- Product selections.
- Multi-step workflow state.
- CSRF tokens or technical attributes managed by the framework.

After login, the application must decide which data to retain. Not every pre-authentication attribute is trustworthy.

### Choosing a Strategy by Data Type

| Pre-Authentication Data | Typically Appropriate Handling |
|---|---|
| Anonymous shopping cart | Can be transferred to the account after validation and merging |
| UI language | Usually safe to keep |
| Navigation state | Can be kept if it contains no permissions |
| Client-supplied roles or permissions | Untrusted; must be reloaded from an authoritative source |
| Client-set authenticated flag | Must never be used as proof of authentication |
| Old tokens or credentials | Do not copy arbitrarily; requires a dedicated policy |
| Sensitive workflow data | Verify owner and permissions before keeping |

`changeSessionId` preserves existing attributes. Therefore, if the application stores pre-authentication data, verify those attributes cannot escalate privileges after login.

`migrateSession` also transfers old attributes. `newSession` drops old application attributes, making it more appropriate when you do not want pre-authentication data carried into the authenticated session.

### Merging the Shopping Cart Is Separate Business Logic

If you need to transfer an anonymous shopping cart to an account, do not simply keep the session attribute and assume the data now belongs to the logged-in user.

Instead:

1. Read the anonymous cart.
2. Validate items and product/quantity limits.
3. Load the account's current cart.
4. Merge according to business rules.
5. Persist the cart under the account's identity.
6. Clear temporary data once transferred successfully.

Rotating the Session ID and merging business data are two related operations with different responsibilities.

## 9. Cookies and Headers After Identifier Rotation

With a cookie resolver, the post-authentication response must send a cookie containing the new Session ID. The browser must store and send back the new cookie on subsequent requests.

The session cookie should have appropriate attributes:

- `Secure`: only transmitted over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie via standard cookie APIs.
- `SameSite`: reduces sending cookies in certain cross-site contexts.
- `Path` and `Domain`: restrict cookie scope as needed.

Spring Session can use the default cookie resolver or a custom cookie serializer configuration. When rotating the ID, the resolver must update the cookie using the same configured cookie name and scope.

For clients using a header resolver, the client must read the new identifier from the response header and send the new ID on subsequent requests. The client must not continue sending the old ID after authentication succeeds.

If the application supports both cookies and headers, define which identifier source takes precedence. Do not let a request simultaneously send an old ID in a cookie and a new ID in a header without a clear server precedence policy.

## 10. Integrating with Custom Authentication Filters

Spring Security's standard form login integrates the session authentication strategy. However, an application may have a custom filter handling login via JSON, OTP, SSO callback, or a custom authentication mechanism.

If a custom filter authenticates on its own and saves `SecurityContext` while bypassing `SessionAuthenticationStrategy`, session fixation protection may not be applied.

A custom authentication flow needs to:

1. Verify credentials using `AuthenticationManager` or an equivalent mechanism.
2. When authentication succeeds, invoke the configured session authentication strategy.
3. Save `SecurityContext` via an appropriate `SecurityContextRepository`.
4. Return the response so the session resolver emits the new identifier.
5. Handle errors without leaving the session in a half-authenticated state.

Do not instantiate a separate `SessionFixationProtectionStrategy` manually if Spring Security already manages the strategy via `HttpSecurity` configuration. Integrate with the framework-configured strategy to avoid bypassing concurrent session control or other session policies.

In Spring Security 6, how to configure and wire the strategy for a custom filter depends on the filter type and authentication flow. Consult the API for your exact version and write integration tests proving the ID rotates after authentication.

## 11. Session Fixation and Session Creation Policy

Session fixation protection is meaningful when the application uses sessions to store authentication state.

Session creation policies:

| Policy | General Meaning |
|---|---|
| `ALWAYS` | Always create a session |
| `IF_REQUIRED` | Create a session when needed |
| `NEVER` | Do not proactively create a session, but may use an existing one |
| `STATELESS` | Do not use HttpSession to store SecurityContext |

If the application uses `STATELESS` and authenticates with stateless tokens, session fixation protection for `HttpSession` is usually not the primary mechanism. However, if another part of the application still uses sessions, evaluate that boundary separately.

Do not enable `STATELESS` merely to avoid handling session fixation if the application relies on sessions to hold `SecurityContext`. Doing so can prevent authentication state from being persisted as intended.

## 12. Testing Session Fixation Protection

A proper test must verify both the ID and authentication state. Merely asserting the login response succeeds does not prove the Session ID was rotated.

### Things to Verify

1. Create an unauthenticated session and obtain the old Session ID.
2. Store a benign attribute before login if you want to verify attribute retention behavior.
3. Submit login credentials along with the old ID.
4. Verify authentication succeeds.
5. Extract the new Session ID from the response.
6. Verify the new ID differs from the old ID.
7. Send an authenticated request with the new ID and verify access succeeds.
8. Send a request with the old ID and verify it is no longer treated as an authenticated session.
9. Verify application attributes were retained or removed according to the chosen strategy.
10. Verify logout invalidates the new session.

### MockMvc Skeleton Example

The example below assumes the Spring Session cookie is named `SESSION`, the login endpoint uses form login, and the project includes Spring Security Test for the CSRF request post-processor.

~~~java
MvcResult beforeLogin = mockMvc.perform(get("/test/session"))
        .andExpect(status().isOk())
        .andReturn();

Cookie oldCookie = beforeLogin.getResponse().getCookie("SESSION");

MvcResult loginResult = mockMvc.perform(post("/login")
        .cookie(oldCookie)
        .with(csrf())
        .param("username", "alice")
        .param("password", "correct-password"))
        .andReturn();

Cookie newCookie = loginResult.getResponse().getCookie("SESSION");

assertThat(newCookie).isNotNull();
assertThat(newCookie.getValue()).isNotEqualTo(oldCookie.getValue());
~~~

This is an illustrative skeleton. The session-creating test endpoint, cookie name, login URL, and authentication mechanism must match your application. If the response does not emit a new cookie because of a different resolver or session policy, inspect your actual configuration instead of assuming the default cookie.

Next, send an authenticated request using `newCookie` and verify that a request using `oldCookie` cannot access protected data.

### Testing Against a Real Repository

An in-memory mock session is not enough to prove Spring Session Redis/JDBC updates the identifier in the repository.

Run integration tests with:

- A test Redis instance or Testcontainers when using Redis.
- The same database engine as production or Testcontainers when using JDBC.
- Production-like Spring Session configuration.
- The real filter chain and authentication flow.
- The real cookie/header resolver.

Verify the repository no longer returns an authenticated session for the old ID and that the new session ID can be loaded by another instance.

## 13. Testing Multiple Instances and Concurrent Requests

In a multi-instance system, the load balancer may route the login request to A and the next request to B.

A test scenario:

1. The first request creates a session on App A with ID S1.
2. The login request is handled on App A.
3. Spring Security requests rotating the ID to S2.
4. The shared repository updates the session.
5. The response returns cookie S2.
6. The next request arrives at App B with S2.
7. App B loads `SecurityContext` and session attributes per policy.
8. A request to App B with S1 cannot access the authenticated session.

### Concurrent Requests Using the Old ID

Other requests may be in flight when the ID rotates. For example, a browser tab sends a parallel request using the old cookie right as login completes.

The application must accept that requests arriving with the old ID may no longer load the authenticated session. Clients should update the cookie from the login response and send the new ID on subsequent requests.

Do not restore the old ID just so in-flight requests keep accessing the authenticated session. If you need to handle in-flight requests, design navigation or post-authentication retry logic around safe state.

For business data updated concurrently in the session, session fixation protection does not solve lost updates on its own. Use synchronization mechanisms or persist business data with explicit versioning/transactions.

## 14. Common Mistakes

**Login succeeds but the Session ID does not change.**  
Check the session management DSL, Servlet version, whether the authentication filter invokes the session strategy, and whether the Spring Session filter runs before Spring Security.

**ID rotates but the user loses their shopping cart.**  
The application may be using `newSession`, or migration logic may not preserve expected attributes. Choose the appropriate strategy and merge business data with validation.

**Old ID still accesses the authenticated session.**  
Check the repository, filter order, resolver, and whether instances share the same store/namespace. Do not manually delete keys via SQL or Redis commands as a workaround.

**App A sees the new session but App B does not.**  
Verify both instances use the same repository, namespace, serializer, and compatible versions.

**Custom authentication filter does not rotate the ID.**  
Confirm the filter invokes `SessionAuthenticationStrategy` after successful authentication and before continuing `SecurityContext` processing.

**Cookie still holds the old ID.**  
Check the response `Set-Cookie` header, cookie name/path/domain, reverse proxy, and whether the client stores the new cookie.

**Session fixation protection disabled due to STATELESS.**  
Determine whether the application truly does not use `HttpSession`. If authentication state is still stored in a session, choose an appropriate policy.

**Manually rotating ID by deleting Redis keys.**  
This bypasses the repository, indexes, and TTL. Use `request.changeSessionId()` via Spring Security/Spring Session.

**Assuming ID rotation replaces CSRF protection.**  
Session fixation and CSRF are two different risks. Cookie-based applications still need appropriate CSRF protection.

## 15. Implementation Checklist

Before deploying a session fixation protection configuration to production, confirm:

- The application uses the Servlet stack and appropriate Spring Security session management.
- The Session ID rotates after successful authentication.
- The `changeSessionId`, `migrateSession`, or `newSession` strategy fits the session data.
- Custom authentication filters invoke the session authentication strategy.
- `SessionRepositoryFilter` runs before the Spring Security filter chain.
- The Redis/JDBC repository is shared across all instances.
- The resolver sends the new ID back to the client.
- Cookies have `Secure`, `HttpOnly`, `SameSite`, and appropriate `Path`/`Domain` scope.
- The old ID can no longer load the authenticated session.
- The new ID loads `SecurityContext` and attributes that should be preserved.
- Integration tests against a real repository exist.
- Multi-instance and concurrent-request tests exist.
- Logout still invalidates the new session per policy.

## 16. Self-Check

1. Under what circumstances does session fixation occur?
2. Why does rotating the Session ID after authentication reduce fixation risk?
3. When is `SessionAuthenticationStrategy` invoked?
4. How does `changeSessionId` differ from `migrateSession`?
5. When is `newSession` appropriate?
6. Why should `none` generally not be used?
7. How does Spring Session coordinate with `HttpServletRequest.changeSessionId()`?
8. Why must `SessionRepositoryFilter` run before the Spring Security filter chain?
9. What must a custom authentication filter do to avoid bypassing session fixation protection?
10. Why should you not rotate the Session ID with direct Redis or SQL commands?
11. What must be verified to confirm the old ID can no longer access the authenticated session?
12. Why does session fixation protection not replace CSRF protection?

### Suggested Answers

1. An attacker knows or fixes a Session ID before the victim logs in, then reuses that ID after the victim authenticates.
2. The new ID is not shared with the attacker; the old ID no longer represents the authenticated session.
3. After authentication succeeds, during session authentication processing before completing the response.
4. `changeSessionId` changes the ID of the current session; `migrateSession` creates a new session and copies old attributes.
5. When you want a clean session without carrying pre-authentication application attributes into the new session.
6. Because it does not rotate the identifier, bypassing the fixation protection layer.
7. Spring Session's request wrapper forwards the ID change operation to the repository and resolver.
8. So Spring Security operates on the Spring Session-managed session rather than the container's local session.
9. Invoke the configured session authentication strategy after successful authentication.
10. Because the repository may manage indexes, TTL, metadata, and data relationships beyond a single key/row.
11. Use the new ID to verify access works; use the old ID to verify it can no longer load the authenticated session; verify via a real repository and another instance.
12. Fixation is a session identifier issue; CSRF is a forged request issue where the browser automatically sends credentials.

## Conclusion

Session fixation occurs when a session identifier known beforehand by an attacker continues to be used after the victim authenticates. Spring Security mitigates this risk by applying `SessionAuthenticationStrategy` after successful authentication and rotating the Session ID according to the chosen strategy. On modern Servlet containers, `changeSessionId` is usually the default choice; `migrateSession` and `newSession` suit different requirements around preserving old attributes.

When using Spring Session Redis or JDBC, `SessionRepositoryFilter` must wrap the request before Spring Security so `HttpServletRequest.changeSessionId()` updates the repository and resolver properly. Do not edit Redis keys or JDBC rows by hand. Test old IDs, new IDs, retained session data, logout, and loading sessions across multiple instances. Rotating the identifier is an important defense layer, but authentication, authorization, CSRF protection, and a sound cookie policy are still required.
