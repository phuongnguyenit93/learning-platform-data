# Enabling Reactive Method Security with the Right Target Configuration

In a Spring WebFlux application, protecting URLs with `SecurityWebFilterChain` does not necessarily protect every place a service is called. A service can be invoked from a controller, a message handler, a scheduled task, or another bean. **Reactive method security** places authorization checks directly on service methods, ensuring permission policies are enforced at the business boundary.

To enable this mechanism, configure the application with `@EnableReactiveMethodSecurity` and place annotations such as `@PreAuthorize` on methods that return reactive types. This configuration differs from `@EnableWebFluxSecurity`: one protects method invocations, while the other protects HTTP requests. The **Spring Security Testing** module uses `spring-security-test`, `@WithMockUser`, `SecurityContext`, `StepVerifier`, and `WebTestClient` to test allowed or denied branches on Servlet and Reactive stacks; this lesson focuses on the right configuration for the Reactive branch.

## 1. What Does Reactive Method Security Protect?

Reactive method security checks permissions when a method is invoked through a Spring-managed proxy and returns a reactive publisher such as `Mono` or `Flux`. Instead of only asking "is this request allowed to enter the URL?", it asks "is the current principal allowed to perform this business action?".

For example:

- `GET /reports/{id}` may be permitted at the URL layer, while the service only allows users with the `report:read` authority to read the report.
- `POST /reports` may be routed to a controller, while the service requires `report:write`.
- Another bean calling the same service must also go through method security if the call goes through the proxy and carries an appropriate reactive security context.

The commonly used annotation to start with is `@PreAuthorize`:

~~~java
@PreAuthorize("hasAuthority('report:read')")
public Mono<Report> findById(UUID id) {
    return repository.findById(id);
}
~~~

When the caller lacks the required authority, the publisher terminates with an access denied error and the business logic is not executed. When the caller has permission, the publisher continues emitting results as normal.

## 2. Enabling with @EnableReactiveMethodSecurity

Place the annotation on a configuration class that Spring loads into the application context:

~~~java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfiguration {
}
~~~

This annotation enables the interceptors required for Spring to apply reactive method authorization. Merely declaring the annotation on a class that is not component-scanned or not imported into the context is not enough; both tests and the application must actually load that configuration.

In a Spring Boot project using WebFlux, the foundational dependencies typically include:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}
~~~

Use Spring Boot dependency management or the Spring Security BOM so that artifacts have compatible versions. Do not arbitrarily mix different Spring Security versions.

### Do Not Confuse with @EnableWebFluxSecurity

The two annotations have different responsibilities:

| Configuration | Protection Scope |
| --- | --- |
| `@EnableWebFluxSecurity` | HTTP requests passing through the WebFlux security web filter chain; e.g. paths, authentication, HTTP authorization. |
| `@EnableReactiveMethodSecurity` | Reactive method invocations protected by a Spring AOP proxy; e.g. `@PreAuthorize` on a service. |

WebFlux applications often need both if they want to protect both HTTP requests and service boundaries:

~~~java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ApplicationSecurityConfiguration {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/health").permitAll()
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The example above shows both configuration layers coexisting. If the application uses an OAuth2 Resource Server, form login, or another mechanism, replace the HTTP authentication part according to the actual design. You do not need to enable `@EnableWebFluxSecurity` just to test a service method in a unit test; however, `@EnableReactiveMethodSecurity` must be present in that service's context.

Conversely, `@EnableReactiveMethodSecurity` **does not automatically configure URL security**. Without a WebFlux security filter chain, annotations on services do not replace HTTP security policies.

## 3. Using @PreAuthorize on Services Returning Mono or Flux

Example of a report management service:

~~~java
public record Report(UUID id, String title) {
}

@Service
class ReportService {

    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('report:read')")
    Mono<Report> findById(UUID id) {
        return repository.findById(id);
    }

    @PreAuthorize("hasAuthority('report:write')")
    Mono<Report> create(CreateReport command) {
        return repository.save(new Report(
            UUID.randomUUID(),
            command.title()
        ));
    }

    @PreAuthorize("hasRole('EDITOR')")
    Flux<Report> findAllForEditor() {
        return repository.findAll();
    }
}
~~~

The protected methods return `Mono` or `Flux`, which are reactive publishers. `@PreAuthorize` checks permissions before the publisher is allowed to proceed with execution. You can use either roles or authorities:

- `hasRole('EDITOR')` typically checks for the `ROLE_EDITOR` authority.
- `hasAuthority('report:write')` checks for the exact string `report:write`.
- `@WithMockUser(roles = "EDITOR")` creates the `ROLE_EDITOR` authority.
- `@WithMockUser(authorities = "report:write")` creates the authority exactly as declared, without automatically adding `ROLE_`.

Choose the declaration style that matches your application's permission conventions. Do not use `roles` for a custom authority and then wonder why the test is denied.

### Methods Must Go Through a Spring Proxy

Method security relies on Spring AOP. For the interceptor to work:

- The service must be a Spring-managed bean.
- The caller must invoke the method through the proxy created by Spring.
- Do not call a protected method via self-invocation such as `this.findById(id)` from another method in the same bean and expect the proxy to intercept that internal call.
- Pay attention to proxy types and limitations of `final` methods/classes; with interface-based proxies, callers must use the interface exposed by the proxy.

An example of self-invocation that easily causes confusion:

~~~java
@Service
class ReportService {

    public Mono<Report> loadForDashboard(UUID id) {
        // Calls via this.* do not go through the Spring proxy.
        return this.findById(id);
    }

    @PreAuthorize("hasAuthority('report:read')")
    public Mono<Report> findById(UUID id) {
        return repository.findById(id);
    }
}
~~~

If you need to apply the same policy, extract the protected method into another bean or design the call to go through a public proxy. Do not rely on self-invocation to enforce authorization.

## 4. SecurityContext in Reactive Lives in the Reactor Context

In imperative applications, many security mechanisms propagate `SecurityContext` via `ThreadLocal`. With Reactive, a request can run across multiple threads and schedulers; therefore Spring Security stores the security context in the **Reactor Context**.

This directly affects how services are written:

- Use Spring Security's reactive-aware mechanisms to read the principal.
- Do not assume `SecurityContextHolder.getContext()` always holds the user when inside a reactive pipeline.
- Do not call `block()` or manually `subscribe()` inside a service just to read authentication.
- Do not detach a publisher from its context and expect authorization to still see the same principal.

Example of retrieving the current username:

~~~java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
}
~~~

`ReactiveSecurityContextHolder` reads the context from the current subscription. Standard Reactor operators preserve context according to Reactor's rules; when creating publishers manually or bridging to another asynchronous mechanism, ensure the security context is propagated in a supported manner.

`@PreAuthorize` in reactive method security also uses the reactive context to evaluate authentication. If a method security test does not see the user, check the Reactor context test support and how the publisher is subscribed.

## 5. Testing Services Directly with StepVerifier

Testing the service directly isolates method security from routing and HTTP filters. Use `@SpringBootTest` to load the `@EnableReactiveMethodSecurity` configuration, then verify the publisher with `StepVerifier`.

Example:

~~~java
@SpringBootTest
class ReportServiceMethodSecurityTest {

    @Autowired
    ReportService reportService;

    @Test
    @WithMockUser(authorities = "report:read")
    void readerCanFindReport() {
        StepVerifier.create(reportService.findById(UUID.fromString(
                "11111111-1111-1111-1111-111111111111")))
            .expectNextMatches(report -> report.title().equals("Quarterly"))
            .verifyComplete();
    }

    @Test
    @WithMockUser(authorities = "report:write")
    void writerWithoutReadAuthorityIsDenied() {
        StepVerifier.create(reportService.findById(UUID.fromString(
                "11111111-1111-1111-1111-111111111111")))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

The example assumes the repository returns a report titled `Quarterly` in the test context. You can use a test repository or an appropriate mock; what needs to be proven is:

- A user with `report:read` receives the result.
- A user with only `report:write` cannot read if `report:read` is missing.
- The denied branch emits an access denied error in the publisher.

### Ensuring Test Listeners Put Authentication into the Reactor Context

Spring Security Test provides `@WithMockUser` and `ReactorContextTestExecutionListener` to support reactive method security tests. When using Spring's default test execution listeners, the necessary listener is registered automatically by Spring Security Test. If the project declares custom `@TestExecutionListeners` and disables default listeners, make sure `ReactorContextTestExecutionListener` is still registered.

One sign of misconfigured tests is when `@WithMockUser` is present on a test method yet the reactive publisher still runs as anonymous. Check the listener/context before changing the expression or relaxing permissions in the service.

## 6. Testing Through WebTestClient When Full-Flow Testing Is Needed

Direct service tests prove the method interceptor works. If you need to verify that WebFlux requests, HTTP-layer authentication, and method security all work together, use `WebTestClient` integrated with Spring Security.

Example controller calling the service:

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/{id}")
    Mono<Report> find(@PathVariable UUID id) {
        return reportService.findById(id);
    }
}
~~~

Testing via WebTestClient:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class ReportEndpointMethodSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void readerCanGetReport() {
        webTestClient
            .mutateWith(mockUser().authorities(
                new SimpleGrantedAuthority("report:read")))
            .get()
            .uri("/api/reports/11111111-1111-1111-1111-111111111111")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void userWithoutReadAuthorityIsForbidden() {
        webTestClient
            .mutateWith(mockUser().authorities(
                new SimpleGrantedAuthority("report:write")))
            .get()
            .uri("/api/reports/11111111-1111-1111-1111-111111111111")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

The corresponding static imports belong to `SecurityMockServerConfigurers.mockUser`. Ensure `WebTestClient` is configured with Spring Security and that the application context loads reactive method security. For WebFlux slice tests, import the required method security configuration and services; for full integration tests, load the actual application context.

In this test, a request can pass URL authorization and still be denied by the service method. This is how you test business boundaries that simple HTTP matchers cannot replace.

## 7. URL Authorization and Method Authorization Do Not Replace Each Other

An application can protect the same endpoint at two layers:

~~~java
http.authorizeExchange(exchanges -> exchanges
    .pathMatchers("/api/reports/**").authenticated()
    .anyExchange().permitAll());
~~~

And in the service:

~~~java
@PreAuthorize("hasAuthority('report:read')")
Mono<Report> findById(UUID id) {
    return repository.findById(id);
}
~~~

The two layers address different goals:

| HTTP authorization | Reactive method authorization | Outcome |
| --- | --- | --- |
| Unauthenticated | Any | HTTP security denies before reaching the controller. |
| Authenticated | Missing `report:read` | Request passes URL rule, service denies it. |
| Authenticated | Has `report:read` | Both layers allow it. |
| `permitAll()` on URL | Missing `report:read` | URL lets it through, service still denies it. |

`permitAll()` does not disable `@PreAuthorize`. Likewise, a protected service method does not automatically guarantee that all other URLs in the application have proper HTTP security.

## 8. Choosing the Right Annotation and Application Type

| Scenario | Configuration to Consider |
| --- | --- |
| WebFlux application, service returns `Mono`/`Flux` | `@EnableReactiveMethodSecurity` |
| Servlet/imperative application, service returns synchronous values | `@EnableMethodSecurity` |
| WebFlux needing both URL and service protection | `@EnableWebFluxSecurity` together with `@EnableReactiveMethodSecurity` |
| Only needing to test a reactive service directly | Load `@EnableReactiveMethodSecurity` in the test context |
| Hybrid application with both Servlet and Reactive contexts | Configure each security context with its matching type; do not use one annotation to replace the other context |

Do not use `@EnableMethodSecurity` as a default substitute for reactive method security. Imperative mechanisms typically rely on a thread-bound security context; reactive method security needs to be Reactor context-aware. If a service returns a synchronous type inside a WebFlux application, do not assume `@EnableReactiveMethodSecurity` will protect that method reactively; identify the boundary and choose the appropriate method security mechanism.

Additional authorization annotations and how they behave may depend on the Spring Security version. When using `@PostAuthorize`, filtering, or JSR-250 annotations, check the version documentation and test the exact return types; this lesson uses `@PreAuthorize` as a stable baseline pattern for reactive services.

## 9. Common Configuration Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `@PreAuthorize` does not block the method | `@EnableReactiveMethodSecurity` is not enabled or the config is not loaded | Check the application context and component scan/imports. |
| User has permission but is still denied | Role/authority does not match the expression | Check `hasRole` versus `hasAuthority` and the `ROLE_` prefix. |
| `@WithMockUser` has no effect in reactive tests | Reactor context test listener is not registered | Check `ReactorContextTestExecutionListener` and test execution listeners. |
| Internal call bypasses annotation | Self-invocation does not go through the proxy | Move the method to another bean or invoke via the proxy. |
| Synchronous method is not protected by the reactive interceptor | Method does not return a Publisher | Choose the method security configuration matching the method type. |
| HTTP request is denied before reaching the service | WebFlux HTTP authorization or authentication rejects it | Verify the HTTP chain before evaluating method security. |
| Service runs but context has no principal | Publisher is detached from the Reactor Context or subscribed improperly | Maintain the reactive chain and use `ReactiveSecurityContextHolder`. |
| Test only works when calling `.block()` | Test is not subscribing properly or is using the wrong API | Use `StepVerifier`/`WebTestClient` and avoid blocking in reactive services. |

Do not fix context issues by calling `subscribe()` inside a service or fetching the user from the imperative `SecurityContextHolder`. Those approaches can break the relationship between the request, publisher, and security context.

## 10. Checklist for Enabling Reactive Method Security

- [ ] The application actually uses the WebFlux/reactive stack for the methods that need protection.
- [ ] Spring Security dependencies are compatible with the Spring Boot/Spring Framework version.
- [ ] The `@EnableReactiveMethodSecurity` configuration is loaded into the application context.
- [ ] HTTP security is configured separately with `@EnableWebFluxSecurity` when URL protection is needed.
- [ ] The service is a Spring bean and calls go through its proxy.
- [ ] Protected methods return `Mono`, `Flux`, or an appropriate Publisher.
- [ ] Expressions use the application's exact roles/authorities.
- [ ] Code reading the principal uses `ReactiveSecurityContextHolder` when needed.
- [ ] Reactive tests have Reactor context test support.
- [ ] Tests cover authorized, unauthorized, and anonymous users according to your target behavior.
- [ ] Direct service tests with StepVerifier and HTTP tests with WebTestClient are present where needed.
- [ ] `@EnableMethodSecurity` is not arbitrarily used as a substitute for reactive method security.

## Practice Exercise

An `InvoiceService` has the following methods:

- `Mono<Invoice> findById(UUID id)` requiring the `invoice:read` authority.
- `Mono<Invoice> approve(UUID id)` requiring the `invoice:approve` authority.

Enable reactive method security and write tests:

1. A user with `invoice:read` reads an invoice successfully.
2. A user with only `invoice:approve` cannot read the invoice.
3. A user with `invoice:approve` approves an invoice successfully.
4. A user with only `invoice:read` cannot approve the invoice.
5. Call the WebFlux endpoint via WebTestClient to prove URL authentication and method authorization operate at two separate layers.

**Self-check:** If you only add `@EnableWebFluxSecurity` without enabling `@EnableReactiveMethodSecurity`, is `@PreAuthorize` on a service activated? No. HTTP security and reactive method security are two separate configurations.

## Key Takeaways

Enable reactive method security with `@EnableReactiveMethodSecurity` in the application context, place `@PreAuthorize` on Spring-managed service methods returning `Mono`/`Flux`, and ensure invocations go through the proxy. Reactive security context resides in the Reactor Context, so tests should use `StepVerifier`, `@WithMockUser` with reactive context support, or `WebTestClient` with a mock user. `@EnableWebFluxSecurity` protects HTTP; `@EnableReactiveMethodSecurity` protects business methods. When an application needs both layers, configure and test both independently.
