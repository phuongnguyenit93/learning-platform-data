# Links for Authenticated Users

A REST API may return the same resource to multiple users, yet the actions they are allowed to perform differ. An order viewer may only be allowed to read the status; a processor may be allowed to approve orders; a manager may be allowed to cancel or issue refunds. Hypermedia lets the server advertise the links corresponding to the actions currently available to the current user.

In Spring HATEOAS, a controller or assembler can add links based on `Authentication`, authorities, and resource access policies. For example, only add the `approve` link when the user is logged in, holds the `order:approve` permission, is an eligible subject, and the order is still in `PENDING` state.

Links only help the client discover actions. They do not grant permission and do not replace checking permissions when a request actually arrives at the server. This lesson explains how to generate links per authenticated user, protect endpoints with Spring Security, enforce resource-level permissions, handle caching of private representations, and test both link visibility and rejection of unauthorized requests.

## 1. Authentication and authorization in representations

Two concepts must be kept separate:

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is sending the request? | User `alice` is logged in |
| Authorization | What is that user allowed to do on this resource? | `alice` has permission to read order 42 but cannot approve the order |

Spring Security provides the `Authentication` object to represent the authenticated identity and its `GrantedAuthority` instances. The application can use this information to decide which links should appear in the representation.

For example, an order can be represented as follows:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "acme:approve": {
      "href": "https://api.example.com/api/orders/42/approval"
    }
  }
}
~~~

A user with read-only permission receives `self`, whereas a user with approval permission who satisfies the business conditions also receives `acme:approve`. The same resource URI can return different sets of links depending on identity, permissions, and current state.

This enables clients to build UIs based on the actions the server advertises. The client does not need to guess permissions from role names or replicate all business rules on its own.

## 2. An available link is not proof of granted permission

An action link is discovery information. The client sees the link to know that the server advertised that capability when the representation was created. Between the GET and when the client sends a POST, the user's permissions or the resource state can change.

For example:

1. `alice` GETs order 42 while the order is `PENDING`.
2. The server advertises the `approve` link.
3. Another employee approves the order first.
4. `alice` sends a POST to the old link.
5. The server must re-check the state and reject the operation if the order is no longer pending approval.

Therefore, the server needs two decision layers:

- When building the representation: decide which links are advertised for the current user.
- When handling an action request: re-check authentication, authority, resource-level permissions, and business conditions.

Seeing a URI must never be treated as an access right. A user can save an old link, craft a request manually, or call an endpoint directly without going through the UI.

## 3. Reading Authentication in Spring MVC

Spring MVC can inject `Authentication` directly into a controller parameter:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @GetMapping("/api/orders/{id}")
    public EntityModel<OrderDto> getOrder(
            @PathVariable Long id,
            Authentication authentication
    ) {
        Order order = orderService.getVisibleOrder(id, authentication);
        return orderAssembler.toModel(order, authentication);
    }
}
~~~

`Authentication` provides `getName()`, `getAuthorities()`, `getPrincipal()`, and authentication status. The controller can pass this object to the assembler or policy to decide links.

In applications using `@AuthenticationPrincipal`, the controller can also receive the principal already converted to the application's user type. This is useful when policies need a mapped user ID or tenant ID:

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;

@GetMapping("/api/orders/{id}")
public EntityModel<OrderDto> getOrder(
        @PathVariable Long id,
        @AuthenticationPrincipal AppUserPrincipal principal
) {
    Order order = orderService.getVisibleOrder(id, principal);
    return orderAssembler.toModel(order, principal);
}
~~~

In some configurations, an anonymous request still carries an `Authentication` of type `AnonymousAuthenticationToken`; do not check only `authentication != null` or `authentication.isAuthenticated()` to conclude the user is logged in. Use appropriate authorities/policies and explicitly exclude anonymous authentication.

## 4. Placing permission rules in a dedicated policy

Avoid scattering role-check expressions across controllers. You can group link-decision rules into a policy bean so they are easy to test and reuse:

~~~java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.stereotype.Component;

@Component
public class OrderActionPolicy {

    public boolean canApprove(
            Authentication authentication,
            Order order
    ) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        boolean hasAuthority = authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .anyMatch("order:approve"::equals);

        boolean isOwner = order.getCreatedBy()
                .equals(authentication.getName());

        return hasAuthority
                && isOwner
                && order.getStatus() == OrderStatus.PENDING;
    }
}
~~~

The example policy requires three conditions simultaneously: the user is logged in, has the `order:approve` authority, and is the creator of the order currently in `PENDING` state. Real-world rules may allow supervisors to approve others' orders or check tenant, business unit, and approval limits.

The policy returns a boolean so the controller can decide whether to add the link. Use the same business rules when protecting the action endpoint; do not maintain two nearly identical versions of the rules that can drift apart over time.

## 5. Adding action links only when the user has sufficient permission

Spring HATEOAS provides `WebMvcLinkBuilder` to build links from controller mappings. Example:

Define the action relation as a constant to keep the vocabulary stable:

~~~java
import org.springframework.hateoas.LinkRelation;

public final class OrderRelations {

    public static final LinkRelation APPROVE =
            LinkRelation.of("https://api.example.com/rels/approve");

    private OrderRelations() {
    }
}
~~~

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

@RestController
public class OrderController {

    private final OrderService orderService;
    private final OrderActionPolicy actionPolicy;

    public OrderController(
            OrderService orderService,
            OrderActionPolicy actionPolicy
    ) {
        this.orderService = orderService;
        this.actionPolicy = actionPolicy;
    }

    @GetMapping("/api/orders/{id}")
    public EntityModel<OrderDto> one(
            @PathVariable Long id,
            Authentication authentication
    ) {
        Order order = orderService.getVisibleOrder(id, authentication);

        EntityModel<OrderDto> model = EntityModel.of(
                OrderDto.from(order),
                linkTo(methodOn(OrderController.class).one(id))
                        .withSelfRel()
        );

        if (actionPolicy.canApprove(authentication, order)) {
            Link approve = linkTo(methodOn(OrderController.class)
                    .approve(id))
                    .withRel(OrderRelations.APPROVE);

            model.add(approve);
        }

        return model;
    }

    @PostMapping("/api/orders/{id}/approval")
    public ResponseEntity<Void> approve(@PathVariable Long id) {
        orderService.approve(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

`methodOn(...)` lets Spring HATEOAS inspect the handler method mapping to construct the URI; it does not execute the `approve` action. `OrderRelations.APPROVE` is a centrally defined relation, such as the extension relation `https://api.example.com/rels/approve`, serialized using a CURIE if the application configures HAL CURIEs.

`getVisibleOrder(...)`, `OrderDto.from(...)`, `OrderRelations`, and the domain types are application components. Loading the order must also enforce read-access rules so users do not see resources outside their scope.

If the policy returns `false`, the representation omits the `approve` link. The client can hide the approve button or render a read-only view without having to infer authorities itself.

## 6. Protecting actions with method security

Protecting links in representations is not enough. The method that performs the action must be protected independently with Spring Security. With modern method security, enable annotations via `@EnableMethodSecurity`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

Then place `@PreAuthorize` on the service method:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    @Transactional
    @PreAuthorize("@orderAuthorization.canApprove(authentication, #orderId)")
    public void approve(@P("orderId") Long orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        order.approve();
    }
}
~~~

The `orderAuthorization` bean referenced in SpEL loads the resource and evaluates the same permission rules before the method is invoked:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderAuthorization")
public class OrderAuthorization {

    private final OrderRepository orderRepository;
    private final OrderActionPolicy actionPolicy;

    public OrderAuthorization(
            OrderRepository orderRepository,
            OrderActionPolicy actionPolicy
    ) {
        this.orderRepository = orderRepository;
        this.actionPolicy = actionPolicy;
    }

    public boolean canApprove(
            Authentication authentication,
            Long orderId
    ) {
        return orderRepository.findById(orderId)
                .filter(order -> actionPolicy.canApprove(authentication, order))
                .isPresent();
    }
}
~~~

When the policy denies access, Spring Security blocks the service call and throws an access-denied error. For HTTP requests, Spring Security's exception translation converts the result into the configured response, typically `403 Forbidden` for an authenticated user lacking sufficient permissions.

Method security is not enabled automatically just by adding the Spring Boot Security starter. You must declare `@EnableMethodSecurity` in the application context. In addition, the annotations guard calls routed through a Spring proxy; calling a protected method from another method on the same object (self-invocation) can bypass the proxy. Place the protection boundary on a service bean invoked from outside.

## 7. Combining request-level security and method-level security

Request-level authorization protects the HTTP surface; method-level authorization protects business operations. You can configure `SecurityFilterChain` to permit GET requests to public resources and require login for write operations:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers(HttpMethod.GET, "/api/orders/**")
                            .permitAll()
                        .requestMatchers(HttpMethod.POST, "/api/orders/**")
                            .authenticated()
                        .anyRequest().denyAll()
                )
                .build();
    }
}
~~~

This is an illustrative configuration for an API that allows viewing public representations while requiring a logged-in user to send POST requests. The service method still checks the `order:approve` permission and permissions on the specific order. If the API does not allow anonymous reads, require `authenticated()` for GET or apply an appropriate policy.

When using method security annotations, methods without annotations are not automatically protected. Maintain a catch-all rule in `HttpSecurity` rather than leaving new routes unintentionally accessible by default. The `anyRequest().denyAll()` rule in the example requires the application to explicitly declare any other routes it intends to allow.

## 8. Distinguishing 401 and 403

These two common responses have distinct meanings:

| Status | Meaning | Example |
| --- | --- | --- |
| `401 Unauthorized` | The request lacks valid authentication credentials | Missing, invalid, or expired token |
| `403 Forbidden` | Authenticated, but not permitted to perform the operation | User lacks the `order:approve` authority |

The name `401 Unauthorized` in HTTP can be misleading, but its actual meaning is that valid authentication is required. In web applications using form login, anonymous requests may be redirected to the login page instead of returning JSON 401; APIs usually configure an authentication entry point to return the appropriate response.

When a user is logged in without sufficient permissions, do not return a representation pretending the operation succeeded. Return errors consistently with the API contract. For resources whose existence must not be revealed, the application may choose to respond with `404 Not Found` per its security policy, but it must apply this consistently and avoid leaks through timing or messages.

## 9. Resource-level and tenant-level permissions

Checking only a broad role such as `ROLE_USER` or `ROLE_ADMIN` is usually not enough. A user may have the `order:read` permission yet only be allowed to read orders belonging to their tenant. Similarly, two users may both have the `order:approve` authority yet only be allowed to approve orders in their assigned group.

Policies should consider multiple factors:

- User identity or subject ID.
- Required authority for the action.
- Owner, assignee, or group responsible for the resource.
- Tenant or organizational scope.
- Business state at the time of evaluation.
- Approval limits, deadlines, or conditions.

Do not take an `id` supplied by the client as proof that the user owns the resource. Load the resource on the server and compare against the authenticated identity/tenant. These checks must be re-executed when the action endpoint handles the request.

## 10. Do not let assemblers read global SecurityContext implicitly

Reading identity via `SecurityContextHolder` works, but an assembler becomes harder to test and coupled to thread context if it pulls global state on its own. A cleaner approach is to pass `Authentication` or the principal into the model-building method:

~~~java
public EntityModel<OrderDto> toModel(
        Order order,
        Authentication authentication
) {
    EntityModel<OrderDto> model = EntityModel.of(
            OrderDto.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId()))
                    .withSelfRel()
    );

    if (actionPolicy.canApprove(authentication, order)) {
        model.add(linkTo(methodOn(OrderController.class)
                .approve(order.getId()))
                .withRel(OrderRelations.APPROVE));
    }

    return model;
}
~~~

The controller obtains `Authentication` from the request and passes it to the assembler. This makes dependencies explicit, simplifies writing unit tests per user, and avoids implicit reliance on thread-local context in asynchronous tasks.

If representations are built inside a background job, message listener, or scheduled task, do not assume a current HTTP user exists. Explicitly pass a service identity or appropriate policy context, or build a non-personalized representation when there is no user context.

## 11. Permission-based links must not leak sensitive information

When creating representations, expose only links and metadata appropriate for the user:

- Do not put internal role names, SpEL rules, or detailed denial reasons into `title` or URIs.
- Do not put access tokens, session IDs, secrets, or authorization metadata into links.
- Do not advertise links to resources the user is not allowed to read just so the client runs into an error.
- Do not use link hiding as a mechanism to conceal data inside the payload.
- Do not serialize an entity containing sensitive fields merely because the client has no link to the related action.

Permission to read a representation and permission to perform an action are two separate decisions. A user might be permitted to view basic order details without being permitted to view the shipping address or payment information. Restrict payloads with appropriate DTOs/projections and enforce authorization for each resource.

## 12. Caching personalized representations

If HAL representations vary by user, responses may differ even for the same URI. For instance, `alice` sees the `approve` link while `bob` does not. A shared cache that stores one person's response and serves it to another can leak inappropriate capabilities or metadata.

For representations containing links dependent on identity or permissions, consider:

~~~http
Cache-Control: private
~~~

If the data is sensitive or permissions change frequently, you can use:

~~~http
Cache-Control: no-store
~~~

`private` prevents shared caches from storing the response, while still allowing the client's private cache. `no-store` instructs caches not to store the response at all. If the system caches by authentication header or cookie, design cache keys and `Vary` properly; adding `Vary` alone does not replace safe cache configuration.

Do not cache a personalized representation in a shared cache keyed solely by URI. Consider the validity lifetime of authorities, memberships, ownership, and business state when selecting a cache policy.

## 13. CSRF when action links use POST

If an API uses session cookies for browser authentication, POST/PUT/PATCH/DELETE typically require CSRF protection. Advertising an action link in HAL does not make the request safe from CSRF.

For browser applications using cookies, keep CSRF protection enabled and supply tokens in a way the client can include in requests. Only disable CSRF after evaluating your authentication model and threat model—for example, a stateless API using bearer tokens in headers where credentials are not attached automatically like cookies.

Do not use GET to perform state-changing operations such as approve or refund simply because clients follow GET links easily. Data-mutating actions require HTTP methods with proper semantics and protections.

## 14. Testing link-decision policies

Policies can be tested independently with different user and state cases:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

class OrderActionPolicyTest {

    private final OrderActionPolicy policy = new OrderActionPolicy();

    @Test
    void allowsOwnerWithApproveAuthorityForPendingOrder() {
        var authentication = new UsernamePasswordAuthenticationToken(
                "alice",
                "n/a",
                List.of(new SimpleGrantedAuthority("order:approve"))
        );
        Order order = Order.pending(42L, "alice");

        assertThat(policy.canApprove(authentication, order)).isTrue();
    }

    @Test
    void hidesApproveForUserWithoutAuthority() {
        var authentication = new UsernamePasswordAuthenticationToken(
                "alice",
                "n/a",
                List.of(new SimpleGrantedAuthority("order:read"))
        );
        Order order = Order.pending(42L, "alice");

        assertThat(policy.canApprove(authentication, order)).isFalse();
    }

    @Test
    void hidesApproveForNonOwner() {
        var authentication = new UsernamePasswordAuthenticationToken(
                "bob",
                "n/a",
                List.of(new SimpleGrantedAuthority("order:approve"))
        );
        Order order = Order.pending(42L, "alice");

        assertThat(policy.canApprove(authentication, order)).isFalse();
    }
}
~~~

`Order.pending(...)` is an illustrative factory method on the domain model. In a real application, construct entities with the corresponding state and owner. You can add cases for anonymous tokens, already-approved orders, mismatched tenants, and managers with special privileges.

## 15. Testing appearing and disappearing links with MockMvc

Integration tests should verify representations under two different identities. The example below assumes the controller accepts `Authentication` and adds `acme:approve` only when the policy returns `true`:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(WebSecurityConfiguration.class)
class OrderLinksSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @MockBean
    OrderActionPolicy actionPolicy;

    @Test
    void exposesApproveLinkToAuthorizedUser() throws Exception {
        Order order = Order.pending(42L, "alice");
        when(orderService.getVisibleOrder(eq(42L), any()))
                .thenReturn(order);
        when(actionPolicy.canApprove(any(), eq(order)))
                .thenReturn(true);

        mockMvc.perform(get("/api/orders/42")
                        .with(user("alice").authorities(
                                new SimpleGrantedAuthority("order:approve")
                        )))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links['acme:approve'].href").exists());
    }

    @Test
    void omitsApproveLinkForReadOnlyUser() throws Exception {
        Order order = Order.pending(42L, "alice");
        when(orderService.getVisibleOrder(eq(42L), any()))
                .thenReturn(order);
        when(actionPolicy.canApprove(any(), eq(order)))
                .thenReturn(false);

        mockMvc.perform(get("/api/orders/42")
                        .with(user("alice").authorities(
                                new SimpleGrantedAuthority("order:read")
                        )))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links['acme:approve']").doesNotExist());
    }
}
~~~

This test illustrates link verification. `WebMvcTest` may need additional imports for HAL configuration, assemblers, and security depending on your application structure. The `spring-security-test` test dependency is required to use the `user(...)` request post-processor.

## 16. Testing method security on action services

Test protected service methods to confirm users cannot perform an operation simply by crafting a URL or calling the service directly:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class OrderServiceAuthorizationTest {

    @Autowired
    OrderService orderService;

    @Test
    @WithMockUser(username = "alice", authorities = "order:read")
    void deniesApproveWhenUserHasOnlyReadAuthority() {
        assertThatThrownBy(() -> orderService.approve(42L))
                .isInstanceOf(AccessDeniedException.class);
    }
}
~~~

The test requires `@EnableMethodSecurity` to be enabled and the `orderAuthorization` bean to be registered. Because the policy is enforced before the method body runs, the request is rejected even if a client knows the URL or calls the service through another path within the application context.

In HTTP integration tests using session cookies, POST requests also need a CSRF token, for example via Spring Security Test's `csrf()` request post-processor. If request-level rules block anonymous users before method security runs, test both HTTP status codes and service methods separately to confirm the intended protective layer is active. Test anonymous callers to confirm the endpoint returns 401 or redirects to login according to the authentication entry point configuration.

## 17. Common pitfalls

**Hiding links without protecting endpoints.** Clients can call URIs directly. Protect service methods or controllers with Spring Security.

**Checking only broad roles.** Also verify owner, tenant, assignment, and resource state when business rules require them.

**Treating `Authentication.isAuthenticated()` as sufficient to exclude anonymous callers.** Anonymous authentication can be marked authenticated. Check for anonymous tokens or use an appropriate principal-identifying policy.

**Putting all permission logic in controllers.** Extract policies into beans so they can be reused both when building links and when checking actions.

**Reading `SecurityContextHolder` implicitly inside assemblers.** Pass `Authentication` or the principal into the assembler to keep dependencies explicit and easy to test.

**Trusting stale links.** Permissions and state can change after a GET. Re-check when the action request arrives.

**Exposing sensitive fields even when links are hidden.** Restrict payloads using DTOs/projections and read authorization on resources.

**Shared caching of private responses.** Links can vary by user. Use an appropriate cache policy such as `private` or `no-store`.

**Disabling CSRF just because an API uses hypermedia.** Action links do not alter the threat model of cookie-based authentication.

**Having no default rule for new endpoints.** Maintain a catch-all authorization rule in `HttpSecurity`, because unannotated methods are not protected automatically.

## 18. Key takeaways

Spring HATEOAS can generate user-specific representations by adding or omitting links based on `Authentication`, `GrantedAuthority`, ownership, tenant, and business state. Place this logic in testable policies and pass `Authentication` explicitly into controllers or assemblers.

Links only advertise capabilities at the time a representation is created. They are not proof of granted permission and do not replace endpoint authorization. Enable `@EnableMethodSecurity`, use `@PreAuthorize` or an authorization service to re-check actions when requests arrive, and maintain comprehensive request-level security rules.

Personalized representations need safe cache policies; POST actions in cookie-based applications still require CSRF protection. Test both link visibility/omission per user and endpoint rejection of unauthorized requests to ensure client and server follow the same access policy.

## References

- [Spring Security Reference – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference – Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [Spring Security Reference – Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security API – Authentication](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/Authentication.html)
- [Spring HATEOAS Reference – Link building](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
