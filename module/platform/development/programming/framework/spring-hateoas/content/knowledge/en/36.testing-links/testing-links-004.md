# Testing collection links

In a REST API with hypermedia, a collection response does not contain only a list of elements. It also publishes a link identifying the collection, navigation links, and sometimes search or resource-creation links. Clients rely on those relations to continue exploring the API. Therefore, testing a collection must verify both the embedded data and the link contract returned by the server.

With Spring HATEOAS, collections are usually represented by **CollectionModel<T>** or **PagedModel<T>**. When serialized to HAL JSON, collection-level links appear in **_links**, while elements may appear in **_embedded** under the collection relation. Each item can have its own self link. If the collection is paginated, the response may also publish **first**, **prev**, **next**, and **last**.

This lesson explains how to test collection links with MockMvc and JsonPath, assert relations and hrefs, check collection names in _embedded, test empty collections, pagination, search URI templates, custom relations, and error cases. The goal is to protect the hypermedia contract so clients can navigate using links published by the server.

## 1. Why test collection links?

A collection response can return the right data yet still have wrong links. For example, an order list may contain all expected items while its self link points to another collection; or the next link may drop the current filter. If tests only verify status 200 and the item count, that contract bug can still slip through.

Common issues:

- Missing self link at the collection level.
- Collection relation in _embedded renamed unintentionally.
- Embedded item missing its self link.
- Item href pointing to the wrong ID or wrong controller.
- Next/prev links dropping filters and sorting.
- Search link missing URI template variables.
- Response media type returned as plain JSON instead of HAL JSON.
- Empty collection producing a different structure than clients expect.
- Wrong link host or context path when the application runs behind a proxy.

Testing collection links requires verifying three layers:

1. **Representation**: data and embedded structure are right.
2. **Navigation**: relations and hrefs match the collection context.
3. **HTTP contract**: status, media type, and endpoint semantics are appropriate.

## 2. HAL collection structure to verify

A HAL collection can look like this:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/orders"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-42"
          }
        }
      },
      {
        "id": "ORD-43",
        "status": "DELIVERED",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-43"
          }
        }
      }
    ]
  }
}
~~~

There are two distinct link levels:

| Location | Relation | Meaning |
|---|---|---|
| $._links.self | self | URI of the current collection |
| $._embedded.orders[0]._links.self | self | URI of the first item |
| $._embedded.orders[1]._links.self | self | URI of the second item |

Do not confuse the collection's self with each item's self. The collection self leads to the list; an item self leads to a specific resource.

The name orders in _embedded is the collection relation. This name can be derived from the resource type or declared explicitly using the Relation(collectionRelation = "orders") annotation. Because this is part of the JSON contract, tests should assert the exact relation name consumed by clients.

## 3. Choosing the right testing tool

Spring MVC offers several ways to test hypermedia endpoints:

| Tool | Scope | When to use |
|---|---|---|
| MockMvc | Sends simulated HTTP requests through Spring MVC | Verifying controllers, serializers, media types, and links |
| @WebMvcTest | Creates a web slice loading only selected MVC components | Fast controller and response structure tests |
| @SpringBootTest + @AutoConfigureMockMvc | Loads nearly the entire application context | Verifying hypermedia configuration, repositories, and integrated security |
| Assembler unit test | Calls the assembler directly | Verifying domain-object-to-model mapping and links |
| Client traversal test | Follows links from responses | Confirming published hrefs are usable by clients |

For collection links, MockMvc is usually the primary test layer because it inspects the response after Spring HATEOAS and Jackson serialize the model. Assembler unit tests add precision for link-building logic. Full-application integration tests are appropriate when relations depend on real configuration or repositories.

Avoid testing only Java objects before serialization. A model with valid links in memory can still be serialized with the wrong relation or media type compared to what clients actually receive.

## 4. Building the model used in examples

Suppose we have an order management API. Minimal domain object:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record Order(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Representation for the API:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "order",
    collectionRelation = "orders"
)
public record OrderSummary(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

The Relation annotation explicitly sets the item and collection relations. As a result, when building a collection model, the embedded relation remains stable even if the Java class name changes.

Service used by the controller:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderQueryService {

    List<Order> findAll();

    Page<Order> findAll(Pageable pageable);

    Order findById(UUID id);
}
~~~

In this lesson, the service is mocked in controller tests. That keeps tests focused on HTTP responses and hypermedia links instead of depending on a database.

## 5. Creating a self link for each item with an assembler

The assembler converts the domain object to an EntityModel and attaches a self link:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderSummary>> {

    @Override
    public EntityModel<OrderSummary> toModel(Order order) {
        OrderSummary body = new OrderSummary(
            order.id(),
            order.status(),
            order.total()
        );

        return EntityModel.of(
            body,
            linkTo(
                methodOn(OrderController.class).one(order.id())
            ).withSelfRel()
        );
    }
}
~~~

The self link is generated from the mapping of OrderController.one(...). If the controller path changes, the assembler continues relying on the mapping rather than manually concatenating URL strings with IDs.

The assembler only creates self for items. The collection-level self link is added by the controller or a collection assembler at the collection level. Both link levels need to be tested separately.

## 6. Controller returning CollectionModel

A controller can transform a list of domain objects into EntityModel instances and wrap them in a CollectionModel:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService service;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderQueryService service,
            OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderSummary>> all() {
        List<EntityModel<OrderSummary>> items =
            service.findAll().stream()
                .map(assembler::toModel)
                .toList();

        Link self = linkTo(
            methodOn(OrderController.class).all()
        ).withSelfRel();

        return CollectionModel.of(items, self);
    }

    @GetMapping(
        value = "/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    public EntityModel<OrderSummary> one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }
}
~~~

CollectionModel holds the items and collection-level links. When serialized to HAL JSON, the collection-level self link appears at _links.self; items are grouped under the orders relation inside _embedded.

If the collection needs a search relation or other links, add them at the CollectionModel level. Do not add a search link to every item when the search operation belongs to the collection.

For paginated endpoints, you can use the following variant to produce a PagedModel instead of a CollectionModel:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;

@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<EntityModel<OrderSummary>> page(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> result = service.findAll(pageable);
    return pagedAssembler.toModel(result, assembler);
}
~~~

This is a variant for paginated collection endpoints; the service must provide Page<Order> and you must not have two indistinguishable GET handlers on the same mapping simultaneously.

## 7. Setting up WebMvcTest

@WebMvcTest loads the controller and related MVC infrastructure. The service can be mocked; the real assembler is imported to verify links generated from mappings:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderQueryService service;

    // Tests in the following sections
}
~~~

If the application uses Spring Security, requests may require a user or CSRF token depending on the endpoint. Use security test configuration matching the application's policy; do not disable filters by default if the goal is to also verify access permissions.

@WebMvcTest does not automatically load all application beans. If the controller requires mappers, validators, or other components, import the necessary beans or mock those dependencies accordingly.

## 8. Testing media type and collection-level self link

The first test confirms that the endpoint returns HAL JSON and includes a self link:

~~~java
@Test
void exposesCollectionSelfLink() throws Exception {
    given(service.findAll()).willReturn(List.of());

    mockMvc.perform(get("/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON
        ))
        .andExpect(jsonPath("$._links.self.href").value(
            org.hamcrest.Matchers.endsWith("/orders")
        ));
}
~~~

This test verifies:

- The endpoint accepts GET requests.
- The client requests HAL JSON.
- The server returns status 200.
- Content-Type is compatible with application/hal+json.
- The collection response has a self link.

Avoid strictly comparing the raw header string when the server may include a valid charset or parameter. contentTypeCompatibleWith is suitable for verifying the primary media type.

If an endpoint does not support HAL JSON, tests should explicitly reflect the actual media type and expected contract. Do not omit Accept by default and accidentally test a different representation than what clients use.

## 9. Testing embedded collection relation

For non-empty collections, tests must confirm that items appear under the expected collection relation:

~~~java
@Test
void embedsOrdersUnderConfiguredCollectionRelation() throws Exception {
    UUID orderId = UUID.fromString(
        "c2d7b8a1-52b0-4a6a-8f10-5d7e8c9a1234"
    );

    Order order = new Order(
        orderId,
        "PROCESSING",
        new BigDecimal("125000")
    );

    given(service.findAll()).willReturn(List.of(order));

    mockMvc.perform(get("/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._embedded.orders").isArray())
        .andExpect(jsonPath("$._embedded.orders.length()").value(1))
        .andExpect(jsonPath("$._embedded.orders[0].id")
            .value(orderId.toString()))
        .andExpect(jsonPath("$._embedded.orders[0].status")
            .value("PROCESSING"));
}
~~~

The $._embedded.orders assertion checks the collection relation. Assertions on the first item verify that the data matches the fixture.

If the relation is configured as acme:orders via a CURIE, JSONPath must use bracket notation:

~~~java
jsonPath("$._embedded['acme:orders']").isArray()
~~~

Do not assert the default orders key when the application intentionally changed the relation. Tests must reflect the real contract consumed by clients.

## 10. Testing each item's self link

After verifying the embedded collection, check that every item has its own self link:

~~~java
@Test
void exposesSelfLinkForEveryEmbeddedOrder() throws Exception {
    UUID firstId = UUID.fromString(
        "c2d7b8a1-52b0-4a6a-8f10-5d7e8c9a1234"
    );
    UUID secondId = UUID.fromString(
        "d3e8c9b2-63c1-4b7b-9a21-6e8f9d0b2345"
    );

    given(service.findAll()).willReturn(List.of(
        new Order(firstId, "PROCESSING", new BigDecimal("125000")),
        new Order(secondId, "DELIVERED", new BigDecimal("89000"))
    ));

    mockMvc.perform(get("/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._embedded.orders[0]._links.self.href"
        ).value(org.hamcrest.Matchers.endsWith(
            "/orders/" + firstId
        )))
        .andExpect(jsonPath(
            "$._embedded.orders[1]._links.self.href"
        ).value(org.hamcrest.Matchers.endsWith(
            "/orders/" + secondId
        )));
}
~~~

Use the endsWith matcher when host, scheme, or context path can vary across environments. If the contract requires absolute URIs with a specific host, you can assert the host in a separate configuration test.

What matters is that the first item's href identifies the first item, and the second item's href identifies the second item. Do not merely check that an href field exists.

## 11. Verifying collection and item relations are not swapped

A common serialization mistake is mixing up the collection relation and item relation. For example, the item relation is order while the collection relation is orders.

You can check the structure as follows:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.order").doesNotExist());
~~~

In real tests, only assert that the item key is absent if the contract clearly requires the collection relation to be orders. If the API uses another relation named order elsewhere, scope the assertion to a specific JSON path instead of forbidding that relation name across the entire response.

The Relation annotation keeps relation names independent of Java class names. When renaming representation classes, this test guards against accidental changes to the collection key.

## 12. Testing empty collections

A collection with zero elements must still return a valid representation and a collection-level self link. However, the HAL serializer may omit the _embedded property when the collection is empty.

For example, an empty response might be:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
~~~

Therefore, empty collection tests should verify the self link and status rather than always requiring _embedded.orders to be an empty array:

~~~java
@Test
void exposesSelfLinkForEmptyCollection() throws Exception {
    given(service.findAll()).willReturn(List.of());

    mockMvc.perform(get("/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON
        ))
        .andExpect(jsonPath("$._links.self.href").exists());
}
~~~

If your application's API explicitly guarantees that an empty collection always includes _embedded.orders: [], add that assertion and configure the serializer accordingly. Without such a guarantee, clients should recognize an empty collection from a valid response and related metadata rather than assuming an embedded key is always present.

## 13. Testing additional collection-level relations

A collection can publish relations beyond self, such as a create or search link:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    },
    "create": {
      "href": "/orders"
    },
    "search": {
      "href": "/orders{?status,page,size}",
      "templated": true
    }
  },
  "_embedded": {
    "orders": []
  }
}
~~~

Testing custom relations:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.create.href").exists())
    .andExpect(jsonPath("$._links.search.href").exists());
~~~

Do not assert that every relation is always present if they depend on permissions or state. For example, the create link might only be published to users with order creation privileges. Tests must configure the security context appropriate for the scenario under test.

If the search link is a URI template, verify both the templated attribute and the advertised variable names:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(org.hamcrest.Matchers.containsString("{?status,page,size}")));
~~~

The exact variable structure may vary depending on how the link builder constructs the URI template. If variable ordering is not part of the contract, assert the presence of each name rather than locking down the entire href string.

## 14. Testing pagination links

With PagedModel, a collection response can advertise navigation relations:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?page=1&size=2"
    },
    "first": {
      "href": "/orders?page=0&size=2"
    },
    "prev": {
      "href": "/orders?page=0&size=2"
    },
    "next": {
      "href": "/orders?page=2&size=2"
    },
    "last": {
      "href": "/orders?page=4&size=2"
    }
  },
  "page": {
    "size": 2,
    "totalElements": 9,
    "totalPages": 5,
    "number": 1
  }
}
~~~

Tests should assert the relations appropriate for the current page:

~~~java
mockMvc.perform(get("/orders")
        .param("page", "1")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.prev.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists())
    .andExpect(jsonPath("$.page.number").value(1));
~~~

Navigation links do not appear identically on every page. The first page usually omits prev; the last page usually omits next. Tests must choose fixtures and page numbers matching the relations being verified.

First page example:

~~~java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.prev.href").doesNotExist())
    .andExpect(jsonPath("$._links.next.href").exists());
~~~

Last page example:

~~~java
mockMvc.perform(get("/orders")
        .param("page", "4")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href").doesNotExist());
~~~

If the response fits on a single page, both next and prev may be absent. This is valid behavior, not a serialization bug.

## 15. Verifying filters are preserved in pagination links

A critical bug occurs when the next link drops current filters. Suppose the request is:

~~~http
GET /orders?status=PROCESSING&customerId=CUS-7&page=0&size=2
~~~

The next link must preserve status and customerId:

~~~json
{
  "_links": {
    "next": {
      "href": "/orders?status=PROCESSING&customerId=CUS-7&page=1&size=2"
    }
  }
}
~~~

Test:

~~~java
UUID customerId = UUID.fromString(
    "e4f9d0c3-74d2-4c8c-ab32-7f9a0e1c3456"
);

mockMvc.perform(get("/orders")
        .param("status", "PROCESSING")
        .param("customerId", customerId.toString())
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("status=PROCESSING")))
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString(
            "customerId=" + customerId
        )))
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("page=1")));
~~~

The test is only valid when the fixture contains enough records for a next page to exist. Create at least three matching records when page size is two.

Do not test by manually assembling the next URL in the test. The test should read the href published by the server and assert that required query parameters are preserved. If deeper verification is needed, extract the href from JSON, send the next request to that URI, and confirm the data still satisfies the filters.

## 16. Testing links by following the actual href

A strong hypermedia test can use a received link to send the next request. This proves the href is not only syntactically valid but also navigates to a working endpoint.

Example with the self link:

~~~java
MvcResult result = mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

String selfHref = JsonPath.read(
    result.getResponse().getContentAsString(),
    "$._links.self.href"
);

URI selfUri = URI.create(selfHref);
mockMvc.perform(get(selfUri.getRawPath())
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());
~~~

Required imports:

~~~java
import java.net.URI;

import org.springframework.test.web.servlet.MvcResult;

import com.jayway.jsonpath.JsonPath;
~~~

The example assumes the href is generated within the same application and the path can be re-dispatched via MockMvc. If the href is an absolute URI on another host or behind a gateway, extract the appropriate path segment or use an HTTP client integration test to call the full URI.

Do not strip the query string if it is part of the collection view's self link. For URIs with queries, use the raw query when building the MockMvc request:

~~~java
URI selfUri = URI.create(selfHref);
String pathAndQuery = selfUri.getRawPath();
if (selfUri.getRawQuery() != null) {
    pathAndQuery += "?" + selfUri.getRawQuery();
}

mockMvc.perform(get(pathAndQuery)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());
~~~

In real code, only append the question mark when raw query is non-null. The objective is to follow the exact URI published by the server, not to construct an equivalent path by guessing.

## 17. Standalone assembler unit tests

MockMvc verifies the response after serialization. Assembler unit tests help catch mistakes earlier if an item self link is constructed incorrectly.

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import static org.assertj.core.api.Assertions.assertThat;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler =
        new OrderModelAssembler();

    @Test
    void createsSelfLinkForEachOrder() {
        UUID id = UUID.fromString(
            "c2d7b8a1-52b0-4a6a-8f10-5d7e8c9a1234"
        );

        Order order = new Order(
            id,
            "PROCESSING",
            new BigDecimal("125000")
        );

        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders");
        request.setScheme("https");
        request.setServerName("api.example.test");
        request.setServerPort(443);
        RequestContextHolder.setRequestAttributes(
            new ServletRequestAttributes(request)
        );

        EntityModel<OrderSummary> model;
        try {
            model = assembler.toModel(order);
        } finally {
            RequestContextHolder.resetRequestAttributes();
        }

        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
        assertThat(
            model.getRequiredLink(IanaLinkRelations.SELF).getHref()
        ).endsWith("/orders/" + id);
    }
}
~~~

This test assumes the request context required by WebMvcLinkBuilder has been initialized. If the assembler is invoked outside a request, you can use MockHttpServletRequest and RequestContextHolder or test through MockMvc so Spring sets up the context automatically.

Unit tests do not replace MockMvc tests because they do not verify HAL JSON, collection relations, or Content-Type.

## 18. Testing custom relations and CURIEs

If the application uses custom relation URIs and CURIEs, the collection key may be acme:orders instead of orders.

Example response:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    },
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.test/rels/{rel}",
        "templated": true
      }
    ]
  },
  "_embedded": {
    "acme:orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING"
      }
    ]
  }
}
~~~

Test:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.curies[0].name").value("acme"))
    .andExpect(jsonPath("$._embedded['acme:orders']").exists());
~~~

CURIE names and relations must match the application configuration. If multiple CURIE prefixes are used, verify each specific prefix and relation; do not assume there is always a first list item if the serializer or configuration renders it differently.

## 19. Testing content negotiation and media type errors

A collection endpoint may publish only HAL JSON or support additional media types. Tests must clearly verify the chosen behavior.

Request asking for HAL JSON:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON));
~~~

A request asking for an unsupported media type can return 406 Not Acceptable if the endpoint has no matching representation:

~~~java
mockMvc.perform(get("/orders")
        .accept("application/xml"))
    .andExpect(status().isNotAcceptable());
~~~

The exact outcome depends on the converters and media types configured for the endpoint. If the application has an XML converter or another fallback, test according to the real contract instead of assuming 406 is always expected.

Do not use tests that only send a wildcard Accept header to verify HAL. Explicitly request the media type used by hypermedia clients.

## 20. Testing links behind a reverse proxy or context path

Hrefs can be generated from the current request. If the application runs behind a reverse proxy, links may have the wrong host, scheme, or prefix when forwarded headers are misconfigured.

A test can send forwarded headers:

~~~java
mockMvc.perform(get("/orders")
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "api.example.test")
        .header("X-Forwarded-Prefix", "/gateway")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.containsString(
            "https://api.example.test"
        )));
~~~

This test is only meaningful if the application has configured an appropriate forwarded header strategy. Not every MockMvc environment processes forwarded headers automatically like a production proxy. Configure the corresponding filter or strategy and then assert the actual href.

If the application intentionally publishes relative URIs, assert that relative format rather than forcing an absolute host.

## 21. Common pitfalls when testing collection links

| Pitfall | Consequence | Fix |
|---|---|---|
| Checking only status 200 | Fails to catch wrong or missing links | Inspect _links and _embedded |
| Checking only collection-level self | Item self links may be wrong | Assert self on each embedded item |
| Hardcoding element ordering | Tests become brittle when data order changes | Sort fixtures or look up items by ID |
| Hardcoding host and port | Tests become environment-dependent | Use path matchers or dedicated host configuration |
| Assuming _embedded always exists for empty collections | Tests fail even on valid HAL responses | Assert self link; check empty array only if guaranteed by contract |
| Confusing item relation with collection relation | Clients cannot locate the collection | Verify Relation and exact JSONPath |
| Ignoring Content-Type | Server might return plain JSON | Verify MediaTypes.HAL_JSON |
| Checking next on the last page | Test expects an invalid relation | Pick matching fixtures and page numbers |
| Not checking filters in next href | Clients navigate to a different result set | Assert filters are preserved |
| Testing only the assembler | Does not verify HAL serialization | Add MockMvc tests |
| Testing only MockMvc | Harder to isolate assembler mapping bugs | Add assembler unit tests |
| Disabling security across all tests | Fails to protect access control behavior | Test both authorized and denied users |

## 22. Collection link testing workflow

When adding or changing a collection endpoint, test in this order:

1. Send GET with Accept set to application/hal+json.
2. Verify status and Content-Type.
3. Verify the collection self link exists.
4. Verify the collection relation in _embedded has the right name.
5. Verify the embedded data matches the fixture.
6. Verify each item has its own self link and its href identifies the right ID.
7. Test an empty collection according to the application's serialization contract.
8. If search exists, verify the relation and URI template variables.
9. If pagination exists, verify first/prev/next/last appear appropriately for the page position.
10. Verify filters and sorting are preserved in pagination hrefs.
11. Follow actual hrefs in tests to prove links are usable.
12. Test unsupported media types, security, and forwarded headers when they are part of the endpoint contract.

Testing collection links protects the navigation layer of a REST API alongside its business data. With Spring HATEOAS, verify collection-level self, per-item self, the collection relation in _embedded, pagination relations, and search links after the serializer produces HAL JSON. When tests rely on actual relations and hrefs rather than reconstructing routes manually, clients can keep navigating even when server URI structures change.

## References

- [Spring HATEOAS Reference Documentation – Representation models and links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS PagedModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.html)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring Framework MockMvc Testing](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Boot @WebMvcTest](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/autoconfigure/web/servlet/WebMvcTest.html)
