# Reducing Payload Size

A HATEOAS representation typically contains resource data, embedded resources in the `_embedded` section, and links in the `_links` section. When an API returns a small object, the hypermedia portion is usually negligible. However, a large collection can duplicate many fields, embed entire related objects, and generate numerous links for every item. The result is a heavy response, increased serialization time, and clients downloading substantial data that the current screen does not use.

Reducing payload size in Spring HATEOAS means selecting the right amount of data and metadata needed for an operation. Start with lean DTOs or projections, embed only useful summaries, limit the number of returned items, keep the links needed for navigation, and enable HTTP compression when appropriate. Each change should be measured by actual byte count alongside query, serialization, and response transfer times.

This lesson focuses on shrinking HAL representation sizes while preserving API discoverability. Examples use orders, customers, and order collections to demonstrate how to reduce fields, embedded resources, link metadata, and response size.

## 1. What Makes Up a HATEOAS Payload?

A HAL representation typically has three main parts:

- **Resource data**: fields describing the current object, such as `id`, `status`, and `total`.
- **_links**: links enabling the client to navigate to other resources or actions.
- **_embedded**: related representations included by the server inside the current response.

For example, an order might contain complete customer details, a list of order lines, and links:

~~~json
{
  "id": 42,
  "number": "SO-0042",
  "status": "PENDING",
  "total": 1250000,
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "Nguyen An",
      "email": "an@example.com",
      "phone": "0900000000",
      "billingAddress": {
        "street": "12 Nguyen Hue",
        "city": "Ho Chi Minh City"
      }
    },
    "orderLine": [
      {
        "productId": 101,
        "productName": "Keyboard",
        "quantity": 2,
        "unitPrice": 450000,
        "warehouse": "WH-A",
        "stockDetails": {
          "reserved": 2,
          "available": 18
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/42/cancellation"
    }
  }
}
~~~

If the client only needs to display order number, status, total, and customer name, the address, inventory, and payment details are redundant. Those fields inflate the response and can force the server to fetch extra data from the database.

Payload size is not just about field count. It also depends on item count, string lengths, link count, nesting depth of embedded objects, and per-link metadata. Therefore, measure the actual response instead of merely counting DTO properties.

## 2. Start with a Summary DTO

Do not serialize persistence entities directly as API representations. Entities often have bidirectional associations, internal fields, large collections, or data needed by only a few screens. Define a dedicated DTO for each read need:

~~~java
import java.math.BigDecimal;

public record OrderSummary(
        Long id,
        String number,
        OrderStatus status,
        BigDecimal total,
        String customerName
) {
}
~~~

`OrderSummary` carries only the data needed for an order list. A detail page can use a different DTO with richer fields. Splitting representations by use case prevents the API from sending every field in every response.

An assembler can convert a domain object to a DTO and add links:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
public class OrderSummaryAssembler {

    public EntityModel<OrderSummary> toModel(Order order) {
        OrderSummary summary = new OrderSummary(
                order.getId(),
                order.getNumber(),
                order.getStatus(),
                order.getTotal(),
                order.getCustomer().getName()
        );

        return EntityModel.of(
                summary,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId()))
                        .withSelfRel()
        );
    }
}
~~~

Here each item carries only a `self` link. If the client needs to open customer details, the representation can also provide a `customer` relation; there is no need to embed the entire customer entity in the order list.

DTOs do not just save transferred bytes. They also clearly define public data, reduce the risk of accidentally serializing sensitive fields, and avoid coupling to entity structure.

## 3. Use DTO Projections to Load Only Necessary Fields

If the repository loads the entire entity and the assembler drops fields afterward, the payload shrinks, yet the database and memory may still process large objects. Spring Data JPA supports projections to query a specific subset of attributes.

Example repository returning a DTO projection for an order list:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface OrderRepository extends JpaRepository<Order, Long> {

    @Query("""
            select new com.example.api.OrderSummary(
                    o.id, o.number, o.status, o.total, c.name
            )
            from Order o join o.customer c
            """)
    Page<OrderSummary> findSummaries(Pageable pageable);
}
~~~

In this query, replace `com.example.api.OrderSummary` with the record's actual package. The constructor expression must match the parameter order and types of the DTO constructor. For interface projections with nested properties, inspect the generated SQL because nested properties can join and materialize more data than expected; DTO projections with explicit column selection offer tighter control.

The assembler can accept the DTO projection directly instead of an entity. Below is an overload of the `toModel` method from the assembler example in the previous section:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;

public EntityModel<OrderSummary> toModel(OrderSummary summary) {
    return EntityModel.of(
            summary,
            linkTo(methodOn(OrderController.class).one(summary.id()))
                    .withSelfRel()
    );
}
~~~

Thus, data is constrained from the query, through the DTO, and finally to JSON. Measure both SQL/query count and payload because a small response can still be produced by an overly expensive query.

## 4. Embed a Summary and Keep a Link to the Full Resource

HAL allows embedding related representations. Embedding is very helpful when the client needs to render part of the data immediately, but embedding full resources can bloat responses. A balanced option is embedding a summary while providing a link to the detailed resource.

Spring HATEOAS includes `HalModelBuilder` to create HAL representations with previews:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

public record CustomerSummary(Long id, String displayName) {
}

@RestController
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping(value = "/api/orders/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public RepresentationModel<?> one(@PathVariable Long id) {
        Order order = orderService.getOrder(id);

        OrderSummary summary = new OrderSummary(
                order.getId(),
                order.getNumber(),
                order.getStatus(),
                order.getTotal(),
                order.getCustomer().getName()
        );

        CustomerSummary customer = new CustomerSummary(
                order.getCustomer().getId(),
                order.getCustomer().getName()
        );

        var customerLink = linkTo(methodOn(CustomerController.class)
                .one(order.getCustomer().getId()))
                .withRel("customer");

        var selfLink = linkTo(methodOn(OrderController.class)
                .one(id))
                .withSelfRel();

        return HalModelBuilder.halModelOf(summary)
                .preview(customer)
                .forLink(customerLink)
                .link(selfLink)
                .build();
    }
}
~~~

`preview(customer).forLink(customerLink)` places `CustomerSummary` inside `_embedded.customer` and advertises the `customer` link in `_links`. The client can display the customer name immediately while following the link when full details are needed.

The resulting representation looks like:

~~~json
{
  "id": 42,
  "number": "SO-0042",
  "status": "PENDING",
  "total": 1250000,
  "customerName": "Nguyen An",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "displayName": "Nguyen An"
    }
  }
}
~~~

In this example, `customerName` and `customer.displayName` duplicate the same information. If the client only needs the name through the embedded relation, remove `customerName` from `OrderSummary`; if the client needs a flat field for rendering a list, keep that field and consider dropping the preview. Avoid sending the same data in multiple places without a clear reason.

## 5. Embed Only Relationships the Client Actually Needs

Not every domain relationship needs to appear in `_embedded`. Before embedding, answer:

- Does the client need this data immediately on the current screen?
- Does it need the full resource or only a few summary fields?
- Is this relationship used in most requests or only in certain flows?
- Does embedding multiply the number of objects per item?
- Can the client follow a link on demand without noticeably slowing down the experience?

For example, an order list may embed a customer summary without embedding all payments, shipments, auditEvents, and inventoryMovements. Infrequently used relationships can expose only links:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders/42"
    },
    "customer": {
      "href": "/api/orders/42/customer"
    },
    "payments": {
      "href": "/api/orders/42/payments"
    },
    "shipments": {
      "href": "/api/orders/42/shipments"
    }
  }
}
~~~

The client can fetch the related resource when the user opens the payments or shipments tab. The server avoids loading and serializing large collections on every request.

Do not turn this rule into "embed nothing at all." If clients always need a few fields to render and that data is small, embedding a summary can reduce request count and total load time. Compare total bytes of one larger response against multiple smaller responses, including headers and round trips.

## 6. Avoid Embedding Unbounded Collections

A common mistake is returning every item of a relationship:

~~~java
// Do not return the entire transaction history in every representation.
List<Payment> payments = paymentRepository.findByOrderId(orderId);
~~~

If an order has thousands of payment events, the detail response can become huge. Paginate the collection and only embed a small subset when the use case requires it:

~~~java
Page<PaymentSummary> payments =
        paymentRepository.findSummaryByOrderId(
                orderId,
                PageRequest.of(0, 10)
        );
~~~

The client can follow the `payments` link to open the full collection and then follow `next`/`prev` links. The limit must be applied at the query/database level, not by slicing a list after loading all data into memory.

For large collections, also cap the maximum page size. If a client sends `size=100000`, the server should not accept it unconditionally. An appropriate cap keeps responses within byte budgets and reduces database pressure.

## 7. Use PagedModel to Return Bounded Collections

`PagedModel` represents a collection together with pagination metadata and navigation links. Spring Data provides `PagedResourcesAssembler` to turn a `Page` into a `PagedModel` and create page links according to the `Pageable` resolver configuration. The following example shows how to cap maximum page size:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/orders")
public PagedModel<EntityModel<OrderSummary>> list(
        Pageable pageable,
        PagedResourcesAssembler<OrderSummary> pagedAssembler
) {
    int safeSize = Math.min(Math.max(pageable.getPageSize(), 1), 50);
    Pageable boundedPageable = PageRequest.of(
            Math.max(pageable.getPageNumber(), 0),
            safeSize,
            pageable.getSort()
    );

    Page<OrderSummary> result = orderRepository.findSummaries(
            boundedPageable
    );

    return pagedAssembler.toModel(result, orderSummaryAssembler::toModel);
}
~~~

This is an illustrative controller body; `orderRepository`, `orderSummaryAssembler`, and the `findSummaries(...)` query must be declared in the application. With Spring Boot, Spring Data web support is usually auto-configured; non-Boot Spring applications can enable support using the appropriate Spring Data web configuration. `PagedResourcesAssembler` converts `Page` into `PagedModel`, creates `PageMetadata`, and adds pagination links according to the active `Pageable` resolver. In a real API, preserve current filters and sorting when generating next-page links so clients do not lose search context.

For Spring applications not using Spring Boot, resolvers and assemblers for web parameters can be enabled with:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class SpringDataWebConfiguration {
}
~~~

`PagedModel` helps clients explore pages instead of forcing the server to send the entire collection. Metadata such as `totalElements` and `totalPages` also consumes bytes; only provide the metadata that clients actually use. If the use case does not require total record counts, consider `Slice` combined with `SlicedResourcesAssembler` or cursor-based pagination to avoid count queries and unnecessary metadata.

## 8. Keep Necessary Links and Avoid Duplicate Metadata

Links are usually smaller than embedded data, yet a large number of links still inflates the response noticeably. A collection of 50 items with 8 links each creates hundreds of link objects.

Keep links that add value for the client:

- `self` to identify the current resource.
- Collection or pagination links required for continued navigation.
- Action links that the client can execute in the current state.
- Relationship links the client needs to follow in the current use case.

Avoid creating multiple links with different relations pointing to the same target and carrying the same meaning simply because each layer adds its own links. Place link rules inside an assembler or a single consistent component so controllers, services, and `RepresentationModelProcessor` implementations do not duplicate them.

Do not remove a link just because it costs a few dozen bytes if that link is how clients discover actions or resources. Hypermedia's primary value lies in navigability; optimizations must preserve the vocabulary and semantics clients rely on.

## 9. Leverage HAL's Compact Single-Link Serialization

HAL allows a relation to hold either a single link object or an array of link objects. When a relation has only one link, Spring HATEOAS defaults to a single object:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders/42"
    }
  }
}
~~~

This form is shorter than a single-element array:

~~~json
{
  "_links": {
    "self": [
      {
        "href": "/api/orders/42"
      }
    ]
  }
}
~~~

If the application configures `HalConfiguration` to serialize every single link as an array, verify whether clients truly require that policy. Array configuration can give client parsers a fixed shape, but it increases payload size and changes the JSON contract. Only change this after considering client compatibility.

Example configuration forcing a single relation to render as an array:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.mediatype.hal.HalConfiguration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration.RenderSingleLinks;

@Configuration
class HalRenderingConfiguration {

    @Bean
    HalConfiguration halConfiguration() {
        return new HalConfiguration()
                .withRenderSingleLinksFor(
                        IanaLinkRelations.ITEM,
                        RenderSingleLinks.AS_ARRAY
                );
    }
}
~~~

The example above shows a configuration that increases the size of the `item` link relation. If the goal is smaller responses, keep the default object representation for single-link relations unless the client contract demands otherwise.

## 10. CURIEs Can Shorten Extension Relations

Extension relations are often represented as absolute URIs. With many custom relations, long repeated URIs can enlarge `_links`. HAL CURIEs allow serializing relations as compact URIs:

~~~json
{
  "_links": {
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approve": {
      "href": "/api/orders/42/approval"
    },
    "acme:cancel": {
      "href": "/api/orders/42/cancellation"
    }
  }
}
~~~

Spring HATEOAS provides `CurieProvider` to configure prefixes and URI templates. CURIEs can save bytes when many extension relations share one base URI, though they also add a `curies` link and require clients to understand prefix resolution. For responses with only one custom relation, the savings may be negligible.

Only use CURIEs when they fit the API's vocabulary and are supported by clients. Do not replace relation URIs with arbitrary short names without providing a mapping.

## 11. Omit Null Fields Only When the Contract Allows

Some optional fields can be null. Jackson allows omitting them during serialization:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record OrderSummary(
        Long id,
        String number,
        OrderStatus status,
        String note
) {
}
~~~

When `note` is null, the field does not appear in JSON. This helps when the field is genuinely optional and clients are designed to handle missing fields.

`NON_EMPTY` also omits empty collections and empty strings. Use it carefully: an empty array can mean "the collection was loaded and currently has zero items," whereas an omitted field can mean "this data was not provided." Do not erase that distinction just to save a few bytes.

Do not configure global null omission before reviewing the API contract. A global serialization change can affect every representation and cause older clients to misinterpret fields.

## 12. Avoid Large or Repeated Fields in Embedded Models

When embedding multiple resources, create dedicated summary models instead of reusing detail DTOs. For instance, `ProductSummary` might contain only `id`, `name`, and `thumbnailUrl`, while the detail representation holds long descriptions, specifications, and image galleries.

~~~java
public record ProductSummary(
        Long id,
        String name,
        String thumbnailUrl
) {
}
~~~

An order line can embed `ProductSummary` alongside a link to the product:

~~~java
public record OrderLineSummary(
        Long id,
        int quantity,
        ProductSummary product
) {
}
~~~

Do not repeat the entire product description for each order line if multiple lines reference the same product. When a collection has many items pointing to the same resource, consider returning only a summary product ID/name and an appropriate single link at the representation level, or letting clients access details via the product resource.

If thumbnails must be shown, use size-optimized thumbnail URLs. Do not embed binary/base64 images inside HAL JSON; publish URLs to media resources instead.

## 13. Weigh Affordances and Link Metadata

Affordances, HAL-FORMS templates, link `title`, `type`, `hreflang`, and other link attributes help clients understand how to interact. They also lengthen the response.

Include metadata when it solves a real need:

- Clients need to discover HTTP methods and payload shapes for dynamic actions: use affordances or HAL-FORMS.
- Clients need to display server-supplied labels directly: provide `title`.
- A link returns a different media type: provide `type`.
- A link varies by language: consider `hreflang`.

If clients already have stable UIs and schemas, repeating long descriptions on every link is unnecessary. Keep the required relations and targets, and let documentation or profiles describe the shared vocabulary.

Do not strip important affordances just to save bytes if clients rely on that metadata to build valid requests. Measure the overhead and consider publishing affordances only for actions available on the current resource.

## 14. Compress HTTP Responses After Optimizing the Representation

JSON/HAL payloads often contain many repeated keys, so gzip can markedly reduce bytes transferred over the network. Spring Boot supports response compression for embedded Tomcat, Jetty, and Reactor Netty:

~~~properties
server.compression.enabled=true
server.compression.min-response-size=2KB
server.compression.additional-mime-types=application/hal+json
~~~

By default, a response must be at least 2048 bytes to be compressed. The default MIME type list includes `application/json` but omits `application/hal+json`; use `additional-mime-types` to add HAL while keeping the defaults. If you set `mime-types`, the default list is replaced, so you must redeclare every MIME type you want compressed.

The client must send the header:

~~~http
Accept-Encoding: gzip
~~~

The server can respond with:

~~~http
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Compression reduces bytes on the wire, but does not make the logical JSON representation smaller. It consumes CPU for compression/decompression and provides little benefit for very small responses. Measure compression ratios and latency before tuning thresholds.

Do not re-compress responses already compressed by a proxy or gateway. Check the full pipeline configuration to avoid double compression or `Content-Encoding` headers that mismatch the body.

## 15. Measure Payloads Before and After Optimization

Do not rely on intuition that a response feels lighter. Measure the same resource, same fixture data, same `Accept` header, and same page size before and after changes.

With MockMvc, you can capture the uncompressed body byte count:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(OrderController.class)
class OrderPayloadSizeTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @BeforeEach
    void setUp() {
        when(orderService.getOrder(42L)).thenReturn(TestOrders.order42());
    }

    @Test
    void orderSummaryResponseStaysWithinPayloadBudget() throws Exception {
        MvcResult result = mockMvc.perform(get("/api/orders/42")
                .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andReturn();

        int bodyBytes = result.getResponse().getContentAsByteArray().length;

        assertThat(bodyBytes).isLessThan(8 * 1024);
    }
}
~~~

The `8 * 1024` threshold is only an example for a small representation. Set budgets based on real data, product requirements, and p95/p99 sizes. Slice tests need mocked services and stable fixtures; `TestOrders.order42()` is an illustrative factory—replace it with your application's fixture builder.

MockMvc measures the JSON body before HTTP compression; it does not replace testing a real server with gzip. To measure transferred bytes, run the application on an embedded server or in a staging environment and compare responses with and without `Accept-Encoding: gzip`. With shared caches, ensure responses vary by `Accept-Encoding` via `Vary: Accept-Encoding`.

A thorough measurement should record:

| Metric | What to Know |
| --- | --- |
| Uncompressed body bytes | JSON/HAL size after serialization |
| Transfer bytes | Actual bytes transmitted after compression |
| Item count and link count | Which components drive payload growth |
| Query count and DB time | Whether shrinking payload made queries heavier |
| Serialization time | Cost of generating JSON/HAL |
| p50/p95/p99 response size | Size under realistic load, not just one fixture |

When comparing, use the same data and conditions. If the new response has fewer items, note the page size; if gzip was also changed, separate the effects of payload shaping from compression.

## 16. Using cURL to Verify Compression

After enabling compression, you can verify the server response:

~~~bash
curl -sS -D headers.txt \
  -H "Accept: application/hal+json" \
  -H "Accept-Encoding: gzip" \
  -o response.gz \
  https://localhost:8080/api/orders/42
~~~

Inspect `headers.txt` to confirm the server returns `Content-Encoding: gzip` and the expected `Content-Type`. Measure the compressed file size:

~~~bash
wc -c response.gz
~~~

To compare against the uncompressed body, send a request without `Accept-Encoding: gzip` and save to a different file. When measuring behind a reverse proxy, verify which component performs compression because the embedded server may not be the final compressor.

## 17. Optimizations That Easily Backfire

**Removing all links to shorten responses.** Clients lose discoverability and must hard-code URIs. Only remove genuinely redundant links, keeping relations needed for navigation.

**Embedding full resources to cut request counts.** One huge request can consume more bytes and serialization time than several smaller requests. Embed summaries per use case.

**Slicing collections only after loading all entities.** The payload shrinks, yet the database and memory still pay the cost. Limit the query before materializing entities.

**Applying `NON_EMPTY` globally.** An absent field and an empty collection can carry different meanings. Preserve contract semantics.

**Forcing all single links into arrays.** HAL defaults to an object for a single link, which is more compact. Change only if clients require it.

**Adding CURIEs to every API.** CURIEs help with many custom relations, but incur the overhead of the `curies` link. Measure before adopting them purely to save bytes.

**Compressing tiny responses.** CPU overhead can outweigh transfer savings. Set a sensible size threshold.

**Optimizing payload while ignoring N+1 queries.** A small body does not guarantee a fast request. Measure queries, serialization, and network together.

## 18. Payload Optimization Workflow

You can proceed in this order:

1. Capture a sample response and measure body bytes, transfer bytes, and item/link counts.
2. Identify the fields, embedded objects, and metadata consuming the most bytes.
3. Create use-case-specific DTOs/projections to load only needed fields.
4. Replace large embedded entities with summaries and links to full resources.
5. Paginate collections and enforce limits at the query layer.
6. Remove genuinely duplicate links/metadata while preserving relations needed by clients.
7. Review default HAL rendering, CURIEs, and affordances as needed.
8. Enable compression for appropriate media types and inspect actual response headers.
9. Re-measure p95/p99, query count, serialization time, and transfer bytes.
10. Add regression tests for payload budgets and client-required relations.

Optimizing one change at a time clarifies what actually helps and prevents breaking compatibility. When removing fields or links from public representations, treat it as a contract change and test clients before releasing.

## 19. Takeaways

HATEOAS payloads grow primarily from excess fields, deeply embedded resources, unbounded collections, and duplicated link metadata. Define lean DTOs/projections per use case, embed summaries when clients need data immediately, and provide links to full resources when deeper navigation is needed.

`PagedModel` lets clients traverse pages instead of forcing the server to send entire collections. HAL renders single links as compact objects by default; CURIEs, affordances, and extra link metadata should be added only when valuable to clients. Spring Boot can compress `application/hal+json` via response compression once the appropriate MIME type is added.

Measure uncompressed body bytes, compressed transfer bytes, query counts, and serialization time. Effective payload reduction eliminates unnecessary data while preserving the semantics, relations, and navigability clients depend on.

## References

- [Spring HATEOAS Reference – Building HAL representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS Reference – Configuring link rendering](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.link-rendering)
- [Spring HATEOAS Reference – CurieProvider](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie-provider)
- [Spring HATEOAS API – HalModelBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html)
- [Spring HATEOAS API – HalConfiguration](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalConfiguration.html)
- [Spring HATEOAS API – PagedModel.PageMetadata](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/PagedModel.PageMetadata.html)
- [Spring HATEOAS API – MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [Spring Data API – PagedResourcesAssembler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring Boot Reference – Enable HTTP Response Compression](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.enable-http-response-compression)
- [Spring Data JPA Reference – Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
