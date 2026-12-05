# Scope-based Resources

In a REST API, an access token can carry **scopes** describing the groups of operations a client is allowed to request, such as reading orders, creating orders, or canceling orders. When Spring Security validates the token, scopes can be mapped into authorities to protect endpoints. Spring HATEOAS adds a discovery layer: responses advertise only the links matching the permissions and state of the current resource.

Scopes help define permissions at the API or feature-group level. They do not by themselves decide whether a user can access every order. A caller with the orders.read scope may still only be permitted to read orders belonging to their tenant; a caller with orders.cancel still cannot cancel a shipped order. Therefore, scopes must be combined with resource-level, tenant-level, and business-state authorization.

## What is a scope?

An OAuth 2.0 scope is a string identifier of permission issued by an authorization server to a client or principal. For example, a token might contain:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders.read orders.cancel",
  "tenant_id": "tenant-42"
}
~~~

In this example:

- orders.read allows calling order-reading operations.
- orders.cancel allows requesting order-cancellation operations.
- tenant_id is a system-specific claim identifying the tenant, not an OAuth scope.
- iss, aud, the signature, and token expiration allow the resource server to verify the token was issued for the right system and is still valid.

Scope names are part of the contract between the authorization server, resource server, and client. Name them after resources and actions using a consistent convention such as orders.read, orders.write, orders.cancel. Scopes should be specific enough for least-privilege access, without creating a scope per individual data record.

## How scopes map to authorities in Spring Security

With Spring Security OAuth2 Resource Server, JwtAuthenticationProvider validates the JWT and JwtGrantedAuthoritiesConverter converts scope claims into GrantedAuthority instances. By default, the converter reads the scope or scp claim, splits space-separated values, and prepends the SCOPE_ prefix.

For example, the claim:

~~~json
{
  "scope": "orders.read orders.cancel"
}
~~~

maps to two authorities:

~~~text
SCOPE_orders.read
SCOPE_orders.cancel
~~~

Accordingly, authorization rules usually check authorities prefixed with SCOPE_ rather than checking raw scope strings directly.

## Configuring a Resource Server for JWT

Add the resource server dependency matching your application's Spring Boot/Spring Security version. With Spring Boot, configure the issuer URI so Spring can discover public keys and verify JWTs:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com
~~~

Declare the security filter chain:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    HttpMethod.POST,
                    "/orders/*/cancellation"
                ).hasAuthority("SCOPE_orders.cancel")
                .requestMatchers(
                    HttpMethod.GET,
                    "/orders/**"
                ).hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.POST,
                    "/orders/**"
                ).hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

Matcher order matters: the POST matcher for cancellation is placed before the general POST matcher so the orders.cancel scope applies to that specific action. Other requests must be authenticated and are subject to their corresponding rules.

The example above demonstrates protection by HTTP method and path. In a real system, filter chains or matchers can be separated by API version, audience, and resource type. Ensure JWT issuer, signature, expiration, and audience are validated as required by your system; simply reading the scope claim without verifying the token is insufficient.

## When the scope claim uses a different name

Some identity providers use a custom claim such as permissions or a different claim structure. In that case, customize JwtGrantedAuthoritiesConverter:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Configuration
class JwtAuthorityConfiguration {

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtGrantedAuthoritiesConverter authoritiesConverter =
            new JwtGrantedAuthoritiesConverter();

        authoritiesConverter.setAuthoritiesClaimName("permissions");
        authoritiesConverter.setAuthorityPrefix("SCOPE_");

        JwtAuthenticationConverter authenticationConverter =
            new JwtAuthenticationConverter();
        authenticationConverter.setJwtGrantedAuthoritiesConverter(
            authoritiesConverter);

        return authenticationConverter;
    }
}
~~~

Register the converter in the resource server:

~~~java
.oauth2ResourceServer(oauth2 -> oauth2
    .jwt(jwt -> jwt.jwtAuthenticationConverter(
        jwtAuthenticationConverter)))
~~~

This configuration snippet goes inside the SecurityFilterChain bean, injecting the converter via constructor or method parameter. If the permissions claim holds a collection of strings, the converter can convert each element into an authority. If the identity provider emits nested structures or non-string values, implement a custom converter rather than assuming the default structure.

Do not arbitrarily change authority prefixes across environments. Scope names and mapping rules must align with the authorization server and test contracts.

## Distinguishing scope, role, and resource permissions

These three concepts are often combined, but they answer different questions:

| Concept | Question | Example |
| --- | --- | --- |
| Scope | Which group of API operations may the client/principal call? | orders.read, orders.cancel |
| Role | Which functional group or responsibility does the user belong to? | ROLE_SUPPORT, ROLE_MANAGER |
| Resource permission | Which specific records may the user act on? | Read only orders belonging to their own tenant |

A scope is not necessarily equivalent to a role. Scopes are typically granted to an access token based on client, user, and authorization grant. Roles categorize users or groups. Resource permissions require inspecting record attributes, tenant, owner, and business state.

Do not use orders.read as a substitute for all ownership checks. If you only check scope on GET /orders/{id}, a user with read scope could try changing IDs to access another tenant's orders.

## Protecting a specific resource

Enable method security to check permissions at the controller or service layer:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Example policy checking both scope and tenant:

~~~java
import java.util.UUID;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderAuthorization")
class OrderAuthorization {

    private final OrderRepository orderRepository;
    private final TenantResolver tenantResolver;

    OrderAuthorization(
            OrderRepository orderRepository,
            TenantResolver tenantResolver) {
        this.orderRepository = orderRepository;
        this.tenantResolver = tenantResolver;
    }

    public boolean canRead(Authentication authentication, UUID orderId) {
        if (!hasScope(authentication, "orders.read")) {
            return false;
        }

        return orderRepository.existsByIdAndTenantId(
            orderId,
            tenantResolver.tenantId(authentication)
        );
    }

    public boolean canCancel(Authentication authentication, UUID orderId) {
        if (!hasScope(authentication, "orders.cancel")) {
            return false;
        }

        return orderRepository.findByIdAndTenantId(
                orderId,
                tenantResolver.tenantId(authentication))
            .filter(order -> order.getStatus() == OrderStatus.PENDING)
            .isPresent();
    }

    private boolean hasScope(Authentication authentication, String scope) {
        String requiredAuthority = "SCOPE_" + scope;

        return authentication.getAuthorities().stream()
            .anyMatch(authority ->
                authority.getAuthority().equals(requiredAuthority));
    }
}
~~~

TenantResolver is an application component that extracts the verified tenant from claims or the principal. Do not accept a client-supplied tenant ID from a query parameter as the sole basis for granting access. The repository methods illustrate tenant-scoped queries; declare them in your actual repository.

Apply the policy on the endpoint:

~~~java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/orders/{id}")
@PreAuthorize("@orderAuthorization.canRead(authentication, #id)")
EntityModel<OrderRepresentation> one(@P("id") @PathVariable UUID id) {
    // Load representation and build links.
}
~~~

@P("id") names the parameter explicitly in method security expressions. You can rely on parameter names compiled with the -parameters flag, but an explicit annotation avoids depending on compiler settings.

For data-mutating operations, place authorization at the service/application layer or protect service methods as well so every call path is governed by the same policy. Do not protect only the controller if the same business logic is also invoked from message listeners, schedulers, or another API.

## Filtering collections by tenant directly in the query

The orders.read scope may permit accessing the collection endpoint, yet the collection must still contain only the orders the principal is permitted to see. Apply tenant/ownership filters directly in the query:

~~~java
import java.util.UUID;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<Order, UUID> {

    Page<Order> findAllByTenantId(UUID tenantId, Pageable pageable);

    boolean existsByIdAndTenantId(UUID id, UUID tenantId);

    Optional<Order> findByIdAndTenantId(UUID id, UUID tenantId);
}
~~~

The controller obtains the tenant from the authenticated principal and calls the scoped query:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.security.core.Authentication;

@GetMapping("/orders")
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
PagedModel<EntityModel<OrderRepresentation>> all(
        Pageable pageable,
        Authentication authentication) {

    UUID tenantId = tenantResolver.tenantId(authentication);
    Page<Order> orders = orderRepository.findAllByTenantId(
        tenantId, pageable);

    return orderAssembler.toModel(orders, authentication);
}
~~~

Here `toModel(Page<Order>, Authentication)` is a custom collection method on the assembler: it transforms each element using conditional policies and builds a `PagedModel` with metadata and navigation links. You must implement this method in your application; the example focuses on the key point that the query already filters by tenant before pagination.

Do not load all orders and filter them in Java after querying. Doing so can leak data via total element counts, pagination metadata, logs, caches, or filtering bugs. With pagination, queries must apply the tenant predicate before computing total counts and building page metadata.

@PostFilter can be useful for small collections in certain cases, but it is unsuitable as a replacement for tenant-scoped queries on large paginated datasets. Post-query filtering can produce inaccurate metadata and waste memory.

## Advertising links only when scope and state allow

Spring HATEOAS helps responses describe available capabilities. For instance, an order in PENDING state includes the cancel link only when the user both holds the orders.cancel scope and is permitted to act on that order.

Define a dedicated relation for the action:

~~~java
import org.springframework.hateoas.LinkRelation;

final class OrderRelations {

    static final LinkRelation CANCEL =
        LinkRelation.of(
            "https://api.example.com/rels/cancel-order");

    private OrderRelations() {
    }
}
~~~

The assembler accepts Authentication and the policy to add links conditionally:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

record OrderRepresentation(UUID id, String status) {
    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(order.getId(), order.getStatus().name());
    }
}

@Component
class OrderModelAssembler {

    private final OrderAuthorization orderAuthorization;

    OrderModelAssembler(OrderAuthorization orderAuthorization) {
        this.orderAuthorization = orderAuthorization;
    }

    EntityModel<OrderRepresentation> toModel(
            Order order,
            Authentication authentication) {

        EntityModel<OrderRepresentation> model =
            EntityModel.of(OrderRepresentation.from(order));

        model.add(linkTo(
            methodOn(OrderController.class).one(order.getId())
        ).withSelfRel());

        if (orderAuthorization.canCancel(authentication, order.getId())) {
            model.add(linkTo(
                methodOn(OrderWorkflowController.class)
                    .cancel(order.getId())
            ).withRel(OrderRelations.CANCEL));
        }

        return model;
    }
}
~~~

The example above uses the same canCancel policy to determine link visibility. In a real application, avoid repeated database queries when building a large collection; load the needed permissions/state in an appropriate projection or query. If the policy depends on rapidly changing state, the response only reflects the decision at representation creation time.

When the user lacks the scope or the order is not in a cancellable state, the cancel relation is not advertised. Clients can rely on the link's presence to enable a Cancel button. When the link is absent, clients should hide or disable the operation.

A basic HAL link carries a relation and href; it does not by itself fully describe the HTTP method or request body schema. If the client needs to discover the POST method and input fields for cancellation, you can attach an affordance and serialize with HAL-FORMS. Whether using HAL or HAL-FORMS, the endpoint must still perform authorization when receiving requests.

## Endpoints must still check permissions when requests arrive

Hiding links is not a security measure. Clients can save old URLs, construct URIs manually, or call endpoints directly. The cancellation endpoint must perform the same check:

~~~java
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;

@PostMapping("/orders/{id}/cancellation")
@PreAuthorize("@orderAuthorization.canCancel(authentication, #id)")
ResponseEntity<Void> cancel(@P("id") @PathVariable UUID id) {
    orderWorkflowService.cancel(id);
    return ResponseEntity.noContent().build();
}
~~~

The service must re-verify the state inside a transaction before updating to avoid race conditions. For example, the order might have transitioned to SHIPPED after the representation was built but before the client called the cancel link. The check during link generation is only a navigation hint; the check at execution time decides whether the request is accepted.

If the policy returns false, Spring Security typically rejects the request with 403 Forbidden for an authenticated principal lacking permissions. For nonexistent resources or resources belonging to another tenant, the system may intentionally return 404 to avoid disclosing resource existence; this choice must remain consistent with the API policy.

## 401, 403, and hidden links

Three states carry distinct meanings:

| Scenario | Typical behavior |
| --- | --- |
| No token or invalid token | 401 Unauthorized |
| Valid token lacking required scope | 403 Forbidden |
| Has scope but no permission on specific resource | 403 or 404 per information-protection policy |
| Has read permission but lacks cancel scope | GET succeeds; cancel link is absent |
| Has read and cancel permission, resource is PENDING | GET succeeds; cancel link is advertised |
| Link was previously seen, but state has changed | POST is re-checked and may be rejected |

Do not return 401 merely for a missing scope if the token was validated successfully. 401 indicates an authentication failure; 403 indicates the principal was identified but is not allowed to perform the operation.

## Testing scopes and links with MockMvc

Add spring-security-test to construct JWT principals in MockMvc. The jwt() request post-processor lets you populate authorities just as the resource server maps them:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void exposesCancelLinkWhenPrincipalHasScopeAndOrderIsPending()
        throws Exception {

    mockMvc.perform(get("/orders/{id}", PENDING_ORDER_ID)
            .with(jwt().jwt(jwt -> jwt.claim(
                "tenant_id", CURRENT_TENANT_ID.toString()))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"),
                    new SimpleGrantedAuthority("SCOPE_orders.cancel")))
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/cancel-order'].href")
            .exists());
}
~~~

Requests without a token must also be blocked by the resource server:

~~~java
@Test
void rejectsReadWithoutAuthentication() throws Exception {
    mockMvc.perform(get("/orders/{id}", PENDING_ORDER_ID)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isUnauthorized());
}
~~~

Testing a user with read-only permission:

~~~java
@Test
void omitsCancelLinkWhenPrincipalHasOnlyReadScope()
        throws Exception {

    mockMvc.perform(get("/orders/{id}", PENDING_ORDER_ID)
            .with(jwt().jwt(jwt -> jwt.claim(
                "tenant_id", CURRENT_TENANT_ID.toString()))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")))
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/cancel-order']")
            .doesNotExist());
}
~~~

Even when the principal has both scopes, the link must remain absent if the order state does not permit cancellation:

~~~java
@Test
void omitsCancelLinkForCompletedOrderEvenWithCancelScope()
        throws Exception {

    mockMvc.perform(get("/orders/{id}", COMPLETED_ORDER_ID)
            .with(jwt().jwt(jwt -> jwt.claim(
                "tenant_id", CURRENT_TENANT_ID.toString()))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"),
                    new SimpleGrantedAuthority("SCOPE_orders.cancel")))
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/cancel-order']")
            .doesNotExist());
}
~~~

And verify that the endpoint cannot be called directly when missing the cancel scope:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void rejectsDirectCancellationWithoutCancelScope() throws Exception {
    mockMvc.perform(post(
            "/orders/{id}/cancellation", PENDING_ORDER_ID)
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}
~~~

These tests assume a fixture where PENDING_ORDER_ID belongs to the principal's tenant and the service/policy are configured in the test context. The jwt() request post-processor creates a test principal; it does not verify a real JWT signature. Separate integration tests are needed for the decoder/issuer, claim mapping, and resource server audience configuration.

If the application uses CSRF protection with session or cookie authentication, POST tests need a valid CSRF token. For stateless APIs authenticating solely with bearer tokens in the Authorization header, configure CSRF appropriately for your authentication model; do not disable CSRF mechanically in applications that have cookie sessions.

## Testing tenant isolation

Testing scopes is insufficient if data is also partitioned by tenant. Verify that a principal with read scope still cannot access another tenant's resources:

~~~java
@Test
void doesNotExposeAnotherTenantsOrder() throws Exception {
    mockMvc.perform(get("/orders/{id}", OTHER_TENANT_ORDER_ID)
            .with(jwt().jwt(jwt -> jwt.claim(
                "tenant_id", CURRENT_TENANT_ID.toString()))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isNotFound());
}
~~~

The test uses 404 according to the resource-hiding policy. If the public API chooses 403, assert 403 consistently. Crucially, the response must contain no representation, embedded data, or links to out-of-tenant resources.

## When using Spring Data REST

If a repository is exported directly by Spring Data REST, URL scope matchers can protect a group of endpoints, but you still need to check method exposure and record-level permissions. You can use method security on repository methods, tenant-scoped queries, or custom controllers/services to enforce policies.

Do not export a sensitive repository simply because the endpoint already requires SCOPE_orders.read. That scope does not automatically filter findAll() results by tenant. If you cannot guarantee every repository access path applies the same predicates, restrict exports or replace them with endpoints enforcing explicit authorization.

RepresentationModelProcessor can augment Spring Data REST representations with links, yet processors only control discoverability. Repository endpoints and custom actions still need request-time authorization checks.

## Common pitfalls

- **Confusing scopes with tenant permissions:** orders.read does not grant permission to read every order.
- **Checking scopes with the wrong prefix:** Spring Security typically maps them to SCOPE_orders.read.
- **Trusting claims from unverified tokens:** the resource server must verify signature, issuer, expiry, and audience.
- **Only hiding links:** endpoints can still be called directly; always protect requests.
- **Protecting only item endpoints:** collections can leak another tenant's data or total count metadata.
- **Filtering after pagination:** total element counts and page metadata can disclose data.
- **Using @PostFilter for large datasets:** causes redundant queries and inaccurate pagination metadata.
- **Checking permissions only during link generation:** state can change before the action executes.
- **Putting scopes into relation names:** relations describe link semantics while scopes govern permissions; do not create different relations as a substitute for authorization.
- **Conflating 401 and 403:** authentication failure differs from an authenticated principal lacking permission.

Scope-based resources combine three layers: validating tokens and mapping scopes to authorities, enforcing authorization by resource/tenant/state, and advertising appropriate links through Spring HATEOAS. Scopes protect API capability groups; policies protect individual resources; links help clients discover actionable operations. Only the endpoint/service enforces the final security decision when a request arrives.

## References

- [Spring Security – OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security – Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security – Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
