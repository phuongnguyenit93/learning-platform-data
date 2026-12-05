# Hiding Unauthorized Actions

A hypermedia representation should advertise only the links and affordances appropriate for the current user. If the user does not have permission to cancel an order, the order representation should not advertise the `cancel` action. If the user does have permission, the server can add the link or affordance so the client can discover that operation.

Spring HATEOAS lets you build representations conditionally: only add a link when the authorization policy allows it. However, hiding a link only controls client discoverability. The endpoint that executes the operation must still check permissions on the server side, because a client can save an old URI, craft a request manually, or call the API using another tool.

This lesson explains how to combine Spring HATEOAS with Spring Security to advertise actions based on permission, role, owner, and business state; while also protecting endpoints and preventing personalized representations from leaking through caches.

## Objectives

After this lesson, you will be able to:

- Explain why links and affordances need to reflect current permissions.
- Hide links or affordances when the user is not permitted to perform an action.
- Separate authorization policy from representation-building logic.
- Combine Spring HATEOAS with `Authentication` and Spring Security method security.
- Check permissions across authority, ownership, and domain state.
- Protect endpoints even when clients call action URIs directly.
- Test advertised links and rejected requests.
- Design caching appropriately for representations with user-dependent links.

## Why hide unauthorized actions?

Suppose an API returns an order:

```json
{
  "id": "42",
  "status": "SUBMITTED",
  "_links": {
    "self": { "href": "/orders/42" },
    "cancel": { "href": "/orders/42/cancellations" },
    "customer": { "href": "/customers/7" }
  }
}
```

If the current user is not permitted to cancel the order, the `cancel` link leads the client to believe this operation is available. The client might display a cancel button or automatically include the operation in a workflow.

The server should build representations tailored to the principal's permissions:

- Users with cancellation permission see the `cancel` link or affordance.
- Users without cancellation permission still see the links they are permitted to use, such as `self` and `customer`.
- If the order state no longer allows cancellation, the `cancel` action is also omitted, even if the user holds the corresponding authority.

Advertising actions by permission prevents the client from having to infer capabilities from roles, states, or internal server rules. The client can navigate based on the capabilities the representation actually provides.

## Links are not a security boundary

The absence of a link in a response does not mean the endpoint is protected. A client can:

- Call an action URI saved from an earlier response.
- Guess or construct a URI from API documentation.
- Send a request directly using an HTTP client, browser, or other tool.
- Continue using a stale representation after permissions or domain state have changed.

Therefore, two independent decision layers are needed:

1. **Presentation:** only advertise a link or affordance when the action is permitted at the time the representation is created.
2. **Enforcement:** re-check authorization when a request actually invokes the endpoint or application service.

```mermaid
flowchart TD
    A["Request to read resource"] --> B["Load resource and principal"]
    B --> C["Authorization policy"]
    C --> D{"Allowed to perform action?"}
    D -->|"Yes"| E["Add link / affordance"]
    D -->|"No"| F["Do not advertise action"]
    E --> G["Return representation"]
    F --> G
    H["Client calls action endpoint"] --> I["Server-side authorization check"]
    I --> J{"Allowed at invocation time?"}
    J -->|"Yes"| K["Execute business logic"]
    J -->|"No"| L["Reject request"]
```

If a client calls an endpoint that was not advertised in the representation, the server must still return a response according to its security policy, typically `403 Forbidden` or `404 Not Found` depending on whether the existence of the resource must not be disclosed.

## Factors that determine whether an action is available

Do not check only a role or authority and assume the action is always available. A real-world decision can depend on multiple factors:

| Factor | Example |
|---|---|
| Authentication | Does the request have a logged-in principal or is it anonymous? |
| Authority | Does the principal have `ORDER_CANCEL`? |
| Ownership | Does the order belong to the current user? |
| Domain state | Is the order `DRAFT` or `SUBMITTED`, or already `SHIPPED`? |
| Tenant or scope | Does the resource belong to the tenant the principal is accessing? |
| Time condition | Has the cancellation window closed? |
| Business rules | Does the order have an in-progress payment transaction or dispute? |

An action should only be advertised when all required conditions are true. This policy should live in a reusable component so controllers, assemblers, and application services use the exact same rules.

## Example model

Suppose the system has orders and a cancel action. The application principal holds a user ID; the `ORDER_CANCEL` authority indicates that the user is generally allowed to perform cancellations.

```java
import java.util.UUID;

public record AppPrincipal(UUID userId) {
}
```

The domain model defines which states are still cancellable:

```java
import java.util.UUID;

enum OrderStatus {
    DRAFT,
    SUBMITTED,
    PAID,
    SHIPPED,
    CANCELLED
}

record Order(UUID id, UUID ownerId, OrderStatus status) {

    boolean isCancellable() {
        return status == OrderStatus.DRAFT
            || status == OrderStatus.SUBMITTED;
    }

    Order cancel() {
        if (!isCancellable()) {
            throw new IllegalStateException(
                "Order is no longer cancellable"
            );
        }

        return new Order(id, ownerId, OrderStatus.CANCELLED);
    }
}
```

In a real application, the entity might be a JPA entity and the state transition would be persisted inside a transaction. The record example here clarifies the business condition: a user's cancellation permission cannot make an already shipped order cancellable.

## Centralizing authorization policy

Create a policy service to decide whether a user can cancel an order. The service checks authentication, authority, owner, and domain state:

```java
import java.util.UUID;

import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.stereotype.Component;

@Component("orderAuthorization")
public class OrderAuthorization {

    private final OrderRepository orders;

    OrderAuthorization(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canCancel(Authentication authentication, UUID orderId) {
        if (!isAuthenticated(authentication)) {
            return false;
        }

        return orders.findById(orderId)
            .map(order -> canCancel(authentication, order))
            .orElse(false);
    }

    public boolean canCancel(Authentication authentication, Order order) {
        if (!isAuthenticated(authentication)) {
            return false;
        }

        boolean hasAuthority = authentication.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .anyMatch("ORDER_CANCEL"::equals);

        boolean isOwner = authentication.getPrincipal()
            instanceof AppPrincipal principal
            && order.ownerId().equals(principal.userId());

        return hasAuthority && isOwner && order.isCancellable();
    }

    private boolean isAuthenticated(Authentication authentication) {
        return authentication != null
            && authentication.isAuthenticated()
            && !(authentication instanceof AnonymousAuthenticationToken);
    }
}
```

`AnonymousAuthenticationToken` must be excluded explicitly: in Spring Security, an anonymous authentication can return `true` from `isAuthenticated()`. Checking that boolean alone is not enough to confirm the principal is a logged-in user.

`AppPrincipal` is this example's custom principal. If your application uses `UserDetails`, JWT claims, or another principal type, extract the user ID according to your authentication mechanism. Avoid comparing ownership against a display username if usernames can change.

The repository can be a Spring Data repository or an application abstraction:

```java
import java.util.Optional;
import java.util.UUID;

interface OrderRepository {
    Optional<Order> findById(UUID id);
    Order save(Order order);
}
```

`canCancel(authentication, order)` is used when the controller has already loaded the resource. The overload accepting `orderId` is used at the execution boundary when the resource needs to be loaded to evaluate the policy.

## Adding links only when policy allows

In the controller, load the order, build the base representation, and add navigation links. Only add the `cancel` relation when the policy confirms the action is available:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

record OrderView(UUID id, String status) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status().name());
    }
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orders;
    private final OrderAuthorization authorization;
    private final OrderCommandService commands;

    OrderController(
            OrderRepository orders,
            OrderAuthorization authorization,
            OrderCommandService commands) {
        this.orders = orders;
        this.authorization = authorization;
        this.commands = commands;
    }

    @GetMapping("/{orderId}")
    EntityModel<OrderView> one(
            @PathVariable("orderId") UUID orderId,
            Authentication authentication) {

        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        EntityModel<OrderView> model = EntityModel.of(
            OrderView.from(order),
            linkTo(OrderController.class).slash(orderId).withSelfRel()
        );

        if (authorization.canCancel(authentication, order)) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(orderId))
                    .withRel("cancel")
            );
        }

        return model;
    }

    @PostMapping("/{orderId}/cancellations")
    ResponseEntity<Void> cancel(@PathVariable("orderId") UUID orderId) {
        commands.cancel(orderId);
        return ResponseEntity.noContent().build();
    }
}
```

In the HAL response, an authorized user might receive:

```json
{
  "id": "42",
  "status": "SUBMITTED",
  "_links": {
    "self": { "href": "/orders/42" },
    "cancel": { "href": "/orders/42/cancellations" }
  }
}
```

An unauthorized user receives a representation without the `cancel` relation:

```json
{
  "id": "42",
  "status": "SUBMITTED",
  "_links": {
    "self": { "href": "/orders/42" }
  }
}
```

Both responses describe the same resource, yet advertise different capabilities depending on the principal and state at read time. The controller still returns the links the user is permitted to use.

### HAL links and affordances

The example above adds a `cancel` link relation. In plain HAL, a link provides the relation and URI; a HAL link by itself does not fully describe the HTTP method or input schema of the operation. If the client needs to discover how to send the request, advertise an affordance using a media type that supports action descriptions, such as HAL-FORMS.

The same principles apply to both links and affordances:

- Only add the `cancel` affordance when the policy allows it.
- Do not expose input templates or action methods to a principal lacking sufficient permissions.
- If the policy changes, new representations must reflect the updated capabilities.
- Do not treat the client not seeing an affordance as proof that the endpoint is protected.

Avoid adding a link and marking it with a custom property such as `disabled: true` if the media type and client contract do not define those semantics. When an action is unavailable, omitting the link/affordance is a clearer expression.

## Protecting the execution endpoint

The controller is not the application's only boundary. A service may be called from another controller, a message listener, a scheduled job, or an internal component. Therefore, place method security checks on the application service executing the command:

```java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    private final OrderRepository orders;

    OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    @PreAuthorize("@orderAuthorization.canCancel(authentication, #orderId)")
    public void cancel(@P("orderId") UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        // Domain model checks state again inside the transaction.
        orders.save(order.cancel());
    }
}
```

Enable method security in configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

`@PreAuthorize` calls the policy again at command execution time. `@P("orderId")` explicitly names the parameter for the SpEL expression; an alternative is to retain parameter names in bytecode using the `-parameters` compiler option and use parameter names recognized by Spring Security.

Method security checks must run through the Spring proxy. Avoid calling a protected method from another method in the same instance if you expect the interceptor to trigger; self-invocation bypasses the proxy. Other call paths into the application service must also go through the protected bean.

In the example, the domain method `order.cancel()` continues to verify the state before mutating. This protects invariants if the state changes between policy evaluation and transaction update. In high-concurrency systems, add appropriate locking or optimistic versioning to handle update conflicts.

## Role-based permissions vs. resource-based permissions

A role or authority is part of the policy, but is usually insufficient to decide an action on a specific resource:

```java
boolean hasCancelAuthority = authentication.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().equals("ORDER_CANCEL"));
```

This check only answers whether the principal has cancellation permission in general. It does not answer:

- Does this order belong to this user?
- Has the order already been shipped or paid?
- Does the order belong to the current tenant?
- Is the cancellation request within the allowed time window?

You can use `hasRole("ADMIN")` or `hasAuthority("ORDER_CANCEL")` for simple rules, but real policies should inspect the resource and context. Avoid duplicating conditions across multiple controllers because endpoints can gradually drift into inconsistent decisions.

## Avoiding information leakage through representations

Hiding action links is one part of secure design. Representations must also avoid exposing information the principal is not allowed to see:

- Do not include sensitive data in the payload and merely hide action links.
- Do not return a list of links to resources the user does not have permission to access.
- Do not use relation names or URIs containing secrets, tokens, or credentials.
- Do not rely on hard-to-guess URIs as a substitute for authorization.
- Do not expose internal policy details in error responses to untrusted clients.

If a user does not have permission to read a resource, enforce the resource read policy right at the GET endpoint. Do not build a partial representation containing sensitive data just because actions are hidden.

### Handling state changes

A representation can become stale immediately after it is returned:

1. The user receives the `cancel` link while the order is still `SUBMITTED`.
2. Another process transitions the order to `SHIPPED`.
3. The client calls the saved `cancel` link.
4. The server evaluates the policy and the new state, then rejects the operation.

This is the expected behavior. Links describe capabilities at the time the representation was created, not a permanent grant. The server must re-check at execution request time and return an appropriate HTTP error.

## Caching user-dependent representations

When links vary by permission, the representation of the same URI can differ between two principals. For example, the order owner sees the `cancel` link, while another user does not. If a shared cache stores the owner's response and serves it to someone else, the cache can leak actions or even personalized data.

For sensitive or personalized representations, you can disable caching:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;

return ResponseEntity.ok()
    .cacheControl(CacheControl.noStore())
    .body(model);
```

If caching is needed, design cache keys and cache policies explicitly around identity/authorization context. `Vary: Authorization` can participate in cache representation selection, but does not by itself replace `private` or `no-store` policies; ensure shared caches do not reuse personalized responses across users.

Do not use an ETag based solely on domain data if the representation content also depends on the principal. The validator must reflect all differences that alter the representation sent to the user.

## Testing policies and advertised links

Test the policy and the representation separately. Policy tests verify that authority, owner, and domain state work together properly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

class OrderAuthorizationTest {

    private final OrderAuthorization authorization =
        new OrderAuthorization(org.mockito.Mockito.mock(OrderRepository.class));

    @Test
    void allowsOwnerWithAuthorityToCancelSubmittedOrder() {
        UUID ownerId = UUID.randomUUID();
        Order order = new Order(
            UUID.randomUUID(),
            ownerId,
            OrderStatus.SUBMITTED
        );

        Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                new AppPrincipal(ownerId),
                "n/a",
                List.of(new SimpleGrantedAuthority("ORDER_CANCEL"))
            );

        assertThat(authorization.canCancel(authentication, order)).isTrue();
    }

    @Test
    void deniesDifferentOwnerEvenWhenAuthorityIsPresent() {
        UUID ownerId = UUID.randomUUID();
        Order order = new Order(
            UUID.randomUUID(),
            ownerId,
            OrderStatus.SUBMITTED
        );
        Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                new AppPrincipal(UUID.randomUUID()),
                "n/a",
                List.of(new SimpleGrantedAuthority("ORDER_CANCEL"))
            );

        assertThat(authorization.canCancel(authentication, order)).isFalse();
    }

    @Test
    void deniesOwnerWithoutCancelAuthority() {
        UUID ownerId = UUID.randomUUID();
        Order order = new Order(
            UUID.randomUUID(),
            ownerId,
            OrderStatus.SUBMITTED
        );
        Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                new AppPrincipal(ownerId),
                "n/a",
                List.of(new SimpleGrantedAuthority("ORDER_READ"))
            );

        assertThat(authorization.canCancel(authentication, order)).isFalse();
    }

    @Test
    void deniesOwnerWhenOrderIsAlreadyShipped() {
        UUID ownerId = UUID.randomUUID();
        Order order = new Order(
            UUID.randomUUID(),
            ownerId,
            OrderStatus.SHIPPED
        );
        Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                new AppPrincipal(ownerId),
                "n/a",
                List.of(new SimpleGrantedAuthority("ORDER_CANCEL"))
            );

        assertThat(authorization.canCancel(authentication, order)).isFalse();
    }
}
```

The tests above call the overload accepting a preloaded `Order`, so they do not use the repository mock. If testing the ID overload, stub the repository and verify the missing-resource case as well. You can extract pure policy logic into a component accepting only the principal and resource if you do not want tests to set up a repository.

For the controller, test the representation in both states:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.UUID;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

UUID orderId = UUID.randomUUID();
UUID ownerId = UUID.randomUUID();
Authentication ownerWithCancelAuthority =
    new UsernamePasswordAuthenticationToken(
        new AppPrincipal(ownerId),
        "n/a",
        List.of(new SimpleGrantedAuthority("ORDER_CANCEL"))
    );
Authentication userWithoutCancelAuthority =
    new UsernamePasswordAuthenticationToken(
        new AppPrincipal(ownerId),
        "n/a",
        List.of(new SimpleGrantedAuthority("ORDER_READ"))
    );

mockMvc.perform(get("/orders/{orderId}", orderId)
        .with(authentication(ownerWithCancelAuthority)))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());

mockMvc.perform(get("/orders/{orderId}", orderId)
        .with(authentication(userWithoutCancelAuthority)))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

This is a test pattern; `ownerWithCancelAuthority` and `userWithoutCancelAuthority` are `Authentication` fixtures constructed with the corresponding principal and authorities. Configure MockMvc with the Spring Security filter chain so requests pass through the same authentication mechanism as the real application.
In controller tests, stub `OrderRepository.findById(orderId)` to return a `SUBMITTED` order; that way both requests read the same resource and differ only in the principal's permissions.

Finally, test the execution endpoint:

```java
mockMvc.perform(post("/orders/{orderId}/cancellations", orderId)
        .with(authentication(userWithoutCancelAuthority)))
    .andExpect(status().isForbidden());
```

If the system intentionally returns `404 Not Found` to avoid disclosing the resource, test for that exact policy. Do not only assert that the link is hidden; you must verify that direct requests to the action are also rejected.

## Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Assuming hiding links is sufficient security | Clients can still call URIs directly | Protect endpoints and application services |
| Checking only a role | Users with broad permissions can act on others' resources | Check ownership, tenant, and domain state |
| Duplicating authorization logic across controllers | Representations may advertise actions inconsistently | Centralize policy in an authorization service |
| Checking permissions only when GETting the resource | Permissions or state may change before the action is called | Re-check when executing the command |
| Treating `isAuthenticated()` as enough to exclude anonymous | Anonymous tokens can be marked authenticated | Exclude `AnonymousAuthenticationToken` or use an appropriate principal check |
| Advertising affordances to everyone and only rejecting POST | Clients are advertised an unavailable action | Add links/affordances only when policy permits |
| Caching responses by URI while ignoring the principal | One user's links and data can leak to another | Use `private`/`no-store` or cache keys scoped by authorization context |
| Using an ETag based only on domain data | Caches may treat two personalized representations as identical | Compute validators from the actual representation |
| Trusting stale links | Clients can invoke an action after the state has changed | Re-check policy and invariants inside the transaction |

## Key takeaways

A hypermedia representation should advertise only the links or affordances that the current principal can use. That decision needs to evaluate authentication, authority, ownership, tenant, and domain state, and should be centralized in a policy service for consistency. Spring HATEOAS supports conditional link generation by calling `model.add(...)` only when the policy allows. However, links only describe capabilities at the time the response is created. Spring Security method security and domain invariants must protect execution requests, even when clients call URIs directly or use stale links. Finally, user-dependent representations require appropriate cache policies to prevent responses from being shared across principals.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security – Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [Spring Framework – CacheControl](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html)
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
