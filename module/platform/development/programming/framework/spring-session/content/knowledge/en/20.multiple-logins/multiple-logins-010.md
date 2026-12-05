# SpringSessionBackedReactiveSessionRegistry and Version Capabilities

In Spring WebFlux applications, Spring Security can limit the number of concurrent login sessions per user. To enforce this limit across multiple instances, the registry tracking sessions must read state from a shared store. `SpringSessionBackedReactiveSessionRegistry` connects Spring Security reactive concurrent session control with session data managed by Spring Session, rather than keeping the session list only in a single node's memory.

This capability depends on versions. `SpringSessionBackedReactiveSessionRegistry` and `ReactiveFindByIndexNameSessionRepository` were introduced in Spring Session 3.3.0; Spring Security's `ReactiveSessionRegistry` and reactive concurrent session control became available in Spring Security 6.3. Older projects can still use WebSession and reactive Redis normally, yet lack this indexed/registry API set. Verify your running Spring Boot, Spring Security, and Spring Session version alignment before applying the configuration.

## 1. Why is a shared registry needed?

Spring Security needs to know how many sessions a user currently holds to enforce policies such as a maximum of one or two login sessions. `ReactiveSessionRegistry` is the abstraction for storing and querying information about authenticated sessions. Key operations include:

- `getAllSessions(principal)`: retrieve sessions for a principal.
- `getSessionInformation(sessionId)`: retrieve information for one session.
- `saveSessionInformation(information)`: save session information after authentication.
- `updateLastAccessTime(sessionId)`: update last access timestamp.
- `removeSessionInformation(sessionId)`: remove session information from the registry.

Spring Security provides `InMemoryReactiveSessionRegistry`. This registry suits single-instance applications or simple test environments, yet its state resides in process memory. If a cluster has two instances A and B, each node has its own registry, and A does not necessarily know about sessions registered at B. When users log in across multiple nodes, session limits may be enforced inconsistently.

`SpringSessionBackedReactiveSessionRegistry` retrieves information from the Spring Session repository. If instances use the same reactive repository and the same principal index, each node can query sessions created by other nodes. In common Redis configurations, that repository is `ReactiveRedisIndexedSessionRepository`. This is the foundation for enforcing concurrent session control in clustered environments.

```mermaid
flowchart TD
    C1[Client logs in via node A] --> A[WebFlux instance A]
    C2[Client logs in via node B] --> B[WebFlux instance B]
    A --> SA[Spring Security reactive]
    B --> SB[Spring Security reactive]
    SA --> RA[SpringSessionBackedReactiveSessionRegistry]
    SB --> RB[SpringSessionBackedReactiveSessionRegistry]
    RA --> R[(Shared Reactive Session Repository)]
    RB --> R
    R --> I[(Principal session index)]
```

The registry does not create a new datastore. It uses the repository and index provided by Spring Session. Therefore, the quality of the principal index, configuration consistency, and Redis/JDBC availability directly affect session limiting.

## 2. Version boundaries

Both the Spring Session APIs and Spring Security APIs must be present together:

| Component | Minimum supported version | Role |
|---|---:|---|
| `ReactiveFindByIndexNameSessionRepository` | Spring Session 3.3.0 | Query sessions by index name/value, including principal name |
| `SpringSessionBackedReactiveSessionRegistry` | Spring Session 3.3.0 | `ReactiveSessionRegistry` adapter backed by Spring Session |
| `ReactiveSessionRegistry` | Spring Security 6.3 | Registry contract for reactive concurrent session control |
| Reactive concurrent session DSL | Spring Security 6.3 | Configure session limits and handling when exceeded |

Spring Session 3.2.x and earlier may provide `ReactiveSessionRepository` and `ReactiveRedisSessionRepository`, yet lack `ReactiveFindByIndexNameSessionRepository` or `SpringSessionBackedReactiveSessionRegistry`. Spring Security 6.2.x and earlier lack the corresponding reactive registry/concurrent session control.

Spring Boot 3.3 is the common baseline bringing Spring Session 3.3 and Spring Security 6.3 into managed dependencies. For newer Boot lines, let the BOM manage compatible versions across Spring Framework, Spring Security, Spring Session, and Spring Data Redis. Do not upgrade a single Spring Session JAR in isolation within an older Boot application while ignoring related dependencies.

If the build reports missing `SpringSessionBackedReactiveSessionRegistry`, `ReactiveFindByIndexNameSessionRepository`, or `ReactiveSessionRegistry`, check the actual resolved dependencies first. This may be a version alignment issue rather than a wrong package or missing import.

## 3. Distinguishing the reactive registry from the Servlet registry

Spring Session has two separate concurrent session control integrations for the two application models:

| Purpose | WebFlux reactive | Blocking Servlet |
|---|---|---|
| Registry | `SpringSessionBackedReactiveSessionRegistry` | `SpringSessionBackedSessionRegistry` |
| Spring Security contract | `ReactiveSessionRegistry` | `SessionRegistry` |
| Index repository | `ReactiveFindByIndexNameSessionRepository` | `FindByIndexNameSessionRepository` |
| Session repository | `ReactiveSessionRepository` | `SessionRepository` |
| Session API | `WebSession` | `HttpSession` |
| Processing model | `Mono`/`Flux` | Synchronous |

Do not use the synchronous `SpringSessionBackedSessionRegistry` in WebFlux and call `block()` to make it reactive. Nor should you use `SpringSessionBackedReactiveSessionRegistry` for Servlet's `HttpSession`/`SessionRegistry`. Choose the right variant for your application stack.

## 4. Dependencies and version alignment

With Spring Boot dependency management, declare the needed starters and let the BOM select compatible versions:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-data-redis-reactive")
    implementation("org.springframework.session:spring-session-data-redis")
}
```

This is an illustrative configuration for WebFlux + reactive Redis. Do not declare individual versions for Spring Session modules when the Boot BOM already manages them. After building, inspect the actual runtime dependencies:

```bash
./gradlew dependencyInsight \
  --dependency spring-session-data-redis \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-security-web \
  --configuration runtimeClasspath
```

If using Maven, inspect `mvn dependency:tree` for the corresponding group/artifact coordinates. Checking `runtimeClasspath` matters more than just reading versions in the build file because dependency mediation or plugins may select a different version.

## 5. Requirement for a repository with a principal index

The constructor of `SpringSessionBackedReactiveSessionRegistry` takes two dependencies:

```java
SpringSessionBackedReactiveSessionRegistry(
        ReactiveSessionRepository<S> sessionRepository,
        ReactiveFindByIndexNameSessionRepository<S> indexedSessionRepository)
```

The first repository finds sessions by ID and performs lifecycle operations. The second repository looks up sessions belonging to a principal. Having only `ReactiveSessionRepository` is insufficient because it does not provide per-user queries.

In Spring Session Redis 3.3 and later, `ReactiveRedisIndexedSessionRepository` implements both interfaces. It can be configured via `@EnableRedisIndexedWebSession`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisIndexedWebSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisIndexedWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
```

The application needs a reactive Redis connection factory and compatible dependencies. Namespace, timeout, serializer, and Redis settings must match across every instance in the same cluster. If using another reactive repository, that implementation must also provide principal indexing capabilities.

## 6. Declaring SpringSessionBackedReactiveSessionRegistry

Register the registry as a bean for Spring Security to use:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.Session;
import org.springframework.session.ReactiveFindByIndexNameSessionRepository;
import org.springframework.session.ReactiveSessionRepository;
import org.springframework.session.security.SpringSessionBackedReactiveSessionRegistry;

@Configuration(proxyBeanMethods = false)
public class ReactiveSessionRegistryConfiguration {

    @Bean
    public <S extends Session> SpringSessionBackedReactiveSessionRegistry<S>
            springSessionBackedReactiveSessionRegistry(
                    ReactiveSessionRepository<S> sessionRepository,
                    ReactiveFindByIndexNameSessionRepository<S> indexedSessionRepository) {
        return new SpringSessionBackedReactiveSessionRegistry<>(
                sessionRepository, indexedSessionRepository);
    }
}
```

Both constructor parameters are required. `sessionRepository` supports ID-based session access; `indexedSessionRepository` supports principal-based lookups. With an indexed Redis setup, the same repository bean typically satisfies both interfaces.

If the application declares custom repositories or has multiple repository beans, verify which bean is injected into the registry. Avoid accidentally wiring the registry to a local repository while `WebSessionManager` uses a different Redis repository. A registry pointing to the wrong repository may fail to see actual request sessions.

## 7. Wiring the registry into Spring Security WebFlux

Spring Security reactive configures concurrent session control via `ServerHttpSecurity.sessionManagement`. Example limiting each user to one session and specifying the Spring Session-backed registry:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.session.ReactiveSessionRegistry;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.authentication.SessionLimit;

@Configuration(proxyBeanMethods = false)
public class SecurityConfiguration {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http,
            ReactiveSessionRegistry sessionRegistry) {

        return http
                .authorizeExchange(exchanges -> exchanges
                        .anyExchange().authenticated())
                .formLogin(Customizer.withDefaults())
                .sessionManagement(sessions -> sessions
                        .concurrentSessions(concurrency -> concurrency
                                .maximumSessions(SessionLimit.of(1))
                                .sessionRegistry(sessionRegistry)))
                .build();
    }
}
```

This snippet demonstrates configuration using Spring Security 6.3+ APIs. If the project uses a different Security version, check the DSL and imports against that exact version's Javadoc. You can supply the registry via a `ReactiveSessionRegistry` bean or specify it directly via `sessionRegistry(...)` in the DSL.

When concurrent session control is enabled, Spring Security tracks successful authentications and registers session information. With default configuration, Spring Security integrates into authentication mechanisms such as form login, OAuth 2.0 login, and HTTP Basic. If the application configures a custom `ServerAuthenticationSuccessHandler`, pay attention to how handlers are registered so you do not accidentally replace the session-control and registration handlers added by the DSL.

## 8. Policies when exceeding the maximum sessions

By default, Spring Security permits unlimited sessions if `maximumSessions` is not configured. When a limit is set, such as `SessionLimit.of(1)`, a new login is compared against the principal's known sessions.

When session count exceeds the limit, the default behavior expires the least recently used session until within the limit. You can select another policy, such as rejecting the new login to preserve active sessions. Spring Security provides corresponding handlers and lets you implement a custom `ServerMaximumSessionsExceededHandler` as needed.

| Policy | Behavior | Suitable use case |
|---|---|---|
| Invalidate least recently used session | Allows new login and expires old session | Prioritize newly logged-in device; accept old device getting logged out |
| Prevent new login | Keeps existing sessions and rejects login exceeding limit | Prioritize not disrupting current session |
| Custom handler | Applies custom rules such as notifications, device tiering, or risk checks | Specific business requirements |

Do not confuse expiring a session with revoking a session at an external Identity Provider. Spring Security concurrent session control manages the application's session; if logging out sessions at an OAuth2/OIDC provider is also required, implement an additional workflow calling the provider's appropriate endpoint/revocation API.

## 9. Limiting sessions per Authentication

`SessionLimit` can be provided as a function taking `Authentication` and returning `Mono<Integer>`. This allows the application to enforce different limits by authority or account type:

```java
private SessionLimit sessionLimit() {
    return authentication -> {
        boolean unlimited = authentication.getAuthorities().stream()
                .anyMatch(authority -> authority.getAuthority()
                        .equals("ROLE_UNLIMITED_SESSIONS"));
        if (unlimited) {
            return Mono.empty();
        }

        boolean admin = authentication.getAuthorities().stream()
                .anyMatch(authority -> authority.getAuthority()
                        .equals("ROLE_ADMIN"));
        return Mono.just(admin ? 2 : 1);
    };
}
```

In this API, `Mono.empty()` indicates unlimited; `Mono.just(2)` allows two sessions; `Mono.just(1)` allows one session. Authorities must come from the authenticated `Authentication`, never from client-supplied roles or flags.

Wire the policy into the DSL:

```java
.sessionManagement(sessions -> sessions
        .concurrentSessions(concurrency -> concurrency
                .maximumSessions(sessionLimit())
                .sessionRegistry(sessionRegistry)))
```

Do not grant unlimited sessions to a broad user group merely to avoid logout support tickets. Define policies based on risk, account type, and device needs; document the rationale and test all limit branches.

## 10. Principal must match between Authentication and index

`SpringSessionBackedReactiveSessionRegistry` must translate the principal received from Spring Security into a string matching the value indexed by Spring Session. Therefore, principal representation must be consistent.

`ReactiveFindByIndexNameSessionRepository` provides:

```java
Mono<Map<String, S>> findByPrincipalName(String principalName);
```

This method is a shortcut for `findByIndexNameAndIndexValue` with `PRINCIPAL_NAME_INDEX_NAME`. Spring Session does not know every authentication mechanism of the application; ensuring the index is populated is the responsibility of the application and `IndexResolver`.

With standard Spring Security configuration, `PrincipalNameIndexResolver` can read the principal from the `SecurityContext` stored in the session. With custom authentication or different context storage, verify that the resolver extracts the principal name. You can set the index attribute explicitly after authentication:

```java
session.getAttributes().put(
        ReactiveFindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        authentication.getName()
);
```

This snippet illustrates populating the principal index in the session; its execution point must be inside a trusted authentication flow and before the session is saved. Never accept index values from a request body or self-declared client headers.

If `Authentication.getName()` returns `alice@example.com` while the index stores `alice`, the registry may fail to find sessions even though the session exists. Normalize principal names consistently, paying attention to case sensitivity and username changes. If usernames can change, establish an index migration or session revocation policy to avoid orphaned sessions.

## 11. What does the registry store and where does it retrieve info?

`SpringSessionBackedReactiveSessionRegistry` implements `ReactiveSessionRegistry` and queries session data from Spring Session instead of holding the full list in a local map. Its APIs return reactive types:

| API | Return type | Meaning |
|---|---|---|
| `getAllSessions(principal)` | `Flux<ReactiveSessionInformation>` | Sessions of the principal |
| `getSessionInformation(sessionId)` | `Mono<ReactiveSessionInformation>` | Information for one session |
| `saveSessionInformation(information)` | `Mono<Void>` | Save registry information |
| `updateLastAccessTime(sessionId)` | `Mono<ReactiveSessionInformation>` | Update last access timestamp |
| `removeSessionInformation(sessionId)` | `Mono<ReactiveSessionInformation>` | Remove registry information |

The registry relies on the repository to find sessions; hence it shares state with other instances using the same store. Do not add a static map or local cache to manage a parallel session list yourself, because state sources can drift out of sync.

## 12. Proactively revoking a user's sessions

In addition to login-time limits, the application may need to revoke all sessions on password change, account lock, or when a user requests logging out all devices. Spring Security allows combining `ReactiveSessionRegistry` with `WebSessionStore`:

```java
public Mono<Void> invalidateSessions(String username) {
    return reactiveSessionRegistry.getAllSessions(username)
            .flatMap(information ->
                    information.invalidate().thenReturn(information))
            .flatMap(information ->
                    webSessionStore.removeSession(information.getSessionId()))
            .then();
}
```

This is a reactive flow: retrieve session information entries, invalidate each session, remove the session from `WebSessionStore`, and complete. Bean names and types must match the application's Spring Security/WebFlux versions.

Revocation endpoints must verify caller authorization. Regular users may only revoke their own sessions; administrators may have permission to revoke others' sessions per policy. Audit the reason and outcome without logging plaintext session IDs or cookies.

For sensitive actions like password changes, combine revocation with a credential/session version or account status checked on subsequent requests. An in-flight request may have already restored the session before revocation completes; the repository registry does not automatically abort every already-executing request.

## 13. Custom AuthenticationSuccessHandler can disable concurrent control

Reactive concurrent session control is attached to the authentication filter's success handlers. Spring Security adds the limit-checking handler and the session-registration handler to the default handler list.

If you directly configure a new `ServerAuthenticationSuccessHandler` on form login or an authentication filter, the application may replace the default handler list and accidentally bypass concurrent session control. When extra post-login logic is needed, use APIs that append handlers to the existing list, or explicitly compose the session check/registration handlers.

After customizing a success handler, test that:

- First login creates and registers session information.
- Login exceeding the limit triggers the proper exceeded handler.
- Custom redirect/response still runs.
- Subsequent requests restore `WebSession` and `Authentication`.

Do not blame the registry when the real issue is that a custom success handler never invoked the session registration logic.

## 14. Difference between session count and device count

Concurrent session control counts `WebSession`s bound to the principal, not physical devices directly. Two tabs in the same browser profile typically share the same cookie and therefore share one `WebSession`. A different browser profile, different browser, or different device typically creates a separate session.

If the business requires a device list, the session registry only provides the foundation for finding sessions. The application needs to store minimal device metadata such as a user-defined label, login time, client type, or sanitized identifying info. Do not treat User-Agent as a definitive device identifier and do not store excessive fingerprints.

Do not store sensitive device details or secrets in the principal index. The index should hold stable lookup keys; device display data can live in separate attributes governed by retention and access policies.

## 15. Concurrency and guarantee limits

A shared registry lets nodes query the same data, yet you should not assume the entire "count sessions then create new session" workflow is a single atomic transaction. Two concurrent logins may both check the session count before the other is fully written. Exact behavior depends on the Spring Security version, repository, timing of authentication success handlers, and backend.

If the session limit is a strict security rule, test race conditions with multiple concurrent login requests across different instances. Verify final session counts, exceeded handlers, expired sessions, and registry state. If harder guarantees are needed, a dedicated per-principal coordination/atomic admission mechanism may be required, designed alongside the session lifecycle while avoiding distributed locks lacking timeouts or recovery mechanisms.

`ReactiveSessionRegistry` also does not revoke sessions at external Identity Providers. With OAuth2 Login, expiring the application's `WebSession` does not automatically terminate the session at the identity provider. If federated logout is needed, implement an additional `ServerMaximumSessionsExceededHandler` or logout flow integrated with the provider.

## 16. Testing across versions and multiple instances

Tests must verify both compile-time APIs and runtime behavior:

| Scenario | How to test | What to verify |
|---|---|---|
| Older version | Build with Spring Session 3.2.x/Security 6.2.x | New reactive registry APIs absent; config must not reference new classes |
| Supported version | Build with compatible Spring Session 3.3+ and Security 6.3+ | Can construct registry and configure concurrent sessions |
| Principal index | Log in a user and call `findByPrincipalName` | Index returns the right session ID |
| One-session limit | Log in same user from two clients | Old session expires or new login is blocked per handler |
| Role-based limit | Use two Authentications with different authorities | Each principal receives the right `SessionLimit` |
| Two instances | First login via A, next login via B | B sees A's session and enforces limit |
| Custom success handler | Add custom handler | Both limit check and session registration still execute |
| Manual revocation | Call logout-all-sessions endpoint | WebSessions are invalidated and cannot be restored |
| Principal rename | Change username or representation | Index and registry do not leave unqueryable sessions |
| Concurrent logins | Send multiple auth requests for same principal | Observe races and confirm final policy |
| Redis unavailable | Disconnect Redis during check/login | Infrastructure error handled explicitly, not treated as zero sessions |
| OAuth2 IdP session | Exceed application limit | Confirm whether IdP logout is performed per design |

For HTTP tests, use `WebTestClient` to log in, keep cookies from the response, and send subsequent requests. Use a test Redis matching production configuration and two application contexts/instances pointing to the same namespace. Use `StepVerifier` when testing reactive registry publishers or reactive services.

Do not test only one node and one login. Cross-node testing is the most important evidence proving the registry reads the shared store rather than local state. Do not use a mocked `ReactiveSessionRegistry` to conclude that Redis indexing or failover works.

## 17. Diagnosing common errors

| Symptom | Possible cause | What to check |
|---|---|---|
| `SpringSessionBackedReactiveSessionRegistry` not found | Spring Session below 3.3 or dependency overridden | Check dependency tree/BOM and runtime version |
| `ReactiveSessionRegistry` not found | Spring Security below 6.3 | Upgrade along compatible Boot line |
| Cannot inject indexed repository | Using `@EnableRedisWebSession` or basic repository | Use indexed repository supporting `ReactiveFindByIndexNameSessionRepository` |
| Multi-node logins exceed limit | Using `InMemoryReactiveSessionRegistry` or different repository/namespace | Confirm registry bean, Redis endpoint, and namespace |
| Principal lookup returns empty | Index not populated or principal name mismatch | Check `IndexResolver`, `Authentication.getName()`, and session attributes |
| Second login is unchecked | Custom success handler replaced default handlers | Check handler registration in authentication filter |
| Single browser with multiple tabs counts as multiple sessions | Client or cookie config creates multiple session IDs | Check cookie path/domain and session creation flow |
| Old session remains accessible after exceeding limit | Session not yet invalidated/expired or request started earlier | Check repository and exceeded handler; test in-flight requests |
| App logout leaves IdP session intact | Registry only manages application WebSessions | Add IdP logout/revocation if needed |
| Unstable behavior during concurrent logins | Race between registry query and session registration | Run concurrent login tests and evaluate admission mechanism |

When investigating, record Spring Boot, Spring Session, Spring Security versions, repository type, principal index resolver, instance, namespace, and correlation ID. Never log plaintext cookies or session IDs.

## 18. Implementation checklist

- [ ] Spring Session 3.3.0 or later.
- [ ] Spring Security 6.3 or later and compatible with the running Spring Boot version.
- [ ] Using WebFlux and reactive Redis repository or a compatible reactive repository.
- [ ] Repository implements both `ReactiveSessionRepository` and `ReactiveFindByIndexNameSessionRepository`.
- [ ] Principal index is populated from the authenticated identity.
- [ ] `SpringSessionBackedReactiveSessionRegistry` receives both repository interfaces.
- [ ] `SecurityWebFilterChain` configures `maximumSessions` and this registry.
- [ ] Exceeded handler matches product policy.
- [ ] Custom authentication success handlers do not accidentally skip session check/registration.
- [ ] Every instance uses the same repository, namespace, serializer, and resolver.
- [ ] Tested cross-node login, concurrent login, logout all sessions, and Redis outage.
- [ ] Dedicated policy for Identity Provider sessions if using OAuth2/OIDC.

## 19. Version reference documentation

- [Spring Session – Common Configurations: ReactiveSessionRegistry integration](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [SpringSessionBackedReactiveSessionRegistry – Spring Session 3.4 API](https://docs.spring.io/spring-session/reference/3.4/api/java/org/springframework/session/security/SpringSessionBackedReactiveSessionRegistry.html)
- [ReactiveFindByIndexNameSessionRepository – Spring Session 3.4 API](https://docs.spring.io/spring-session/docs/3.4.6/api/org/springframework/session/ReactiveFindByIndexNameSessionRepository.html)
- [Spring Security – Reactive Concurrent Sessions Control](https://docs.spring.io/spring-security/reference/reactive/authentication/concurrent-sessions-control.html)
- [ReactiveSessionRegistry – Spring Security 6.3 API](https://docs.spring.io/spring-security/site/docs/6.3.x/api/org/springframework/security/core/session/ReactiveSessionRegistry.html)

`SpringSessionBackedReactiveSessionRegistry` connects reactive concurrent session control with shared session data, allowing Spring Security to see sessions created on different instances. To use this feature, a project needs Spring Session 3.3.0 or later, Spring Security 6.3 or later, a repository with principal indexing, and appropriate `SecurityWebFilterChain` configuration. The registry is the lookup foundation; limit policies, exceeded-session handling, principal indexing, concurrent login races, and Identity Provider logout still require design and testing per application requirements.
