# Customizing EntityLinks

`EntityLinks` is a Spring HATEOAS abstraction that helps build links to collection resources and item resources based on a domain type. It decouples where links are consumed from controller and route details. Instead of letting every assembler piece together URIs itself, the application can ask `EntityLinks` to create a link for a type such as `Order` or for a specific order.

In standard cases, Spring HATEOAS can infer mappings from controllers annotated with `@ExposesResourceFor`. When URIs have a special structure—containing tenants, API versions, or custom routing rules—the application can introduce a custom link strategy. That strategy can be an implementation of `EntityLinks` or a specialized class encapsulating link creation for a specific domain.

## What problem does EntityLinks solve?

An application may have many places that need links to the same resource type: controllers, assemblers, processors, and other presentation components. If each place manually assembles `/orders/{id}`, changing a route forces edits across many files. `EntityLinks` provides a resource-type-based entry point to centralize URI resolution.

The two fundamental needs are:

- A link to the **collection resource** of a type, such as the list of orders.
- A link to a specific **item resource**, such as the order with ID `42`.

`EntityLinks` fits resource-identifying links. For action links such as `approve`, `cancel`, or `pay`, `WebMvcLinkBuilder`/`WebFluxLinkBuilder` directly or a dedicated action-link factory is typically used, since those links are tied to specific controller operations.

## Default mapping configuration with @ExposesResourceFor

`ControllerEntityLinks` is the implementation based on controller mappings. A controller declares the domain type it exposes using `@ExposesResourceFor`:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/orders")
class OrderController {

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        // Return representation of the order collection.
        return orderQueryService.findAllModels();
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable("id") UUID id) {
        // Return representation of a single order.
        return orderQueryService.findModel(id);
    }
}
```

`Order` is the exposed domain type; `OrderRepresentation` is the data type returned over the API. The annotation lets Spring HATEOAS associate the domain type with the controller managing the resource. The methods in the example are simplified to focus on mappings.

Once the controller has suitable mappings, `EntityLinks` can build links by resource type:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    private final EntityLinks entityLinks;

    OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation body = new OrderRepresentation(
            order.getId(), order.getStatus().name(), order.getTotal());

        Link self = entityLinks
            .linkForItemResource(Order.class, order.getId())
            .withSelfRel();

        Link collection = entityLinks
            .linkFor(Order.class)
            .withRel("orders");

        return EntityModel.of(body, self, collection);
    }
}
```

This example illustrates using `EntityLinks`: `linkFor(Order.class)` creates a link to the collection, while `linkForItemResource(Order.class, id)` creates a link to an item. The links are built from the mapping known to the implementation, so the assembler does not need to know which controller class handles it or what the exact route is.

## Commonly used methods

`EntityLinks` provides variants for creating links by resource type and route parameters. Depending on the Spring HATEOAS version, methods return a `LinkBuilder` to continue attaching relations or convert to a `Link`.

| Method | Purpose |
| --- | --- |
| `linkFor(Order.class)` | Link to the collection resource of `Order` |
| `linkFor(Order.class, parameters...)` | Link to the collection when the route needs extra path parameters |
| `linkFor(Order.class, parameterMap)` | Collection link with path variables passed by name |
| `linkForItemResource(Order.class, id)` | Link to an item by identifier |
| `linkForItemResource(Order.class, parameterMap)` | Item link when the route requires multiple path variables |
| `linkForItemResource(order)` | Link to an item from a domain instance |

When a route is simply `/orders/{id}`, the overload accepting `id` is usually enough. When a route is nested such as `/tenants/{tenantId}/orders/{orderId}`, you must provide all path variable values required by the mapping. Using a map by variable name makes calls easier to read when routes have multiple parameters.

## When is a custom EntityLinks strategy needed?

The default implementation based on controller mappings is the right choice if resource URIs directly mirror those mappings. A custom strategy is useful when the application has routing rules that cannot be inferred from controllers alone:

- **Multi-tenant:** every order URI must live under `/tenants/{tenantId}/orders/...` and the tenant is determined from the current context.
- **Versioning:** public URIs carry a version prefix such as `/api/v2/orders`, while internal controllers do not use the same structure.
- **Legacy routes:** resources remain exposed at legacy URIs for compatibility while controllers or services have changed.
- **Multiple hosts or gateways:** links need to point to a public API host or a separate gateway rather than an internal host.
- **Identifier rules:** item URIs require a region code, resource kind, or composite key.

Before writing a custom implementation, verify whether controller mappings and `EntityLinks` parameter overloads already solve your need. If only a few special routes exist, a dedicated link factory class is often easier to test and maintain than replacing the shared `EntityLinks`.

## Example: route with tenant and multiple path variables

Suppose the public URI of an order has the form:

```text
/tenants/{tenantId}/orders/{orderId}
```

The controller exposes `Order`, but the route requires both `tenantId` and `orderId`:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/tenants/{tenantId}/orders")
class TenantOrderController {

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all(
            @PathVariable("tenantId") UUID tenantId) {
        return orderQueryService.findModels(tenantId);
    }

    @GetMapping("/{orderId}")
    EntityModel<OrderRepresentation> one(
            @PathVariable("tenantId") UUID tenantId,
            @PathVariable("orderId") UUID orderId) {
        return orderQueryService.findModel(tenantId, orderId);
    }
}
```

With the controller mapping above, you can pass path variables by name to `EntityLinks`:

```java
import java.util.Map;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;

Link collection = entityLinks
    .linkFor(Order.class, Map.of("tenantId", tenantId))
    .withRel("orders");

Link item = entityLinks
    .linkForItemResource(Order.class,
        Map.of("tenantId", tenantId, "orderId", orderId))
    .withSelfRel();
```

The keys in the map must match the path variable names in the controller. For this route, passing only `orderId` is insufficient because the item URI also depends on `tenantId`. The application must also verify that `orderId` actually belongs to `tenantId`; being able to construct a link does not prove that relationship is valid.

If the `EntityLinks` implementation in use does not support or cannot derive multi-variable mappings in the way your application requires, you can build a specialized factory using `WebMvcLinkBuilder`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
class TenantOrderLinks {

    Link collection(UUID tenantId) {
        return linkTo(methodOn(TenantOrderController.class).all(tenantId))
            .withRel("orders");
    }

    Link item(UUID tenantId, UUID orderId) {
        return linkTo(methodOn(TenantOrderController.class)
            .one(tenantId, orderId)).withSelfRel();
    }
}
```

This factory is an application-level custom strategy: it keeps link-building rules for tenant orders in one place. `methodOn(...)` uses real controller mappings to construct URIs instead of concatenating route strings manually. If the project needs a unified `EntityLinks` SPI across many domain types, it can implement that interface and delegate non-customized types to the default implementation.

## Organizing a custom EntityLinks implementation

When it is truly necessary to replace default link generation for a group of domain types, the custom implementation should have a clear scope:

1. Define which domain types the implementation supports, such as `Order.class` only.
2. Build collection and item links following the chosen public URI rules.
3. Accept all required route parameters, including tenant or version if needed.
4. Handle missing parameters or unsupported types with explicit errors.
5. Preserve relations chosen by callers; the implementation is responsible for building URIs, not arbitrarily altering relation semantics.
6. Register the implementation as a Spring bean and configure bean/delegate selection explicitly so it does not conflict when the default implementation is also present.

An implementation can support a narrow set of domain types and delegate other types to the default implementation. Avoid a giant class full of `if/else` branches across entities, tenants, versions, and endpoints. As the number of strategies grows, split them into small factories or a delegating mechanism with explicit selection rules.

If a class directly implements `EntityLinks`, it must satisfy all overloads exposed by the project's Spring HATEOAS version: collection link by type, parameterized collection link, item link by ID, item link by path variable map, and item link from a domain instance. Do not implement only the method currently called by one assembler, because another component may call the remaining overloads. Overloads that do not fit the strategy should explicitly reject or delegate; never return fake URIs or links missing path variables.

When an application has both the default implementation and a custom implementation, configure bean selection intentionally. You can scope injection with qualifiers or designate a primary implementation if it truly replaces the general strategy. If a custom implementation only handles `Order`, do not let it inadvertently become the sole implementation for all other domain types.

For applications using both Spring MVC and WebFlux, choose the matching builder in the custom strategy. `WebMvcLinkBuilder` creates links synchronously for Spring MVC; `WebFluxLinkBuilder` produces reactive results that must be composed into `Mono`/`Flux`. Do not reuse MVC builders inside a WebFlux pipeline just because both APIs have similar method names.

## Using EntityLinks in assemblers and processors

An assembler is the right place to use `EntityLinks` when links are tied to resource identity:

```java
@Component
class OrderModelAssembler {

    private final EntityLinks entityLinks;

    OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation body = toRepresentation(order);

        Link self = entityLinks
            .linkForItemResource(Order.class, order.getId())
            .withSelfRel();

        return EntityModel.of(body, self);
    }
}
```

If links depend on state—for example, `cancel` is only available when an order is pending—an assembler or `RepresentationModelProcessor` can add action links conditionally. Do not use `EntityLinks` to hide business rules or authorization checks; those conditions belong in services/policies, and endpoints must still validate requests when invoked.

## Testing custom EntityLinks

Tests should verify that URIs are generated according to the rules, both at the link factory level and in final HTTP responses.

A unit test for the tenant factory can assert that path variables are placed in the right positions:

```java
assertThat(tenantOrderLinks.item(tenantId, orderId).getHref())
    .endsWith("/tenants/" + tenantId + "/orders/" + orderId);
```

For an integration test, call the endpoint and verify the `self` link in HAL JSON:

```java
mockMvc.perform(get("/tenants/{tenantId}/orders/{orderId}",
        tenantId, orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(endsWith("/tenants/" + tenantId + "/orders/" + orderId)));
```

Test cases should cover:

- Collection links contain the right tenant and never mix up tenants.
- Item links contain all required path variables.
- Non-existent IDs or IDs not belonging to the tenant return errors per API policy.
- Domain types unsupported by the implementation produce an explicit error or delegate to the right handler.
- Context path, API version, and reverse proxy produce the expected public base URI.
- Assemblers and processors do not produce two duplicate `self` links.

## Common design pitfalls

- **Hardcoding routes in assemblers:** multiple assemblers build the same URI manually, forcing route changes to touch many files.
- **Missing `@ExposesResourceFor`:** the controller-based implementation cannot tell which domain type a controller exposes.
- **Missing path variables:** a nested tenant route requires `tenantId`, yet the call only passes `orderId`.
- **Using EntityLinks for action links:** links like `cancel` or `approve` depend on specific operations, not merely the entity type.
- **Ambiguous multiple implementations:** Spring does not know which bean to inject or delegate selection is inconsistent.
- **Confusing links with authorization:** the presence of a link does not grant permission; endpoints must enforce tenant and access checks independently.
- **Hardcoding hosts:** links can break when the application runs behind a gateway or reverse proxy.

`EntityLinks` helps standardize collection and item link generation by domain type. Start with `@ExposesResourceFor` and the controller-based implementation; only introduce custom strategies when URIs have special rules. By keeping link-building logic centralized, supplying all path variables, and testing real hypermedia responses, a Spring HATEOAS API can evolve routes without forcing assemblers and clients to depend on old URL structures.