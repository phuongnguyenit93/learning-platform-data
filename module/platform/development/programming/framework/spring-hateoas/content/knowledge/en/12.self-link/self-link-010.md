# The self Relation Convention

In hypermedia, the **`self` relation** is the link relation used to point to the resource currently being represented. When a REST API returns order `/orders/42`, the representation can include a `self` link whose `href` points to that order's URI. Clients can use this link to re-access the resource without assembling URLs from order IDs or memorizing route structures.

Spring HATEOAS provides `withSelfRel()` and the `IanaLinkRelations.SELF` constant to create links following this convention. The `self` link is part of the hypermedia contract: it lets clients discover the URI of the current resource while allowing the server to change internal URL structures and update `href` accordingly.

## Meaning of the self relation

The `self` relation is a standard link relation registered in the IANA Link Relation Type Registry. It denotes a link to the exact resource in question. In HAL JSON, this link typically lives under `_links.self`.

Example order representation:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    }
  }
}
```

`href` is the URI for clients to re-access the order; `self` is the meaning of the link. Clients should read the relation instead of deriving URLs from the `id` field or a hardcoded path-concatenation rule.

A self link identifies the resource within the API context. It is not an authentication or authorization mechanism, nor does it guarantee that every caller can access the URI. The target endpoint must still check identity, permissions, and business state as usual.

## A self link is not an action link

`self` and action relations serve different purposes:

| Relation | Meaning | Example target |
| --- | --- | --- |
| `self` | The current resource itself | `/orders/42` |
| `collection` | Collection containing the resource or group of related resources | `/orders` |
| `customer` | Customer related to the order | `/customers/7` |
| `cancel` | Entry point for the cancel operation defined by the API | `/orders/42/cancellation` |

An order can carry `self`, `customer`, and `cancel` links simultaneously. The `self` link lets the client re-fetch the order; the `cancel` link represents a different interaction. Never use `self` in place of update, cancel, or payment action links.

The `self` link also does not fully describe the HTTP method or request body. When operations need to be described, publish dedicated relations and consider affordances with a supporting media type such as HAL-FORMS.

## Creating a self link with Spring HATEOAS

`WebMvcLinkBuilder` constructs URIs from controller mappings. `linkTo(...)` selects the target controller or method; `methodOn(...)` creates a simulated invocation so Spring HATEOAS can inspect the mapping and parameters. This simulated call does not execute controller method logic.

Example DTO representing an order:

```java
import java.math.BigDecimal;

public record OrderRepresentation(
    Long id,
    String status,
    BigDecimal total
) {}
```

The assembler converts the domain object into an `EntityModel` and attaches a self link:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        return EntityModel.of(body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }
}
```

`Order` and `OrderController` are illustrative application types. `withSelfRel()` creates a link with the `self` relation. Deriving URIs from mappings keeps links synchronized with controller routes and reduces manual string concatenation.

The controller can return the model created by the assembler:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository repository;
    private final OrderModelAssembler assembler;

    OrderController(OrderRepository repository, OrderModelAssembler assembler) {
        this.repository = repository;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        Order order = repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        return assembler.toModel(order);
    }
}
```

`OrderRepository` and `OrderNotFoundException` are application components. The controller focuses on fetching the resource and returning the model; the assembler handles data conversion and attaching the self link. This organization allows representation rules to be reused across multiple endpoints.

## Using IanaLinkRelations.SELF

Besides `withSelfRel()`, you can create a link using the standard relation `IanaLinkRelations.SELF`:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("https://api.example.com/orders/42",
    IanaLinkRelations.SELF);
```

Both approaches express the exact same relation. In most cases, `withSelfRel()` on the link builder is easier to read because it states intent right where the URI is constructed. `IanaLinkRelations.SELF` is useful when building a `Link` from an existing URI or when passing the relation as a standalone value.

## Self links for collections and the current page

Self links are not only for single resources. A collection is also a resource, and a collection representation can carry a `self` link pointing to that collection itself.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.of(items,
        linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

For filtered or paginated collections, the self link should identify the exact current view, including query parameters that affect the result. For example, `/orders?status=PENDING&page=1&size=20` is a specific view of the collection. The `self` link should bring the client back to that exact view.

If the controller accepts filtering and pagination parameters, you can pass them into the simulated call:

```java
Link self = linkTo(methodOn(OrderController.class)
    .list("PENDING", 1, 20)).withSelfRel();
```

This example assumes `list(status, page, size)` is the collection's GET mapping. For Spring Data paginated endpoints, `PagedResourcesAssembler` can generate `PagedModel` along with `self`, `first`, `prev`, `next`, and `last` links from the `Page` and current request. Avoid adding a second self link if the assembler has already created one.

## Self links and the current request URI

Sometimes an application wants to use the current request's exact URI as the self link, such as when an endpoint accepts dynamic query parameters. Spring provides `ServletUriComponentsBuilder` to read the URI from the request being processed:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

String currentUri = ServletUriComponentsBuilder
    .fromCurrentRequest()
    .build()
    .toUriString();

Link self = Link.of(currentUri, IanaLinkRelations.SELF);
```

This captures the current request URI, including its query string. It is helpful when you need to mirror the exact filter or parameters submitted. However, use this only when the request URI is truly the URI the API intends to publish for the resource. If the request carries temporary parameters, tracking parameters, or parameters outside the representation's identity, consider stripping them.

When using `linkTo(methodOn(...))`, the URI is derived from the controller mapping and concrete arguments. This approach generally fits when you want to publish a stable URI aligned with the resource's route. Avoid building self links by manually concatenating strings with hosts or paths, because they break easily when the application changes its context path, runs behind a reverse proxy, or updates mappings.

## Self links, canonical URIs, and content negotiation

A self link is a reference URI to a resource in the hypermedia contract. In many APIs, it is also a stable URI for accessing the resource. However, distinguish the `self` relation from the SEO concept of a canonical URL or from an immutable snapshot of a representation.

The same URI can return different representations depending on `Accept`, caller permissions, or the resource's current state. For example, a client can request `application/hal+json` or another media type supported by the server. The self link still identifies the resource; the media type and content negotiation determine the returned representation format.

For single resources, it is usually best to use a stable identifying URI such as `/orders/42`. For filtered or paginated collections, the self link typically includes the query parameters defining the current view. Clarify which parameters the API considers part of the view so the self link reliably reproduces the intended response.

## Self links in HAL JSON

When a representation is serialized as HAL JSON, the self link resides inside `_links.self`:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/customers/7"
    }
  }
}
```

Clients can look up `_links.self.href` to re-access the order. If multiple links share a relation, HAL can represent them as a list; for a resource's self link, it is standard practice to publish a single unambiguous self target so clients do not have to choose among indistinguishable URIs.

## Testing the self relation

Verify the self link in the final HTTP response to confirm the assembler ran, the link was constructed accurately, and the serializer rendered the relation in the expected format. Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

Tests can additionally check that `href` ends with `/orders/42` per application configuration, or use matchers to assert the full expected URI. For collections, verify that the self link preserves current filter and page parameters. If the application runs behind a reverse proxy or uses a context path, test the generated URIs under the corresponding deployment configuration.

Common mistakes:

- **Self link points to the wrong resource:** using the collection mapping by mistake or passing the wrong ID to `methodOn(...)`.
- **Concatenating URIs manually:** dropping the context path, scheme, or proper host when running behind a proxy.
- **Losing query parameters:** the collection's self link fails to reproduce the current filter, sort, or page.
- **Adding duplicate self links:** both the assembler and controller attach the `self` relation, resulting in unnecessary extra links in the response.
- **Confusing `self` with access permissions:** having a link does not mean the caller is guaranteed permission to access the endpoint.
- **Confusing `self` with affordances:** `self` only identifies the resource; it does not describe update or cancel operations.

The `self` relation convention lets clients identify the URI of the current resource or collection view through hypermedia. When links are built from mappings with Spring HATEOAS, meaningful query parameters are preserved, duplicate links are avoided, and HAL responses are tested, the API can evolve internal routes while clients keep navigating reliably via stable relations.
