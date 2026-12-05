# Collection Processors

In Spring HATEOAS, `RepresentationModelProcessor<T>` lets you post-process a representation model before Spring serializes it into an HTTP response. When you need to add links at the collection level, you can declare a processor that accepts a `CollectionModel` containing element models. This type of processor is suited for adding shared collection relations such as `search`, `create`, or a navigation link according to application policy.

It is important to distinguish collection-level links from per-item links. `CollectionModel` represents the entire collection; each `EntityModel` inside it represents an individual resource. A collection processor operates on the outermost model, whereas `self`, `customer`, and `cancel` links for individual items are usually created in an assembler or a processor targeting `EntityModel`.

## CollectionModel and RepresentationModelProcessor

`CollectionModel<T>` is a representation model that holds a collection of elements of type `T` and can carry collection-level links. For example:

```java
CollectionModel<EntityModel<OrderRepresentation>>
```

This type means the collection holds `EntityModel<OrderRepresentation>` items. Each child model can carry its own data and links; the `CollectionModel` can carry additional `self`, `search`, `create`, or other collection-related relations.

The general processor interface looks like this:

```java
public interface RepresentationModelProcessor<T extends RepresentationModel<?>> {
    T process(T model);
}
```

`T` specifies the exact representation type the processor accepts and returns. For an order collection, the typical declaration is:

```java
RepresentationModelProcessor<CollectionModel<EntityModel<OrderRepresentation>>>
```

The `process` method receives an already-created model, adds or adjusts hypermedia metadata, and returns the model. A processor does not replace a repository, service, or assembler; it should not query individual elements or perform write operations.

## Where the Processor Fits in the Response Flow

A typical collection processing flow consists of these steps:

1. The controller calls a service or repository to retrieve collection data.
2. The assembler maps each domain object into an `EntityModel` and attaches item-specific links.
3. The controller or assembler constructs a `CollectionModel` and attaches known collection-level links.
4. Spring HATEOAS applies matching registered `RepresentationModelProcessor` beans.
5. The message converter serializes the representation into the negotiated media type, such as HAL JSON.

Processors are registered as Spring beans, typically with `@Component`. In a Spring MVC application, Spring HATEOAS integrates processor execution into the representation return-value handling pipeline. Declaring the right generic type is critical: a processor for `CollectionModel<EntityModel<OrderRepresentation>>` is designed to handle order collections of that exact type.

## Example: Adding search and create Links to a Collection

Suppose the `/orders` endpoint returns a list of orders. The collection needs to advertise a search link and only advertise a create link when policy allows the current user to create an order.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderCollectionProcessor implements
        RepresentationModelProcessor<CollectionModel<EntityModel<OrderRepresentation>>> {

    private static final LinkRelation CREATE_ORDER =
        LinkRelation.of("https://api.example.com/rels/create-order");

    private final OrderPolicy orderPolicy;

    OrderCollectionProcessor(OrderPolicy orderPolicy) {
        this.orderPolicy = orderPolicy;
    }

    @Override
    public CollectionModel<EntityModel<OrderRepresentation>> process(
            CollectionModel<EntityModel<OrderRepresentation>> model) {

        if (model.getLink(IanaLinkRelations.SEARCH).isEmpty()) {
            model.add(Link.of("/orders{?status,page,size}",
                IanaLinkRelations.SEARCH));
        }

        if (orderPolicy.canCreateOrder()
                && model.getLink(CREATE_ORDER).isEmpty()) {
            model.add(linkTo(methodOn(OrderController.class).create(null))
                .withRel(CREATE_ORDER)
                .andAffordance(afford(
                    methodOn(OrderController.class).create(null))));
        }

        return model;
    }
}
```

`OrderRepresentation`, `OrderController`, and `OrderPolicy` are illustrative application types. `OrderPolicy.canCreateOrder()` should evaluate the caller's permissions and current business conditions. The `search` relation is a standard relation; `create-order` is an API-owned extension relation URI. `Link.of(...)` creates a URI template link for querying; the create link has an affordance attached based on the controller's POST mapping.

The processor preserves the collection's content and existing links. It only adds a link if the corresponding relation does not already exist, avoiding duplicate links when an assembler or controller is already responsible for that relation. In a real application, the search URI template should reflect the base path, context path, and public route; do not hardcode a relative path if the application is deployed under a different prefix.

## Collection-Level Links vs. Item-Level Links

The two link levels serve different purposes:

| Location | Example Relation | Meaning |
| --- | --- | --- |
| `CollectionModel` | `self` | The collection itself or the current collection view |
| `CollectionModel` | `search` | How to search or filter the collection |
| `CollectionModel` | `create-order` | Entry point to create a new element |
| `EntityModel<OrderRepresentation>` | `self` | A specific order |
| `EntityModel<OrderRepresentation>` | `customer` | The customer associated with the order |
| `EntityModel<OrderRepresentation>` | `cancel` | Action on that specific order |

Do not add a `cancel` link to the collection just because a few elements can be cancelled. When orders have different states, the cancel link should live on each eligible order's representation. A collection processor should only advertise operations that make sense for the whole set or for the collection as a resource.

Similarly, the collection's `self` link does not replace each element's self link. Clients use `_links.self` at the outer level to re-fetch the collection; the self link inside each embedded item accesses that specific resource.

## Processors for Empty Collections

An empty collection is still a valid resource. Even when `_embedded` has no elements, the representation can still contain `self`, `search`, and `create` links if those interactions are available.

```java
CollectionModel<EntityModel<OrderRepresentation>> empty =
    CollectionModel.empty();
```

A processor can still receive an empty collection and add collection-level links. This is a key advantage: clients can still discover how to search or create the first item, even when the collection currently has no data.

Do not assume an empty collection means the user is allowed to create items. Creation permissions must still be evaluated separately via a policy/service, and the POST endpoint must still enforce authorization when receiving requests.

## Pagination and PagedModel

`PagedModel<T>` represents a collection with pagination metadata and extends the collection model structure. When a controller uses `PagedResourcesAssembler`, Spring HATEOAS can already generate `first`, `prev`, `self`, `next`, and `last` links based on `Page<T>`.

If you need to add custom links to a paginated representation, you can declare a dedicated processor matching the `PagedModel` type returned by the endpoint:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderPagedModelProcessor implements
        RepresentationModelProcessor<PagedModel<EntityModel<OrderRepresentation>>> {

    @Override
    public PagedModel<EntityModel<OrderRepresentation>> process(
            PagedModel<EntityModel<OrderRepresentation>> model) {

        if (model.getLink(IanaLinkRelations.SEARCH).isEmpty()) {
            model.add(Link.of("/orders{?status,page,size}",
                IanaLinkRelations.SEARCH));
        }

        return model;
    }
}
```

This example assumes the controller returns `PagedModel<EntityModel<OrderRepresentation>>`. The processor only adds `search` and leaves the `page` metadata and navigation links generated by `PagedResourcesAssembler` intact. Avoid modifying `next` or `prev` manually unless explicitly required, since those links must accurately reflect the current page and active query parameters.

When processing `PagedModel`, declare the processor with the exact model type published by the endpoint and test it over HTTP. This makes the processing target explicit and helps catch differences in processor selection across Spring HATEOAS versions.

## Building Collections with an Assembler Before the Processor Runs

The assembler should focus on mapping items and building the collection model. For example:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
class OrderCollectionAssembler {

    private final OrderModelAssembler orderModelAssembler;

    OrderCollectionAssembler(OrderModelAssembler orderModelAssembler) {
        this.orderModelAssembler = orderModelAssembler;
    }

    CollectionModel<EntityModel<OrderRepresentation>> toModel(List<Order> orders) {
        List<EntityModel<OrderRepresentation>> items = orders.stream()
            .map(orderModelAssembler::toModel)
            .collect(Collectors.toList());

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

The assembler maps each `Order` and adds the collection's self link. The processor can add `search` or `create-order` afterward. For Java versions prior to 16, use `collect(Collectors.toList())` instead of `Stream.toList()`.

Do not move all representation-building logic into the processor. The assembler knows how to map domain objects into models; the processor applies shared or conditional hypermedia rules to an already-built model. This boundary keeps code easy to test and evolve.

## Conditions and Request Context

A processor can use a policy or service to decide whether a link is available. Common conditions include:

- Whether the current user has permission to create or manage this resource type.
- Whether the system is open for new orders or in read-only mode.
- Whether the collection belongs to a tenant or organization the caller can access.
- Whether advanced search is enabled for the current user group.

Place rules in a clearly named service or policy instead of embedding complex logic directly inside `process`. If the current tenant or user is needed, the policy should read it from the application-managed security/request context. Avoid storing request data in fields of a singleton processor, as that can mix data across concurrent requests.

Processors should avoid querying the database for every item in a collection. If per-item permissions need to be evaluated, batch-load the necessary data in the service/assembler or use a policy that evaluates against already-loaded data. Issuing a separate query per item turns large collection responses into an N+1 problem and increases latency.

## Collection Processors Do Not Replace Security

Omitting a `create-order` or `cancel` link only tells the client which interactions the API advertises in the current representation. It is not an authorization mechanism. Clients can still send requests directly to known or guessed URIs.

The target endpoint must always authenticate the caller and verify permissions, tenant, business state, and input data. Policies in processors and policies at endpoints should share business rules where possible, but the endpoint remains the final authority because state can change after a representation is returned.

## HAL JSON After the Processor Runs

A collection representation after the processor adds links might look like this:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "7a8b...",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.com/orders/7a8b..."
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    },
    "search": {
      "href": "https://api.example.com/orders{?status,page,size}",
      "templated": true
    },
    "https://api.example.com/rels/create-order": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

`_embedded.orders` holds each order's representation; each item's `self` link points to that item resource. The outer `_links` holds collection relations. If the policy denies creation permission, the `create-order` relation does not appear. Depending on the media type, affordances may be represented additionally; plain HAL JSON only conveys links and relations.

## Testing Collection Processors

You should test the processor directly in unit tests and test the final response via MockMvc. Unit tests verify the processor adds links while preserving elements:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

CollectionModel<EntityModel<OrderRepresentation>> input =
    CollectionModel.of(List.of(orderModel));

when(orderPolicy.canCreateOrder()).thenReturn(true);

var result = processor.process(input);

assertThat(result.getContent()).containsExactly(orderModel);
assertThat(result.getLink(IanaLinkRelations.SEARCH)).isPresent();
assertThat(result.getLink(LinkRelation.of(
    "https://api.example.com/rels/create-order"))).isPresent();
```

This test snippet assumes `processor` is an instance of `OrderCollectionProcessor`, `orderPolicy` is a Mockito mock, and `orderModel` is an item model created from a fixture. Fixture setup is omitted to focus on processor behavior.

When the policy denies creation, verify the create link is not added:

```java
import static org.mockito.Mockito.when;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

when(orderPolicy.canCreateOrder()).thenReturn(false);

CollectionModel<EntityModel<OrderRepresentation>> result =
    processor.process(CollectionModel.empty());

assertThat(result.getLink(LinkRelation.of(
    "https://api.example.com/rels/create-order"))).isEmpty();
assertThat(result.getLink(IanaLinkRelations.SEARCH)).isPresent();
```

Integration tests confirm that Spring detects and applies the processor when serializing the response:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/create-order'].href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray());
```

The HTTP test above assumes the fixture creates at least one order so `_embedded.orders` is serialized as an array. For empty collections, verify collection-level links and `_embedded` behavior according to the application's HAL configuration.

Additional tests should cover empty collections, collections with pre-existing links, authorized and unauthorized users, different tenants, and paginated responses. If an assembler has already added `search` or `create-order`, the processor should not create duplicate links.

## Common Mistakes

- **Declaring the wrong generic type:** the processor does not match the collection type returned by the controller. Use the exact `CollectionModel<EntityModel<...>>` or actual model type.
- **Confusing link levels:** adding per-order action links onto the collection, misleading clients about operation scope.
- **Losing existing links:** creating a new model or replacing links instead of adding to the received model.
- **Adding duplicate links:** failing to check whether a relation already exists before adding it.
- **Putting business logic in processors:** querying or mutating data inside `process` makes the presentation layer hard to test.
- **Causing N+1 queries:** checking each element with a separate query.
- **Using links as access control:** hiding links without protecting the endpoint.
- **Arbitrarily modifying pagination links:** breaking `next`, `prev`, or query filters generated by the pagination assembler.

`RepresentationModelProcessor` for collections is the right place to apply shared hypermedia rules onto a `CollectionModel`. Keeping the assembler responsible for item mapping, letting the processor add collection-level links, preserving pagination links, and testing HAL responses help the API advertise search, creation, and navigation consistently.
