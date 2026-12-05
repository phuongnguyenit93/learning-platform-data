# JSON path for HATEOAS

When testing a REST API built with Spring HATEOAS, JSON responses contain both business data and hypermedia structure. In addition to fields such as `id`, `status`, or `total`, clients rely on `_links`, `_embedded`, relations, `href`, URI templates, and pagination metadata. A response can return HTTP `200 OK` and still break clients if the `self` link disappears, a collection relation is renamed, or a link switches from an object to an array.

JsonPath lets you assert directly on parts of the JSON without comparing the entire raw response string. In Spring MVC Test, `MockMvc` provides `jsonPath(...)` to verify a node's value, data type, existence, and structure. Combining JsonPath with status and media type assertions lets tests protect the HAL/HATEOAS contract in a readable way that is resilient to whitespace and property ordering.

## JSONPath and HAL structure

HAL represents links in `_links` and embedded resources in `_embedded`. A collection response might look like this:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-1001",
        "status": "OPEN",
        "_links": {
          "self": { "href": "/api/orders/ORD-1001" }
        }
      },
      {
        "id": "ORD-1002",
        "status": "PAID",
        "_links": {
          "self": { "href": "/api/orders/ORD-1002" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders" },
    "next": { "href": "/api/orders?page=1&size=2" }
  },
  "page": {
    "size": 2,
    "totalElements": 10,
    "totalPages": 5,
    "number": 0
  }
}
```

JsonPath always starts with `$`, representing the JSON root. Dots traverse properties, and square brackets access array indexes or keys with special characters:

| Target | JsonPath |
|---|---|
| ID of a single-item response | `$.id` |
| Collection self link | `$._links.self.href` |
| Next link | `$._links.next.href` |
| Embedded collection | `$._embedded.orders` |
| ID of the first element | `$._embedded.orders[0].id` |
| Self link of the second element | `$._embedded.orders[1]._links.self.href` |
| Total page count | `$.page.totalPages` |
| Current page number | `$.page.number` |

Array indexes start at `0`. When a relation or property contains hyphens, colons, dots, or `/`, use bracket notation with the key enclosed in quotes, such as `$._links['acme:approval'].href`.

## Using jsonPath in MockMvc

Spring MVC Test integrates JsonPath via `MockMvcResultMatchers.jsonPath(...)`. Tests typically assert four things: HTTP status, `Content-Type`, data fields, and hypermedia links.

Example endpoint returning `EntityModel<OrderResponse>`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderResponse> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }
}
```

Test sending `Accept: application/hal+json` and verifying the actual response:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHalJsonTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsOrderWithSelfAndCustomerLinks() throws Exception {
        UUID orderId = UUID.fromString("c4126a60-0d15-4df3-9d9d-5bb9b88a2a10");

        mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(orderId.toString()))
            .andExpect(jsonPath("$.status").value("OPEN"))
            .andExpect(jsonPath("$._links.self.href")
                    .value(endsWith("/api/orders/" + orderId)))
            .andExpect(jsonPath("$._links.customer.href").exists());
    }
}
```

`contentTypeCompatibleWith(...)` verifies a compatible media type without forcing tests to depend on charset parameters. `endsWith(...)` asserts the required path without locking tests to an environment's hostname, scheme, or port.

The following snippets show assertion fragments you can place into a similar test class. Each example assumes `mockMvc` is injected and the endpoint returns HAL JSON.

## Verifying values, types, and existence

`jsonPath(expression).value(expected)` checks the value at a path. You can pass a direct value or a Hamcrest matcher:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.status").value("OPEN"))
    .andExpect(jsonPath("$.total").value(1250000))
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/ORD-1001")));
```

You can assert node types to protect the response structure:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links").isMap())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._links.self.href").isString())
    .andExpect(jsonPath("$.page.totalPages").isNumber());
```

Common type matchers:

| Matcher | Condition |
|---|---|
| `isString()` | Node is a string |
| `isNumber()` | Node is a number |
| `isBoolean()` | Node is a boolean |
| `isArray()` | Node is a JSON array |
| `isMap()` | Node is a JSON object |
| `isEmpty()` | Node is an empty collection, map, or string |
| `isNotEmpty()` | Node has content |
| `exists()` | Path resolves to a non-`null` value |
| `doesNotExist()` | Path has no non-`null` value |

`exists()` and `doesNotExist()` do not distinguish a missing property from a property present with a `null` value. When the contract must differentiate these two cases, use `hasJsonPath()` and `doesNotHaveJsonPath()`.

Example of a property that may exist with a null value:

```java
import static org.hamcrest.Matchers.nullValue;

mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.note").hasJsonPath())
    .andExpect(jsonPath("$.note").value(nullValue()));
```

If the serializer omits the `note` property completely, use:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.note").doesNotHaveJsonPath());
```

Thus, `hasJsonPath()` answers "does the property appear in the JSON?", while `exists()` answers "does the path have a non-null value?". Choose the matcher that matches Jackson's null-inclusion contract.

## Verifying links and relations in _links

Standard relations such as `self`, `next`, `prev`, `first`, and `last` are normally accessed with dot notation:

```java
mockMvc.perform(get("/api/orders?page=1&size=2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.prev.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists());
```

This snippet assumes the server publishes all of those relations on the page under test. On the first page, `prev` usually does not exist; on the last page, `next` usually does not exist. Tests must match the page position and the API's link-publishing policy.

For custom relations that are full URIs or CURIEs, use bracket notation:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['acme:approval'].href").exists())
    .andExpect(jsonPath("$._links['https://api.example.com/rels/invoice'].href")
            .exists());
```

Dot notation is unsuitable for keys containing `:`, `/`, or `.` because JsonPath can interpret those characters as property traversal syntax. Bracket notation treats the entire relation as a single key.

If the API does not configure CURIEs, the relation may be serialized as a full URI. If the API enables CURIEs, the key may be `acme:approval`. Tests must match the serialization policy advertised to clients.

## Verifying _embedded and collections

`_embedded` holds embedded resources grouped by relation. For collections, verify that the node is an array, its element count, and the content of each element:

```java
mockMvc.perform(get("/api/orders?page=0&size=2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders.length()").value(2))
    .andExpect(jsonPath("$._embedded.orders[0].id").value("ORD-1001"))
    .andExpect(jsonPath("$._embedded.orders[1].id").value("ORD-1002"))
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

JsonPath supports the `[*]` wildcard to select every element in an array:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders[*].id").isNotEmpty())
    .andExpect(jsonPath("$._embedded.orders[*]._links.self.href").isNotEmpty());
```

Wildcards are helpful when you do not want to depend on element positions. If collection order is part of the contract, assert specific indexes or use a matcher that compares lists in order.

### Filtering elements with predicates

Filter expressions find elements by field values. For example, verify that the collection contains at least one open order:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders[?(@.status == 'OPEN')]")
            .isNotEmpty());
```

You can also match an item by ID:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders[?(@.id == 'ORD-1001')]")
            .isNotEmpty());
```

Predicates in the examples use Jayway JsonPath syntax: `?()` opens the filter and `@` represents the current element. String comparisons use single quotes. For numeric, boolean, or nested fields, use literals and paths matching the actual JSON types.

### Empty collections

If the contract specifies that the embedded relation still appears as an empty array, verify both type and length:

```java
mockMvc.perform(get("/api/orders?status=UNKNOWN")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders.length()").value(0));
```

Depending on how `CollectionModel` is constructed, fallback types, and HAL configuration, an empty collection may omit `_embedded.orders`. If the contract allows omitting the relation when there are no items, test that behavior with `doesNotHaveJsonPath()` instead of assuming every empty collection must be an array. What matters is keeping a consistent rule and documenting it for clients.

## Verifying pagination metadata and links

`PagedModel` typically includes a `page` object with `size`, `totalElements`, `totalPages`, and `number` fields. You can verify metadata together with navigation links:

```java
import static org.hamcrest.Matchers.containsString;

mockMvc.perform(get("/api/orders?page=1&size=2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$.page.totalElements").value(10))
    .andExpect(jsonPath("$.page.totalPages").value(5))
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$._links.first.href").value(containsString("page=0")))
    .andExpect(jsonPath("$._links.prev.href").value(containsString("page=0")))
    .andExpect(jsonPath("$._links.next.href").value(containsString("page=2")));
```

In real tests, import `containsString` from `org.hamcrest.Matchers`. Avoid locking tests to a hostname or port; check query parameters or paths meaningful to the contract. If the API preserves filters and sorting across page links, verify they are not dropped:

```java
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;

mockMvc.perform(get("/api/orders?page=1&size=2&status=OPEN&sort=createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href")
            .value(allOf(
                    containsString("status=OPEN"),
                    containsString("sort=createdAt"),
                    containsString("page=2")
            )));
```

`allOf(...)` combines multiple matchers on the same value. If query parameters are URL-encoded, assert the encoded values or parse the `href` URI in a separate assertion.

## Single links and multi-element links

By default, HAL serializes a single link under a relation as an object:

```json
{
  "_links": {
    "self": { "href": "/api/orders/ORD-1001" }
  }
}
```

When a relation has multiple links, the relation value is an array:

```json
{
  "_links": {
    "item": [
      { "href": "/api/cart/items/1" },
      { "href": "/api/cart/items/2" }
    ]
  }
}
```

Corresponding assertions:

```java
mockMvc.perform(get("/api/cart")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    // Single link, default HAL rendering.
    .andExpect(jsonPath("$._links.self.href").exists())
    // Multiple links with the same relation.
    .andExpect(jsonPath("$._links.item").isArray())
    .andExpect(jsonPath("$._links.item[0].href").exists())
    .andExpect(jsonPath("$._links.item[1].href").exists());
```

An application can configure `HalConfiguration` to render even single links as arrays. In that case, the path must be `$._links.self[0].href`. Do not hardcode a JsonPath assertion without checking the actual HAL configuration; switching from an object to an array is a JSON structural change that clients will notice.

## Verifying URI templates

Templated links include `templated: true` and an `href` containing URI Template variables:

```json
{
  "_links": {
    "search": {
      "href": "/api/orders/search{?status,page,size}",
      "templated": true
    }
  }
}
```

The test verifies both the flag and the advertised variable names:

```java
import static org.hamcrest.Matchers.containsString;

mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
            .value(containsString("{?status,page,size}")));
```

If the API changes variable ordering in the template while keeping the variable set and semantics, tests can verify the required variables instead of comparing the entire string. If variable order or template syntax is part of the client contract, assert it more strictly.

## Verifying HAL-FORMS with JsonPath

HAL-FORMS adds `_templates` to describe operations and properties clients can submit. Example:

```json
{
  "_links": {
    "self": { "href": "/api/employees/42" }
  },
  "_templates": {
    "default": {
      "method": "put",
      "properties": [
        { "name": "email", "required": true, "type": "text" }
      ]
    }
  }
}
```

Assert templates and properties using nested paths or filters:

```java
mockMvc.perform(get("/api/employees/42")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._templates.default.method").value("put"))
    .andExpect(jsonPath("$._templates.default.properties[0].name").value("email"))
    .andExpect(jsonPath("$._templates.default.properties[?(@.name == 'email')]")
            .isNotEmpty());
```

Only assert `_templates` when the client requests HAL-FORMS and the controller/assembler actually publishes affordances. Plain HAL JSON does not require `_templates`.

## Verifying optional links and unpublished fields

Not every link appears in every state. For example, an order exposes the `cancel` relation only while in `OPEN` status. You can test both states:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());

mockMvc.perform(get("/api/orders/ORD-1002")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotHaveJsonPath());
```

Similarly, JsonPath can guard responses against accidentally exposing internal fields:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.internalCost").doesNotHaveJsonPath())
    .andExpect(jsonPath("$.databaseVersion").doesNotHaveJsonPath());
```

Testing optional links should be driven by specific business states. Do not treat a missing link as an error if the API intentionally omits that capability; conversely, if a relation is required by contract, assert its presence.

## Relations with special keys and multiple links under one name

Relation URIs often contain `:`, `/`, or dots. Use bracket notation for accurate access:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/approval'].href")
            .exists());
```

If the relation is a CURIE such as `acme:approval`, the corresponding path is:

```java
mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['acme:approval'].href").exists());
```

When a relation has multiple links, JsonPath can access individual indexes or use a wildcard:

```java
mockMvc.perform(get("/api/cart")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.item[*].href").isNotEmpty());
```

If a key contains single quotes, escape them according to JsonPath syntax or access JSON nodes in Java to avoid malformed expressions. Never concatenate untrusted input directly into expression strings.

## Reading responses with Jayway JsonPath for complex logic

MockMvc matchers work well for direct assertions. When you need to extract multiple values for complex processing or comparison, parse the body using Jayway JsonPath:

```java
import java.util.List;

import com.jayway.jsonpath.DocumentContext;
import com.jayway.jsonpath.JsonPath;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

MvcResult result = mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

DocumentContext document = JsonPath.parse(
        result.getResponse().getContentAsString()
);

String selfHref = document.read("$._links.self.href");
List<String> orderIds = document.read("$._embedded.orders[*].id");
Integer totalPages = document.read("$.page.totalPages");
```

This snippet assumes the endpoint returns a `PagedModel` with an `orders` relation. If your response has a different structure, adjust the paths and Java types accordingly. `JsonPath.parse(...)` only reads existing JSON; it does not execute HTTP requests or verify status/media types in place of MockMvc.

If `json-path` is not on the test classpath, add the corresponding test dependency. In Spring Boot projects, `spring-boot-starter-test` typically already provides the needed testing libraries:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

There is no need to declare the dependency explicitly again if the starter already brings `com.jayway.jsonpath:json-path` onto the test runtime.

## Common pitfalls when writing JsonPath for HATEOAS

| Pitfall | Consequence | Fix |
|---|---|---|
| Using `$.links.self` instead of `$._links.self` | Fails to find HAL links | Start from the `_links` property |
| Using `$._embedded.order` when the relation is `orders` | Path does not match the collection relation | Check the exact serialized relation name |
| Using dot notation with a URI relation | JsonPath parses the key as nested properties | Use bracket notation and quote the key |
| Assuming single links are always objects | Tests break when `RenderSingleLinks.AS_ARRAY` is enabled | Align paths with `HalConfiguration` |
| Using index `[1]` for the first element | Reads the second element by mistake | Remember array indexes start at 0 |
| Using `exists()` to distinguish null from missing property | Both cases may produce the same outcome | Use `hasJsonPath()`/`doesNotHaveJsonPath()` |
| Comparing the entire JSON string | Tests break over whitespace or property order | Use JsonPath per contract segment |
| Locking tests to hostname or port | Tests become environment-dependent | Assert required suffixes or query parameters |
| Assuming `_embedded` always exists for empty collections | Tests depend on empty-collection serialization | Define the contract and fallback type clearly |
| Asserting `_templates` on HAL JSON | Assertion targets the wrong media type | Request HAL-FORMS when testing affordances |
| Using invalid filter expression syntax | JsonPath fails to parse or finds nothing | Use `?(@.field == 'value')` with right literal types |

## JSON path testing checklist for HATEOAS

1. Send requests with `Accept` set to the proper media type, such as HAL JSON or HAL-FORMS.
2. Check HTTP status and `Content-Type` before inspecting the body.
3. Verify key data fields and their JSON types.
4. Check `_links.self` along with required workflow relations.
5. Use bracket notation for custom URI relations or CURIEs.
6. Verify `_embedded`, the collection relation, element count, and item links.
7. Verify pagination metadata and `first`/`prev`/`next`/`last` when paginated.
8. Confirm templated links have `templated: true` and publish the expected variables.
9. Distinguish null properties from absent properties.
10. Verify optional links by business state and confirm internal fields do not appear.
11. Align assertions with HAL link rendering configuration and relation naming.
12. Avoid comparing full raw JSON strings when targeted structural assertions protect the contract.

## Conclusion

JsonPath lets you verify Spring HATEOAS JSON contracts at the exact places clients rely on: `_links`, `_embedded`, relations, `href`, URI templates, pagination metadata, and HAL-FORMS `_templates`. In MockMvc, `jsonPath(...)` combined with Spring and Hamcrest matchers lets you assert values, types, arrays, filters, and node existence. By using bracket notation for special relations, distinguishing null from missing properties, and aligning tests with `HalConfiguration`, your tests will catch hypermedia changes that could break clients without coupling to raw JSON formatting.

## References

- [Spring Framework – Defining Expectations](https://docs.spring.io/spring-framework/reference/testing/mockmvc/hamcrest/expectations.html): verifying MockMvc responses with matchers and JsonPath.
- [Spring Framework – JsonPathResultMatchers API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/servlet/result/JsonPathResultMatchers.html): `exists`, `hasJsonPath`, `doesNotHaveJsonPath`, `isArray`, `isMap`, and `value` matchers.
- [Jayway JsonPath](https://github.com/json-path/JsonPath): JSONPath syntax, filter expressions, and JSON reading API.
- [Spring HATEOAS Reference – HAL](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal): `_links`, `_embedded`, relations, and link serialization configuration.
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms): `_templates` structure and affordances in HAL-FORMS.
