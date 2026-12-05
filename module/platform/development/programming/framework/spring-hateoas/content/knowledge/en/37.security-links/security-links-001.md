# Links by Access Permission

In a hypermedia-driven REST API, links inform the client which navigation paths and operations a representation advertises. However, not every user has permission to perform the same action on the same resource. An employee might be able to view an order but not approve it; a manager can approve orders belonging to their branch; a delivered order may no longer be cancelable.

Spring HATEOAS lets you generate links and affordances conditionally based on the current user, permissions, tenant scope, and business state. When a client reads a representation, it sees only the capabilities currently advertised for its context. Still, hiding links only improves discoverability and client experience. The server must still authenticate and authorize every request arriving at the target endpoint.

## Links reflect current capabilities

Suppose an API returns an order awaiting approval. A user with approval permission might receive the representation:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "approve": {
      "href": "https://shop.example/api/orders/o-42/approval"
    }
  }
}
~~~

A user with read-only permission receives a representation without the **approve** link:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    }
  }
}
~~~

The client can use the presence of the **approve** relation to decide whether to render an approval button. The client does not need to infer this on its own from role names, order status, or URL structure.

The condition for advertising a link can depend simultaneously on:

- Whether the caller is authenticated.
- Whether the caller has the appropriate authority or role.
- Whether the caller has permission on this specific order.
- Whether the order belongs to the caller's tenant, organization, or data scope.
- Whether the current business state allows the action.
- Other conditions such as processing deadlines, data locks, or an in-progress workflow.

A broad role such as MANAGER is not necessarily sufficient to approve every order. The decision often requires a policy based on resource, tenant, and state.

## Authentication and authorization

Two concepts must be distinguished:

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is the caller? | The logged-in user has username an.nguyen. |
| Authorization | What is that user allowed to do on a specific resource? | an.nguyen can view order o-42 but cannot approve orders belonging to another branch. |

Spring Security provides **Authentication** to represent the principal and authorities of the current request. However, checking only **hasRole("MANAGER")** is usually not enough for resource-level permissions. A policy may need to look up tenant, ownership, organizational relationships, and domain state.

An assembler should not write complex permission rules itself or read directly from multiple tables. Put the decision into a shared policy/authorization service, then invoke that policy when building the representation and when executing the command.

## Decision model for advertising links

A controllable design approach is to use a policy service with explicit questions:

~~~java
boolean canRead(Authentication authentication, UUID orderId);
boolean canApprove(Authentication authentication, UUID orderId);
boolean canCancel(Authentication authentication, UUID orderId);
~~~

The policy needs to evaluate both the principal and the resource. For example, canApprove can return true when the user has approval authority, belongs to the right tenant, has permission on the order, and the order is still in PENDING state.

Do not rely solely on checking the MANAGER authority to conclude that a user is allowed to approve every order. Authority is one part of the decision; it does not replace ownership, tenant, or business state checks.

The DTO in the example can be defined as follows:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderDto(
        UUID id,
        String status,
        BigDecimal total) {
}
~~~

The Order, ApprovalRequest, and OrderPermissionService classes are domain/application types defined by the project.

## Generating conditional links in an assembler

The following example uses a policy service to decide whether to advertise the **approve** link. The relation in the example is the extension token **approve**; a public API should document its relations, or use stable URI relations and CURIEs when needed.

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    private final OrderPolicy orderPolicy;

    OrderModelAssembler(OrderPolicy orderPolicy) {
        this.orderPolicy = orderPolicy;
    }

    EntityModel<OrderDto> toModel(
            Order order,
            Authentication authentication) {

        OrderDto dto = new OrderDto(
                order.getId(),
                order.getStatus().name(),
                order.getTotal());

        EntityModel<OrderDto> model = EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel());

        if (orderPolicy.canApprove(authentication, order.getId())) {
            model.add(linkTo(methodOn(OrderController.class)
                    .approve(order.getId(), null))
                    .withRel("approve"));
        }

        if (orderPolicy.canCancel(authentication, order.getId())) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId()))
                    .withRel("cancel"));
        }

        return model;
    }
}
~~~

**methodOn(...)** describes the controller mapping to build the URI; it does not invoke the approve or cancel methods. The policy only decides which links are added to the representation. If the user lacks sufficient permissions or the state is unsuitable, the corresponding link does not appear.

To avoid duplicating logic, the same policy should be used at the command-executing endpoint. If the assembler and the endpoint have two different sets of rules, the client might see a link whose request is always rejected, or fail to see a link even though the user is actually permitted to perform the operation.

## Building policies by user, tenant, and state

Example policy service:

~~~java
import java.util.UUID;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderPolicy")
class OrderPolicy {

    private final OrderPermissionService permissions;

    OrderPolicy(OrderPermissionService permissions) {
        this.permissions = permissions;
    }

    boolean canApprove(Authentication authentication, UUID orderId) {
        return permissions.canApprove(authentication, orderId);
    }

    boolean canCancel(Authentication authentication, UUID orderId) {
        return permissions.canCancel(authentication, orderId);
    }
}
~~~

**OrderPermissionService** is the application component responsible for permission decisions. It can check the authenticated principal, authority, current tenant, order scope, and workflow state. Conceptual example of policy logic:

~~~text
canApprove(user, order) =
    user is authenticated
    AND user has order:approve authority
    AND user belongs to order.tenant
    AND user is allowed to approve this order
    AND order.status == PENDING
    AND order is not locked
~~~

Checking the state here serves to advertise capabilities at the time the representation is created. The state can change immediately afterward; the command handler must still re-check it before updating.

If the API uses multi-tenancy, the tenant must be determined from a trusted context such as the authenticated principal or tenant context. Do not take tenantId from a query parameter and assume the user is allowed to access that tenant.

## Protecting target endpoints with method security

Hiding links does not protect endpoints. A user can learn a URL from logs, browser history, a stale representation, or another client and send a request directly. Therefore, endpoints and the business layer must check permissions independently.

Enable method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Apply the same policy to the command service:

~~~java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderCommandService {

    @PreAuthorize("@orderPolicy.canApprove(authentication, #orderId)")
    public void approve(UUID orderId, ApprovalRequest request) {
        // Reload order, verify state, and perform the state transition.
    }

    @PreAuthorize("@orderPolicy.canCancel(authentication, #orderId)")
    public void cancel(UUID orderId) {
        // Reload order, verify state, and perform the cancellation.
    }
}
~~~

In the example, Spring Security evaluates the expression before invoking the method. The policy bean is referenced by the name orderPolicy; #orderId is the method parameter. You must enable method security and ensure Spring can resolve parameter names, or use a parameter reference syntax compatible with your build configuration.

The controller forwards the request to the command service:

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;

@PostMapping("/api/orders/{orderId}/approval")
@ResponseStatus(HttpStatus.NO_CONTENT)
void approve(
        @PathVariable UUID orderId,
        @RequestBody ApprovalRequest request) {
    orderCommandService.approve(orderId, request);
}
~~~

If the policy denies access, Spring Security blocks the command via method security and the application's exception translation mechanism. For REST APIs, you should configure an authentication entry point and an access denied handler to return the appropriate status/body, typically **401** for unauthenticated and **403** for authenticated but unauthorized.

Do not rely on the assumption that controllers are the only path calling the command. If a command can be invoked from a message handler, scheduled job, or another controller, permission rules should be placed at the appropriate business boundary and clearly distinguish user tasks from system tasks.

### Re-checking inside a transaction

The decision to advertise a link happens before the client sends the command. During that interval, another administrator might have already approved the order, the user's permissions might have been revoked, or the order might have been locked. This is a time-of-check to time-of-use (TOCTOU) situation.

Therefore, the command must reload the data and verify invariants inside the transaction before writing. For concurrent workflows, you can use optimistic locking via a version field, or lock the appropriate record so that two concurrent requests do not perform the same state transition simultaneously. Method security verifies permission to invoke the method; domain checks inside the transaction ensure the state is still valid at update time.

Do not treat the presence of a link from an old response as proof that an action is still valid. The client needs to handle conflict statuses such as 409 Conflict if the resource state has changed.

## Conditional links in collections

When returning a collection, each item can have a different set of links depending on the user and permissions on each resource. For example, a manager can only approve orders from their own branch:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/orders")
CollectionModel<EntityModel<OrderDto>> all(Authentication authentication) {
    List<EntityModel<OrderDto>> items = orderQueryService
            .findVisibleTo(authentication)
            .stream()
            .map(order -> orderAssembler.toModel(order, authentication))
            .toList();

    return CollectionModel.of(items);
}
~~~

**findVisibleTo(...)** must filter the set of resources the principal is allowed to view before building the representation. Do not load all orders and merely hide sensitive links: data for orders that are not permitted to be read must not appear in _embedded either.

If the policy must check permissions for hundreds of items, avoid issuing a separate query for each item. N+1 authorization queries can slow down collection endpoints significantly. You can use queries filtered by tenant/permission, batch authorization, or preload the required policy data. Even with optimizations, the detail endpoint and command must still check permissions on the requested resource.

## Links and affordances by access permission

A link states what a target means. An affordance can additionally describe how to perform an operation such as the HTTP method, input type, and template. When an action is unavailable, omit both the corresponding link and affordance.

For example, if an order is eligible for approval and the user has permission, the representation can provide the **approve** link along with an affordance accepting **ApprovalRequest**. Otherwise, both are absent. When serialized with HAL-FORMS, the template can expose inputs for the client to render a form.

Do not expose an affordance and only hide the button in the UI. Any client can send a request manually. The endpoint still needs authorization and validation. Likewise, do not use an affordance to transmit sensitive data that the principal is not allowed to read.

An action can be hidden for two different reasons:

- **Not permitted:** the principal does not have permission on the resource.
- **Invalid in current state:** the user has general permission, but the resource cannot perform the action yet.

You can use a combined policy method such as canApprove for both conditions, or separate permission policy from workflow policy to present an appropriate reason. If you need to explain why an action is unavailable, expose safe information without disclosing other users' permissions or sensitive internal rules.

## Hiding links is not a security boundary

This is the most important principle when designing security links:

> An absent link does not replace server-side authorization.

A client can:

- Call a URI directly that it already knows.
- Use a link saved from an old response.
- Modify a request using HTTP tools.
- Send requests using a client that does not follow the hypermedia interface.
- Follow a link after permissions or resource state have changed.

Therefore, the endpoint must check authentication, authorization, tenant scope, and business state at execution time. Do not treat URIs as secrets; do not treat links as security capabilities unless the API is designed around a dedicated capability model with unforgeable tokens and clear lifecycle rules.

If the user is not logged in, the request typically receives **401 Unauthorized**. If logged in but lacking sufficient permissions, the request typically receives **403 Forbidden**. Some APIs return **404 Not Found** to avoid disclosing the existence of a resource to unauthorized users; this is a policy decision that must be applied consistently.

## Avoiding information leakage through links

Links and relations are also data. A representation can inadvertently reveal:

- URIs of administrative functions or resources belonging to another tenant.
- The existence of a workflow restricted to a specific user group.
- IDs or resource names that the principal is not allowed to know.
- Internal relation names that expose backend processes or systems.
- Actions that can be performed on a resource the caller is not allowed to view.

Check read permission on the resource before building the representation, and only then decide on action links. For sensitive resources, consider using the same 404 policy for both direct access and link traversal to prevent resource enumeration.

Do not put access tokens, session secrets, or credentials into href. Links must be navigational URIs; credentials are sent via appropriate HTTP mechanisms such as the Authorization header or secure cookies.

## Caching user-dependent representations

When the set of links varies by principal, the same URI can return different representations for two users. For example, a manager sees the approve link, while a viewer sees only self. If a personalized response is stored in a shared cache and served to someone else, the cache can leak inappropriate links or data.

For permission-dependent representations, choose an appropriate caching policy:

- Use **Cache-Control: private** when only client-side private caching is permitted.
- Use **Cache-Control: no-store** if the response contains sensitive data or should not be stored.
- If caching is allowed, ensure the cache key properly distinguishes the authentication context and any headers affecting the representation.
- Do not use a shared ETag across representations that differ by principal.

For example, a controller can set the cache policy for a personalized response:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;

return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(orderAssembler.toModel(order, authentication));
~~~

Do not merely add **Vary: Authorization** and assume every reverse proxy will cache safely. Check the actual caching behavior of your CDN, gateway, and proxy. For sensitive data, private or no-store is usually easier to control.

## Security links in the Spring Security request flow

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Security filter chain]
    B --> C{Authenticated?}
    C -- No --> D[401 / authentication entry point]
    C -- Yes --> E[Controller]
    E --> F[Load resource within visible scope]
    F --> G[Policy evaluates principal, tenant and state]
    G --> H[Assembler adds only permitted links]
    H --> I[HAL response]
    I --> J[Client follows action link]
    J --> K[Security filter chain again]
    K --> L[Method security and domain validation]
    L --> M[Execute command or return 403/404/409]
~~~

Every new request passes through the security filter chain again. When the client follows the approve link, the server must evaluate permissions on the new request; permissions may have been revoked or the order may have transitioned to a different state since the previous GET.

## Distinguishing security filter, request authorization, and method security

These protective layers complement one another:

| Layer | Scope | Example |
| --- | --- | --- |
| Security filter chain | Protects requests by URL, HTTP method, authentication, and general policy. | Require login for /api/**. |
| Request authorization | Access rules at the endpoint level. | Only authority order:read can GET the collection. |
| Method security | Rules at the service method or command level. | @PreAuthorize checks permission to approve the specific order. |
| Domain validation | State conditions and business invariants. | Do not approve an already canceled order. |

Do not protect URLs only with matchers and skip business-layer checks if the same command is called from multiple places. Conversely, method security does not replace endpoint configuration, CSRF, CORS, and other HTTP protections.

With browser sessions and state-changing requests such as POST/PATCH/DELETE, CSRF protection must be considered. CORS only controls which browser origins are allowed to make calls; CORS is not an authorization mechanism. APIs must use HTTPS to protect data and credentials in transit.

## Testing links by access permission

Tests should verify both conditions:

1. The representation exposes a link only when the policy allows it.
2. The endpoint still rejects direct requests when the policy denies them.

MockMvc example with Spring Security Test:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityLinksTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "approver", authorities = "order:approve")
    void exposesApproveLinkWhenPolicyAllows() throws Exception {
        mockMvc.perform(get("/api/orders/o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.approve.href").exists());
    }

    @Test
    @WithMockUser(username = "viewer", authorities = "order:read")
    void hidesApproveLinkWhenPolicyDenies() throws Exception {
        mockMvc.perform(get("/api/orders/o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.approve").doesNotExist());
    }

    @Test
    @WithMockUser(username = "viewer", authorities = "order:read")
    void rejectsDirectApprovalRequest() throws Exception {
        mockMvc.perform(post("/api/orders/o-42/approval")
                        .with(csrf())
                        .contentType("application/json")
                        .content("{\"comment\":\"Reviewed\"}"))
                .andExpect(status().isForbidden());
    }
}
~~~

The tests assume a fixture with order o-42 in PENDING state, a policy allowing approver to approve and denying viewer, and a REST security handler returning 403 for authenticated users without sufficient permissions. If the application configuration uses 404 to conceal resource existence, adjust assertions to match the chosen contract.

To run these tests, the project needs the **spring-security-test** dependency. Tests with **@WithMockUser** check authorities in the SecurityContext; they do not automatically simulate tenants or ownership. Add policy tests for other tenants, resources not owned by the user, and disallowed states.

### Cases that should be in the test suite

- User with read permission but not approval permission: approve link is absent.
- User with approval permission on the right tenant: link appears if the state permits.
- User has the authority but the order belongs to another tenant: no link and direct request is rejected.
- Order has transitioned state: approve link is absent; old request is still rejected.
- Unauthenticated user: protected endpoint returns the appropriate challenge/status.
- Collection contains only resources the user is permitted to read.
- Cache headers prevent shared caches from storing personalized representations when policy requires it.

## Common pitfalls

| Issue | Consequence | Solution |
| --- | --- | --- |
| Assuming hiding links is enough security | Users can still call known URLs directly. | Protect endpoints and services with authorization. |
| Checking only a broad role | Users might access orders from another tenant or branch. | Policy checks principal, resource, tenant, and state. |
| Assembler and endpoint use two different policies | Links appear but operations always fail, or vice versa. | Share a single policy service and re-evaluate on command execution. |
| Returning unreadable resources while only hiding links | Data leaks through _embedded or fields. | Filter collections by read permission before serialization. |
| Checking permissions per item with separate queries | Collections suffer from N+1 authorization queries. | Use batch permission checks or filter directly in the query. |
| Shared caching of user-specific linked responses | Other users may receive representations outside their permissions. | Use private/no-store or a cache key distinguishing the principal. |
| Putting credentials into href | Tokens can leak via logs, history, or referrer. | Send credentials via secure HTTP authentication mechanisms. |
| Treating CORS as authorization | Non-browser requests or other clients can still call the API. | Use Spring Security and server-side policies. |
| Not re-checking state on execution | Stale links can be used after the workflow changes. | Re-check state and permissions inside the command transaction. |

## Design principles

- Only advertise links/affordances when the current user is permitted and the action fits the resource state.
- Place decisions into a reusable policy service instead of scattering role checks across assemblers.
- Evaluate principal, authority, ownership, tenant, and business state.
- Filter resources by read permission before creating collection representations.
- Protect target endpoints with request authorization and method security.
- Re-evaluate permissions and state at command execution time.
- Do not treat an absent link as a security boundary; do not treat URIs as secrets.
- Avoid leaking links, relations, IDs, or metadata of resources that are not permitted to be viewed.
- Choose a safe cache policy for user-dependent representations.
- Test both the presence/absence of links and endpoint rejection of direct requests.

Links by access permission make hypermedia reflect the user's current capabilities on each resource. Spring HATEOAS enables assemblers to advertise links and affordances conditionally; Spring Security together with business-layer policies protect the actual requests. When both parts share the same rules, clients can navigate more accurately while the server enforces permissions on every request.
