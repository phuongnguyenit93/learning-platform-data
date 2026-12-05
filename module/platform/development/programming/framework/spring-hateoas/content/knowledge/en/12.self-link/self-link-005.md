# Page Self Links

In a paginated REST API, the page-level `self` link is the link pointing to **the representation of the current page itself**. It tells the client which URI can be called again to retrieve the same page with the corresponding query conditions. In Spring HATEOAS, a page is typically represented using `PagedModel`, so the `self` link is attached at the `PagedModel` level alongside page metadata and navigation links.

The key point is to distinguish the page's `self` link from each element's `self` link. The page-level `self` points to the collection under a specific query state; an order's `self` points to an individual order resource. A response can—and usually should—contain both types of links.

## 1. What does a page self link mean?

Suppose an API returns orders by page. A client sends the request:

```http
GET /orders?status=PAID&page=1&size=20&sort=createdAt,desc HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

This request specifies a page in the orders collection:

- `status=PAID` restricts the result set to paid orders.
- `page=1` selects the second page under the zero-based indexing convention.
- `size=20` requests a page size of 20 items.
- `sort=createdAt,desc` sorts by creation timestamp descending.

The page's self link should point to the collection with that query state. For example:

```text
https://api.example.test/orders?status=PAID&page=1&size=20&sort=createdAt,desc
```

When a client follows the `self` link, the server can reconstruct the corresponding page according to the pagination contract. If the self link pointed only to `/orders` without keeping the required parameters, a follow-up request might return the default page or a different result set.

A self link is not a copy of the page's data, nor does it guarantee that the data is immutable. It identifies the current request/representation via the published URI and parameters. If the underlying data changes between two calls, the results at the same URI may change.

## 2. Distinguishing page-level and item-level self links

A paged response typically has a structure containing the collection page's links and each embedded resource's links:

```mermaid
flowchart TD
    P[PagedModel: current page] -->|self| P
    P -->|next / prev| P2[Other page]
    P -->|embedded| O1[Order 101]
    P -->|embedded| O2[Order 102]
    O1 -->|self| O1
    O2 -->|self| O2
```

| Location | Example URI | Meaning |
| --- | --- | --- |
| Page `self` | `/orders?status=PAID&page=1&size=20` | Re-accesses the second page of the paid orders collection |
| Item `self` | `/orders/ORD-101` | Directly accesses a specific order |
| Page `next` | `/orders?status=PAID&page=2&size=20` | Moves to the next page of the same query |
| Page `prev` | `/orders?status=PAID&page=0&size=20` | Moves to the previous page of the same query |

In HAL, the page's self link sits in `_links.self` on the root object. Each element's self link sits in `_embedded` on that element. Do not use an item's `self` link in place of the page's `self` link, because the two links represent two different resources.

## 3. Page self links in a HAL response

Example response for the second page of the orders collection:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-101",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-101"
          }
        }
      },
      {
        "id": "ORD-102",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-102"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?status=PAID&page=1&size=20&sort=createdAt,desc"
    },
    "prev": {
      "href": "https://api.example.test/orders?status=PAID&page=0&size=20&sort=createdAt,desc"
    },
    "next": {
      "href": "https://api.example.test/orders?status=PAID&page=2&size=20&sort=createdAt,desc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 43,
    "totalPages": 3,
    "number": 1
  }
}
```

Here:

- Root `_links.self` represents the current page.
- Root `_links.prev` and `_links.next` navigate between pages of the same collection.
- Each order has its own `_links.self` to open the order resource.
- `page.number` equal to `1` means the second page, since numbering starts at `0`.

Query parameters in the navigation links preserve the filter and sort. This lets the client keep browsing the same result set. The order of query parameters in the URI carries no meaning; what matters is that their values and semantics are preserved accurately.

## 4. Creating a page self link with PagedResourcesAssembler

When the application uses Spring Data, a convenient approach is to obtain a `Page<T>` from a service or repository and convert it into a `PagedModel` using `PagedResourcesAssembler`. The assembler can generate page metadata and pagination links, including `self`, based on the current request and pagination parameter resolution configuration.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;
    private final PagedResourcesAssembler<Order> pagedAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler,
            PagedResourcesAssembler<Order> pagedAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
        this.pagedAssembler = pagedAssembler;
    }

    @GetMapping("/orders")
    PagedModel<EntityModel<OrderRepresentation>> all(
            @RequestParam(required = false) OrderStatus status,
            Pageable pageable) {

        Page<Order> page = orderService.findAll(status, pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
```

In this example, `OrderService` returns a `Page<Order>` matching the filter and `Pageable`; `OrderModelAssembler` converts each `Order` into an `EntityModel<OrderRepresentation>`. `pagedAssembler.toModel(page, orderAssembler)` produces the `PagedModel` with metadata and navigation links.

With the default request context, `PagedResourcesAssembler` derives links from the current request URI. Spring Data Web configuration and the pageable resolver govern how `Pageable` is translated into query parameters. Test the actual response to confirm `self` preserves filtering parameters such as `status`, as well as `page`, `size`, and `sort`.

If the API uses custom query parameters or special routing, you can pass an explicit base link via the `toModel(page, assembler, baseLink)` overload. The base link should represent the collection endpoint and carry the necessary query criteria; the pageable resolver will be used to build the corresponding page links. Verify the generated URIs in tests to avoid duplicating or dropping parameters.

## 5. Manually creating a self link for PagedModel

When not using `PagedResourcesAssembler`, the application can build the content, metadata, and self link manually and assemble them into a `PagedModel`:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.PagedModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

PagedModel<EntityModel<OrderRepresentation>> toPagedModel(
        Page<Order> page,
        OrderStatus status,
        Pageable pageable) {

    List<EntityModel<OrderRepresentation>> content = page.getContent().stream()
            .map(orderAssembler::toModel)
            .toList();

    PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
            page.getSize(),
            page.getNumber(),
            page.getTotalElements(),
            page.getTotalPages());

    Link self = linkTo(methodOn(OrderController.class)
            .all(status, pageable)).withSelfRel();

    return PagedModel.of(content, metadata, self);
}
```

This example assumes the controller has a matching `all(OrderStatus, Pageable)` handler and `orderAssembler` is provided to the model-building component. `methodOn(...)` describes the controller invocation to construct the URI; it does not execute queries or business logic.

Building `PagedModel` manually this way only adds the `self` link. If you want clients to navigate pages, the application must also construct `first`, `prev`, `next`, and `last` links based on metadata and pagination rules. You must also ensure the self URI preserves the request's filter, sort, and other parameters. For standard Spring Data applications, `PagedResourcesAssembler` reduces boilerplate and the risk of inconsistent links.

## 6. Components to preserve in a page self link

The self link should accurately describe the query that produced the current page. Depending on the API, it may need to preserve the following components:

| Component | Example | Reason |
| --- | --- | --- |
| Collection path | `/orders` | Identifies the queried collection |
| Page index | `page=1` | Identifies the current page |
| Page size | `size=20` | Preserves the page size |
| Sort | `sort=createdAt,desc` | Preserves item ordering |
| Filter | `status=PAID` | Preserves the filtered result set |
| Search term | `q=invoice` | Preserves the search condition |
| Public tenant or scope | `tenant=acme` | Keep only if it is a documented API parameter required for the query |

Never place access tokens, session IDs, passwords, or sensitive data in the self link's query string. Credentials should be transmitted via an appropriate HTTP authentication mechanism, such as an `Authorization` header or secure cookie per system design. A self link identifies a request, not a place to store secrets.

## 7. Self links and base URIs in deployment

If the application runs behind a reverse proxy or API gateway, the public address may differ from the internal address seen by the application. For instance, external clients call `https://api.example.test/platform/orders`, while the proxy forwards to the application at `http://orders-service:8080/orders`.

When Spring builds links from the request context, configure forwarded headers properly so the application recognizes the right public scheme, host, port, and prefix. Only trust forwarded headers from managed proxies. Otherwise, clients could send forged headers to manipulate the host in server-generated links.

For background tasks or places without a request context, use a public base URI from application configuration to build links. Do not hardcode a production host in a shared assembler used across environments.

## 8. A self link is not a data snapshot

A page's self link lets you re-run the same query at the same page position, but it does not necessarily return the exact same records as before. Suppose the second page holds orders at positions 20 through 39. If a new order is inserted at the start of the collection, the contents of `page=1` can shift.

Thus, a self link under offset pagination typically represents the query at invocation time, not an immutable snapshot. If the business workflow needs to traverse a stable dataset across multiple requests, consider designing cursor pagination, snapshot tokens, or an appropriate data-versioning mechanism. Do not mistake a `self` link for a guarantee of historical consistency.

## 9. Testing page self links

Tests should verify that the root self link exists and contains the necessary query state. At the same time, verify that each element's self link still points to its individual resource:

```java
mockMvc.perform(get("/orders")
        .param("status", "PAID")
        .param("page", "1")
        .param("size", "20")
        .param("sort", "createdAt,desc")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.containsString("page=1")))
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.containsString("status=PAID")))
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

This is an illustrative example; real tests need suitable test data, services, and HAL configuration. Avoid comparing the entire URI against a rigid string if query parameter ordering can change. Parsing the URI and asserting individual query parameters makes tests more resilient.

Additional scenarios to test:

- The first page has a self link pointing to the default page index or `page=0`.
- A middle page preserves filter, sort, page, and size, and includes both `prev` and `next` when applicable.
- The last page keeps the right self link and omits `next` when no further pages remain.
- An empty collection still has a page-level self link.
- Each item has its own self link, distinct from the collection's self link.
- Links use the correct scheme, host, and context path when running behind a proxy or gateway.
- Query parameters contain no credentials or sensitive data.

## 10. Common mistakes

**Using an item's self link for the page:** an item and the collection page are two distinct resources. Create self links at the proper representation level.

**Dropping filters or sorting from the self link:** requests following the link will return a different result set. Preserve query parameters that affect the query.

**Building page URLs from `number` on the client:** clients may drop parameters or assume a URI structure. Follow the links published by the server.

**Attaching a self link pointing to the default page:** if the response is on the second page while the self link points to the first page, metadata and links become inconsistent.

**Manually creating links while forgetting navigation links:** `PagedModel.of(...)` does not infer all `next` and `prev` links from metadata alone. Add them explicitly or use `PagedResourcesAssembler`.

**Trusting hosts from untrusted headers:** absolute links could be generated with a client-controlled host. Process forwarded headers only from trusted proxies.

**Treating a self link as a snapshot:** the same URI can return different data when the collection changes. Use cursors or snapshots if the domain requires higher stability.

## 11. Implementation checklist

- Place `self` at the root `PagedModel` to represent the current page.
- Maintain a separate self link for each item in `_embedded` when items have independent URIs.
- Ensure the page self link preserves page index, size, filter, sort, and relevant search criteria.
- Use `PagedResourcesAssembler` when integrating with Spring Data to generate consistent metadata and pagination links.
- If creating `PagedModel` manually, add the required navigation links and verify they match the metadata.
- Build URIs from the request context or a trusted configured base URI.
- Never include tokens or sensitive data in the query string.
- Test the root self link, item self links, and key query parameters.
- Clarify whether the API requires offset pagination or cursor/snapshot pagination for continuously changing data.

A page self link gives clients a clear reference to the collection representation at the current page. When the link preserves the query criteria and sits at the `PagedModel` level, clients can reload the page, continue navigating via `next`/`prev`, and cleanly distinguish the collection from each embedded resource.
