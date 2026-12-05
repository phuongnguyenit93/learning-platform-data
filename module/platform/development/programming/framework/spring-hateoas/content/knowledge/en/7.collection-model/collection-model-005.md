# What Is Generic CollectionModel?

`CollectionModel<T>` is a representation type in Spring HATEOAS used to wrap a collection of elements of type `T` along with collection-level links. The generic parameter `T` describes **the type of each element in the collection**, not the type of the entire list. For example, `CollectionModel<OrderResponse>` contains order DTOs; `CollectionModel<EntityModel<OrderResponse>>` contains order models where each item can carry its own links.

CollectionModel helps an API expose a collection as a hypermedia resource. The response can advertise a `self` link for the collection, pagination navigation links, and the items inside can have `self` or domain-specific links. As a result, clients can both browse the list and discover each element's individual resource.

In Spring HATEOAS, choosing the right generic type determines the data structure returned by a controller and the links each element can carry. This lesson focuses on the generic type of `CollectionModel`, creating collections from DTOs or `EntityModel`, integrating with assemblers and controllers, HAL JSON serialization, handling empty collections, and contract testing.

After this lesson, you will be able to:

- Explain the meaning of the parameter `T` in `CollectionModel<T>`.
- Distinguish `CollectionModel<OrderResponse>` from `CollectionModel<EntityModel<OrderResponse>>`.
- Create a collection using factory methods and attach collection-level links.
- Combine collection-level links with per-item links.
- Use `RepresentationModelAssembler` to convert a collection of resources.
- Understand how a collection is represented in HAL and how to test the response.

## What Problem Does CollectionModel Solve?

An orders list endpoint can return `List<OrderResponse>` directly:

```java
@GetMapping
List<OrderResponse> all() {
    return orderService.findAll();
}
```

This response contains the order data, but has no standardized place to put collection navigation links. Clients may have to know the next page's URL, each order's detail URL, or how to find related resources on their own.

Spring HATEOAS provides `CollectionModel` to wrap the collection and add links:

```java
CollectionModel<OrderResponse> model = CollectionModel.of(
    orderService.findAll(),
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

In this case, `T` is `OrderResponse`. The collection has a `self` link; each element remains just a DTO and does not yet have its own links. If you want each order to have a `self` link, choose `CollectionModel<EntityModel<OrderResponse>>`.

## Structure and Generic Meaning of CollectionModel

`CollectionModel<T>` inherits link-holding capabilities from `RepresentationModel` and represents a collection of elements of type `T`. You can visualize the structure as follows:

```text
CollectionModel<T>
├── content: Collection<T>
│   ├── item 1: T
│   ├── item 2: T
│   └── item 3: T
└── links
    ├── self
    ├── next
    └── related
```

`content` holds the elements; the outer `links` describe the collection. If `T` is also a representation model, each element can have additional links of its own.

### T as a DTO Type

```java
CollectionModel<OrderResponse>
```

The collection contains `OrderResponse` objects. This type is suitable when the API needs to provide list data and general navigation links for the collection, while clients do not need per-item links or item links are provided another way.

### T as EntityModel

```java
CollectionModel<EntityModel<OrderResponse>>
```

Each element is an `EntityModel<OrderResponse>`, so each order can have a `self` link, a link to the customer, or state-based affordances. The outermost collection can still have `self`, `next`, `prev`, and other links.

This is the commonly used structure when building hypermedia REST APIs: the collection has list-level navigation and each item has resource-level navigation.

### T as a Custom Model

```java
CollectionModel<OrderSummaryModel>
```

If `OrderSummaryModel` extends `RepresentationModel<OrderSummaryModel>`, each element can carry summary data and its own links. This approach is useful when an item representation needs a structure different from a DTO wrapped in `EntityModel`.

## Distinguishing List, EntityModel, and CollectionModel

These types serve different purposes:

| Type | Meaning | Outer Links | Per-Item Links |
| --- | --- | --- | --- |
| `List<OrderResponse>` | Standard Java list | No link mechanism from Spring HATEOAS | None |
| `EntityModel<OrderResponse>` | One item with links | Yes, for that item | Applies to the item itself |
| `CollectionModel<OrderResponse>` | Collection of DTOs | Yes | None unless the DTO carries links |
| `CollectionModel<EntityModel<OrderResponse>>` | Collection of item models | Yes | Yes, per item |
| `PagedModel<EntityModel<OrderResponse>>` | Collection with pagination metadata | Yes | Yes, per item |

Do not use `EntityModel<List<OrderResponse>>` just to add links to a list. That type wraps the entire list as a single content object, fails to express collection semantics clearly, and does not create separate models for each item. Use `CollectionModel<T>` for collections.

## Creating CollectionModel with Factory Methods

Spring HATEOAS provides the static factory `CollectionModel.of(...)`. You can pass an `Iterable<T>` and collection-level links:

```java
List<OrderResponse> orders = orderService.findAll();

CollectionModel<OrderResponse> model = CollectionModel.of(
    orders,
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

The factory method infers `T` from the element type. In this example, `orders` is a `List<OrderResponse>`, so the result is `CollectionModel<OrderResponse>`.

You can create a collection without links first and add them later:

```java
CollectionModel<OrderResponse> model = CollectionModel.of(orders);
model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

Or create an empty collection:

```java
CollectionModel<OrderResponse> empty = CollectionModel.empty();
```

When there is no target variable for Java to infer the generic type, you can specify a type witness:

```java
CollectionModel<EntityModel<OrderResponse>> empty =
    CollectionModel.<EntityModel<OrderResponse>>empty();
```

You can pass links even when the collection is empty:

```java
CollectionModel<OrderResponse> empty = CollectionModel.empty(
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

An empty collection is still a valid result. The API should return an empty collection with appropriate navigation links rather than treating the absence of elements as a server error.

## Understanding Generic Types Through Examples

Suppose we have an order DTO:

```java
public record OrderResponse(Long id, String description, String status) {}
```

And a service returning a list of DTOs:

```java
public interface OrderService {
    List<OrderResponse> findAll();
}
```

If you need a collection containing only DTOs:

```java
List<OrderResponse> orders = orderService.findAll();

CollectionModel<OrderResponse> result = CollectionModel.of(
    orders,
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

If each item needs its own link, wrap each DTO into an `EntityModel` before building the collection:

```java
List<EntityModel<OrderResponse>> items = orders.stream()
    .map(order -> EntityModel.of(order,
        linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()))
    .toList();

CollectionModel<EntityModel<OrderResponse>> result = CollectionModel.of(
    items,
    linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

There are two levels of links here:

- The collection's `self` link points to the list endpoint.
- Each `EntityModel`'s `self` link points to the corresponding item's detail endpoint.

The generic type accurately expresses those two layers. If the type is declared incorrectly, the compiler will report an error when assigning or returning an incompatible value.

## Generic Invariance and Element Types

Java generics are invariant. This means `CollectionModel<EntityModel<OrderResponse>>` is not a subtype of `CollectionModel<RepresentationModel<?>>` simply because `EntityModel<OrderResponse>` inherits from `RepresentationModel`.

For example, the following assignment is invalid:

```java
CollectionModel<EntityModel<OrderResponse>> entityModels = ...;
CollectionModel<RepresentationModel<?>> representations = entityModels; // Does not compile
```

If a method only needs to read elements that are subtypes of a model type, you can consider a wildcard in the parameter position:

```java
void inspect(CollectionModel<? extends RepresentationModel<?>> models) {
    models.forEach(model -> System.out.println(model.getLinks()));
}
```

The `? extends` wildcard is useful when consuming a collection. Because of generic invariance, it does not change the actual return type of a collection and does not allow adding an arbitrary different representation into the input collection.

In controllers, declare concrete and explicit types, such as `CollectionModel<EntityModel<OrderResponse>>`. Avoid raw types like `CollectionModel` because they discard compile-time type checking and easily cause errors to surface only during serialization or at runtime.

## Collection-Level Links and Item-Level Links

A collection response may need both kinds of links. The outermost links describe how to navigate the collection; the inner links describe individual resources.

Example logical structure:

```text
CollectionModel<EntityModel<OrderResponse>>
├── collection links
│   ├── self -> /orders?page=0
│   └── next -> /orders?page=1
└── content
    ├── EntityModel<OrderResponse>
    │   └── self -> /orders/42
    └── EntityModel<OrderResponse>
        └── self -> /orders/43
```

Do not confuse a collection's `next` link with an item's `self` link. Clients follow `next` to retrieve the next page; clients follow an item's `self` to access that resource's details.

### Pagination Links

For large collections, the server usually returns a page of data and pagination links:

```java
CollectionModel<EntityModel<OrderResponse>> page =
    CollectionModel.of(items,
        linkTo(methodOn(OrderController.class).search("PAID", 0, 20))
            .withSelfRel(),
        linkTo(methodOn(OrderController.class).search("PAID", 1, 20))
            .withRel("next"));
```

This is an illustrative example, assuming the controller has a `search(status, page, size)` method. In a real application, only advertise `next` when a subsequent page exists and `prev` when a previous page exists. The server should compute links from actual pagination metadata, avoiding generating `next` on the last page.

When you need metadata such as page number, page size, total elements, or total pages, `PagedModel<T>` is a more specialized type because it extends `CollectionModel<T>` and adds page information.

## Integrating CollectionModel into a Controller

A controller can return `CollectionModel<T>` directly. The following example converts each DTO into an `EntityModel` so every item has a `self` link, while attaching a `self` link for the collection:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

public interface OrderService {
    Optional<OrderResponse> findById(Long id);
    List<OrderResponse> findAll();
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable Long id) {
        OrderResponse order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> all() {
        List<EntityModel<OrderResponse>> items = orderService.findAll().stream()
            .map(order -> EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()))
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

The example assumes `OrderResponse` has an `id()` method, `OrderService.findById` returns `Optional<OrderResponse>`, and `findAll` returns a list. `methodOn` provides mapping information to build links; it does not send an actual request to the controller.

The signature `CollectionModel<EntityModel<OrderResponse>>` tells both clients and the compiler that each element is a model with links. If the endpoint only needs to return DTOs and collection links, it can be simplified to `CollectionModel<OrderResponse>`.

## Using RepresentationModelAssembler with CollectionModel

When multiple endpoints convert `OrderResponse` into representations, centralize the rules in an assembler:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderResponse, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(OrderResponse order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
    }
}
```

`RepresentationModelAssembler` provides the default `toCollectionModel(...)` method, which can convert an `Iterable` of source objects into a `CollectionModel` of the created models:

```java
CollectionModel<EntityModel<OrderResponse>> collection =
    assembler.toCollectionModel(orderService.findAll())
        .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

The result has per-item links created by `toModel`, along with the collection-level link added afterward. The controller can return this collection directly.

An assembler can add domain links based on each item's state. For example, only a `PENDING_PAYMENT` order gets a `payment` link. Building representations that reflect state helps clients understand which actions are advertised for each resource. The server must still authenticate and validate business conditions when processing requests.

## CollectionModel and HAL JSON

When serialized in HAL, collection-level links are placed in `_links`, while elements are embedded under `_embedded` under the collection's relation.

General example for `CollectionModel<EntityModel<OrderResponse>>`:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "description": "Mechanical keyboard",
        "status": "PENDING_PAYMENT",
        "_links": {
          "self": { "href": "https://api.example.com/orders/42" }
        }
      },
      {
        "id": 43,
        "description": "Wireless mouse",
        "status": "PAID",
        "_links": {
          "self": { "href": "https://api.example.com/orders/43" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "https://api.example.com/orders" }
  }
}
```

In this example:

- `_embedded.orders` contains the elements in the collection.
- Each element is an `EntityModel`, so it has its own `_links.self`.
- The outer `_links.self` points to the collection.
- The `orders` relation is the relation name used to represent the embedded elements; the exact name depends on the relation provider configuration and resource type.

If using `CollectionModel<OrderResponse>`, embedded items contain only DTO properties and no individual links unless the content type itself can represent links. HAL JSON is typically returned with the `application/hal+json` media type; clients should send an appropriate `Accept` header and verify the response content type.

## Empty Collections and Generic Types

A collection with no elements is still a valid collection. A service may return an empty list when no orders match a filter condition. A controller can return `CollectionModel.empty()` and still provide a `self` link or a link back to the root collection.

When creating an empty collection, the generic type may need to be specified explicitly to avoid Java inferring `Object`, especially when using `var` or passing across multiple methods:

```java
CollectionModel<EntityModel<OrderResponse>> empty =
    CollectionModel.<EntityModel<OrderResponse>>empty(
        linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

When an embedded element relation is needed in HAL while the collection is empty, the serializer cannot infer the item type from an actual element. Spring HATEOAS supports a fallback type on the collection model in situations where type information is needed to resolve the relation. For a collection containing DTOs, you can declare a fallback type as follows:

```java
Link selfLink = linkTo(methodOn(OrderController.class).all()).withSelfRel();

CollectionModel<OrderResponse> empty = CollectionModel.<OrderResponse>empty(selfLink)
    .withFallbackType(OrderResponse.class);
```

Declare a fallback type when the application needs a stable `_embedded` relation name across both populated and empty responses, and test serialization on the Spring HATEOAS version in use.

Do not return `null` instead of an empty collection. `null` makes it hard for clients to distinguish "no elements" from "no representation", whereas an empty collection has a clear structure and can still carry links.

## CollectionModel and PagedModel

`CollectionModel<T>` represents a collection with links. It does not require pagination metadata. `PagedModel<T>` is the specialized type for paginated results, adding metadata such as elements in the page, page number, and page size.

| Need | Appropriate Type |
| --- | --- |
| Small list, unpaginated | `CollectionModel<T>` |
| List with navigation links but without needing page metadata | `CollectionModel<T>` |
| List with page number, page size, total elements, and total pages | `PagedModel<T>` |
| Page of results with item links | `PagedModel<EntityModel<T>>` |

Do not add `page`, `size`, and `total` fields directly to an item DTO just to describe pagination. That metadata belongs to the collection or page representation, not to individual resources.

## Testing CollectionModel

Testing a collection needs to verify structure and links at both levels. A response could have the right number of items but miss the collection's `self` link, or items could have the right data but lose their `self` links.

Example with Spring MVC Test:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCollectionControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void collectionContainsItemsAndNavigationLinks() throws Exception {
        mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._embedded.orders[0].id").exists())
            .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
    }
}
```

The test assumes the collection has at least one order and the embedded relation is named `orders` in the application's HAL configuration. If the relation name is customized, the JSONPath must follow the actual name.

Add a test for an empty collection as well:

```java
@Test
void emptyCollectionStillHasSelfLink() throws Exception {
    mockMvc.perform(get("/orders?status=UNKNOWN").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists());
}
```

Other checks should include:

1. Each item has the expected content type and only the allowed fields.
2. Collection links point to the appropriate collection.
3. Each item's `self` link points to the correct resource.
4. Pagination links only appear when the corresponding page exists.
5. An empty collection still returns a valid representation and preserves required links.
6. The `_embedded` relation is stable between populated collections and empty collections.
7. Media types and content negotiation work according to the API contract.

## Common Mistakes

**Thinking T is the type of the entire collection.** In `CollectionModel<T>`, `T` is the type of each element. All elements are held inside the content collection.

**Using `CollectionModel<OrderResponse>` while expecting each item to have its own links.** DTOs usually do not hold links. If each item needs links, use `CollectionModel<EntityModel<OrderResponse>>` or a custom model extending `RepresentationModel`.

**Using `EntityModel<List<T>>` for a list.** This type wraps a list as a single content object. `CollectionModel<T>` expresses collections more clearly and supports collection-level links.

**Adding links only to the collection and forgetting links for items.** Clients can reach the list page but lack standard links to open individual resources. Clearly define navigation needs at both levels.

**Using raw types or overly broad generics.** Raw types lose type checking; declaring concrete types like `CollectionModel<EntityModel<OrderResponse>>` keeps the contract clear and reduces runtime errors.

**Treating an empty collection as an error.** Having no elements is a normal outcome. Return an empty collection with appropriate links instead of `null` or a server error.

**Confusing CollectionModel with PagedModel.** CollectionModel does not automatically provide pagination metadata. When page information is needed, use PagedModel.

**Testing only item counts.** The hypermedia contract also includes collection links, item links, embedded relations, and media types. Tests must verify the parts clients rely on.

## Conclusion

`CollectionModel<T>` is the representation for a collection, where `T` is the type of each element. Choose `CollectionModel<DTO>` when items contain only data; choose `CollectionModel<EntityModel<DTO>>` when each item needs its own links. Collection-level links serve list navigation, while item links serve individual resource access.

In Spring HATEOAS, use `CollectionModel.of(...)` or `CollectionModel.empty(...)`, create item models with `EntityModel` or an assembler when needed, and return the collection from the controller. When testing HAL, verify `_embedded`, outer links, per-item links, empty collections, and media types. Explicit generic declarations keep code type-safe and make the API contract easier to understand.
