# Role-based Affordances

A HATEOAS resource can advertise different links and operations depending on the logged-in user, granted permissions, and the business state of the resource. For example, an order processor may see the `cancel` link, a manager may see `approve`, while a read-only user sees only `self` and `customer`. This is a **role-based affordance**: the representation reflects the capabilities the server is willing to advertise to the current principal.

Spring HATEOAS lets you add links and affordances conditionally when building representations. Spring Security provides `Authentication`, authorities, roles, and method security to protect the endpoints that execute operations. Both parts must share the same business policy: representations advertise affordances only when appropriate, and the server still re-authenticates and re-authorizes on actual requests.

This lesson belongs to the **Security links** chapter of the **SPRING_HATEOAS** module, focusing on how to advertise links by role/authority, ownership, and domain state; integrating `Authentication`, `@PreAuthorize`, and Spring HATEOAS affordances; handling user-specific caching; and testing both link visibility and endpoint authorization.

After this lesson, you will be able to:

- Distinguish roles, authorities, and resource-level permissions.
- Advertise links and affordances conditionally based on `Authentication`.
- Use `@EnableMethodSecurity` and `@PreAuthorize` to protect action endpoints.
- Combine permissions with ownership, tenant, and business state.
- Use the same policy when building representations and executing operations.
- Understand the difference between HAL links and affordances represented with HAL-FORMS.
- Avoid treating link hiding as a security mechanism.
- Configure caching appropriately when representations vary by user.
- Test permissions using MockMvc, `@WithMockUser`, and Spring Security Test.

## 1. What is a role-based affordance?

An affordance describes an action that can be performed in relation to a resource. When users hold different permissions, the advertised actions can also differ.

Example for the same order in `PENDING` state:

| User | Permissions | Links/affordances that can be advertised |
|---|---|---|
| Order owner | `ORDER_READ`, `ORDER_CANCEL` | `self`, `customer`, `cancel` |
| Read-only employee | `ORDER_READ` | `self`, `customer` |
| Manager | `ORDER_READ`, `ROLE_ADMIN` | `self`, `customer`, `cancel`, `approve` |
| Unauthenticated user | No valid principal | Depends on public read policy; no login-required actions. |

The server can choose to omit the `cancel` relation from the representation if the user does not meet the conditions. The client then avoids rendering a cancel button or offering that operation.

Advertising affordances is part of the hypermedia experience. It does not replace endpoint security checks. Clients can craft requests themselves or call a URI learned elsewhere; the server must reject unauthorized requests even when the link does not appear.

## 2. Roles, authorities, and resource-level permissions

Spring Security uses `GrantedAuthority` to represent permissions held by an `Authentication`. A role is usually a naming convention built on authorities, whereas an authority can describe a specific permission.

| Concept | Example | How to check |
|---|---|---|
| Role | `ROLE_ADMIN`, `ROLE_OPERATOR` | `hasRole("ADMIN")`, `hasRole("OPERATOR")` |
| Authority | `ORDER_READ`, `ORDER_CANCEL`, `ORDER_APPROVE` | `hasAuthority("ORDER_CANCEL")` |
| Resource-level permission | User may cancel order `42` because they are the owner | Policy checks principal, entity, tenant, and state. |

By default, `hasRole("ADMIN")` checks the `ROLE_ADMIN` authority due to the `ROLE_` role prefix. Do not pass `ROLE_ADMIN` into `hasRole` unless you have changed the role prefix. `hasAuthority("ROLE_ADMIN")` compares the exact authority string.

A role such as `ADMIN` can represent a broad group of permissions; an authority such as `ORDER_CANCEL` expresses a specific operation. Applications should pick a consistent naming convention and avoid mixing both conventions arbitrarily in the same policy.

Resource-level permissions usually require more than a role. Someone with the `ORDER_CANCEL` authority might still only be allowed to cancel orders they created. A real policy can combine:

- The principal's authorities or roles.
- The owner or delegated user on the resource.
- The tenant/organization owning the resource.
- The current state of the resource.
- Business rules such as cancellation deadlines or payment status.

## 3. Enabling method security

Spring Security method security lets you protect methods with annotations like `@PreAuthorize`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

`@EnableMethodSecurity` activates method security interceptors. If the application already enables method security in another configuration class, you do not need to declare it twice.

Example of an order-cancellation endpoint allowing only principals with authority `ORDER_CANCEL` or role `ADMIN` to enter the method:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping("/{id}/cancellation")
@PreAuthorize("hasAuthority('ORDER_CANCEL') or hasRole('ADMIN')")
OrderResponse cancel(
        @PathVariable Long id,
        @RequestBody CancelOrderRequest request) {
    // Call service to evaluate the order policy and perform cancellation.
}
```

Method security protects method invocations routed through the Spring proxy. Request-level authorization in `SecurityFilterChain` still needs proper configuration to determine which endpoints are public, which require login, and how `401`/`403` responses are returned.

## 4. Obtaining Authentication in a request

In an MVC controller, Spring Security stores the current `Authentication` in `SecurityContext`. You can accept it as a method argument:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/{id}")
EntityModel<OrderResponse> one(
        @PathVariable Long id,
        Authentication authentication) {

    Order order = orderService.findById(id);
    return orderModelAssembler.toModel(order, authentication);
}
```

Spring MVC can resolve `Authentication` from the request's security context. This makes passing the principal to an assembler or policy explicit.

Do not store `Authentication` in a field of a singleton assembler or service. Every request has its own principal; keeping authentication in a field can leak state across users. Pass authentication via method parameters or read from `SecurityContextHolder` within the proper request scope.

For code running outside a request thread, do not assume `SecurityContextHolder` always holds a principal. Background jobs should receive an explicit actor identifier or service identity, along with an appropriate delegation policy.

## 5. Writing a policy combining authority, ownership, and state

Avoid duplicating permission conditions across multiple controllers and assemblers. Create a policy service to determine whether a user can perform an action on a resource:

```java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.stereotype.Component;

import java.util.Set;
import java.util.stream.Collectors;

@Component
class OrderAccessPolicy {

    boolean canCancel(Authentication authentication, Order order) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        Set<String> authorities = authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toSet());

        boolean administrator = authorities.contains("ROLE_ADMIN");
        boolean hasCancelAuthority = authorities.contains("ORDER_CANCEL");
        boolean isOwner = order.getOwnerUsername().equals(authentication.getName());
        boolean canManageOrder = administrator || (hasCancelAuthority && isOwner);

        return order.getStatus() == OrderStatus.PENDING && canManageOrder;
    }
}
```

This policy permits cancellation only when the order is `PENDING` and the user is either an administrator or holds `ORDER_CANCEL` and owns the order. `AnonymousAuthenticationToken` is explicitly excluded because anonymous authentication can report `isAuthenticated() == true`.

In a multi-tenant system, the policy must also verify that the principal's tenant matches the order's tenant. Do not rely on `ownerUsername` if usernames can change; prefer an immutable user ID or stable subject claim.

## 6. Advertising conditional links in an assembler

The assembler builds the representation and adds the `cancel` link only when the policy permits:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    private final OrderAccessPolicy accessPolicy;

    OrderModelAssembler(OrderAccessPolicy accessPolicy) {
        this.accessPolicy = accessPolicy;
    }

    EntityModel<OrderResponse> toModel(
            Order order,
            Authentication authentication) {

        Link self = linkTo(methodOn(OrderController.class)
                .one(order.getId(), null)).withSelfRel();

        EntityModel<OrderResponse> model = EntityModel.of(
                OrderResponse.from(order), self);

        if (accessPolicy.canCancel(authentication, order)) {
            Link cancel = linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null))
                    .withRel("cancel");

            model.add(cancel);
        }

        return model;
    }
}
```

The example assumes `OrderController.one(Long id, Authentication authentication)` and `OrderController.cancel(Long id, CancelOrderRequest request)` have corresponding mappings. `methodOn(...)` only provides mapping metadata to build URIs; it does not invoke the controller method. If your actual controller signature differs, adjust the proxy invocation to match the method parameters.

When the user does not qualify, the representation omits the `cancel` relation. Relations such as `self` can still appear according to the application's read policy.

## 7. Attaching affordances to links

A link advertises a URI and relation. An affordance adds action descriptions such as HTTP method, input, and output. With Spring HATEOAS, you can attach an affordance from a controller method:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

if (accessPolicy.canCancel(authentication, order)) {
    var cancelInvocation = methodOn(OrderController.class)
            .cancel(order.getId(), null);

    Link cancel = linkTo(cancelInvocation)
            .withRel("cancel")
            .andAffordance(afford(cancelInvocation));

    model.add(cancel);
}
```

The `cancel` method must declare mappings such as `@PostMapping`, the request body, and the appropriate response type. Spring HATEOAS inspects the mapping metadata to construct the affordance.

Affordances should only be added when the policy allows. If you add an affordance for everyone and only hide the link elsewhere, clients may still receive action metadata inappropriate for the current principal.

When applying this approach to the assembler in Section 6, replace the simple `cancel` link block with the affordance-attached block; there is no need to add two links with the same relation unless your contract specifically requires two separate links.

## 8. HAL links and HAL-FORMS templates

HAL advertises links under `_links`. A `cancel` relation can inform the client of the target URI, but plain HAL does not fully describe the input form.

When the response is serialized with HAL-FORMS, the affordance can be rendered as a template in `_templates`, for example:

```json
{
  "_links": {
    "self": { "href": "/orders/42" },
    "cancel": { "href": "/orders/42/cancellation" }
  },
  "_templates": {
    "cancel": {
      "method": "POST",
      "target": "/orders/42/cancellation",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "type": "text",
          "required": true,
          "maxLength": 500
        }
      ]
    }
  }
}
```

This structure is illustrative; actual template names and properties depend on the affordance model and serializer. The client must send an `Accept` header compatible with the HAL-FORMS media type to receive template metadata. If it accepts only `application/hal+json`, the client sees the link without detailed form descriptions.

Do not treat a template as proof that permission is still valid. Permissions can change after the response is built; the server must re-check when the client sends the request.

## 9. Protecting action-executing endpoints

Hiding links helps the client know an operation is not advertised in the current context. The endpoint must still protect itself independently:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping("/{id}/cancellation")
@PreAuthorize("hasAuthority('ORDER_CANCEL') or hasRole('ADMIN')")
ResponseEntity<EntityModel<OrderResponse>> cancel(
        @PathVariable Long id,
        @RequestBody CancelOrderRequest request) {

    Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
    Order updated = orderService.cancel(authentication, id, request);
    return ResponseEntity.ok(orderModelAssembler.toModel(updated, authentication));
}
```

The service must reload the resource and invoke the same policy before changing state:

```java
Order cancel(Authentication authentication, Long id, CancelOrderRequest request) {
    Order order = orderRepository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

    if (!accessPolicy.canCancel(authentication, order)) {
        throw new AccessDeniedException("Not permitted to cancel this order");
    }

    order.cancel(request.reason());
    return orderRepository.save(order);
}
```

`@PreAuthorize` blocks principals lacking the baseline authority/role. The service re-checks ownership, tenant, and state to protect all other call paths to the service inside the application. If the state changed after the client read the link, the service rejects the operation rather than trusting the stale representation.

In a real application, exception handling should map `AccessDeniedException` and domain errors to appropriate HTTP responses, such as `403 Forbidden` or `409 Conflict`. Do not return internal policy details in the error body if doing so leaks data.

## 10. Resource-level permissions are more than roles

Having the `ORDER_CANCEL` authority does not necessarily grant permission to cancel every order. For example:

| Condition | Result |
|---|---|
| Has `ORDER_CANCEL`, is owner, state `PENDING` | Can cancel. |
| Has `ORDER_CANCEL`, not owner, not admin | Cannot cancel. |
| Has `ROLE_ADMIN`, state `PENDING` | Can cancel per sample policy. |
| Has `ROLE_ADMIN`, state `SHIPPED` | Cannot cancel per sample policy. |
| Has `ORDER_CANCEL`, is owner, state `CANCELLED` | Cannot cancel again. |

This demonstrates that authorization is a decision over both principal and resource, not just matching a single role. For tenant, project, or organization permissions, place those conditions in the policy/service and test them separately.

## 11. Do not put role names into relations

Relations should describe the semantics of the action or resource, such as `approve`, `cancel`, or `refund`. Do not create relations like `admin-cancel` simply because only admins see the link.

For instance, the same `approve` relation can be advertised to different roles if they share the same business capability. The client does not need to know the server's internal role names; the client only needs to know which operations are advertised.

Role and authority names are details of the security policy. Relations are the hypermedia contract. Keeping the two concepts separate allows the server to evolve its authorization model without changing relations or client code.

## 12. Handling anonymous users

A read endpoint may be public while an action requires login. In that case, a representation for an anonymous user can include `self` and public links while omitting `cancel` or `approve`.

When checking authentication, remember that Spring Security's anonymous authentication can be represented by `AnonymousAuthenticationToken` and `isAuthenticated()` can still return `true`. The sample policy in Section 5 already excludes anonymous tokens.

If the API does not allow anonymous users to read the resource, the request can be rejected in the security filter before the controller builds a representation. The client then receives `401 Unauthorized` or the configured authentication entry point behavior, rather than a representation missing action links.

## 13. Caching responses that vary by user

If the same URL returns different links depending on the principal, the response is a user-specific representation. Shared caches must not serve User A's response to User B.

For sensitive data or permission-dependent affordances, consider:

- `Cache-Control: private` to prevent shared proxy caches from storing responses across multiple users.
- `Cache-Control: no-store` when responses should not be stored in any cache.
- `Vary: Authorization` if representations depend on the Authorization header and caches can store responses keyed by that header.
- With session cookies, configure caching according to your actual authentication mechanism; `Vary: Cookie` can create many cache variants and requires careful consideration.

Do not assume adding `Vary: Authorization` alone is sufficient for every system. Verify the behavior of actual cache layers, cookies/sessions, CDNs, and reverse proxies. For sensitive responses, `private, no-store` is usually a clearer choice.

If caching responses per user, test cache headers and confirm two different principals never receive the same cached representation. Do not cache representations with sensitive affordances in a shared cache unless you have a reliable cache partitioning mechanism.

## 14. Testing role-based links with MockMvc

Spring Security Test provides `@WithMockUser` to configure principals and authorities for tests. Example for an order owner with cancellation permission:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderRoleAffordanceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "alice", authorities = {"ORDER_READ", "ORDER_CANCEL"})
    void ownerWithCancelAuthoritySeesCancelLink() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.cancel.href").exists());
    }

    @Test
    @WithMockUser(username = "bob", authorities = {"ORDER_READ", "ORDER_CANCEL"})
    void nonOwnerDoesNotSeeCancelLink() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.cancel").doesNotExist());
    }

    @Test
    @WithMockUser(username = "alice", authorities = "ORDER_READ")
    void readOnlyUserDoesNotSeeCancelLink() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.cancel").doesNotExist());
    }
}
```

The tests assume the fixture for order `42` has owner `alice` and state `PENDING`. `bob` holds the same `ORDER_CANCEL` authority but is not the owner, so the policy does not advertise the link. If using `roles = "ADMIN"`, Spring Security creates authority `ROLE_ADMIN` with the default role prefix.

## 15. Testing endpoints even when links are hidden

An important test is calling the endpoint directly with an unauthorized principal. The request must be rejected even when the client knows the URL:

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
@WithMockUser(username = "alice", authorities = "ORDER_READ")
void readOnlyUserCannotCallCancelEndpointDirectly() throws Exception {
    mockMvc.perform(post("/orders/42/cancellation")
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"reason\":\"Changed my mind\"}"))
            .andExpect(status().isForbidden());
}
```

`csrf()` is added because Spring Security enables CSRF protection for state-changing requests in its default configuration. If your application configures CSRF differently, tests must match the actual configuration. If a custom authentication entry point or access denied handler returns a custom response, verify status and error body against the published contract.

Include a separate test for a user who holds the authority but is not the owner: method-level `@PreAuthorize` allows the baseline authority through, yet the service policy must return `403`. That proves ownership is enforced on the actual operation.

## 16. Testing domain state

Even an authorized principal must not see the link when the state is ineligible:

```java
@Test
@WithMockUser(username = "alice", authorities = {"ORDER_READ", "ORDER_CANCEL"})
void ownerDoesNotSeeCancelLinkAfterShipment() throws Exception {
    // Fixture sets order 42 to SHIPPED state.
    mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
```

At minimum, tests should cover a valid owner, a non-owner, a user lacking authority, an admin, an anonymous user (if the read endpoint is public), and a resource in a disallowed state. If the policy includes tenants, add same-tenant and cross-tenant scenarios.

## 17. Testing affordances in HAL-FORMS

If the API advertises form templates, tests should request the HAL-FORMS media type and confirm templates appear only for eligible principals:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

mockMvc.perform(get("/orders/42")
                .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
        .andExpect(jsonPath("$._templates.cancel.method").value("POST"))
        .andExpect(jsonPath("$._templates.cancel.target")
                .value(endsWith("/orders/42/cancellation")));
```

These assertions cover an authorized user when the state is `PENDING`. For an unauthorized user, the test should verify that the `cancel` template is not advertised. If the serializer places templates under another name or uses the default template, inspect the actual response structure and keep tests aligned with your application's HAL-FORMS contract.

## 18. Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Hiding links without protecting endpoints | Users can still call URIs directly. | Use request authorization, `@PreAuthorize`, and service policy checks. |
| Checking only roles and skipping ownership | Users with a role act on resources outside their authority. | Check principal against owner, tenant, and resource state. |
| Storing Authentication in a singleton field | Can leak principals across requests. | Pass Authentication as a parameter or read request context on demand. |
| Using `hasRole("ROLE_ADMIN")` | Role prefix may be applied twice. | Use `hasRole("ADMIN")` or `hasAuthority("ROLE_ADMIN")`. |
| Confusing roles and authorities | Policy fails to match the actual GrantedAuthority string. | Choose `hasRole` or `hasAuthority` consistently. |
| Advertising affordances unconditionally | Clients see operations the principal lacks permission for. | Evaluate policy before adding links/affordances. |
| Trusting stale representations | Permissions or state may change after links were generated. | Re-authorize on every execution request. |
| Shared caching of user-specific responses | Another user may receive sensitive affordances. | Use private/no-store and configure proper cache variations. |
| Using role names in relations | Clients become coupled to internal permission models. | Name relations after action semantics. |
| Testing only links, not endpoints | Direct invocation vulnerabilities go undetected. | Test both visibility and rejected requests. |

## 19. Workflow for designing role-based affordances

1. Identify the action and relation semantics, such as `cancel`, `approve`, or `refund`.
2. Identify required permissions using roles or authorities.
3. Identify resource conditions: owner, tenant, state, and business limits.
4. Centralize conditions into a reusable access policy.
5. Pass `Authentication` to the assembler and add links only when policy permits.
6. Attach affordances when needed to describe method, input, and output; choose a media type capable of expressing them.
7. Protect endpoints with request authorization and method security.
8. Re-check policy in the service before modifying domain state.
9. Configure caching so user-dependent representations are never shared across principals.
10. Test links for each role, owner, tenant, and state, while also calling endpoints directly to confirm proper rejection.

Role-based affordances make representations reflect actions appropriate for the current user and resource. When link visibility shares the same policy as service authorization and endpoints always verify permissions upon receiving requests, hypermedia becomes a reliable navigation guide without weakening the application's security boundary.

## References

- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security – Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security – Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring HATEOAS – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
