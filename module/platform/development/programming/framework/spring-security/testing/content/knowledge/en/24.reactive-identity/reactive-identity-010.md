# Checking the Principal and Authorities Observed by a Reactive Handler

In a Spring WebFlux application, a request may be properly authenticated by Spring Security at the HTTP layer yet the handler still reads the wrong username, mistakes the principal type, or misunderstands the granted permissions. Conversely, a test checking only a `200 OK` response can miss bugs: the controller receives a different identity than expected, authorities lack prefixes, or code retrieves `SecurityContext` improperly in the Reactive flow.

This lesson belongs to the **Reactive Identity** chapter of the **`SPRING_SECURITY_TESTING`** module, where learners verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive. We will use `WebTestClient` to inject test `Authentication` types into a WebFlux handler, then check **the exact principal and authorities observed by the handler**. Scenarios include mocked user/password, JWT, OAuth2/OIDC, custom principals, and granted or denied permissions.

Learning objectives:

- Distinguish `Authentication`, `Authentication.getPrincipal()`, `Authentication.getName()`, and `Authentication.getAuthorities()` in WebFlux.
- Explain why `ReactiveSecurityContextHolder` uses **Reactor Context**, and cannot by default be read using ThreadLocal-based `SecurityContextHolder`.
- Configure `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` so requests traverse the real `SecurityWebFilterChain`.
- Use `mockUser()`, `mockAuthentication()`, `mockJwt()`, and `mockOidcLogin()` to deliver the right identity type into the handler.
- Assert both the HTTP response and data returned by the handler; distinguish 401 and 403 from cases where authentication succeeded yet principal/authorities are wrong.
- Know the boundary of mocked identity tests: they verify **behavior once an Authentication exists**, without automatically proving passwords, JWT signatures, or OIDC redirects/token exchanges were tested.

## 1. Path of Identity in Spring Security Reactive

When a request enters Spring WebFlux, an `AuthenticationWebFilter` or appropriate security mechanism can authenticate the request. The `SecurityContext` holding the result propagates via **Reactor Context** through the pipeline. From there, authorization and handlers can read the same `Authentication`.

```mermaid
flowchart TD
    A["WebTestClient / HTTP request"] --> B["WebFilterChainProxy"]
    B --> C["Reactive authentication mechanism"]
    C --> D["SecurityContext containing Authentication"]
    D --> E["Reactor Context"]
    E --> F["AuthorizationWebFilter"]
    F -->|Allowed| G["WebFlux handler/controller"]
    F -->|Denied| H["AuthenticationEntryPoint or AccessDeniedHandler"]
    G --> I["Principal / Authentication / authorities"]
    I --> J["Mono / Flux response"]
```

In tests, a mutator such as `mockUser("alice")` can directly supply an `Authentication` for the request to test downstream pipeline components. Here **security filters and authorization still execute**, while password checking or token decoding is replaced by the test identity.

| Value | What Does It Describe? | How to Read in Handler |
| --- | --- | --- |
| `Authentication` | Current authentication token, authentication type, authorities, and status | `Mono<Principal>` cast to `Authentication` or `ReactiveSecurityContextHolder` |
| `Authentication.getName()` | Name derived from the authentication/principal type | `authentication.getName()` |
| `Authentication.getPrincipal()` | Identity object: `UserDetails`, `Jwt`, `OidcUser`, custom principal… | `authentication.getPrincipal()` |
| `Authentication.getAuthorities()` | List of `GrantedAuthority` used to make permission decisions | `authority.getAuthority()` |
| `SecurityContext` | Holder of `Authentication` for the current execution flow | `ReactiveSecurityContextHolder.getContext()` |

**A principal is not necessarily a string.** With `mockUser()`, the principal is usually `org.springframework.security.core.userdetails.User`; with `mockJwt()` it may be `Jwt`; with `mockOidcLogin()` it is `OidcUser`. `getName()` is convenient for logging/displaying an identifier, but does not replace verifying the principal's type and properties when the application depends on them.

**Authorities are not automatically synonymous with roles.** `ROLE_ADMIN` and `SCOPE_reports.read` are both string-based `GrantedAuthority` objects, yet have different meanings and prefix conventions. A `hasRole("ADMIN")` rule normally looks for `ROLE_ADMIN`; `hasAuthority("SCOPE_reports.read")` looks for the exact `SCOPE_reports.read` string.

## 2. Why Should WebFlux Not Read Identity via ThreadLocal?

In Servlet applications, developers frequently see:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
```

`SecurityContextHolder` relies on `ThreadLocal` by default. A Reactive pipeline may switch schedulers or resume on another thread after an asynchronous operation. If WebFlux code depends on this ThreadLocal to read identity, the result may be `null` or a context not matching the current subscriber.

With WebFlux, use **Reactor Context**:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication())
            .map(Authentication::getName);
}
```

`ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`. Never call `.block()` inside a handler processing a reactive request to fetch Authentication, because blocking breaks the asynchronous model and can cause errors on the non-blocking event loop.

In a controller, you can also declare:

```java
@GetMapping("/api/current")
Mono<String> current(Mono<Principal> principal) {
    return principal.map(Principal::getName);
}
```

Spring WebFlux resolves `Mono<Principal>` from the current request. If authorities are needed, `Authentication` implements `Principal` so it can be cast after Spring Security authenticates the request:

```java
@GetMapping("/api/authorities")
Mono<List<String>> authorities(Mono<Principal> principal) {
    return principal.cast(Authentication.class)
            .map(auth -> auth.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .sorted()
                    .toList());
}
```

For an endpoint that allows anonymous access, `exchange.getPrincipal()` or `Mono<Principal>` may be empty depending on the security mechanism. Never force `block()` or assume every request has a logged-in identity. When authentication is mandatory, configure `authenticated()` in the security chain first, then write tests for both allowed and denied branches.

## 3. Creating a Sample Reactive App to Observe Authentication

Examples use Java 17+, Spring Boot 3.x, Spring Security 6.x, and dependencies `spring-boot-starter-webflux`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`. Run as a **pure WebFlux application** (do not add `spring-boot-starter-web` just because of Servlet examples). The classes below can live in the same package, each public class in its own Java file.

### 3.1. Application and SecurityWebFilterChain

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ReactiveIdentityDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ReactiveIdentityDemoApplication.class, args);
    }
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.core.userdetails.ReactiveUserDetailsService;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;

@Configuration
@EnableWebFluxSecurity
class ReactiveIdentitySecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityWebFilterChain(
            ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/api/admin").hasRole("ADMIN")
                        .pathMatchers("/api/**").authenticated()
                        .anyExchange().permitAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    ReactiveUserDetailsService demoUsers() {
        UserDetails alice = User.withUsername("alice")
                .password("{noop}test-password")
                .roles("USER")
                .build();
        return new MapReactiveUserDetailsService(alice);
    }
}
```

`httpBasic()` in this example makes the unauthenticated branch for `/api/**` endpoints return `401 Unauthorized` in tests. If the real app uses form login, OAuth2 Login, or a bearer token API, the entry point and HTTP status code may differ; assert according to the configured security chain. The `{noop}` account here is strictly for running in a learning environment. Real applications need a proper password encoder, identity source, and authentication mechanism.

### 3.2. Controller Returning the Exact Identity It Observes

To verify results clearly, the controller returns the name, Authentication type, principal type, and sorted authorities. In production, an identity endpoint does not need to expose all of these internal details; these fields are strictly for learning and testing.

```java
import java.security.Principal;
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

record IdentityView(
        String name,
        String authenticationType,
        String principalType,
        List<String> authorities
) {}

@RestController
class ReactiveIdentityController {

    @GetMapping("/api/identity")
    Mono<IdentityView> identity(Mono<Principal> principal) {
        return principal
                .cast(Authentication.class)
                .map(authentication -> new IdentityView(
                        authentication.getName(),
                        authentication.getClass().getSimpleName(),
                        authentication.getPrincipal()
                                .getClass().getSimpleName(),
                        authentication.getAuthorities().stream()
                                .map(GrantedAuthority::getAuthority)
                                .sorted()
                                .toList()));
    }

    @GetMapping("/api/admin")
    Mono<String> admin(Mono<Principal> principal) {
        return principal.map(p -> "admin:" + p.getName());
    }

    @GetMapping("/api/user-details")
    Mono<String> userDetails(
            @AuthenticationPrincipal UserDetails user) {
        return Mono.just(user.getUsername());
    }

    @GetMapping("/api/context-name")
    Mono<String> nameFromReactorContext() {
        return ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication().getName());
    }
}
```

The three ways of retrieving the principal have distinct responsibilities:

- `Mono<Principal>` works well when the handler wants to read the principal for the current HTTP request. We cast to `Authentication` to inspect authorities.
- `@AuthenticationPrincipal UserDetails` is suitable when the security principal is known to be `UserDetails`, such as after username/password authentication. It is unsuitable if the request carries a `Jwt` or `OidcUser` principal; in that case use the matching type.
- `ReactiveSecurityContextHolder.getContext()` works for service code deep inside the pipeline, where controller method argument resolvers are unavailable.

**Observation point to verify:** if the request carries mock user "alice" with `ROLE_USER`, `/api/identity` must return `name=alice`, principal type `User`, and authorities containing `ROLE_USER`. That proves the handler actually received the expected object/roles placed in the Reactive security context.

## 4. Building WebTestClient Properly

`WebTestClient` can bind directly to the application context without opening a real HTTP port. To integrate Spring Security Test, apply `springSecurity()`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(classes = ReactiveIdentityDemoApplication.class)
class ReactiveIdentityWebTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void prepareClient() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    // The @Test methods below are placed inside this class.
}
```

`bindToApplicationContext(...)` uses the WebFlux components registered in the context, including `SecurityWebFilterChain` and controllers. `springSecurity()` hooks test support for Reactive security context; without this step, some `spring-security-test` mutators may not affect the request as expected.

Another option is using Spring Boot's `@AutoConfigureWebTestClient` in a WebFlux `@SpringBootTest`. In this lesson, manual binding makes the integration point explicit. Never mix Servlet's `MockMvc` with WebFlux's `SecurityWebFilterChain`.

**Never assume `WebTestClient.bindToController(controller)` already includes the application's Spring Security protection.** When binding a single controller directly without the application context/filter chain, 401/403 assertions may have no security meaning. Use bind-to-context as above or explicitly configure matching security WebFilters/handlers when writing a slice test intentionally.

## 5. Testing Users and Authorities with `mockUser()`

`SecurityMockServerConfigurers.mockUser()` attaches a test `UsernamePasswordAuthenticationToken` to the request. Despite the name "mockUser", the test can observe the exact principal received by the handler.

Place the following `@Test` examples **inside `ReactiveIdentityWebTest`**:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

@Test
void userPrincipal_andRoleAreVisibleToHandler() {
    client.mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("alice")
            .jsonPath("$.authenticationType")
                .isEqualTo("UsernamePasswordAuthenticationToken")
            .jsonPath("$.principalType").isEqualTo("User")
            .jsonPath("$.authorities[0]").isEqualTo("ROLE_USER");
}

@Test
void handlerCanReadAuthenticatedUserDetails() {
    client.mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/user-details")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("alice");
}

@Test
void reactiveContextContainsSameCurrentUsername() {
    client.mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/context-name")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("alice");
}
```

In the first test, `roles("USER")` converts to authority `ROLE_USER`. The second test uses `@AuthenticationPrincipal UserDetails`, and the third goes through `ReactiveSecurityContextHolder`. If all three return "alice", you have verified three ways of retrieving identity within **the same security setup**.

Changing to `.roles("ADMIN")` creates authority `ROLE_ADMIN`; if you need an arbitrary permission like `inventory:read` or `SCOPE_reports.read`, use:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")))
        .get()
        .uri("/api/identity")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.authorities[0]")
        .isEqualTo("SCOPE_reports.read");
```

**Do not confuse `hasRole` with `hasAuthority`:** `hasRole("ADMIN")` checks `ROLE_ADMIN`; passing an authority `"ADMIN"` is not automatically treated as `ROLE_ADMIN`. When testing JWT/resource servers, scopes usually have the `SCOPE_` prefix rather than `ROLE_`, unless the application configures a custom converter.

### Distinguishing Unauthenticated, Insufficient Permission, and Allowed

With the `httpBasic()` and `/api/**` setup from section 3:

```java
@Test
void anonymousRequest_isRejectedWith401() {
    client.get()
            .uri("/api/identity")
            .exchange()
            .expectStatus().isUnauthorized();
}

@Test
void authenticatedUserWithoutAdminRole_isRejectedWith403() {
    client.mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
}

@Test
void authenticatedAdmin_isAllowedAndObserved() {
    client.mutateWith(mockUser("root").roles("ADMIN"))
            .get()
            .uri("/api/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("admin:root");
}
```

These are three distinct pieces of evidence:

1. **401**: the security chain requires authentication, yet the request provided no identity.
2. **403**: an authenticated identity exists, yet it lacks `ROLE_ADMIN` to enter the endpoint.
3. **200**: permissions suffice; the controller also observes the exact allowed user's name.

In applications with `formLogin()`, OAuth2 Login, or custom entry points, unauthenticated requests may redirect to a login page instead of returning 401. Keep assertions aligned with the test configuration rather than forcing one default status code onto every security chain.

## 6. Custom Principal with `mockAuthentication()`

Real applications sometimes define custom principals holding details like tenant, account ID, or display name. Tests using only `mockUser()` cannot verify that the handler receives that specific principal type. `mockAuthentication()` allows attaching a pre-built `Authentication` to the request.

Define a small principal:

```java
import java.security.Principal;

record MemberPrincipal(String name, String tenant)
        implements Principal {
    @Override
    public String getName() {
        return name;
    }
}
```

The controller can read the custom principal via `@AuthenticationPrincipal`:

```java
@GetMapping("/api/tenant")
Mono<String> tenant(@AuthenticationPrincipal MemberPrincipal member) {
    return Mono.just(member.tenant());
}
```

Add this endpoint to `ReactiveIdentityController` in section 3 before running the test. Then construct the test authentication:

```java
import java.util.List;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockAuthentication;

@Test
void customPrincipal_isVisibleToReactiveHandler() {
    MemberPrincipal member = new MemberPrincipal("mai", "tenant-blue");

    Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                    member,
                    null,
                    List.of(new SimpleGrantedAuthority("ROLE_USER")));

    client.mutateWith(mockAuthentication(authentication))
            .get()
            .uri("/api/tenant")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("tenant-blue");

    client.mutateWith(mockAuthentication(authentication))
            .get()
            .uri("/api/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("mai")
            .jsonPath("$.principalType")
                .isEqualTo("MemberPrincipal");
}
```

The `UsernamePasswordAuthenticationToken(principal, credentials, authorities)` constructor creates an authenticated token, so the authorization filter can check roles. Since `MemberPrincipal` implements `Principal#getName()`, `authentication.getName()` returns "mai", while `authentication.getPrincipal()` remains the `MemberPrincipal` object with full tenant details.

**Pitfall to avoid:** using `@AuthenticationPrincipal MemberPrincipal` on a route while the test attaches `mockUser()`. The principal from `mockUser()` is `UserDetails`, not `MemberPrincipal`; the argument may fail to resolve to the expected type. Tests must attach the exact identity type used by the real application.

To guarantee tenants are never mixed, add tests with `MemberPrincipal("mai","tenant-blue")` and `MemberPrincipal("mai","tenant-red")` on **independent requests**, and assert each request's response. Never store principals in static fields or global `ThreadLocal`s.

## 7. JWT, OAuth2, and OIDC: One Handler Can See Different Principals

A WebFlux REST API may authenticate with JWT or opaque bearer tokens; another WebFlux UI may use OAuth2/OIDC login. `spring-security-test` helpers construct **different authentication types** without calling an Identity Provider.

| Test Mutator | Typical Authentication Created | Typical Principal Seen | Verifies Real Credentials/Token? |
| --- | --- | --- | --- |
| `mockUser("alice")` | `UsernamePasswordAuthenticationToken` | `UserDetails` | Does not verify password |
| `mockAuthentication(auth)` | The exact `Authentication` provided | Whatever the test passes in | No, unless test invokes verification itself |
| `mockJwt()` | `JwtAuthenticationToken` | `Jwt` | Does not decode or verify signature |
| `mockOpaqueToken()` | `BearerTokenAuthentication` | `OAuth2AuthenticatedPrincipal` | Does not introspect a real token |
| `mockOAuth2Login()` | `OAuth2AuthenticationToken` | `OAuth2User` | Does not run redirect/token exchange |
| `mockOidcLogin()` | `OAuth2AuthenticationToken` | `OidcUser` | Does not verify ID token/nonce/issuer |

### 7.1. Observing `JwtAuthenticationToken` and Scopes

`mockJwt()` creates a `JwtAuthenticationToken` for the request. We explicitly set subject and authorities to verify the handler:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

@Test
void jwtPrincipalAndScope_areVisibleToHandler() {
    client.mutateWith(mockJwt()
                    .jwt(jwt -> jwt
                            .claim("sub", "service-42")
                            .claim("scope", "reports.read"))
                    .authorities(
                            new SimpleGrantedAuthority(
                                    "SCOPE_reports.read")))
            .get()
            .uri("/api/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("service-42")
            .jsonPath("$.authenticationType")
                .isEqualTo("JwtAuthenticationToken")
            .jsonPath("$.principalType").isEqualTo("Jwt")
            .jsonPath("$.authorities[0]")
                .isEqualTo("SCOPE_reports.read");
}
```

In this test, `.authorities(...)` specifies permissions directly. It **does not prove that production's `JwtGrantedAuthoritiesConverter` read the `scope` claim and generated the right authority**. To verify the real converter and the filter reading bearer headers, send `Authorization: Bearer token` to the WebFlux Resource Server with a mocked `ReactiveJwtDecoder`, then verify the decoder was called and check 200/403 outcomes. To verify signature, `exp`, or issuer, test the real `ReactiveJwtDecoder` with appropriate keys and validators.

If the application uses a custom `roles` claim, `mockJwt().authorities(...)` helps test post-conversion rules; integration tests for the converter must separately verify claims map to authorities per application rules.

### 7.2. Observing an OIDC Principal

In a WebFlux application supporting OAuth2 Login, you can use `mockOidcLogin()`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

@Test
void oidcUser_isObservedAsOAuth2Authentication() {
    client.mutateWith(mockOidcLogin()
                    .idToken(idToken ->
                            idToken.claim("sub", "oidc-user-7")))
            .get()
            .uri("/api/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("oidc-user-7")
            .jsonPath("$.authenticationType")
                .isEqualTo("OAuth2AuthenticationToken")
            .jsonPath("$.principalType")
                .isEqualTo("DefaultOidcUser");
}
```

With OIDC, `getName()` typically uses the ID token's subject according to principal configuration; if the system uses a custom name attribute, the test must assert against that contract. `OidcUser` also exposes `getIdToken()` and claims. If a controller expects an `OidcUser` principal via `@AuthenticationPrincipal`, use the corresponding helper instead of `mockUser()`.

`mockOAuth2Login()` serves `OAuth2User` identities; `mockOpaqueToken()` serves principals from introspection. Each helper changes the authentication type the handler sees. Choose the helper matching the endpoint's **real stack and authentication mechanism**, rather than simply looking for a way to make the response return 200.

### 7.3. When You Need to Test Real Bearer or OAuth2 Login Flows

A test with `mockJwt()` does not send a bearer header or call the decoder. A test with `mockOidcLogin()` likewise does not redirect to an IdP or validate a callback. Those tests are useful for verifying **handler behavior once an identity is present**.

To expand coverage:

- **Reactive JWT Resource Server:** send a real Bearer header via `WebTestClient`, mock `ReactiveJwtDecoder.decode(rawToken)` to verify filter/provider/claim converter; add real-decoder tests for signature/validation.
- **Reactive opaque resource server:** mock `ReactiveOpaqueTokenIntrospector.introspect(rawToken)` with `Mono<OAuth2AuthenticatedPrincipal>`; assert 401/403/200 and verify the token reaches the introspector.
- **OAuth2/OIDC Login:** test redirect, state/session/cookie, authorization callback, token exchange, and ID token verification with a mock provider when verifying the full flow.

Each test layer answers a different question. Never use a principal shortcut to claim you tested external authentication steps.

## 8. Testing `ReactiveSecurityContextHolder` at the Service Layer with StepVerifier

Not all logic resides in handlers. A Reactive service may read the security context to attach the username to an audit record or filter data by identity. You can test that service separately without HTTP.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

class ReactiveCurrentUserService {
    Mono<String> currentName() {
        return ReactiveSecurityContextHolder.getContext()
                .map(context -> context.getAuthentication())
                .map(Authentication::getName);
    }
}
```

Use `StepVerifier` and put `Authentication` into Reactor Context upon subscription:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

class ReactiveCurrentUserServiceTest {

    @Test
    void currentName_readsAuthenticationFromReactorContext() {
        Authentication alice =
                new UsernamePasswordAuthenticationToken(
                        "alice",
                        null,
                        List.of(new SimpleGrantedAuthority("ROLE_USER")));

        var result = new ReactiveCurrentUserService()
                .currentName()
                .contextWrite(
                        ReactiveSecurityContextHolder
                                .withAuthentication(alice));

        StepVerifier.create(result)
                .expectNext("alice")
                .verifyComplete();
    }

    @Test
    void withoutSecurityContext_noUsernameIsProduced() {
        StepVerifier.create(
                    new ReactiveCurrentUserService().currentName())
                .verifyComplete();
    }
}
```

`ReactiveSecurityContextHolder.withAuthentication(alice)` creates the Reactor `Context` for the corresponding subscriber. `contextWrite(...)` sets the context at the subscription boundary; `currentName()` reads it downstream in the flow. Without a security context, `getContext()` returns `Mono.empty()`, so the second test completes without emitting a username.

There is no need to bring Spring Test, `WebTestClient`, or `@WithMockUser` into this pure service test. For logic requiring HTTP requests and authorization filters, return to `WebTestClient`. Never put test context into a global static variable: Reactor Context is subscriber-scoped, ideal for testing concurrent requests without mixing identities.

### What Happens When Switching Schedulers?

In Reactor, operators work with the subscription's `Context`. A pipeline using `publishOn(...)` can still access Reactor Context across operators properly:

```java
Mono<String> name = ReactiveSecurityContextHolder.getContext()
        .publishOn(reactor.core.scheduler.Schedulers.parallel())
        .map(ctx -> ctx.getAuthentication().getName());
```

The key point is not "every thread has `SecurityContextHolder`", but **the Reactor subscription carries Context through the pipeline**. For APIs that spawn threads manually, callbacks outside the chain, or libraries lacking context propagation support, evaluate separately. Never move `SecurityContext` into a global variable to work around a lost context bug.

## 9. Method-Level Authorization and Meaningful Assertions

In addition to `authorizeExchange(...)`, WebFlux can use Reactive method security:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class ReactiveReportService {
    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Mono<String> readReport() {
        return Mono.just("report");
    }
}
```

For the annotation to take effect, enable `@EnableReactiveMethodSecurity` in configuration and invoke the method through the Spring bean proxy—do not instantiate the service with `new ReactiveReportService()` in a test controller. With this example, to verify the allowed route:

```java
client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
```

The snippet above assumes a `GET /api/reports` controller calling the `ReactiveReportService.readReport()` bean and method security configuration already exist. Add a test lacking `SCOPE_reports.read` returning 403 to prove the annotation is active.

If a test only asserts `/api/identity` returns 200 with a JWT, it does not guarantee method security checked the scope. Conversely, if a test only asserts 403, the request might have been blocked at the HTTP chain without reaching method security. Define the route so HTTP requires only `authenticated()`, letting `@PreAuthorize` decide permission; then 200/403 tests accurately observe the method layer.

## 10. Mistakes That Make Reactive Tests "Right Status, Wrong Identity"

**1. Checking only `200 OK`.** The endpoint may succeed with an unintended principal. Return or inspect internal details in handler tests: name, principal type, and authority strings; assert the attributes that form the actual contract.

**2. Reading `SecurityContextHolder` in reactive code.** ThreadLocal is not the primary source of a subscriber's security context. Prefer `Mono<Principal>`, `@AuthenticationPrincipal`, `ReactiveSecurityContextHolder`, and Reactor Context.

**3. Not calling `apply(springSecurity())` when manually binding WebTestClient.** Mutators may have no effect on requests if mock security infrastructure is not integrated. Inspect client setup, security filters, and direct handler outcomes.

**4. Using `bindToController` and claiming the Spring Security filter chain was tested.** Bare controller binding does not reproduce the entire application's security configuration. For authorization tests, use an application context with the appropriate `SecurityWebFilterChain`.

**5. Using the wrong principal type.** `mockUser()` normally supplies `UserDetails`; `mockJwt()` supplies `Jwt`; `mockOidcLogin()` supplies `OidcUser`. A handler expecting `@AuthenticationPrincipal OidcUser` will not receive that type if you use mock user.

**6. Confusing roles, authorities, and scopes.** `roles("ADMIN")` produces `ROLE_ADMIN`. `hasAuthority("SCOPE_reports.read")` requires that exact full string. A JWT `scope` claim does not prove the real converter ran if the test set authorities directly via the mutator.

**7. Using `mockJwt()` to prove the bearer filter and JWT signature work.** The mutator supplies a test authentication, bypassing the decoder. Test the bearer pipeline with an HTTP Authorization header + `ReactiveJwtDecoder`; test signature/issuer/expiration with a real decoder.

**8. Attaching an identity to a WebTestClient and reusing it for anonymous tests.** `mutateWith(...)` creates a derived client carrying the identity for requests on that client. Anonymous tests must use the original `client` without a mock user, or build a fresh clean client.

**9. Calling `block()` to "quickly grab the principal".** Blocking inside a Reactive request handler undermines pipeline correctness and can cause event-loop errors. Use `Mono.map/flatMap` and assert via WebTestClient/StepVerifier.

**10. Testing a service without setting Reactor Context on subscription.** `ReactiveSecurityContextHolder.getContext()` will be empty; assertions fail even when the service is correct. Use `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` or test through the HTTP security chain.

**11. Reading identity outside subscription.** `ReactiveSecurityContextHolder.getContext()` is meaningful within a specific pipeline/subscription. Pulling it out into a static singleton or saving to thread-local at assembly time can leak wrong identities to other requests.

**12. Ignoring HTTP status when checking handlers.** If a request lacks permission, the handler is not executed; a test observing only an empty body without asserting 401/403 can mistake it for an empty publisher. Check status first, body/principal second.

## 11. Decision Table and Testing Checklist

| Goal | Helper/Setup | Evidence to Assert |
| --- | --- | --- |
| Check handler sees username and role | `mockUser("alice").roles("USER")` | `name=alice`, principal `User`, `ROLE_USER` |
| Check application-defined principal | `mockAuthentication(auth)` | Exact custom principal type and properties |
| Check handler sees JWT identity | `mockJwt()` | `JwtAuthenticationToken`, subject, authorities |
| Check OIDC handler | `mockOidcLogin()` | `OidcUser` and needed claims |
| Check ADMIN role | `mockUser("root").roles("ADMIN")` | 200; regular user gets 403 |
| Check unauthenticated request | No mutator on base client | 401 or redirect per entry point |
| Check Reactive service reading context | `StepVerifier` + `contextWrite(withAuthentication)` | Expected username emitted from subscriber |
| Check real bearer token decoding | `Authorization` header + suitable decoder/introspector | Decoder invoked, claims converted to authorities |
| Check real password/OIDC login | Authentication manager or test IdP | Real credential/callback/token validation |

A good **Reactive identity** test should answer all three questions:

1. Did the request pass the authorization filter, and under what condition?
2. **Who** did the handler or service see (name and principal type), and **what permissions** (exact `GrantedAuthority` strings)?
3. Was that authentication **mocked** for test purposes or created through a **real authentication mechanism** tested separately?

### Practice Exercises

**Exercise 1.** With `mockUser("alice").roles("USER")`, write a test asserting both `/api/identity` and `/api/context-name` return the same name. Change the name to "bob" on the next request and prove no identity leaks from the previous request.

**Exercise 2.** Write one test for `/api/admin` with authority `ADMIN` and one with `ROLE_ADMIN`. Explain why only the second test satisfies `hasRole("ADMIN")` in the sample configuration.

**Exercise 3.** Create `MemberPrincipal("mai","tenant-blue")` using `mockAuthentication()`; write a controller using `@AuthenticationPrincipal` to return the tenant, and assert the right tenant. Try using `mockUser("mai")` and observe why the principal type does not match.

**Exercise 4.** Use `mockJwt()` to set subject `svc-123` and `SCOPE_reports.read`, verifying `authenticationType`, `principalType`, and authority. Write another test using a mocked `ReactiveJwtDecoder` with a bearer header to verify the difference.

**Exercise 5.** Put `ReactiveSecurityContextHolder.withAuthentication(alice)` into `contextWrite(...)` of `StepVerifier`. Switch to "bob" in a second subscription; both must emit their own name without needing static variables.

### References

- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security — WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Mock Authentication for WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html)
- [Spring Framework — WebFlux Controller Method Arguments](https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/arguments.html)

In WebFlux, what must be proven is not only that a request is granted access, but also that **identity is faithfully preserved through Reactor Context all the way to the handler**. `WebTestClient` with `springSecurity()` lets you test HTTP authorization and observe principals/authorities; `StepVerifier` helps test Reactive logic independently. Using the right test `Authentication` type and asserting name, principal type, and authority strings catches bugs early that plain status assertions cannot reveal.
