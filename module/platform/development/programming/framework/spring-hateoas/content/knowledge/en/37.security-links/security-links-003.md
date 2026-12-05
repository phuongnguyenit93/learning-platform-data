# Links for Anonymous Users

A REST API may allow unauthenticated users to explore part of its resources, read public documentation, or learn how to authenticate. A representation for an anonymous user can therefore still contain hypermedia links. However, operations that require an identity or specific permissions should only be advertised when the caller meets the corresponding conditions.

Spring HATEOAS helps build representations with links tailored to the caller's context; Spring Security provides authentication details and access control mechanisms. These two parts must work together: links reflect the capabilities the API wants the client to discover, while security filters and services still enforce permissions on every request. Hiding a link does not replace server-side authorization.

## 1. Anonymous users in Spring Security

An anonymous user is an unauthenticated caller who is still allowed to access certain public endpoints. When anonymous authentication is enabled, Spring Security usually places an `AnonymousAuthenticationToken` into the `SecurityContext`, rather than leaving `Authentication` always `null`.

An easy-to-miss detail is that `AnonymousAuthenticationToken.isAuthenticated()` can return `true`. Therefore, you cannot simply call `authentication.isAuthenticated()` to conclude that the user is logged in. Use `AuthenticationTrustResolver` to distinguish anonymous, remember-me, and fully authenticated states:

```java
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component
class AuthenticationState {

    private final AuthenticationTrustResolver trustResolver =
            new AuthenticationTrustResolverImpl();

    boolean isAnonymous(Authentication authentication) {
        return authentication == null || trustResolver.isAnonymous(authentication);
    }

    boolean isFullyAuthenticated(Authentication authentication) {
        return authentication != null
                && trustResolver.isFullyAuthenticated(authentication);
    }
}
```

`isAnonymous(...)` detects both missing authentication and anonymous tokens. `isFullyAuthenticated(...)` is useful when sensitive operations do not accept remember-me authentication. Choose the authentication level required by your business rules rather than treating every non-anonymous state as equivalent.

## 2. The API root can still serve anonymous users

A public API root can return service information, documentation links, and links describing how to authenticate. An unauthenticated client can still discover the entry point without knowing internal routes in advance.

For custom API relations, use stable extension relation URIs. Example vocabulary:

```java
import org.springframework.hateoas.LinkRelation;

public final class SecurityRelations {

    public static final LinkRelation AUTHENTICATION =
            LinkRelation.of("https://api.example.test/rels/authentication");

    public static final LinkRelation REGISTRATION =
            LinkRelation.of("https://api.example.test/rels/registration");

    public static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.test/rels/cancel");

    private SecurityRelations() {
    }
}
```

Because these relations are extension relation URIs, HAL should advertise them via CURIEs. Configure the namespace once:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HalRelationConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "acme",
                UriTemplate.of("https://api.example.test/rels/{rel}"));
    }
}
```

With this configuration, HAL serializes these relations as `acme:authentication`, `acme:registration`, and `acme:cancel`. Clients can expand the `acme` prefix via the `curies` link to obtain the full relation URI.

The `authentication` relation points to a resource describing how to authenticate. That resource can advertise supported mechanisms, the authorization server URI, or instructions for the client. It does not have to be an HTML login form, and it should not contain a username, password, or access token.

API root controller:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiRootController {

    private final AuthenticationState authenticationState;

    ApiRootController(AuthenticationState authenticationState) {
        this.authenticationState = authenticationState;
    }

    @GetMapping(value = "/api", produces = "application/hal+json")
    EntityModel<ApiRootRepresentation> root() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();
        EntityModel<ApiRootRepresentation> model = EntityModel.of(
                new ApiRootRepresentation("Order API"),
                Link.of("/auth", SecurityRelations.AUTHENTICATION));

        if (authenticationState.isAnonymous(authentication)) {
            model.add(Link.of("/register", SecurityRelations.REGISTRATION));
        }

        return model;
    }
}
```

DTO used in the example:

```java
public record ApiRootRepresentation(String name) {
}
```

The API root is publicly accessible, always includes the link describing authentication, and only advertises registration when policy allows open sign-up. The controller obtains the current authentication from `SecurityContextHolder`, avoiding putting it in the handler signature so security information is not treated as a URL parameter when building links.

The `/auth` path should point to the application's actual authentication endpoint or documentation. With OAuth 2.0/OIDC, this resource can guide the client to the authorization server or discovery metadata. With browser form login, the link can lead to the login page. With machine-to-machine bearer tokens, clients usually obtain tokens through an agreed token issuance mechanism outside the resource API. Describe the exact flow your system supports.

## 3. Security configuration for public and protected endpoints

Spring Security decides which endpoints anonymous users can access. Example stateless API configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api", "/api/**", "/auth", "/register", "/orders/**")
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers(HttpMethod.GET, "/api", "/auth", "/register", "/orders/**").permitAll()
                        .requestMatchers(HttpMethod.POST, "/register").permitAll()
                        .requestMatchers("/orders/**").authenticated()
                        .anyRequest().denyAll())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

This is an example API using HTTP Basic to demonstrate stateless authentication; production systems can use an OAuth 2.0 Resource Server with bearer tokens. HTTP Basic credentials can still be sent automatically by browsers on subsequent requests, so do not infer that stateless means free of CSRF risk. The example keeps default CSRF protection enabled. `permitAll()` only permits requests to reach public endpoints; it does not decide which representation should be returned or which links should appear.

If the application uses cookie/session authentication, CSRF protection must be considered for state-changing requests. Do not disable CSRF simply because an endpoint looks RESTful. With stateless bearer tokens sent in the `Authorization` header and not automatically attached by browsers, the CSRF policy may differ; configure it according to your actual credential mechanism.

## 4. Advertising action links only when the caller is permitted

Suppose anonymous users can view a public summary of an order, while only permitted users can cancel the order. A shared policy can decide cancellability:

```java
import java.util.UUID;

import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

enum OrderStatus {
    PENDING, PAID, SHIPPED, CANCELLED
}

record Order(UUID id, String ownerUsername, OrderStatus status) {
}

record OrderRepresentation(UUID id, String status) {

    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(order.id(), order.status().name());
    }
}

record CancelOrderRequest(String reason) {
}

@Component
class OrderAccessPolicy {

    private final AuthenticationTrustResolver trustResolver =
            new AuthenticationTrustResolverImpl();

    boolean canCancel(Authentication authentication, Order order) {
        if (authentication == null || trustResolver.isAnonymous(authentication)) {
            return false;
        }

        boolean hasAuthority = authentication.getAuthorities().stream()
                .anyMatch(authority ->
                        authority.getAuthority().equals("ORDER_CANCEL"));

        boolean ownsOrder = order.ownerUsername().equals(authentication.getName());

        return hasAuthority
                && ownsOrder
                && order.status() == OrderStatus.PENDING;
    }
}
```

The policy checks four conditions: the caller is authenticated, has the `ORDER_CANCEL` authority, is the owner of the order, and the order is still in `PENDING` state. A real system might include support staff permissions or tenant-scoped rules; place those rules in a reusable business policy.

The assembler uses the same policy to build the representation:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;
import org.springframework.security.core.Authentication;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    private final OrderAccessPolicy accessPolicy;

    OrderModelAssembler(OrderAccessPolicy accessPolicy) {
        this.accessPolicy = accessPolicy;
    }

    EntityModel<OrderRepresentation> toModel(
            Order order, Authentication authentication) {
        EntityModel<OrderRepresentation> model = EntityModel.of(
                OrderRepresentation.from(order),
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel());

        if (accessPolicy.canCancel(authentication, order)) {
            model.add(linkTo(methodOn(OrderCommandController.class)
                    .cancel(order.id(), null))
                    .withRel(SecurityRelations.CANCEL)
                    .andAffordance(afford(methodOn(OrderCommandController.class)
                            .cancel(order.id(), null))));
        }

        return model;
    }
}
```

When an anonymous user reads the public summary, the representation contains only the `self` link and public links. When an authenticated owner with the right authority reads it, the representation adds `cancel` together with the command affordance. Sharing `OrderAccessPolicy` keeps link-generation logic and action-execution logic consistent.

A client accepting `application/hal+json` sees the link; a client accepting `application/prs.hal-forms+json` can also read the affordance metadata. Negotiate HAL-FORMS when clients need to learn the HTTP method and input fields of the `POST` operation.

`Order`, `OrderStatus`, `OrderRepresentation.from(...)`, `OrderController`, and `OrderCommandController` are illustrative domain/application types. The example focuses on passing `Authentication` into the assembler and applying the policy; substitute your application's real models.

Minimal service contract for the examples:

```java
import java.util.UUID;

import org.springframework.security.core.Authentication;

interface OrderService {
    Order getReadable(UUID id, Authentication authentication);

    Order cancelIfAllowed(
            UUID id, CancelOrderRequest request, Authentication authentication);
}
```

The controller reading the resource can retrieve authentication from `SecurityContextHolder` and pass both to the service and assembler:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/orders/{id}", produces = {
            "application/hal+json", "application/prs.hal-forms+json"})
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();
        Order order = orderService.getReadable(id, authentication);
        return assembler.toModel(order, authentication);
    }
}
```

## 5. Do not let links reveal the existence of resources

Hiding action links is not enough if the representation itself leaks sensitive data. Before creating an `EntityModel`, the service must decide whether the caller is allowed to read the full resource or only view a public projection.

A clean separation is to have two queries or projections:

- `findPublicSummary(id)` returns only fields allowed to be public to everyone.
- `findVisibleTo(id, authentication)` checks permissions and returns a detailed representation for authorized callers.

If the API does not want to disclose whether a private resource exists, it can return `404 Not Found` for both nonexistent resources and unauthorized views, following a consistent security policy. If a resource is public but a particular action is forbidden, `403 Forbidden` may be more appropriate.

Do not build a full representation and simply strip sensitive links at the end. Data in the body, embedded resources, error messages, and metadata must also follow access policies.

## 6. Authentication links are not tokens or access grants

An `authentication` link only helps the client discover where or how to authenticate. It does not grant permissions, prove identity, or belong with credentials in a query string.

Do not design links like:

```text
/login?username=alice&password=secret
```

URLs can be recorded in browser history, access logs, proxy logs, analytics, and referrers. Send credentials via appropriate authentication mechanisms, such as an OAuth 2.0/OIDC authorization flow or an `Authorization` header according to the API contract.

Do not place access tokens into `href`, URI templates, or relation metadata. If a response includes a link to an authorization server, the client must still execute the flow and validate issuer, audience, redirect URI, and state/nonce per the protocol.

## 7. Anonymous, remember-me, and fully authenticated

Not all non-anonymous authentications carry the same level of trust. Spring Security can distinguish:

| State | Meaning | Policy example |
| --- | --- | --- |
| Anonymous | Identity not authenticated | Public resources and authentication discovery only |
| Remember-me | Login restored via remember-me token | Allow normal reads, require stronger authentication for sensitive actions |
| Fully authenticated | Caller authenticated fully via the current mechanism | Eligible for operations requiring full login, if authority and domain policy also allow |

`AuthenticationTrustResolver.isFullyAuthenticated(...)` returns false for both anonymous and remember-me authentication. However, being fully authenticated does not automatically imply business permission. You must still check authority, ownership, tenant, and resource state.

For example, changing a billing address might require full authentication, whereas reading order information might accept remember-me. Do not use a single login condition for every action.

## 8. Protecting command endpoints independently of links

Command endpoints must enforce authorization on their own. You can use method security for general authorities and verify resource-level conditions in the service:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.MediaType;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderCommandController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderCommandController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @PreAuthorize("hasAuthority('ORDER_CANCEL')")
    @PostMapping(value = "/orders/{id}/cancellations",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = {"application/hal+json", "application/prs.hal-forms+json"})
    EntityModel<OrderRepresentation> cancel(
            @PathVariable UUID id,
            @RequestBody CancelOrderRequest request) {

        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();
        Order updated = orderService.cancelIfAllowed(id, request, authentication);
        return assembler.toModel(updated, authentication);
    }
}
```

`@EnableMethodSecurity` was already enabled in the configuration earlier. `OrderService.cancelIfAllowed(...)` should reuse `OrderAccessPolicy.canCancel(...)` to check authority, owner, and state, while also checking concurrency conditions before writing data. If the client received the `cancel` link earlier but the state changed before the request was sent, the endpoint must reject the operation based on the new state.

Do not treat URLs as capability tokens. Anyone can copy an `href`; the server must re-authenticate and re-authorize on every request.

## 9. Caching caller-dependent representations

If an anonymous user's representation differs from a logged-in user's representation, responses may contain different links per caller. Shared caches must not serve one user's representation to another.

For personalized representations, consider:

```http
Cache-Control: private
Vary: Authorization, Cookie
```

`private` prevents shared caches from storing the response as a shared representation; `Vary` helps caches distinguish requests by the relevant headers when caching policy allows. For sensitive data, you can use `Cache-Control: no-store`. `Vary` does not replace authorization and does not make a private response safe to cache publicly.

Public representations that are identical for all callers can have their own cache policy. Do not mark a response containing personalized links as `public` merely because the DTO body holds no sensitive data; the links themselves disclose the caller's capabilities and permission context.

## 10. Testing anonymous and authenticated users

Spring Security Test provides `@WithAnonymousUser` and `@WithMockUser` to populate the security context in MockMvc tests. Example testing the public API root:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.security.core.Authentication;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.http.MediaType;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AnonymousLinksTest {

    private static final UUID ORDER_ID =
            UUID.fromString("a6a1f2b4-1f0d-4a7c-8e12-123456789abc");
    private static final Order PENDING_ORDER =
            new Order(ORDER_ID, "alice", OrderStatus.PENDING);

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @Test
    @WithAnonymousUser
    void anonymousCanDiscoverAuthentication() throws Exception {
        mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath(
                        "$._links['acme:authentication'].href")
                        .exists())
                .andExpect(jsonPath(
                        "$._links['acme:registration'].href")
                        .exists());
    }
}
```

The JSONPath expressions above verify the relation names shortened with the `acme` CURIE prefix configured earlier.

Testing that action links appear only for authorized users:

Add the following two methods to `AnonymousLinksTest` from earlier:

```java
@Test
@WithAnonymousUser
void anonymousDoesNotReceiveCancelLink() throws Exception {
    given(orderService.getReadable(eq(ORDER_ID), any(Authentication.class)))
            .willReturn(PENDING_ORDER);

    mockMvc.perform(get("/orders/{id}", ORDER_ID)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links['acme:cancel']").doesNotExist());
}

@Test
@WithMockUser(username = "alice", authorities = "ORDER_CANCEL")
void authorizedOwnerReceivesCancelLink() throws Exception {
    given(orderService.getReadable(eq(ORDER_ID), any(Authentication.class)))
            .willReturn(PENDING_ORDER);

    mockMvc.perform(get("/orders/{id}", ORDER_ID)
                    .accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links['acme:cancel'].href").exists())
            .andExpect(jsonPath("$._templates").exists());
}
```

Both tests assume `ORDER_ID` is owned by `alice`, the service returns a `PENDING` order, and the endpoint allows anonymous users to read the public summary. If the API does not expose that resource publicly, the anonymous test should expect `401` or `404` per policy rather than expecting a representation.

`@MockitoBean` was introduced in Spring Framework 6.2. For older Spring Boot/Spring Framework versions, replace it with `@MockBean` if the project uses that annotation.

## 11. Testing that endpoints still reject unauthorized requests

Hiding links is only part of the contract. You must test the command endpoint directly to ensure anonymous users cannot perform actions by constructing URLs themselves:

```java
@Test
@WithAnonymousUser
void anonymousCannotCancelOrderDirectly() throws Exception {
    mockMvc.perform(post("/orders/{id}/cancellations", ORDER_ID)
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"reason\":\"Requested by caller\"}"))
            .andExpect(status().isUnauthorized());
}
```

The status code depends on `AuthenticationEntryPoint` and security configuration. Stateless REST APIs typically return `401 Unauthorized`; form-login applications may redirect to the login page (`302`). Verify the response matches the implemented API contract.

An authenticated user lacking the required authority usually receives `403 Forbidden`:

```java
@Test
@WithMockUser(username = "alice", authorities = "ORDER_READ")
void authenticatedUserWithoutCancelAuthorityIsForbidden() throws Exception {
    mockMvc.perform(post("/orders/{id}/cancellations", ORDER_ID)
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"reason\":\"Requested by caller\"}"))
            .andExpect(status().isForbidden());
}
```

If CSRF is enabled and the request uses cookie/session authentication, include `.with(csrf())` for valid POST tests or corresponding authorization tests. A request missing a CSRF token can be rejected before reaching authorization logic. For stateless bearer-token APIs, configure CSRF according to your application's actual threat model.

## 12. Anonymous links and content negotiation

The API root may expose HAL to anonymous users, whereas an HTML login page and API representations may use different media types. Do not assume every authentication link leads to a HAL response.

- A link to authentication metadata may return `application/hal+json`.
- A browser login page may return `text/html`.
- An OAuth2 authorization endpoint typically performs protocol redirects.
- A token endpoint accepts requests per the OAuth2 contract, not an arbitrary resource API form.

Clients should read the relation and follow the link with an `Accept` header appropriate for the target resource. If a link leads to another origin or media type, the client must follow the corresponding protocol rules.

## 13. Common pitfalls

**Using `isAuthenticated()` to identify logged-in users:** anonymous tokens can also return true. Use `AuthenticationTrustResolver`.

**Advertising all actions to anonymous users:** clients see unauthorized capabilities. Use a policy to build links based on caller and domain state.

**Assuming hiding links is enough security:** clients can call URLs directly. Protect endpoints and services with real authorization.

**Putting passwords or tokens in query strings:** URLs can be saved in logs and history. Use proper authentication protocols and headers.

**Returning the full resource and only stripping sensitive links:** the body or embedded resources can still leak data. Build a separate public projection and check read permissions before serialization.

**Using relations without clear semantics:** clients struggle to discover authentication flows. Use documented relations and stable URIs for custom relations.

**Shared caching of personalized representations:** one user's links may be served to another caller. Use private/no-store and configure appropriate cache variations.

**Testing only representations without testing command endpoints:** links are hidden, yet the server may still allow unauthorized requests. Test both links and direct requests.

## 14. Design checklist for anonymous user links

- Identify which endpoints are truly public.
- Distinguish anonymous, remember-me, and fully authenticated callers.
- Use `AuthenticationTrustResolver`, not `isAuthenticated()` alone.
- Advertise meaningful authentication or registration links with valid targets.
- Never put credentials into `href` or query parameters.
- Create a separate public projection when anonymous users may see only a subset of data.
- Add action links only when the caller has permission and domain state allows it.
- Share the same policy between link assemblers and service authorization.
- Protect command endpoints even when links are not advertised.
- Test anonymous users, authorized users, and users lacking permission.
- Test response status codes against the actual `AuthenticationEntryPoint`.
- Protect personalized representations from shared caches.
- Verify content negotiation for authentication resources and API resources.

Links for anonymous users keep an API discoverable from a public starting point while accurately expressing the capabilities the current caller is allowed to see. When Spring HATEOAS generates links from `Authentication` and domain policies, and Spring Security protects every endpoint independently, clients can navigate appropriately without turning hypermedia into an authorization vulnerability.

## References

- [Spring Security Reference – Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html)
- [Spring Security Reference – Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [Spring Security Reference – Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring HATEOAS Reference – Representation models and links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
