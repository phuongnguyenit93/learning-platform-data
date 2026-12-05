# Empty CollectionModel

In a REST API, a valid query may find no elements. For example, a client filters orders by the cancelled status, yet there are currently no matching orders. The endpoint can still return a valid collection resource with empty content and the necessary navigation links. Spring HATEOAS provides CollectionModel to represent that collection.

An empty CollectionModel does not mean the endpoint does not exist or the request failed. It represents an existing collection that currently contains no elements. When using CollectionModel.empty(), you must also understand a Java issue: due to type erasure, the runtime cannot infer the element type from a collection that has no elements. Spring HATEOAS allows declaring a fallback type so the infrastructure can identify the payload type even when the collection is empty.

This lesson focuses on how to create an empty CollectionModel, add collection-level links, declare a fallback element type, handle empty query results in controllers, understand the impact on RepresentationModelProcessor, and test HAL responses.

## 1. CollectionModel Represents a Resource Collection

CollectionModel<T> is Spring HATEOAS's wrapper class for a collection of elements. It extends RepresentationModel, so in addition to the collection content, it can hold collection-level Links.

Order collection example:

~~~java
List<OrderRepresentation> orders = List.of(
    new OrderRepresentation(orderId, "PROCESSING", total)
);

CollectionModel<OrderRepresentation> model =
    CollectionModel.of(orders);
~~~

A collection can be created with links:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.of(orders, selfLink, searchLink);
~~~

When a query produces no results, the application can still return a CollectionModel with empty content:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.empty();
~~~

Key components:

- Content is accessed via getContent(). CollectionModel guarantees the content is non-null; when there are no elements, it is an empty collection.
- Links are managed via the API inherited from RepresentationModel, such as add(), getLinks(), and hasLink(...).
- The element type is expressed through the generic parameter T at compile time. For an empty collection, declare a fallback type if the runtime needs to know that type.

CollectionModel.empty() creates a wrapper with no elements. It does not automatically add a self link, search link, or pagination links. Those links must be created and added according to the API contract.

## 2. When Should You Return an Empty CollectionModel?

An empty collection is appropriate when the endpoint represents a valid resource collection, but the current query has no elements.

Examples:

- The list of orders for a customer who has no orders yet.
- A search result with no matching resources.
- A valid filter returning an empty set.
- A valid query page containing no elements because the dataset changed or the page is beyond the current range.

Distinguish the following cases:

| Scenario | Meaning | Common Response |
|---|---|---|
| Valid query, no elements | The collection exists but is empty | 200 with an empty CollectionModel |
| Single resource not found | The requested resource does not exist | 404 Not Found |
| Malformed request or invalid parameters | The client sent an invalid request | 400 Bad Request |
| Caller is not authorized to access | Access is denied | 403 Forbidden or appropriate security policy |
| Endpoint has no content to return by design | The server intentionally returns no representation | Can use 204 No Content |

For hypermedia APIs, 200 with an empty CollectionModel is often more useful than 204 when the client still needs to receive a self link, creation link, search link, or navigation information. 204 has no response body, so it cannot carry CollectionModel or links in the body.

Do not return 404 solely because a list query has no results. 404 is generally appropriate when a single resource URI is not found. The final HTTP semantics must still remain consistent with the application's API contract.

## 3. Creating an Empty CollectionModel with empty()

Basic approach:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.empty();
~~~

Java can infer type T from the target type of the assignment. However, this generic information primarily serves the compiler. Due to type erasure, at runtime the collection has no elements from which the runtime can infer the actual type.

If you only need to return a simple empty collection and no infrastructure component needs to know the element type, empty() may be enough. However, if the application uses RepresentationModelProcessor or representation type-resolution mechanisms, declare a fallback type explicitly.

### 3.1. Creating an Empty Collection with Links

CollectionModel.empty() has overloads that accept links. For example:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.empty(selfLink, searchLink);
~~~

You can also pass an Iterable<Link>:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.empty(links);
~~~

Here, links is a previously created collection of Links. If you need to add links after creation:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.<OrderRepresentation>empty();

model.add(selfLink);
model.add(searchLink);
~~~

The self link should point to the URI of the collection itself, including query parameters if those query parameters are part of the query state to preserve. The search link can point to a search endpoint or an affordance representation matching the API contract.

### 3.2. Declaring the Fallback Type at Creation Time

Spring HATEOAS provides the empty(Class<T> elementType, Class<?>... generics) overload to create an empty collection along with a fallback element type:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.empty(OrderRepresentation.class);
~~~

Here, OrderRepresentation is the type of each element in the collection. The fallback type helps representation-processing components recognize the payload type when no actual elements exist.

If the element is a nested generic type, you can use ParameterizedTypeReference or ResolvableType to preserve full type information. For example, a collection containing EntityModel<OrderRepresentation>:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.empty(
        new ParameterizedTypeReference<EntityModel<OrderRepresentation>>() {}
    );
~~~

This declaration preserves both the EntityModel wrapper type and the OrderRepresentation content type in the fallback type.

## 4. Type Erasure and Why a Fallback Type Is Needed

Java performs type erasure: most generic parameters are removed from runtime types after compilation. For example:

~~~java
CollectionModel<OrderRepresentation> orders =
    CollectionModel.empty();

CollectionModel<CustomerRepresentation> customers =
    CollectionModel.empty();
~~~

The two variables have different generic types in source code, yet both are instances of the same CollectionModel class at runtime. Because the collection is empty, the runtime cannot inspect the first element to determine whether it is OrderRepresentation or CustomerRepresentation.

For a non-empty collection, the infrastructure can inspect an actual element to infer the type. For an empty collection, there are no elements to analyze. The fallback type supplies the substitute information for that case.

You can visualize it as follows:

~~~text
CollectionModel.of(nonEmptyItems)
        |
        +-- Has elements
        |     |
        |     +-- Runtime can inspect element type
        |
CollectionModel.empty()
        |
        +-- No elements
              |
              +-- Cannot infer payload type from content
              |
              +-- Fallback type supplies backup type information
~~~

The fallback type does not create dummy elements and does not alter the collection's content. It only declares the element type that the collection is designed to hold.

### 4.1. Using withFallbackType() When a Collection May Be Empty

The application does not always know in advance whether a collection will be empty. You can create the model from a repository result and then declare the fallback type:

~~~java
Iterable<OrderRepresentation> result =
    orderQuery.findByStatus(status);

CollectionModel<OrderRepresentation> model =
    CollectionModel.of(result)
        .withFallbackType(OrderRepresentation.class);
~~~

If result has elements, Spring HATEOAS can inspect the actual element type. If result is empty, the fallback type still provides the OrderRepresentation type.

Overloads exist for Class, ParameterizedTypeReference, and ResolvableType. Choose the overload matching the complexity of the element type:

| API | When to Use |
|---|---|
| empty() | Creating a basic empty collection |
| empty(Class<T>) | Creating an empty collection with a simple element type |
| empty(Link...) | Creating an empty collection with links |
| empty(ParameterizedTypeReference<T>) | Declaring a full generic element type |
| empty(ResolvableType) | Declaring an element type using Spring's type model |
| withFallbackType(Class, ...) | Adding a fallback type to an already created collection |
| withFallbackType(ParameterizedTypeReference) | Adding a generic fallback type |
| withFallbackType(ResolvableType) | Adding a fallback type using ResolvableType |

Example using ResolvableType for an EntityModel<OrderRepresentation> element:

~~~java
import org.springframework.core.ResolvableType;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

ResolvableType elementType = ResolvableType.forClassWithGenerics(
    EntityModel.class,
    OrderRepresentation.class
);

CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.<EntityModel<OrderRepresentation>>empty(elementType);
~~~

For complex nested types, declare the exact element type of CollectionModel. If the collection contains EntityModel<OrderRepresentation>, the fallback type must describe EntityModel<OrderRepresentation>, not just OrderRepresentation.

## 5. Impact of Empty Collections on RepresentationModelProcessor

RepresentationModelProcessor is a mechanism that allows adding to or adjusting a representation model after the model is built. A processor can be declared for a specific model type, such as an orders collection:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class OrderCollectionProcessor implements
        RepresentationModelProcessor<
            CollectionModel<EntityModel<OrderRepresentation>>> {

    @Override
    public CollectionModel<EntityModel<OrderRepresentation>> process(
            CollectionModel<EntityModel<OrderRepresentation>> model) {

        // Collection-level links can be added here.
        return model;
    }
}
~~~

Spring HATEOAS infrastructure needs to determine which processor matches the model being handled. For a non-empty CollectionModel, it can analyze the elements to infer the payload type. For an empty collection, there are no elements to inspect.

Therefore, by default, a RepresentationModelProcessor may not be invoked for an empty CollectionModel if the infrastructure cannot determine the payload type. This is an important practical reason to declare a fallback type.

Example of creating an empty collection with an explicit type:

~~~java
CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.empty(
        new ParameterizedTypeReference<EntityModel<OrderRepresentation>>() {}
    );

return model.add(selfLink);
~~~

When a fallback type is present, the infrastructure has additional information to match the model type against registered processors. If the application relies on a processor to attach links or apply common policies across every order collection, test the empty collection case separately.

Do not treat the fallback type as a trick solely for the serializer. It also matters for selecting RepresentationModelProcessor by generic type.

## 6. Creating an Empty CollectionModel in a Controller

Example of an endpoint searching orders by status. The repository/service returns a list that may be empty:

~~~java
@GetMapping
public CollectionModel<EntityModel<OrderRepresentation>> all(
        @RequestParam(required = false) String status) {

    List<Order> orders = service.findByStatus(status);

    if (orders.isEmpty()) {
        return CollectionModel
            .<EntityModel<OrderRepresentation>>empty(
                new ParameterizedTypeReference<EntityModel<OrderRepresentation>>() {}
            )
            .add(linkTo(methodOn(OrderController.class).all(status))
                .withSelfRel());
    }

    return assembler.toCollectionModel(orders)
        .add(linkTo(methodOn(OrderController.class).all(status))
            .withSelfRel());
}
~~~

This snippet illustrates handling both cases: when there are elements, use the assembler to convert each Order into an EntityModel; when there are no elements, create an empty CollectionModel with a fallback type. Both branches return a self link for the same endpoint and the same query parameter.

In complete source code, import ParameterizedTypeReference, CollectionModel, EntityModel, and the corresponding WebMvcLinkBuilder classes. The OrderRepresentation type is the API DTO, while Order and service are domain components.

You can extract the self link creation logic to avoid duplication:

~~~java
private Link selfLink(String status) {
    return linkTo(methodOn(OrderController.class).all(status))
        .withSelfRel();
}
~~~

Then use selfLink(status) for both empty and non-empty collections. This keeps the relation and URI construction consistent.

### 6.1. A Single Path Using Fallback for Both Cases

If you want to avoid an if/else branch, you can build the CollectionModel from the results and then set the fallback type:

~~~java
List<EntityModel<OrderRepresentation>> items =
    service.findByStatus(status).stream()
        .map(assembler::toModel)
        .toList();

return CollectionModel.of(items)
    .withFallbackType(
        new ParameterizedTypeReference<EntityModel<OrderRepresentation>>() {}
    )
    .add(selfLink(status));
~~~

This approach is simple when the service already returns a bounded list. For large datasets or paginated queries, do not load all elements into memory just to construct a CollectionModel. Use bounded queries and an appropriate pagination model.

## 7. Collection-Level Links When There Are No Elements

An empty CollectionModel can still carry several meaningful links. For example:

~~~java
CollectionModel<OrderRepresentation> emptyOrders =
    CollectionModel.empty(OrderRepresentation.class)
        .add(selfLink)
        .add(searchLink)
        .add(createLink);
~~~

These links can include:

- self: URI of the current collection, potentially including active filters.
- search: path or affordance to perform another query.
- create: path to create a new resource if the current user is permitted.
- profile: description of the resource profile or semantics under the API contract if the application uses this relation.

Not every empty collection needs all of these links. Only advertise links that are meaningful in context and aligned with access permissions. For example, if a user is not allowed to create orders, do not add a create link simply because the collection is empty.

An illustrative HAL response:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?status=CANCELLED"
    },
    "search": {
      "href": "/orders{?status}",
      "templated": true
    },
    "create": {
      "href": "/orders"
    }
  }
}
~~~

This is an illustrative representation for an empty collection with navigation links. The _embedded section may not appear when there are no elements; the exact shape must be confirmed against the application's serializer and relation provider configuration. The essential contract is that the client still receives the collection resource and the advertised links.

## 8. Empty CollectionModel and Pagination

An empty collection can occur in paginated APIs. For example, a client requests page 5 when the dataset currently has only 2 pages, or records were deleted after the client read the previous page.

Distinguish an empty CollectionModel from an empty PagedModel:

| Type | Purpose |
|---|---|
| CollectionModel<T> | Represents a collection and the collection's links |
| PagedModel<T> | Represents a collection with pagination metadata |
| PagedModel.PageMetadata | Contains page size, current page, total elements, and total pages |

If the API advertises pagination metadata, use PagedModel instead of stuffing page information into arbitrary fields on CollectionModel.

A page with no elements can still have metadata and a self link. Links such as next, prev, first, or last should only appear when the actual pagination state allows them. Do not generate a next link just because the collection is empty; that could lead clients into a meaningless navigation loop.

With Spring Data repositories, Spring HATEOAS's assemblers or pagination helpers can convert a Page into a PagedModel. When the result is empty, preserve the element type and appropriate pagination metadata so serializers and processors understand the representation properly.

## 9. Testing an Empty CollectionModel

Tests need to confirm that the collection has no elements, yet still has collection-level links and the right media type. With Spring MVC, you can use MockMvc:

~~~java
mockMvc.perform(get("/orders")
        .param("status", "CANCELLED")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

If the relation and serializer configuration produces _embedded.orders with an empty array, you can verify that path as well. However, do not assume every HAL configuration always generates the same _embedded structure for a collection with no elements. Inspect your application's actual JSON and define the structure committed to clients.

You can test the model content directly:

~~~java
CollectionModel<OrderRepresentation> model =
    CollectionModel.empty(OrderRepresentation.class)
        .add(selfLink);

assertThat(model.getContent()).isEmpty();
assertThat(model.hasLink("self")).isTrue();
~~~

If using a RepresentationModelProcessor, write a dedicated test for an empty collection:

~~~java
CollectionModel<EntityModel<OrderRepresentation>> model =
    CollectionModel.empty(
        new ParameterizedTypeReference<EntityModel<OrderRepresentation>>() {}
    );

CollectionModel<EntityModel<OrderRepresentation>> processed =
    processor.process(model);

assertThat(processed.hasLink("self")).isTrue();
~~~

Testing the processor directly only verifies the process logic. To test Spring HATEOAS's automatic processor selection mechanism, test through an integration flow where RepresentationModelProcessorInvoker actually processes the model.

Cases to include in the test suite:

1. A query result with elements.
2. An empty query result.
3. An empty collection with a fallback type.
4. An empty collection still having a self link.
5. Whether the processor is applied to an empty collection when the fallback type is declared.
6. The create or search link appearing only when permitted by authorization and the contract.
7. The response having the HAL JSON media type advertised by the endpoint.

## 10. Common Mistakes When Creating an Empty CollectionModel

| Mistake | Consequence | Fix |
|---|---|---|
| Returning null when a query has no results | Clients do not receive a consistent collection representation | Return an empty CollectionModel |
| Returning 404 for an empty list | Confuses an empty collection with a non-existent single resource | Use 200 with an empty collection when the query is valid |
| Calling empty() without declaring a fallback type | Runtime cannot infer the element type; processors may not be invoked | Use empty(Class), empty(ParameterizedTypeReference), or withFallbackType |
| Thinking fallback type creates elements | Misunderstands the role of type metadata | Remember that fallback type only supplies type information; content remains empty |
| Forgetting to add a self link | Clients struggle to identify the current collection's URI | Add a self link reflecting the request and filters |
| Always adding a create link | Advertises an action unavailable to the current user | Check authorization and business policy |
| Using CollectionModel when page metadata is needed | Clients do not know their position or total pages | Use PagedModel for paginated responses |
| Writing tests assuming _embedded always has an empty array | Tests depend on unguaranteed serializer details | Check the actual response and media type contract |

## 11. Implementation Workflow

When an endpoint may return an empty collection, follow these steps:

1. Determine whether the query is valid when there are no elements.
2. Return an empty CollectionModel instead of null for valid list results.
3. Add a self link and required collection-level links.
4. Declare a fallback type when processors or runtime components need to identify the payload type.
5. Use ParameterizedTypeReference or ResolvableType for nested generic element types.
6. Use PagedModel when the response requires pagination metadata.
7. Test both populated and empty collections, including links and processors.

CollectionModel.empty() helps an API clearly represent a collection that currently has no elements. The fallback type bridges the type information gap caused by Java type erasure so Spring HATEOAS components can still process the representation even when the collection is empty. Combining an empty collection with meaningful links helps clients continue discovering the API and take the next step under the hypermedia contract.

## References

- [Spring HATEOAS Reference Documentation – Collection resource representation model](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [RepresentationModelProcessor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
