# Configuring maximumSessions and Policies to Reject or Expire Old Sessions

Spring Security can limit the number of concurrent login sessions for a principal. For example, an account may only maintain at most two sessions. When a user logs in on a third device, the application can reject the new login or accept the new session and mark an older session as expired. Spring Session enables this policy to work across multiple instances by storing sessions in a shared store such as Redis or JDBC.

To limit sessions accurately cluster-wide, Spring Security needs a SessionRegistry that sees sessions from every node. A registry stored only in each JVM's memory is insufficient for distributed systems: node A may not know the user has already logged in on node B. With Spring Session, SpringSessionBackedSessionRegistry is typically used together with a repository that supports finding sessions by principal.

## 1. What does maximumSessions control?

In Spring Security configuration, maximumSessions(n) sets the maximum number of sessions a principal may hold. The limit is applied per principal name recognized by SessionRegistry, not by IP address, browser, or individual session ID.

For example:

- maximumSessions(1) allows one active session per principal.
- maximumSessions(2) allows two sessions.

This limit differs from limiting concurrent requests. A single session can send many parallel requests and still count as only one login session. Conversely, the same account can hold multiple session IDs across different browsers or devices.

The maximum sessions policy is typically enforced within the Servlet authentication flow when a new Authentication succeeds. Therefore, inspect the actual filter chain and Authentication mechanism. A custom endpoint that creates an Authentication manually while bypassing Spring Security's strategies may not trigger concurrent session control as expected.

## 2. Two policies when exceeding the limit

Spring Security provides two main choices via maxSessionsPreventsLogin:

| Configuration | When session count reaches the limit | Outcome |
|---|---|---|
| maxSessionsPreventsLogin(true) | New login attempt occurs | Rejects the new session; active sessions are kept |
| maxSessionsPreventsLogin(false) | New login attempt occurs | Accepts the new session and marks one or more old sessions expired to bring the total back within the limit |

The default is typically false: the system allows the new login and expires the old session. You can configure it explicitly to avoid misunderstandings about the policy.

### 2.1. Rejecting the new login

When maxSessionsPreventsLogin(true) is set, if the principal already has enough sessions, the new authentication is rejected. The user continues using their existing sessions. The application can display a message such as "Account is already logged in on another device; please log out of that device before continuing".

This policy suits organizations that want to keep the current session stable, such as internal accounts allowed only on a single administrative device. Users need to know how to recover login access if the old device is lost or inaccessible.

### 2.2. Expiring old sessions to accept the new session

When maxSessionsPreventsLogin(false) is set, Spring Security allows the new login. If the limit is exceeded, the concurrent session strategy selects an old session to mark as expired. Typically, the session with the oldest last request time is selected first.

The old session is not necessarily deleted from Redis/JDBC immediately at the moment of the new login. It is marked expired in the session state. When the next request carrying the old session ID passes through ConcurrentSessionFilter, the filter detects the expired state, performs logout/invalidation, and invokes the expiration response strategy. Therefore, the client using the old session may only notice being logged out on its next request.

This is the difference between marking expired, rejecting a request, and physically deleting session data. Physical data cleanup in the repository may occur according to session lifecycle or separate expiration mechanisms.

## 3. Concurrent session handling flow

When a user logs in:

1. The authentication filter validates credentials.
2. The concurrent session strategy retrieves the principal's existing sessions from SessionRegistry.
3. If the session count is below the limit, the login is allowed to proceed.
4. If the limit is reached, the strategy applies the reject policy or marks the old session expired.
5. When the new session is saved, the session ID and principal are written to the repository/index.
6. Under the expire-old-session policy, the next request from the marked session is handled by ConcurrentSessionFilter.

~~~mermaid
flowchart TD
    A[Credentials login succeeds] --> B[Query SessionRegistry by principal]
    B --> C{maximumSessions reached?}
    C -->|No| D[Allow login]
    C -->|Yes, preventsLogin=true| E[Reject new login]
    C -->|Yes, preventsLogin=false| F[Mark old session expired]
    F --> G[Allow new session]
    G --> H[Next request uses old session]
    H --> I[ConcurrentSessionFilter detects expired]
    I --> J[Logout/invalidate old session]
~~~

When using Spring Session, SessionRegistry must query shared data. If the registry only holds local data, the diagram above reflects only one node and the limit can be exceeded when requests are distributed across instances.

## 4. Configuring maximumSessions with Spring Security

Servlet configuration example with a one-session limit:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.core.session.SessionRegistry;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            SessionRegistry sessionRegistry) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form.permitAll())
            .sessionManagement(session -> session
                .maximumSessions(1)
                .maxSessionsPreventsLogin(false)
                .expiredUrl("/login?expired")
                .sessionRegistry(sessionRegistry)
            );

        return http.build();
    }
}
~~~

In the example, each principal has at most one session. When a new login arrives, the old session is marked expired and the new login is accepted. The next request from the old session is redirected to the expiration URL.

To reject new logins, change maxSessionsPreventsLogin to true. When choosing the rejection policy, configure authentication failure handling to clearly communicate the reason. Depending on the login mechanism, exceptions from concurrent-session control may pass through AuthenticationFailureHandler or the corresponding filter's error handler. Verify actual behavior and message contents in your application.

DSL methods may vary slightly across Spring Security versions. Use the API of your project's dependency version and avoid mixing examples from older generations with modern configurations.

## 5. Why the default SessionRegistry is insufficient for multiple instances

Spring Security's default SessionRegistry typically stores session information in process memory. In a single-node application, this may work well. However, in a multi-instance cluster:

- A user logs in on node A; A's registry records the session.
- The user logs in again on node B; B's registry may not see A's session.
- Both nodes allow the login because each registry thinks the session count is below the limit.
- The total number of sessions across the cluster exceeds maximumSessions.

Sticky sessions at the load balancer do not completely solve the problem. Nodes can restart, fail over, or rebalance request distribution. Session control data must be shared through a repository.

With Spring Session, use SpringSessionBackedSessionRegistry to query sessions from FindByIndexNameSessionRepository:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;
import org.springframework.security.core.session.SessionRegistry;

@Configuration
public class ConcurrentSessionConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }
}
~~~

This bean replaces the local SessionRegistry with a registry reading data from the Spring Session repository. The injected repository must support looking up sessions by principal. Do not use a repository that only supports ID lookup if it lacks the index API required by the registry.

## 6. Requirements for SpringSessionBackedSessionRegistry to work

SpringSessionBackedSessionRegistry relies on FindByIndexNameSessionRepository. It needs to know each session's principal name to find all sessions belonging to a user.

Requirements to guarantee:

- The actual repository implements FindByIndexNameSessionRepository.
- Sessions are indexed by principal name after the user authenticates.
- All nodes use the same repository, namespace, database, and index configuration.
- The principal name is stable across logins and across nodes.
- Compatible versions of Spring Session and Spring Security.

With Redis, use a repository/index resolver that supports principal lookups; in some configurations you must enable the indexed session repository rather than a non-indexed repository. With JDBC, verify the implementation in use supports principal lookup and the schema contains the corresponding index data.

If the application uses a custom principal, define the rule for extracting the principal name. Two nodes must not use two different representations—for example, node A indexing by lowercase username while node B indexes by email. If they differ, the registry may treat the same person as two principals and fail to enforce the limit accurately.

### 6.1. Checking the principal index

One way to check via the repository API:

~~~java
Map<String, ? extends Session> sessions =
    repository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName
    );
~~~

The result should contain active sessions associated with that principal name. If it is always empty despite the user being logged in, check how the repository determines the principal, the SecurityContext attribute, and the index configuration. Do not manually write raw indexes using Redis commands or SQL if the repository already provides a management API.

## 7. Which old session is chosen to expire?

When the policy allows a new login, Spring Security must select one or more existing sessions to bring the total back to the limit. The concurrent session strategy typically relies on SessionInformation's last request timestamp.

For example, a user has three sessions while the limit is two:

| Session | Last access | Illustrative outcome |
|---|---|---|
| Office PC | 08:10 | May be chosen to expire first |
| Phone | 09:45 | Kept |
| Personal PC | 10:20 | Kept |

This is an example of the least-recently-used principle; exact outcomes depend on when the registry records updates and processing order. Do not treat this order as a business contract for deciding which device must be kept if the application has device-priority requirements.

If special policies are required—such as always keeping a trusted device or prioritizing administrative sessions—design a dedicated strategy based on explicitly managed metadata. Do not infer devices from user-agent or IP and directly mutate SessionRegistry state.

## 8. ConcurrentSessionFilter and the expired session experience

ConcurrentSessionFilter checks the current session against SessionRegistry on every request. If SessionInformation indicates the session has expired, the filter:

1. Performs logout for the current request.
2. Invalidates the session using the appropriate mechanism.
3. Invokes SessionInformationExpiredStrategy to produce the response.

For traditional web applications, expiredUrl("/login?expired") can be used. For REST APIs, use a strategy returning JSON and an appropriate status—such as error code SESSION_EXPIRED_BY_CONCURRENT_LOGIN—instead of an HTML redirect.

Clients should handle the expired state by clearing local session IDs/cookies per the response and directing the user back to the login flow. Do not keep retrying requests with the old session ID.

### 8.1. Old sessions are not always deleted immediately

The "expire old session" policy typically marks a session expired for the filter to process on the next request. This differs from deleting all session keys or rows immediately at the moment of the new login. Data may remain in the repository briefly, yet requests passing through the filter chain must be rejected due to the expired state.

For clients that never send another request, the old session may remain until timeout or cleanup. This is why you should configure a reasonable idle timeout and an appropriate session revocation mechanism.

## 9. Handling concurrent logins and race conditions

maximumSessions controls new authentications, yet two nearly simultaneous logins may both read state before the other's new session is written/indexed. In high-load systems, checking and then writing is not inherently an atomic operation across the cluster.

Example with a limit of one:

1. Node A authenticates the user and checks the registry, seeing no sessions.
2. Node B almost simultaneously authenticates the same user and also sees no sessions.
3. Both proceed to create a session.
4. Two sessions are saved to the repository.

The result can temporarily exceed the limit if the operation is not atomically coordinated. SpringSessionBackedSessionRegistry provides a session-store-backed registry, but you should not assume it turns the entire authentication process into a distributed atomic transaction.

If the limit is a strict requirement, evaluate additional synchronization mechanisms at the application or store layer:

- Per-principal distributed lock with a short hold time and explicit timeout handling.
- A central session management service with an atomic check-and-register operation.
- Constraints/records managing session slots in the business database if the model fits.
- Bounded retries after re-reading state, avoiding holding locks too long.

Additional designs must avoid deadlocks and handle node crashes while holding locks. Do not lock the entire Redis instance or database for every login.

## 10. Logout, timeout, and the registry

SessionRegistry must reflect the actual lifecycle of sessions:

- Successful login: the new session is registered or appears in the repository/index.
- Logout: the session is invalidated and no longer considered active.
- Idle timeout reached: the repository rejects the session and cleans up data per the storage mechanism.
- Concurrent-session expiration: the session is marked expired and handled by ConcurrentSessionFilter when the next request arrives.
- Account locked or permissions revoked: the application may need to proactively delete all sessions by principal.

With SpringSessionBackedSessionRegistry, data comes from the shared repository; do not rely on a single JVM's local listener as the sole source. Logout and expiration tests must verify that other nodes also see the updated state.

If "log out of all devices" is required, query sessions by principal and delete/invalidate each session via supported APIs. Do not only clear the session ID in the current browser.

## 11. Combining maximumSessions with other session policies

Concurrent session control is part of session management. It needs to coordinate with:

| Component | Relationship to maximumSessions |
|---|---|
| SessionCreationPolicy | Decides whether to use/create an HttpSession to store authentication |
| Session fixation protection | Changes the session ID after authentication; registry must track the new ID |
| SecurityContextRepository | Stores Authentication so subsequent requests are recognized |
| SessionRegistry | Lists and marks sessions by principal |
| ConcurrentSessionFilter | Detects sessions marked as expired |
| Spring Session repository | Stores shared sessions so all nodes can look them up |
| Logout handler | Invalidates the session and clears context |

For stateful applications using Spring Session, SessionCreationPolicy.IF_REQUIRED is typically more appropriate than STATELESS. If configured as STATELESS, Spring Security does not use HttpSession to maintain SecurityContext and session-based concurrent-session control will not function as expected.

Do not disable session fixation protection when adding maximumSessions. After login, the ID may be rotated; tests must use the new cookie/ID so subsequent requests are recognized.

## 12. Full configuration example for multiple instances

The following example combines a shared registry and a one-session limit:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration
public class SessionSecurityConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            SessionRegistry sessionRegistry) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/session-expired").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(form -> form.permitAll())
            .sessionManagement(session -> session
                .maximumSessions(1)
                .maxSessionsPreventsLogin(false)
                .expiredUrl("/session-expired")
                .sessionRegistry(sessionRegistry)
            );

        return http.build();
    }
}
~~~

To use this example:

1. Configure Spring Session Redis or JDBC for the Servlet application.
2. Ensure the created repository supports FindByIndexNameSessionRepository.
3. Configure principal indexing so it works for the actual Authentication.
4. Ensure all nodes share the same store and the same security configuration.
5. Confirm custom authentication flows also pass through the concurrent-session strategy or integrate equivalently.

Do not merely declare the registry bean and forget to configure the indexed repository. Without a principal index, the registry may not find existing sessions and the limit will not be enforced properly.

## 13. Customizing responses when login is rejected or a session expires

The two policies produce two different kinds of outcomes:

| Situation | Handling point | Suggested experience |
|---|---|---|
| New login rejected because limit reached | Authentication failure handling | Inform user the session limit is reached; guide them to log out another device |
| Old session marked expired | ConcurrentSessionFilter and expired strategy | Inform user the session ended due to a new login |

Do not use the exact same message for both cases if users need to know what action to take next. For REST APIs, define stable error codes and do not expose sensitive information about other devices. For web UIs, the redirect URL must permit public access to avoid redirect loops.

If using expiredUrl, verify that URL does not require authentication; otherwise requests from expired sessions may enter a redirect loop. For SPAs, use a custom SessionInformationExpiredStrategy to return JSON.

## 14. Testing maximumSessions

Tests must run through the authentication filter and a real session repository. Calling methods directly on SessionRegistry alone does not validate the entire flow.

Basic matrix for maximumSessions(1):

| Scenario | Configuration | Expected outcome |
|---|---|---|
| First login | Both policies | Succeeds, session created |
| Second login, prevent new | maxSessionsPreventsLogin(true) | Second fails; first session still usable |
| Second login, expire old | maxSessionsPreventsLogin(false) | Second succeeds; next request of first session is rejected |
| Log out first session | Any policy | Session slot is freed per repository |
| Log in again after logout | Any policy | Succeeds if no sessions remain over limit |
| Two nodes | Spring Session-backed registry | Node B sees session created by node A |
| Different principals | Limit of one | Each principal can hold one session independently |
| Two concurrent logins | Multiple nodes | Observe and evaluate race conditions |
| Idle timeout expires | Repository with TTL/cleanup | Expired session does not count as an active session |
| Session fixation | changeSessionId enabled | Registry recognizes post-authentication ID |

### 14.1. Testing example with MockMvc

The example below illustrates testing the reject-new-login policy. Endpoints, statuses, and authentication setup must match the application's test configuration:

~~~java
MvcResult firstLogin = mockMvc.perform(formLogin()
        .user("alice")
        .password("password"))
    .andExpect(authenticated())
    .andReturn();

mockMvc.perform(formLogin()
        .user("alice")
        .password("password"))
    .andExpect(unauthenticated());

MockHttpSession firstSession =
    (MockHttpSession) firstLogin.getRequest().getSession(false);

mockMvc.perform(get("/profile").session(firstSession))
    .andExpect(authenticated());
~~~

With the expire-old-session policy, tests must retain the first session, log in a second time, then send a request using the first session and verify it gets redirected or receives an expired response. With real Spring Session, use Redis/JDBC integration tests and two application contexts/instances to prove the registry is shared.

## 15. Diagnosing when maximumSessions does not work

When users can log in multiple times beyond the limit, check in order:

1. Does SecurityFilterChain configure maximumSessions on the right request chain?
2. Does the authentication flow pass through the concurrent session strategy?
3. Is the SessionRegistry bean actually SpringSessionBackedSessionRegistry?
4. Does the repository implement FindByIndexNameSessionRepository?
5. Is the principal name indexed and identical in value across all nodes?
6. Is the new session saved and indexed before the next login?
7. Is ConcurrentSessionFilter installed in the filter chain and running for old requests?
8. Does session fixation or custom logout cause the registry to see a different ID than the actual one?
9. Do all nodes share the same Redis/database, namespace, and schema?
10. Is there a race condition caused by two concurrent logins?

Do not conclude a bug solely from the row/key count of sessions in Redis/JDBC. A session may already be marked expired while not yet physically deleted; verify status via repository/registry APIs and request behavior through the filter.

## 16. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Logins exceed limit across multiple nodes | Local-memory SessionRegistry | Use SpringSessionBackedSessionRegistry |
| Registry always returns an empty list | Repository lacks principal index or principal mapping is wrong | Use an indexed repository and verify index |
| Old session is not kicked out | ConcurrentSessionFilter not running or flow bypasses strategy | Check filter chain and custom authentication |
| New login unexpectedly rejected | maxSessionsPreventsLogin(true) or stale sessions remain | Verify policy and repository state |
| Old session only logs out on next request | Mark-expired then filter-handled behavior | Normal flow; customize expired strategy if needed |
| Still cannot log in after logout | Old session not invalidated or index not updated | Check logout handler and repository |
| One principal treated as two users | Nodes index principal with different rules | Standardize principal name/index resolver |
| Limit exceeded during concurrent logins | Non-atomic check-and-register | Add atomic coordination if strictly required |
| Expired URL causes redirect loop | Expired endpoint requires authentication | Permit public access to the expired endpoint |
| Tests pass with mocks but fail in prod | Mocks do not simulate index, Redis/JDBC, and multi-node | Use integration tests with a real store |

## 17. Implementation principles

- Clearly choose maximumSessions(n) and decide whether to keep the old session or reject the new one.
- Use maxSessionsPreventsLogin(true) to reject new logins; use false to accept new logins and mark old sessions expired.
- Use SpringSessionBackedSessionRegistry when session control is needed across multiple instances.
- Ensure the repository implements FindByIndexNameSessionRepository and principal indexing works.
- Synchronize principal names, session repository, namespaces, and security configuration across all nodes.
- Understand that ConcurrentSessionFilter handles expired sessions on the next request; marking expired does not mean immediate physical deletion.
- Coordinate maximumSessions with session creation policy, fixation protection, SecurityContextRepository, and logout.
- Customize clear failure/expired responses for web or REST APIs.
- Test both policies, node switching, logout, timeout, session fixation, and two concurrent logins.
- If the limit is a strict constraint under concurrent load, evaluate additional atomic coordination mechanisms.

maximumSessions sets the session count policy per principal; maxSessionsPreventsLogin decides whether the new session is rejected or the old session is expired. In a Spring Session cluster, SpringSessionBackedSessionRegistry and a principal-indexed repository let nodes share visibility into a user's sessions. When configured consistently and tested across multiple instances, applications can enforce login limits reliably and notify devices that are rejected or have their sessions terminated.
