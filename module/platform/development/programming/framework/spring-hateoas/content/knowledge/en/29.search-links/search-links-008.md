# Empty Results

## Objectives

A search endpoint can receive valid filters yet find no matching records. In a REST API built with Spring HATEOAS, an empty response still needs to describe the collection, provide a link back to the current query, and expose the ability to initiate a new query. That way, clients can continue navigating the API rather than receiving a response stripped of navigation metadata.

Spring HATEOAS provides `CollectionModel` and `PagedModel` to represent collections, even when a collection contains zero elements. When there are no elements, Java type erasure prevents the framework from inferring the element type from the collection contents. You must declare a fallback type so HAL can determine the embedded relation and `RepresentationModelProcessor` can locate matching processors.

After this lesson, you will be able to:

- Distinguish a search with no results from a requested page that is out of range.
- Return an empty collection with HTTP 200 and hypermedia links.
- Keep the embedded relation stable using `CollectionModel.empty(Class)` or `withFallbackType(...)`.
- Use `PagedResourcesAssembler.toEmptyModel(...)` for pages with no content.
- Preserve `self` and `search` links even when there are no results.
- Understand why processors are not invoked by default for empty `CollectionModel` instances.
- Test the HAL response of a query returning zero results.

## Empty results are still a collection resource

Suppose a client searches for archived orders:

~~~http
GET /api/orders?status=ARCHIVED
Accept: application/hal+json
~~~

The filter is valid and the endpoint works normally, yet no orders have the `ARCHIVED` status. This is an empty search result, not a routing error or a missing item resource.

For a collection endpoint, return HTTP 200 OK with an empty collection representation. The response can contain:

- An empty embedded collection so clients know which resource type the result set holds.
- A `self` link pointing to the executed query, including active filters.
- A `search` link so clients can initiate another query.
- Pagination metadata if the endpoint supports pagination.

HAL example:

~~~json
{
  "_embedded": {
    "orders": []
  },
  "_links": {
    "self": {
      "href": "/api/orders?status=ARCHIVED"
    },
    "search": {
      "href": "/api/orders{?status,customerName,page,size,sort}",
      "templated": true
    }
  }
}
~~~

The client can inspect `self` to see which query was executed and use `search` to supply different filters. Having zero items does not eliminate navigation capabilities.

Do not return `404 Not Found` just because a search collection has no elements. `404` is appropriate when a client requests a specific nonexistent resource, such as `GET /api/orders/{id}`. Do not use `204 No Content` if clients need to receive links or metadata, because status `204` carries no response body.

## Distinguishing three scenarios

A response with empty content can arise from different causes:

| Scenario | Content | Metadata | Handling |
|---|---:|---|---|
| Valid filter with no matching records | Empty | totalElements = 0, totalPages = 0 | Return an empty collection and preserve search/self links. |
| Results exist, but client requested an out-of-range page | Empty | totalElements > 0, totalPages > 0 | Preserve real metadata and provide links back to valid pages. |
| Invalid filter or parameter | No valid query executed | Not a search result | Return a 400 error per the validation contract. |

For example, the database contains 42 orders matching the filter and `size` is 20. The API has 3 pages. If the client requests `page=8`, the current page's content is empty, while `totalElements` remains 42 and `totalPages` remains 3. The client needs to navigate back to `first` or `last` instead of assuming the filter matched no data.

For an item resource, the situation is completely different:

~~~http
GET /api/orders/does-not-exist
~~~

If the ID does not exist, the controller can return `404`. Do not mix "item not found" semantics with "collection search returned no results".

## Declaring relations for empty collections

When a collection has elements, Spring HATEOAS can inspect the element type to determine the HAL relation. When the collection is empty, the runtime sees only a `CollectionModel` without items. Due to Java type erasure, the framework cannot automatically know which type that `CollectionModel` holds.

Declare stable relations on the representation type:

~~~java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderSummary(UUID id, String status) {
}
~~~

The `@Relation` annotation defines the item relation as `order` and the collection relation as `orders`. The name `orders` will be used as the key under `_embedded`.

Create an empty collection with a fallback type:

~~~java
import org.springframework.hateoas.CollectionModel;

CollectionModel<OrderSummary> empty =
        CollectionModel.empty(OrderSummary.class);
~~~

Or if the model is created from query results:

~~~java
CollectionModel<OrderSummary> model =
        CollectionModel.of(results)
                .withFallbackType(OrderSummary.class);
~~~

Both approaches supply a fallback type so the serializer and hypermedia infrastructure know the collection relation even when `results` is empty. Without `@Relation`, `LinkRelationProvider` falls back to default rules or configured pluralization; for public contracts, declare relations explicitly so embedded keys do not depend on class names.

## Preserving self and search links when results are empty

The `self` link describes the current query. The `search` link describes where clients can start another query. For a search endpoint accepting query parameters, you can use a URI template to advertise the parameters clients are allowed to send:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link searchLink = Link.of(
        "/api/orders{?status,customerName}",
        IanaLinkRelations.SEARCH);
~~~

The `search` link relation is a standard IANA relation. The URI template contains the `status` and `customerName` variables; clients can expand the template with new search values without guessing the endpoint structure.

Example controller returning `CollectionModel`:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/api/orders")
    CollectionModel<OrderSummary> search(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false) String customerName) {

        List<OrderSummary> results =
                orderService.search(status, customerName);

        Link self = Link.of(
                ServletUriComponentsBuilder.fromCurrentRequest()
                        .build()
                        .toUriString(),
                IanaLinkRelations.SELF);

        Link search = Link.of(
                "/api/orders{?status,customerName}",
                IanaLinkRelations.SEARCH);

        return CollectionModel.of(results)
                .withFallbackType(OrderSummary.class)
                .add(self, search);
    }
}
~~~

`ServletUriComponentsBuilder.fromCurrentRequest()` captures the current request URI, including submitted query parameters, to build the `self` link. The `search` link is a URI template for a new query. Even if `results` is empty, the fallback type preserves the `orders` relation in HAL.

Do not add the `search` link only when `results` has elements. The `search` link is a capability of the collection endpoint, independent of the current query's results. Nor should you replace `self` with `search`: `self` points to the query that was run, whereas `search` describes how to initiate a new query.

## CollectionModel.empty and RepresentationModelProcessor

A processor can attach shared links to a collection:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderSearchProcessor
        implements RepresentationModelProcessor<CollectionModel<OrderSummary>> {

    @Override
    public CollectionModel<OrderSummary> process(
            CollectionModel<OrderSummary> model) {

        if (!model.hasLink(IanaLinkRelations.SEARCH)) {
            model.add(Link.of(
                    "/api/orders{?status,customerName}",
                    IanaLinkRelations.SEARCH));
        }

        return model;
    }
}
~~~

There is an important detail: Spring HATEOAS does not invoke `RepresentationModelProcessor` for empty `CollectionModel` instances by default. The infrastructure needs to inspect the generic type to match processors, yet an empty collection has no items from which to infer the type due to Java type erasure.

Therefore, if you want processors to run for empty collections, create the model with `CollectionModel.empty(OrderSummary.class)` or call `withFallbackType(OrderSummary.class)`. Setting the fallback type in the earlier controller example also ensures processors have sufficient type information.

If you only need to add links at this single endpoint, you can attach them directly to the model as shown in the controller example. Processors are suited when a shared link policy applies across multiple endpoints returning the same collection type.

## Paginated empty results

When an endpoint supports pagination, the repository returns `Page<T>`. A page can be empty either because no records matched the filter or because the page number is out of range. `PagedResourcesAssembler` converts `Page` into `PagedModel`, but when content is empty you must specify the element type to generate the embedded collection relation.

For a `Page` with no content, use `toEmptyModel`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@GetMapping("/api/orders")
PagedModel<?> search(
        @RequestParam(required = false) OrderStatus status,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.search(status, pageable);

    PagedModel<?> model;
    if (page.isEmpty()) {
        model = pagedAssembler.toEmptyModel(page, OrderSummary.class);
    } else {
        model = pagedAssembler.toModel(page, orderAssembler);
    }

    if (!model.hasLink(IanaLinkRelations.SELF)) {
        model.add(Link.of(
                ServletUriComponentsBuilder.fromCurrentRequest()
                        .build()
                        .toUriString(),
                IanaLinkRelations.SELF));
    }

    model.add(Link.of(
            "/api/orders{?status,page,size,sort}",
            IanaLinkRelations.SEARCH));

    return model;
}
~~~

`toEmptyModel(Page, Class)` creates a `PagedModel` with an empty embedded wrapper for the given element type. `PagedResourcesAssembler` still uses the `Page` metadata and its pagination link generation mechanism. The example adds a `self` link if the model does not already have that relation, then always adds the `search` link.

For a valid filter with zero results, the metadata can look like:

~~~json
{
  "_embedded": {
    "orders": []
  },
  "_links": {
    "self": {
      "href": "/api/orders?status=ARCHIVED&page=0&size=20"
    },
    "search": {
      "href": "/api/orders{?status,page,size,sort}",
      "templated": true
    }
  },
  "page": {
    "size": 20,
    "totalElements": 0,
    "totalPages": 0,
    "number": 0
  }
}
~~~

Do not assume every pagination relation appears when results are empty. The `first`, `prev`, `next`, and `last` links depend on current metadata and `PagedResourcesAssembler` policies. Verify which links make sense for the page state while preserving the `search` link so clients can adjust filters.

## Empty embedded collections inside a HAL document

`CollectionModel` is used when the collection is the primary representation of the endpoint. If an empty list is merely embedded data inside another resource, use `HalModelBuilder`.

Example of an order containing an empty line-items collection:

~~~java
import java.util.Collections;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

Link selfLink = Link.of(
        "/api/orders/order-42",
        IanaLinkRelations.SELF);

var document = HalModelBuilder.halModelOf(orderSummary)
        .embed(Collections.emptyList(), OrderLineSummary.class)
        .link(selfLink)
        .build();
~~~

Passing `OrderLineSummary.class` lets Spring HATEOAS resolve the collection relation even though the list has zero elements. If you call `embed(collection)` without supplying a type or relation, the builder cannot infer the relation from an empty collection and may omit the field from `_embedded`.

You can pass an explicit `LinkRelation` instead of a class:

~~~java
import java.util.Collections;

import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var document = HalModelBuilder.emptyHalModel()
        .embed(Collections.emptyList(), LinkRelation.of("orderLines"))
        .build();
~~~

The result has an `orderLines` key with an empty array. This approach is useful when the relation is determined by the document context rather than a Java type.

## Testing empty search results

`MockMvc` tests should assert status, media type, embedded relation, and links:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .param("status", "ARCHIVED")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._embedded.orders").isArray())
        .andExpect(jsonPath("$._embedded.orders").isEmpty())
        .andExpect(jsonPath("$._links.self.href")
                .value(containsString("status=ARCHIVED")))
        .andExpect(jsonPath("$._links.search.href").exists())
        .andExpect(jsonPath("$._links.search.templated").value(true));
~~~

For a paginated endpoint, verify metadata:

~~~java
mockMvc.perform(get("/api/orders")
                .param("status", "ARCHIVED")
                .param("page", "0")
                .param("size", "20")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.page.size").value(20))
        .andExpect(jsonPath("$.page.totalElements").value(0))
        .andExpect(jsonPath("$.page.totalPages").value(0))
        .andExpect(jsonPath("$._embedded.orders").isEmpty())
        .andExpect(jsonPath("$._links.search.href").exists());
~~~

Add a test for an out-of-range page: content is empty, yet `totalElements` remains greater than 0 and `totalPages` still reflects the total result count. This test prevents confusing an empty page with a query that matched zero records.

If you use a `RepresentationModelProcessor`, add a test with an empty `CollectionModel` configured with a fallback type and verify that the processor's link was added. Without a fallback type, the processor may not be invoked even though the variable declaration carries a generic type.

## Common mistakes

- **Returning 404 when a search collection is empty:** 404 is for specific nonexistent resources; a collection with no matches should still return 200.
- **Returning 204 and losing hypermedia:** clients do not receive `self`, `search`, or page metadata.
- **Using CollectionModel.empty() without a fallback type:** serializers or processors cannot determine the element type or embedded relation.
- **Not declaring stable relations:** keys under `_embedded` may depend on class names or default pluralization.
- **Adding the search link only when results exist:** clients lose the ability to adjust filters right when they need to search again.
- **Confusing self with search:** `self` represents the current query; `search` is the URI or URI template to run a query.
- **Treating an out-of-range page as zero results:** check `totalElements` and `totalPages` before interpreting empty content.
- **Expecting processors to run on empty collections without a fallback type:** supply a fallback type when constructing `CollectionModel`.
- **Creating embedded keys by guessing names:** use `@Relation` or `LinkRelationProvider` to keep relations aligned with the contract.
- **Testing only status 200:** assert embedded arrays, relations, links, and page metadata.

## Workflow for handling empty results

1. Determine whether the case is a collection with no matches, an out-of-range page, or an invalid filter request.
2. For a valid collection search, return HTTP 200 with `CollectionModel` or `PagedModel`.
3. Declare stable item/collection relations using `@Relation` or `LinkRelationProvider`.
4. Supply a fallback type for empty collections via `CollectionModel.empty(Class)` or `withFallbackType(...)`.
5. For an empty `Page`, use `PagedResourcesAssembler.toEmptyModel(page, type)`.
6. Preserve the `self` link for the current query and the `search` link for new queries.
7. Test zero-result searches, out-of-range pages, and invalid filters.

An empty result is still a meaningful state of a collection resource. When Spring HATEOAS preserves the element type, relations, search link, and page metadata, clients understand that the query was valid even though no items matched, and can continue exploring or refining search criteria.

## References

- Spring HATEOAS Reference Documentation, Collection resource representation model and empty collection models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models.collection-resource
- Spring HATEOAS Reference Documentation, Processing empty collection models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-processors.empty-collection-models
- Spring HATEOAS API, CollectionModel: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html
- Spring Data API, PagedResourcesAssembler: https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html
- Spring HATEOAS Reference Documentation, HAL embedded collections: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal
