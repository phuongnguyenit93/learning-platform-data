# Do Not Use Links in Place of Authorization

## Objectives

Spring HATEOAS can advertise only the links or affordances that the current user can use. For example, an API adds the cancel relation only when the caller has permission to cancel orders and the order is in a cancellable state. This representation helps clients understand available capabilities, yet it does not protect the target endpoint.

Clients can save an href from an old response, construct URIs themselves, call endpoints directly, or resend requests after permissions and states have changed. Therefore, the server must authenticate and authorize every request, even when the corresponding link does not appear in the representation.

After this lesson, you will be able to:

- Distinguish hypermedia discovery from authorization.
- Hide or advertise action links based on permissions and business state.
- Protect endpoints with Spring Security request authorization.
- Use method security and per-object permission checks.
- Prevent cross-tenant access and IDOR vulnerabilities.
- Handle stale links, state changes, and race conditions.
- Test both link visibility and direct endpoint requests.

## Links describe capabilities, not permissions

Suppose an order representation can contain:

~~~json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/api/orders/order-42"
    },
    "cancel": {
      "href": "/api/orders/order-42/cancel"
    }
  }
}
~~~

The cancel relation indicates that the API is advertising a capability related to the order. If the user lacks cancellation permission or the order has already shipped, the server can omit that relation from the representation.

The absence of a link only helps clients discover the API more accurately. It does not prevent a user from:

- Calling a known or guessed URI directly.
- Reusing an href saved from an earlier response.
- Sending requests from a script or another HTTP client.
- Changing an ID in the URI to try accessing someone else's resource.
- Resubmitting an operation after business state has changed.

The server must treat every request as untrusted input requiring verification. Access rights are decided at the time the request arrives, based on the principal, authorities, specific resource, tenant, and current state.

## Two separate responsibilities

| Component | Question to answer | Example |
|---|---|---|
| Hypermedia links/affordances | Which capabilities can the client currently discover? | Should the cancel relation be advertised? |
| Authentication | Who did the request come from? | Which principal does the token or session identify? |
| Authorization | Is this principal allowed to perform this request on this resource? | Does the caller have orders:cancel and access to order-42? |
| Domain rule | Is the operation valid in the current state? | Only PENDING orders can be canceled. |

These layers complement one another. Hypermedia keeps clients from having to guess operations. Spring Security guards HTTP entry points and methods. The domain model guards state transition rules.

A cancel relation alone also does not fully describe the HTTP method or request body. If the API needs to advertise operation details, affordances or HAL-FORMS can describe the method and inputs. Regardless of how thoroughly a representation describes an action, the endpoint must still perform authorization.

## Advertising action links by permission and state

The assembler can generate a self link for any user permitted to read the order, then add the cancel link only when policy indicates the operation is currently available:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    private final OrderLinkPolicy linkPolicy;

    OrderModelAssembler(OrderLinkPolicy linkPolicy) {
        this.linkPolicy = linkPolicy;
    }

    EntityModel<OrderResponse> toModel(Order order) {

        OrderResponse response = new OrderResponse(
                order.id(),
                order.status());

        EntityModel<OrderResponse> model = EntityModel.of(
                response,
                linkTo(methodOn(OrderController.class)
                        .findById(order.id()))
                        .withSelfRel());

        if (linkPolicy.canCancel(order)) {
            Link cancel = linkTo(methodOn(OrderController.class)
                    .cancel(order.id()))
                    .withRel("cancel");
            model.add(cancel);
        }

        return model;
    }
}
~~~

A centralized policy decides whether the link should appear:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

import java.util.UUID;

@Component
class OrderLinkPolicy {

    private final TenantResolver tenantResolver;

    OrderLinkPolicy(TenantResolver tenantResolver) {
        this.tenantResolver = tenantResolver;
    }

    boolean canCancel(Order order) {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();

        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        boolean hasAuthority = authentication.getAuthorities().stream()
                .anyMatch(authority ->
                        authority.getAuthority().equals("orders:cancel"));
        if (!hasAuthority) {
            return false;
        }

        UUID currentTenantId = tenantResolver.tenantIdFor(authentication);

        return currentTenantId != null
                && currentTenantId.equals(order.tenantId())
                && order.isCancelable();
    }
}
~~~

The example assumes TenantResolver retrieves the tenant ID from the authenticated principal or a trusted server-side source. OrderLinkPolicy reads Authentication from SecurityContextHolder within the current MVC request. Never use a client-supplied tenant ID as the basis for granting access.

The controller receives Authentication from Spring Security and passes it into the assembler:

~~~java
@GetMapping("/{id}")
EntityModel<OrderResponse> findById(@PathVariable UUID id) {

    Order order = orderService.findReadableOrder(
            id,
            tenantResolver.currentTenantId());
    return assembler.toModel(order);
}
~~~

The controller also maps the action link to the real endpoint:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;

@PostMapping("/{id}/cancel")
ResponseEntity<Void> cancel(@PathVariable UUID id) {
    orderCommandService.cancel(id);
    return ResponseEntity.noContent().build();
}
~~~

The example assumes the controller injects TenantResolver and OrderCommandService. These two methods illustrate building the link and its corresponding endpoint; both belong to the same controller managing orders.

If cancellation criteria are not met, the response still includes the self link and readable data, without the cancel relation. Clients can hide the cancel button based on links. The cancel endpoint must still re-check permissions when invoked.

In larger applications, share a common policy or authorization service between link-visibility logic and action-protection logic so two places never interpret permissions differently. However, sharing a policy does not mean request authorization can be skipped.

## Protecting endpoints at the HTTP layer

Spring Security can restrict requests by HTTP method and path:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers(
                                HttpMethod.GET,
                                "/api/orders/**")
                        .hasAuthority("orders:read")
                        .requestMatchers(
                                HttpMethod.POST,
                                "/api/orders/*/cancel")
                        .hasAuthority("orders:cancel")
                        .anyRequest()
                        .authenticated())
                .build();
    }
}
~~~

When a POST arrives at the cancel path, Spring Security verifies the orders:cancel authority before the request reaches the controller. A user holding only orders:read will be unable to cancel an order by calling the URI directly.

Matcher order matters: Spring Security applies the first matching rule. Place specific rules before general rules. In an OAuth2 Resource Server application, also configure resource server JWT or your system's actual authentication mechanism; the snippet above illustrates only authorization.

When using session/cookie authentication, CSRF protection generally needs to remain active for state-changing requests. For stateless APIs using bearer tokens in the Authorization header, CSRF policies can differ; configure CSRF based on how credentials are transmitted, not merely because endpoints return JSON.

## Protecting at the method layer

Request matchers protect the HTTP entry point. Method security adds a boundary at the service where business operations actually execute:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Example service requiring order cancellation authority:

~~~java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    @PreAuthorize("hasAuthority('orders:cancel')")
    @Transactional
    public void cancel(UUID orderId) {
        Order order = repository.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        orderAuthorization.requireAccessToCurrentTenant(order);
        order.cancel();
    }
}
~~~

This condensed example assumes repository and orderAuthorization are constructor-injected. The tenant policy must use the authenticated principal's tenant. The domain method cancel() checks the current state and rejects invalid state transitions.

@PreAuthorize checks the authority before running the method. Tenant/object verification inside the service guarantees that a user with a broad authority still cannot act on another tenant's orders. The domain model verifies state transitions directly inside the business operation.

You can place object-level checks inside the @PreAuthorize expression, such as calling a policy bean with authentication and orderId. Either way, sensitive operations should still verify mutable invariants inside the transaction executing the command. Do not rely on a previously computed policy result when state or ownership can change concurrently.

## Preventing IDOR and cross-tenant access

IDOR (Insecure Direct Object Reference) occurs when the server authenticates a user without verifying whether they have permission on the referenced object. For example, a user with orders:read swaps the ID in /api/orders/{id} to read another tenant's order.

Checking only this is insufficient:

~~~java
@PreAuthorize("hasAuthority('orders:read')")
Order findById(UUID id) {
    return repository.findById(id).orElseThrow();
}
~~~

The orders:read authority only states that the principal may read some orders. It does not prove the principal may read every order.

Scope the query to the principal's data boundary:

~~~java
Order findReadableOrder(UUID orderId, UUID currentTenantId) {
    return repository.findByIdAndTenantId(orderId, currentTenantId)
            .orElseThrow(OrderNotFoundException::new);
}
~~~

currentTenantId must be obtained from the security context or a trusted server-side component. Never accept a tenant ID from a query parameter or request body and use it as an access scope without verification.

You can use an authorization policy checking owner, tenant, role, and state. For sensitive data, scoping queries directly at the repository is usually easier to audit than loading every object and filtering in the controller.

## Stale links and race conditions

Suppose a response at 10:00 included the cancel relation because the order was PENDING. Before the client calls the link, another process confirms the order. The link in the old response still exists in the client's memory, yet cancellation is no longer valid.

The server must re-evaluate everything at request arrival time:

1. Authenticate the principal.
2. Check the required authority.
3. Load the object within the permitted tenant/owner scope.
4. Check the current state and transition conditions.
5. Perform the update inside a transaction.

If protection against concurrent updates is needed, use optimistic locking with @Version or a conditional update predicated on the current state. Checking state only during link generation does not protect the operation against race conditions.

Links can vary by permission and state, so personalized responses require an appropriate caching policy. Avoid storing responses containing user-specific links in a public shared cache. Depending on the authentication mechanism, use Cache-Control: private or no-store and appropriate Vary headers; for sensitive data, no-store is usually the clearest option.

## Responding to unauthorized requests

In APIs with an authentication entry point returning HTTP statuses, Spring Security typically distinguishes:

| Scenario | Common HTTP status | Meaning |
|---|---:|---|
| Unauthenticated | 401 Unauthorized | Client needs valid authentication. |
| Authenticated but missing authority | 403 Forbidden | Principal is not permitted to perform the operation. |
| Resource does not exist | 404 Not Found | Resource could not be found. |

Some APIs intentionally return 404 instead of 403 when concealing the existence of objects the caller is not allowed to know about. This is an information-disclosure prevention policy at the resource level; apply it consistently and never use 404 arbitrarily.

Never return 200 merely because the controller omitted the action link. If a client directly calls a disallowed endpoint, the server must return the appropriate error status and must not execute the operation.

## Testing link visibility and authorization separately

Representation tests can verify that a reader sees only permitted links:

~~~java
import org.junit.jupiter.api.Test;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(authorities = "orders:read")
void readerDoesNotSeeCancelLink() throws Exception {
    mockMvc.perform(get("/api/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
~~~

The test above verifies only discoverability. A separate test is needed to prove that a reader cannot invoke the endpoint by constructing the URI themselves:

~~~java
import org.junit.jupiter.api.Test;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

@Test
@WithMockUser(authorities = "orders:read")
void readerCannotCancelByCallingUriDirectly() throws Exception {
    mockMvc.perform(post("/api/orders/{id}/cancel", orderId)
                    .with(csrf()))
            .andExpect(status().isForbidden());
}
~~~

The example uses a CSRF token because Spring Security's default configuration enables CSRF for state-changing requests. If your API uses stateless bearer tokens and a different CSRF configuration, tests should supply credentials matching the application's actual mechanism.

Additionally, test:

- A user with orders:cancel belonging to a different tenant cannot cancel the object.
- A user in the same tenant is rejected when the order is already in a non-cancellable state.
- An unauthenticated user is rejected per the 401 policy.
- A user with the right authority who owns the resource can perform the operation.
- A request replayed using an old link is still checked against current permissions and state.
- The service performs no data mutations when authorization fails.
- Personalized links are not cached and served to another principal.

With OAuth2 Resource Server, use the jwt() test post-processor to construct mock JWTs with corresponding authorities. With session-based authentication, @WithMockUser or user() is more appropriate. Use test mechanisms reflecting how the application authenticates in production.

## Common pitfalls

- **Treating hidden links as security:** users can still send requests directly to the target URI; protect endpoints with Spring Security.
- **Checking roles only in controllers:** services may be called from other paths; protect business methods and specific objects.
- **Checking only broad authorities:** orders:read does not mean permission to read every order; check tenant or owner.
- **Trusting client-supplied tenant IDs:** obtain data scope from the authenticated principal or a trusted server source.
- **Checking state only when creating links:** state can change before the request arrives; re-check inside the transaction.
- **Treating old links as proof of authorization:** an href is not a capability token unless the system designs a dedicated token mechanism; ordinary HATEOAS links do not grant permission.
- **Testing only missing links:** also test direct endpoint invocations and assert appropriate 401/403 responses.
- **Using 404 inconsistently:** conceal resource existence only when it is an intentional security policy.
- **Caching personalized representations publicly:** configure Cache-Control and Vary according to your authentication mechanism; use no-store for sensitive data.
- **Disabling CSRF just because an API returns JSON:** choose CSRF settings based on how credentials are transmitted and application statefulness.

## Workflow for designing security-aware links

1. Identify which relations/affordances are useful to the client in the current state.
2. Use a policy to decide whether to advertise an action link based on principal, tenant, object, and state.
3. Protect HTTP endpoints with request authorization in SecurityFilterChain.
4. Protect service methods with method security for sensitive operations.
5. Enforce object and tenant permissions on the server; do not rely on client-declared IDs or tenants.
6. Re-verify state and invariants inside the transaction executing the operation.
7. Configure appropriate status codes, cache policies, and CSRF protection.
8. Test both representation links and direct endpoint requests when links are hidden or stale.

Hypermedia tells the client which operations are advertised in the current context. Authorization decides whether a request is permitted when the server receives it. Keeping these two responsibilities distinct makes the API easy to discover while protecting data and business rules against direct requests, stale links, cross-tenant access, and concurrent state changes.

## References

- Spring Security Reference Documentation, Authorize HTTP Requests: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security Reference Documentation, Method Security: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security Reference Documentation, Testing: https://docs.spring.io/spring-security/reference/servlet/test/index.html
- Spring HATEOAS Reference Documentation, Affordances: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.affordances
