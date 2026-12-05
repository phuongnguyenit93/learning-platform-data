# Collection Links

In a REST API, a **collection resource** represents a group of resources of the same type—for example, `/orders` represents the collection of orders. The collection's representation typically contains the elements or information about them, and can also provide links describing the collection itself, how to search it, how to create a new element, and how to move between pages.

Spring HATEOAS uses `CollectionModel<T>` to represent a collection of representation models. Links attached directly to `CollectionModel` describe the collection at the set level; links inside each `EntityModel` describe individual elements. Distinguishing these two levels helps clients understand whether they are navigating the collection or operating on a specific resource.

## Collection-Level Links vs. Element-Level Links

Suppose an order management API has two URIs:

- `/orders`: the collection resource containing orders.
- `/orders/42`: the order resource with ID `42`.

The collection can have a `self` link pointing to `/orders`. Each element in the collection can have a `self` link pointing to its own URI. If the collection has a `create` link, that link describes the entry point for creating a new order. If the collection has a `search` link, the client can discover how to search or filter the collection.

| Link Location | What the Link Usually Describes | Example Relations |
| --- | --- | --- |
| On `CollectionModel` | The collection itself, collection-level operations, search, pagination | `self`, `search`, `create`, `next` |
| On each `EntityModel` | A specific element and operations on that element | `self`, `customer`, `cancel`, `update` |

A collection may contain hundreds of elements, but the collection's `self` link still points to a single URI representing the collection. Do not use the collection's `self` link in place of each order's `self` link. Clients need relations at the proper level to know whether they are accessing the list or a specific order.

## Common Relations on a Collection

### `self`: the current collection itself

`self` points to the collection representation being returned. If the request has filter or pagination parameters, the `self` URI should identify the current collection view accurately, including the parameters that affect the results.

For example, `/orders?status=PENDING&page=1&size=20` is a view of the orders collection. The `self` link in the response should allow the client to access that exact view again. When the client follows the `next` link, the server can return another representation with a new `self` link corresponding to the new page.

### `search`: discovering search capabilities

`search` can point to a URI template or a resource describing how to search the collection. A URI template allows the client to fill in variables such as status, creation date, or keyword. For example:

```text
/orders{?status,createdAfter,page,size}
```

This is a URI template with optional query variables. In HAL, a templated link can be represented with the `templated: true` attribute. Clients must understand the URI template according to the format advertised by the API before expanding it.

### `create`: entry point to create a new element

A collection is often the right entry point for creating a new element via `POST`. The API can advertise a `create` relation pointing to the collection URI or a creation form resource. `create` in this example is an API-defined relation; if multiple systems need to share this relation, publish a stable relation definition, such as via a documentation URI.

A plain link only indicates the target destination. It does not fully describe the HTTP method, request body, or required fields by itself. If the client needs a description of the creation interaction, you can attach an affordance to the link and use a media type capable of expressing affordances, such as HAL-FORMS.

### Pagination links: `first`, `prev`, `next`, `last`

When a collection is split into multiple pages, the response can provide navigation relations:

- `first`: the first page.
- `prev`: the page immediately before the current page, if available.
- `next`: the next page, if available.
- `last`: the last page, if the server can determine it.
- `self`: the current page.

These relations allow clients to navigate by following links returned by the server rather than calculating page numbers or assembling query parameters themselves. On the first page, `prev` typically does not appear; on the last page, `next` typically does not appear. Clients must treat the absence of a link as a normal part of the hypermedia contract.

## Creating Collection Links with Spring HATEOAS

`CollectionModel<T>` can be created from a list of models and links intended for the collection. The example below uses an assembler to build the representation for each order, then attaches collection-level links:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository repository;
    private final OrderModelAssembler assembler;

    OrderController(OrderRepository repository, OrderModelAssembler assembler) {
        this.repository = repository;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        List<EntityModel<OrderRepresentation>> items = repository.findAll().stream()
            .map(assembler::toModel)
            .collect(Collectors.toList());

        Link self = linkTo(methodOn(OrderController.class).all())
            .withSelfRel();

        Link create = linkTo(methodOn(OrderController.class).create(null))
            .withRel("create")
            .andAffordance(afford(methodOn(OrderController.class).create(null)));

        return CollectionModel.of(items, self, create);
    }

    @PostMapping
    ResponseEntity<?> create(@RequestBody CreateOrderRequest request) {
        // Call the application service to create the order and return the appropriate result.
        return ResponseEntity.accepted().build();
    }
}
```

`OrderRepository`, `OrderModelAssembler`, `OrderRepresentation`, and `CreateOrderRequest` are application-specific types. The body of `create` is simplified to focus on how links are constructed. `methodOn(...)` simulates a controller method call so Spring HATEOAS can infer the URI from the mapping; it does not execute the order creation logic.

`self` is built from the GET `all()` method. The `create` link points to the same collection URI but attaches the creation relation; the affordance extracts interaction metadata from the POST `create(...)` method. If the response uses plain HAL JSON, the client receives the link, though this format does not necessarily represent the full affordance. When you need to describe the method and request body for clients, choose a media type that supports affordances and configure it accordingly.

For a collection that does not need affordances, you can build simple links:

```java
CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.of(items,
        linkTo(methodOn(OrderController.class).all()).withSelfRel(),
        linkTo(methodOn(CustomerController.class).all()).withRel("customers"));
```

The `customers` link in this example allows clients to navigate from the orders collection to a related collection. The relation should reflect the meaning of the target and remain stable in the API contract.

## Search Links and URI Templates

If the collection supports status filtering and pagination, the API can advertise a templated `search` link. The following example illustrates a URI template relative to the application root:

```java
import org.springframework.hateoas.Link;

Link search = Link.of("/orders{?status,createdAfter,page,size}", "search");

CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.of(items, self, search);
```

In a real implementation, ensure the URI template reflects the application's actual route, query parameters, and context path. Clients can expand the template with appropriate values, such as `status=PENDING` and `page=0`. The server must still validate and check filter values, limit the page size, and enforce authorization on the returned results.

Abbreviated HAL example for a templated link:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    },
    "search": {
      "href": "https://api.example.com/orders{?status,createdAfter,page,size}",
      "templated": true
    }
  }
}
```

A templated link describes how to build a URI from a published pattern. Clients should not guess parameter names or add parameters outside the contract.

## Pagination and Collection Navigation Links

For large collections, avoid loading all elements in a single response. Spring Data and Spring HATEOAS can work together to create a `PagedModel` from a `Page<T>`. `PagedResourcesAssembler` converts a page into a paged representation and builds the corresponding navigation links. If the endpoint needs pagination, use the `all(...)` method below instead of the simple `all()` method from the previous example; the two methods are not simultaneous mappings on the same route.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;

@GetMapping
PagedModel<EntityModel<OrderRepresentation>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = repository.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
```

The example assumes `OrderModelAssembler` implements `RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>>` and the repository supports querying with `Pageable`. `PagedResourcesAssembler` builds a `PagedModel` containing pagination metadata and navigation links appropriate to the current page. Common links include `first`, `prev`, `self`, `next`, and `last` when the corresponding page exists.

Do not force clients to increment `page` themselves or calculate `last` from the total element count. The server can change its pagination strategy or URI structure; clients that follow links will be less coupled to implementation details. With cursor pagination, the relations can still be `next` and `prev`, even though the value in the URI is a cursor instead of a page number.

## Collection Links in HAL JSON

In HAL JSON, collection links appear under `_links`. Embedded elements can appear under `_embedded`; the relation used as the embedded entry name depends on the model's relation configuration. The following illustrative example focuses on collection-level links and omits the elements:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    },
    "create": {
      "href": "https://api.example.com/orders"
    },
    "search": {
      "href": "https://api.example.com/orders{?status,page,size}",
      "templated": true
    },
    "next": {
      "href": "https://api.example.com/orders?page=1&size=20"
    }
  }
}
```

`create` and `self` can point to the same URI while expressing different relations. `self` identifies the collection; `create` expresses the interaction for creating a new element according to the API contract. If clients need to know that `create` uses POST and what body it requires, use affordances with a supporting format rather than inferring it solely from the URL.

## Principles for Designing Collection Links

- **Place links at the right level:** collection links go on `CollectionModel`; element links go on the element model.
- **Choose relations by semantics:** `self`, `next`, `prev`, `first`, `last` have clear navigation semantics; custom domain relations must be defined and kept stable.
- **Build URIs from mappings:** prefer `linkTo(...)` and `methodOn(...)` to avoid manual URL string concatenation.
- **Do not emit meaningless links:** only advertise `next` when a next page exists; only advertise an operation when it is available in the current context.
- **Distinguish links from affordances:** a link indicates a target destination; an affordance can describe the interaction method and data if the media type supports it.
- **Keep the contract consistent:** changing a relation or the meaning of a link can affect clients even if the collection data has not changed.
- **Enforce data controls:** links do not replace authentication, authorization, or input validation on the target endpoint.

## Testing Collection Links

You should test the actual HTTP response rather than only checking the link list in unit tests. With MockMvc and HAL JSON, you can verify collection links and pagination links:

```java
mockMvc.perform(get("/orders?page=0&size=20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.create.href").exists());
```

For paginated endpoints, verify that `next` appears when a subsequent page exists and is absent on the last page. Also verify that the `self` URI preserves the current filters and page parameters, that the `next` URI advances to the right page, and that each element's link points to the correct resource. If using a URI template, confirm that `templated` is serialized and that the variable names match the contract.

A good collection representation tells the client what the current collection is, how to search or create elements, and how to continue navigating. When using `CollectionModel`, design collection-level links intentionally, keep per-element links separate, and let clients discover paths through relations rather than depending on how the server constructs URLs.
