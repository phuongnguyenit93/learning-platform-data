# Distinguishing WebFlux Configuration from Servlet SessionRepositoryFilter

Spring Session supports session persistence for two distinct Spring web models: Servlet and reactive WebFlux. Both can use a shared data store such as Redis, but how they integrate into the request pipeline differs. Servlet applications use `HttpSession` and `SessionRepositoryFilter`; WebFlux applications use `WebSession`, `WebSessionManager`, and a reactive repository. Choosing the wrong mechanism can keep filters from running, prevent sessions from being saved, block requests, or fail to restore login state.

The first step is determining which web stack the application actually runs. Adding `spring-boot-starter-webflux` to a build does not automatically turn a Spring MVC application into a reactive one. If both Servlet and WebFlux starters are present, Spring Boot normally selects Spring MVC by default. In that case, `SessionRepositoryFilter` remains the right session integration component. Understand the runtime application type before choosing annotations, repositories, filters, and security configuration.

## 1. Two ways to integrate Spring Session

Spring Session replaces default session storage with a repository shareable across instances. The API surface the application sees depends on the web stack:

| Component | Servlet | WebFlux |
| --- | --- | --- |
| Session API | `HttpSession` | `WebSession` |
| Request context | `HttpServletRequest` / `HttpServletResponse` | `ServerWebExchange` |
| Primary integration component | `SessionRepositoryFilter` | `WebSessionManager` and `WebSessionStore` |
| Repository contract | `SessionRepository` | `ReactiveSessionRepository` |
| Operation model | Blocking/synchronous | Reactive, returning `Mono`/`Flux` |
| Filter chain | Servlet `Filter` and `FilterChain` | `WebFilter` and `WebFilterChain` |
| Spring Security | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Cookie/session ID | Spring Session's `HttpSessionIdResolver` and cookie serializer | `WebSessionIdResolver`, typically `CookieWebSessionIdResolver` |
| HTTP testing | `MockMvc` and Servlet container | `WebTestClient` and reactive server |

The two integrations are not two names for the same filter. `SessionRepositoryFilter` only participates in the Servlet filter chain and wraps `HttpServletRequest`/`HttpServletResponse`. In WebFlux, sessions are retrieved from `ServerWebExchange` and managed by reactive components; there is no Servlet filter chain for `SessionRepositoryFilter` to intercept.

## 2. Which web stack does Spring Boot choose?

Spring Boot determines the web application type from dependencies and runtime configuration. Common cases:

- Only Servlet web starter present: the application normally runs Spring MVC on a Servlet container.
- Only WebFlux starter and an appropriate reactive server present: the application normally runs WebFlux.
- Both `spring-boot-starter-web` and `spring-boot-starter-webflux` present: Boot typically prioritizes Spring MVC. The WebFlux dependency may have been added solely to use `WebClient`.
- Wanting to force reactive execution when multiple dependencies are present: you can set `spring.main.web-application-type=reactive`, but ensure components and the server are actually compatible with the reactive stack.

Example application type configuration:

```yaml
spring:
  main:
    web-application-type: reactive
```

Only set `reactive` when the deployment target is WebFlux. If the application needs Spring MVC, do not force reactive just because a service uses `Mono` or `WebClient`. An MVC application can call `WebClient` while still running on the Servlet stack; a service's return type does not by itself dictate the server type.

When checking at runtime, inspect startup logs, the server type initialized, the corresponding request/handler beans, and the active filter chain. Do not look only at dependencies in `pom.xml` or `build.gradle` to conclude an application is reactive.

## 3. SessionRepositoryFilter belongs to the Servlet stack

In a Servlet application, `SessionRepositoryFilter` is a Servlet `Filter`. The filter reads the session ID from the request via the resolver, looks up the session in `SessionRepository`, and wraps the request and response so downstream components use `HttpSession` as usual. When the response completes, Spring Session saves changes according to repository configuration.

Simplified flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Servlet container]
    B --> C[SessionRepositoryFilter]
    C --> D[Read session ID and call SessionRepository]
    D --> E[Redis or JDBC]
    E --> D
    D --> F[HttpServletRequest wrapper]
    F --> G[Spring Security FilterChainProxy]
    G --> H[DispatcherServlet / Spring MVC]
    H --> I[Controller using HttpSession]
```

This filter must run before Spring Security and any other filter that may call `request.getSession()`. If an earlier filter calls `getSession()` before Spring Session wraps the request, it may create or use the Servlet container's session instead of the session in the shared repository.

Spring Boot and Spring Session can auto-register the filter when appropriate dependencies and configuration are present. Do not register an extra `SessionRepositoryFilter` if auto-configuration already creates one. Two filters managing the same request can cause layered wrappers, inconsistent session IDs, or hard-to-diagnose session state.

## 4. WebFlux uses WebSessionManager and WebSessionStore

In WebFlux, `ServerWebExchange` provides `getSession()` returning `Mono<WebSession>`. `WebSessionManager` is responsible for retrieving or creating a session for the exchange. `WebSessionStore` is the session storage abstraction; Spring Session connects it to `ReactiveSessionRepository` so data is stored in a shared store.

Simplified flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Reactive server]
    B --> C[WebFilter chain]
    C --> D[ServerWebExchange]
    D --> E[WebSessionManager]
    E --> F[WebSessionStore]
    F --> G[ReactiveSessionRepository]
    G --> H[Reactive Redis]
    H --> G
    G --> F
    F --> I[WebSession]
    I --> J[WebFlux handler / controller]
```

Reactive components do not wrap Servlet requests and never create an `HttpSession`. Controllers access the session via `exchange.getSession()` or the corresponding argument resolution mechanism. Operations such as rotating IDs and invalidation return publishers, so they must be composed into the reactive pipeline.

Do not register `SessionRepositoryFilter` for WebFlux. Do not add a Servlet `OncePerRequestFilter` to read `WebSession`. If you need logic before controllers, use a `WebFilter` and work with `ServerWebExchange`.

## 5. Choosing annotations and repositories matching the web stack

Spring Session Data Redis provides configuration for both Servlet and WebFlux. Common annotations have similar names yet serve two different models:

| Configuration | Used for | Corresponding repository/API |
| --- | --- | --- |
| `@EnableRedisHttpSession` | Servlet | Blocking Redis repository for `HttpSession` |
| `@EnableRedisWebSession` | WebFlux | Reactive Redis repository for `WebSession` |

Servlet configuration example:

```java
@Configuration
@EnableRedisHttpSession
class ServletSessionConfiguration {
}
```

WebFlux configuration example:

```java
@Configuration
@EnableRedisWebSession
class ReactiveSessionConfiguration {
}
```

These two examples are stack-specific alternatives, not two annotations to enable together in the same application. Declaring both can cause the application to instantiate repositories, managers, or filters incompatible with the active request model.

With Spring Boot, auto-configuration can automatically pick the mechanism based on web application type and dependencies. Before adding manual annotations, check whether Boot already configured the repository and integration beans. If manual configuration is needed, use the right annotation for the stack and avoid creating duplicate beans.

## 6. Shared Redis configuration but different connections/repositories

Both stacks can share the same Redis server, yet the client API required by each repository differs. The traditional Servlet repository uses Redis connections synchronously/blockingly; the WebFlux repository requires a reactive Redis connection factory and reactive operations.

Example Redis endpoint configuration in Spring Boot 3:

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD}
      timeout: 2s
  session:
    timeout: 30m
    redis:
      namespace: portal:sessions
```

Property prefixes and auto-configuration capabilities depend on the Spring Boot version. In a WebFlux application, verify that a reactive Redis client/connection factory is created. In a Servlet application, the repository must receive a connection factory compatible with the blocking implementation. Never assume an arbitrary `RedisConnectionFactory` substitutes for a reactive factory.

All instances of the same application must align on the Redis endpoint, namespace, serializer, and session timeout. If independent Servlet and WebFlux applications share a Redis server, use separate namespaces unless an explicitly compatible session-sharing design exists. Do not share the same keyspace merely because both call their data "session"; session structures and serialization may differ.

## 7. Differences between Servlet JDBC repository and WebFlux

Traditional Spring Session JDBC implements a blocking repository for Servlet sessions. JDBC drivers perform synchronous I/O; a query typically holds a thread until the database returns results. This fits Servlet request threads, but is not a reactive repository.

WebFlux requires a reactive repository for the session store so the event loop is not blocked. Calling blocking JDBC in a reactive controller can reduce throughput and stall the event loop. Wrapping the call in `Mono.just(...)` does not make it non-blocking because the blocking method already ran before the publisher was constructed.

If a WebFlux application must read from a legacy blocking system, you can isolate the call on an appropriate scheduler such as `Schedulers.boundedElastic()`, yet that merely shifts waiting to a thread pool. It does not turn Spring Session JDBC into a WebFlux session repository. For core sessions, prefer a reactive repository supported by Spring Session.

## 8. Spring Security must also follow the right stack

Servlet and WebFlux have their own security filter chains:

| Servlet | WebFlux |
| --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `FilterChainProxy` | `WebFilterChainProxy` and `WebFilter` |
| `SecurityContextRepository` | `ServerSecurityContextRepository` |
| `HttpSessionSecurityContextRepository` | `WebSessionServerSecurityContextRepository` |
| `HttpSession` | `WebSession` |

In Servlet, Spring Security can store `SecurityContext` in `HttpSession`. In WebFlux, `WebSessionServerSecurityContextRepository` can store the context in `WebSession`. A Servlet security configuration does not automatically become a reactive configuration just by changing controllers to return `Mono`.

WebFlux security example:

```java
@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
            .authorizeExchange(exchange -> exchange
                    .pathMatchers("/public/**", "/login").permitAll()
                    .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
```

Servlet security uses `SecurityFilterChain` accepting `HttpSecurity`. Do not declare both chain types and expect them to manage the same request pipeline. Identify the application context type and choose the right security DSL.

## 9. Cookies and resolvers depend on the stack

Servlet Spring Session typically uses `HttpSessionIdResolver` and `CookieSerializer` to read/write session IDs. WebFlux uses `WebSessionIdResolver`, typically `CookieWebSessionIdResolver`. The two resolvers have different APIs and configuration styles.

In both cases, session cookies should be protected with appropriate `HttpOnly`, `Secure`, and `SameSite` settings. If TLS terminates at a reverse proxy, the application must recognize the right scheme or explicitly configure secure cookies. Only trust forwarded headers rewritten by trusted proxies; do not let arbitrary clients dictate the scheme or host used by the backend.

Do not put session IDs in URLs or logs. Cookies carry only the identifier; session data lives in the repository. If the browser does not send the cookie back, check domain, path, `Secure`, `SameSite`, HTTPS, and proxies before concluding the repository lost data.

## 10. How to spot misconfiguration

The following symptoms typically indicate an application is mixing the two stacks:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `SessionRepositoryFilter` does not appear in a WebFlux app | Expecting a Servlet filter in a reactive pipeline | Check application type and use `WebSession` integration |
| WebFlux controller lacks `HttpServletRequest` | Using Servlet APIs in a reactive controller | Use `ServerWebExchange` and `WebSession` |
| `HttpSession` saves on node A but node B cannot read it | Mismatched filter/repository or namespace | Check the right Servlet repository, filter order, and Redis namespace |
| WebFlux event loop is blocked | Calling blocking JDBC/Redis or `.block()` | Use a reactive repository/client and return publishers |
| Security context lost on next request | Wrong security chain/repository used | Check `SecurityContextRepository` vs. `ServerSecurityContextRepository` |
| Cookie is issued but next request does not send it back | Mismatched resolver/cookie policy | Inspect `HttpSessionIdResolver` or `WebSessionIdResolver`, path/domain/`SameSite`/`Secure` |
| Both types of session config initialize together | Overlapping annotations or auto-configuration | Inspect actual repository, manager, and filter beans |

A common mistake is adding a WebFlux dependency to an MVC application solely to use `WebClient`, and then enabling `@EnableRedisWebSession`. If Boot still runs MVC, real requests keep flowing through the Servlet stack and reactive session configuration does not replace `SessionRepositoryFilter`. Conversely, when an application runs WebFlux, enabling `@EnableRedisHttpSession` does not produce a reactive `WebSession`.

## 11. Testing for the right runtime

Do not use a single test suite to extrapolate both integrations. Tests must run against the right server type and verify session IDs, stored data, and follow-up requests.

| Test item | Servlet | WebFlux |
| --- | --- | --- |
| HTTP tool | `MockMvc` or embedded Servlet container | `WebTestClient` or reactive server |
| Session API | `HttpSession` | `WebSession` |
| Filter/chain verification | `SessionRepositoryFilter` and `SecurityFilterChain` | `WebSessionManager`/store and `SecurityWebFilterChain` |
| Repository | Blocking `SessionRepository` | `ReactiveSessionRepository` |
| Multi-instance test | Cookie from node A sent to node B | Cookie from node A sent to node B |
| Logout | Invalidate `HttpSession` and clear cookie | Reactive `WebSession.invalidate()` and resolver clears ID |

Scenarios to cover:

1. Initial request has no cookie and does not yet need to create a session.
2. Writing a session attribute, receiving the session ID cookie, and sending it on the next request.
3. Logging in and verifying the security context is restored on subsequent requests.
4. Rotating the session ID after authentication and verifying the old ID no longer works for the authenticated session.
5. Logging out and resending the old cookie to confirm the server revoked the session.
6. Sending requests to another instance sharing the same Redis repository/namespace.
7. Testing timeouts and repository connection errors.
8. For WebFlux, verifying there is no blocking I/O on the event loop.

In integration tests, use a real Redis instance or Testcontainers to verify serialization, TTL, and session sharing. Mock repositories help with service unit tests, but do not prove filters, cookie resolvers, or the runtime web stack are configured properly.

## 12. Workflow for choosing the right configuration

1. Determine whether the application actually runs Servlet or WebFlux via dependencies, Boot application type, and the initialized server.
2. If Servlet, use `HttpSession`, `SessionRepositoryFilter`, a blocking repository, and `@EnableRedisHttpSession` or the corresponding auto-configuration.
3. If WebFlux, use `WebSession`, `WebSessionManager`/`WebSessionStore`, a reactive repository, and `@EnableRedisWebSession` or the corresponding auto-configuration.
4. Choose the right Redis connection factory/client and align namespace, timeout, and serializer across all instances.
5. Configure the security chain and security context repository matching the web stack.
6. Configure the corresponding cookie/session ID resolver and verify HTTPS and reverse proxies.
7. Avoid simultaneously declaring a Servlet filter and a WebFlux session manager for the same runtime; avoid duplicate repository beans.
8. Test login, persistence, ID rotation, logout, timeout, and multiple instances using stack-appropriate tools.

## 13. Architectural conclusion

`SessionRepositoryFilter` is Spring Session's bridge to Servlet `HttpSession`; it is not a universal component for every Spring application. WebFlux manages `WebSession` through `WebSessionManager`, `WebSessionStore`, and reactive repositories. Redis can serve as a shared data store for both models, but client APIs, repositories, cookie resolvers, security chains, and request handling must align with the web stack.

By clearly distinguishing Servlet and WebFlux runtimes, applications avoid overlapping configuration errors, unshared sessions, and event-loop blocking. With Spring Session, choosing the right integration mechanism from the start is essential for session data, cookies, and authentication state to behave consistently across multiple instances.
