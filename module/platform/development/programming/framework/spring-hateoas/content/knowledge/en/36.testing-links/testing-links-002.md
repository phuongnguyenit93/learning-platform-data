# Testing relations

In a HATEOAS API, the relation is the semantic contract between the server and the client. Clients look up links by relations such as `self`, `next`, `customer`, or `cancel`, and then use the `href` published by the server to navigate. Therefore, link testing should not merely verify that the JSON contains a URL string; it must confirm that the relation has the right semantics, appears in the right state, points to the appropriate target, and is represented in the media type advertised by the API.

Spring HATEOAS provides `LinkDiscoverer` to locate links by relation in a representation and `Links` to inspect the discovered link collection, while Spring MVC Test and Spring REST Docs help test actual HTTP responses. Combining these tools catches bugs when a relation is renamed, a link is missing, a link appears under the wrong conditions, or the serializer produces an invalid HAL structure.

This lesson belongs to the **Testing links** chapter in the **SPRING_HATEOAS** module and focuses on testing relations in HAL responses: verifying relation existence, asserting `href` and metadata, handling conditional links, multiple links with the same relation, CURIEs, URI templates, state transitions, and generating link documentation from tests.

After this lesson, you will be able to:

- Test relations and hrefs with MockMvc/JSONPath.
- Use `LinkDiscoverers` and `LinkDiscoverer` to locate links by media type.
- Distinguish between testing required links and optional links.
- Test multiple links with the same relation without depending on object/array serialization.
- Test CURIEs, URI templates, and link metadata.
- Test relations across business states and access permissions.
- Distinguish root resource links from links inside embedded resources.
- Use Spring REST Docs to detect undocumented relations.
- Design tests that remain resilient when hrefs change while semantics stay the same.

## 1. Test relations instead of hardcoded URLs

Suppose an order response contains these links:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "https://api.example.com/orders/42" },
    "customer": { "href": "https://api.example.com/customers/7" },
    "cancel": { "href": "https://api.example.com/orders/42/cancellation" }
  }
}
```

Key assertions a test needs to verify:

- The `self` relation is present to identify the current resource.
- The `customer` relation is present when the order is associated with a customer.
- The `cancel` relation is present when the order is in a cancellable state.
- `cancel.href` leads to the published cancellation endpoint.
- The representation is returned with the right media type, such as `application/hal+json`.

Do not force tests to always expect a specific host or port such as `http://localhost:8080`. Those values can vary across local, test, staging, and production environments. If the contract only requires the URI to end with `/orders/42`, assert the path or corresponding semantics. If the base URI is part of the contract, test it in a dedicated configuration test.

## 2. Choose the right testing tool

Different tools serve different levels of verification:

| Tool | Best suited for verifying | When to use |
|---|---|---|
| `MockMvc` | HTTP status, headers, media type, and body produced by controller/converter | Spring MVC integration testing. |
| `jsonPath(...)` | Relation keys, hrefs, metadata, and `_links` structure | Specific assertions on HAL JSON. |
| `LinkDiscoverer` | Finding links by relation regardless of HAL object/array representation | Testing semantics and reusing client-side logic. |
| `LinkDiscoverers` | Selecting the discoverer matching a media type | Applications supporting multiple hypermedia formats. |
| `WebTestClient` | Sending requests and asserting responses via a reactive or MVC API | HTTP testing with a fluent API. |
| Spring REST Docs | Verifying links are documented and generating snippets | Keeping documentation aligned with real responses. |

A good test typically verifies the HTTP contract with MockMvc/WebTestClient and then uses JSONPath or `LinkDiscoverer` to assert relations. You do not need to use every tool in a single test; choose the abstraction suited to what you need to protect.

With Spring Boot, `spring-boot-starter-hateoas` provides Spring HATEOAS integration for MVC applications; `spring-boot-starter-test` provides JUnit, AssertJ, MockMvc, and common testing libraries. If you use `LinkDiscoverer`, ensure JSONPath is on the classpath because Spring HATEOAS registers JSONPath-based discoverers when that library is present. If generating documentation with REST Docs, add `spring-restdocs-mockmvc` with a version managed consistently alongside the project's Spring REST Docs.

## 3. Testing relations with JSONPath

With Spring MVC, `MockMvc` can verify the HAL structure directly:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLinksJsonPathTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesExpectedOrderRelations() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").value(endsWith("/orders/42")))
                .andExpect(jsonPath("$._links.customer.href").value(endsWith("/customers/7")))
                .andExpect(jsonPath("$._links.cancel.href")
                        .value(endsWith("/orders/42/cancellation")));
    }
}
```

The example assumes the test fixture has order `42`, customer `7`, and the order in a cancellable state. `contentTypeCompatibleWith` lets you verify a compatible media type without depending on charset parameters.

JSONPath is very intuitive when testing a specific HAL structure. However, if a relation may be serialized as either an object or an array, an expression like `$._links.alternate.href` will not handle both forms. When you need to test relation semantics independently of JSON shape, use `LinkDiscoverer`.

## 4. Using LinkDiscoverer to find links by relation

`LinkDiscoverer` is Spring HATEOAS's client-side abstraction. It accepts a representation as a string or `InputStream`, searches for links by relation, and returns `Optional<Link>` or `Links`.

With Spring Boot auto-configuration, you can inject `LinkDiscoverers`:

```java
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.client.LinkDiscoverers;

class RelationAssertions {

    private final LinkDiscoverers linkDiscoverers;

    RelationAssertions(LinkDiscoverers linkDiscoverers) {
        this.linkDiscoverers = linkDiscoverers;
    }

    Link findCancel(String responseJson) {
        LinkDiscoverer halDiscoverer = linkDiscoverers
                .getRequiredLinkDiscovererFor(MediaTypes.HAL_JSON);

        return halDiscoverer.findRequiredLinkWithRel(
                LinkRelation.of("cancel"), responseJson);
    }
}
```

`getRequiredLinkDiscovererFor(...)` selects the implementation matching the media type and throws an exception if no matching discoverer exists. `findRequiredLinkWithRel(...)` requires the relation to exist; if not found, it throws `IllegalArgumentException`. When a link can validly be absent, use `findLinkWithRel(...)` to receive an `Optional<Link>`.

Example assertions:

```java
assertThat(cancel.getHref()).endsWith("/orders/42/cancellation");
assertThat(cancel.getRel()).isEqualTo(LinkRelation.of("cancel"));
```

If the application does not use Spring Boot auto-configuration, ensure Spring HATEOAS has registered a `LinkDiscoverer` for the media type under test. When using `@EnableHypermediaSupport`, Spring HATEOAS can automatically register JSONPath discoverers if the JSONPath library is on the classpath.

## 5. Testing the HTTP response before parsing links

One way to combine MockMvc and `LinkDiscoverer` is to retrieve the actual response body and then parse it by media type:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.client.LinkDiscoverers;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLinkDiscovererTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    LinkDiscoverers linkDiscoverers;

    @Test
    void discoversCancelRelationFromHalResponse() throws Exception {
        MvcResult result = mockMvc.perform(get("/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andReturn();

        String json = result.getResponse().getContentAsString();
        LinkDiscoverer discoverer = linkDiscoverers
                .getRequiredLinkDiscovererFor(MediaTypes.HAL_JSON);

        Link cancel = discoverer.findRequiredLinkWithRel(
                LinkRelation.of("cancel"), json);

        assertThat(cancel.getHref()).endsWith("/orders/42/cancellation");
    }
}
```

This test verifies the path from the HTTP request to the HAL representation and then looks up the relation using the right media type. It is less coupled to JSON structure than direct JSONPath assertions.

## 6. Testing optional relations with Optional

Some relations only appear when a resource is in a specific state. For example, `cancel` is only present when the order is `PENDING`. Once the order is `SHIPPED`, omitting the `cancel` link is the expected behavior.

```java
import java.util.Optional;

LinkDiscoverer discoverer = linkDiscoverers
        .getRequiredLinkDiscovererFor(MediaTypes.HAL_JSON);

Optional<Link> cancel = discoverer.findLinkWithRel(
        LinkRelation.of("cancel"), shippedOrderJson);

assertThat(cancel).isEmpty();
```

With JSONPath:

```java
mockMvc.perform(get("/orders/42")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

Tests must set up a specific business state, such as a shipped order. Do not skip assertions simply because the test fixture failed to produce the link; if a link is unexpectedly absent, the test should fail.

Distinguish between the two types of assertions:

- Required relation: use `findRequiredLinkWithRel(...)` or the JSONPath `.exists()` assertion.
- Optional relation: use `findLinkWithRel(...)` and assert `Optional`, or `.doesNotExist()` for scenarios where the link should be absent.

## 7. Testing multiple links with the same relation

HAL allows a relation to contain either a single link object or an array of link objects. When there are multiple links with the same relation, use `findLinksWithRel(...)`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.Links;

Links alternates = discoverer.findLinksWithRel(
        LinkRelation.of("alternate"), orderWithAlternateLinksJson);

assertThat(alternates.toList()).hasSize(2);
assertThat(alternates.toList())
        .extracting(Link::getHref)
        .contains("/orders/42", "/orders/42.pdf");
```

`Links` is an iterable container with APIs such as `hasSize(...)`, `getLink(...)`, `getRequiredLink(...)`, `stream()`, and `toList()`. `findLinksWithRel(...)` always returns `Links`, even when no links are found.

If you only need a single link, `findLinkWithRel(...)` returns the first one. Do not use a single-link lookup API to assert that a relation has only one link; check the count with `findLinksWithRel(...)` when cardinality is part of the contract.

## 8. Avoid depending on HAL single-link object vs. array

HAL allows a relation with one link to be represented as either an object or a single-element array. By default, Spring HATEOAS serializes one link as an object; when multiple links share the same relation, the value is an array. An application can also configure a policy to always render single links as arrays.

Therefore, client or contract tests should avoid assuming a relation always has one fixed JSON shape. For example:

```java
Links links = discoverer.findLinksWithRel(
        LinkRelation.of("alternate"), responseJson);

assertThat(links.toList()).hasSize(1);
assertThat(links.getRequiredLink("alternate").getHref())
        .endsWith("/orders/42.pdf");
```

This test continues to work if the serializer changes from an object to an array while relation semantics remain unchanged. If the API explicitly guarantees a specific JSON structure, you can assert it with targeted JSONPath; treat that as testing serialization policy, not testing relation semantics.

## 9. Testing standard relations and extension relations

Standard relations should use constants from `IanaLinkRelations` to reduce typos:

```java
import org.springframework.hateoas.IanaLinkRelations;

Link self = discoverer.findRequiredLinkWithRel(
        IanaLinkRelations.SELF, responseJson);

Link next = discoverer.findRequiredLinkWithRel(
        IanaLinkRelations.NEXT, collectionJson);
```

Extension relations can use `LinkRelation.of(...)`:

```java
Link refund = discoverer.findRequiredLinkWithRel(
        LinkRelation.of("https://api.example.com/rels/refund"), responseJson);
```

If HAL uses CURIEs, the relation key may appear as `acme:refund`. Tests need to confirm that both the CURIE declaration and the compacted relation are advertised according to the contract:

```java
assertThat(discoverer.findRequiredLinkWithRel(
        LinkRelation.of("curies"), responseJson).getHref())
        .contains("/rels/{rel}");

Link refund = discoverer.findRequiredLinkWithRel(
        LinkRelation.of("acme:refund"), responseJson);
assertThat(refund.getHref()).endsWith("/orders/42/refund");
```

Do not replace a relation URI with an endpoint URL in tests. An extension relation identifies semantics; href is the link target. When the server changes routes while keeping the relation, the test should continue passing as long as the new href still satisfies the contract.

## 10. Testing URI templates and link metadata

If a link contains a URI template, test both the href and the `templated` flag:

```java
Link search = discoverer.findRequiredLinkWithRel(
        LinkRelation.of("search"), collectionJson);

assertThat(search.isTemplated()).isTrue();
assertThat(search.getHref()).contains("{?status,page,size}");
```

For links with metadata, verify the exact published attributes:

```java
Link help = discoverer.findRequiredLinkWithRel(
        LinkRelation.of("help"), responseJson);

assertThat(help.getType()).contains("text/html");
assertThat(help.getTitle()).contains("Order guide");
assertThat(help.getHreflang()).contains("vi");
```

Metadata getters such as `getType()`, `getTitle()`, and `getHreflang()` return nullable strings rather than `Optional`; use matching assertions such as `isEqualTo("text/html")` or `isNull()`. `findLinkWithRel(...)` is the API that returns `Optional<Link>`. Do not assert `templated: false` unless the contract requires that property, because serializers may omit default attributes.

## 11. Testing links in embedded resources

A HAL document can contain links at the root resource level as well as inside `_embedded`. For example, a collection has items, and each item has its own `self` or `customer` link.

By default, the HAL link discoverer searches for links in the document at the root structure. If you need to search recursively inside embedded resources, `HalLinkDiscoverer` provides `inspectEmbeddeds()`:

```java
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

LinkDiscoverer embeddedDiscoverer = new HalLinkDiscoverer().inspectEmbeddeds();

Link customer = embeddedDiscoverer.findRequiredLinkWithRel(
        LinkRelation.of("customer"), collectionJson);
```

Use recursive mode when the test target is genuinely a link inside an embedded representation. If a collection has multiple items with the `self` relation, inspect all links with `findLinksWithRel(...)` or parse each embedded item individually to avoid confusing one item's link with another's.

## 12. Testing relations across state transitions

Relations can change based on business state. For example:

| Order status | Expected relations |
|---|---|
| `PENDING` | `self`, `customer`, `cancel`, `payment` |
| `PAID` | `self`, `customer`, `receipt` |
| `SHIPPED` | `self`, `customer`, `tracking` |
| `CANCELLED` | `self`, `customer` |

Tests should verify the state matrix instead of checking only a single response:

```java
@Test
void pendingOrderExposesCancelAndPayment() throws Exception {
    String json = getOrderJson("PENDING");

    assertThat(discoverer.findLinkWithRel("cancel", json)).isPresent();
    assertThat(discoverer.findLinkWithRel("payment", json)).isPresent();
    assertThat(discoverer.findLinkWithRel("receipt", json)).isEmpty();
}

@Test
void paidOrderExposesReceiptInsteadOfPayment() throws Exception {
    String json = getOrderJson("PAID");

    assertThat(discoverer.findLinkWithRel("receipt", json)).isPresent();
    assertThat(discoverer.findLinkWithRel("payment", json)).isEmpty();
    assertThat(discoverer.findLinkWithRel("cancel", json)).isEmpty();
}
```

`getOrderJson(...)` is a test helper that calls the endpoint after the fixture puts the order into the corresponding state. In integration tests, change state through valid service/repository fixtures rather than editing the JSON response directly.

These tests protect the state transition contract: clients know which operations are advertised at each point in time. Endpoints must still validate state when receiving a request, because state can change between the moment a client reads the link and the moment it sends the request.

## 13. Testing relations and authorization

If the API only advertises the `approve` link to users with approval permissions, test both contexts:

- Authorized user: the `approve` link appears when state permits.
- Unauthorized user: the `approve` link does not appear if that is the API's publishing policy.

An example test with Spring Security can use `@WithMockUser`:

```java
@Test
@WithMockUser(authorities = "ORDER_APPROVE")
void approverSeesApproveLink() throws Exception {
    mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.approve.href").exists());
}

@Test
@WithMockUser(authorities = "ORDER_READ")
void readerDoesNotSeeApproveLink() throws Exception {
    mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.approve").doesNotExist());
}
```

These examples assume method security and fixtures are configured so links are added based on authority. Never treat hiding a link as the sole security measure; the `approve` endpoint must still authenticate and authorize when called directly.

## 14. Testing media types and content negotiation

A relation serialized with the right structure but returned with the wrong media type can still cause clients to choose the wrong parser. Therefore, test both `Accept` and `Content-Type`:

```java
mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists());
```

If the API supports multiple media types, write separate tests for each type and use `LinkDiscoverers.getRequiredLinkDiscovererFor(mediaType)` to select the right parser. Do not use a HAL discoverer to parse UBER or Collection+JSON representations.

When a client sends `Accept: application/json`, Spring Boot may configure HAL as the default JSON format. This behavior depends on the `spring.hateoas.use-hal-as-default-json-media-type` setting; tests should use an explicit media type if the contract requires HAL.

## 15. Testing link documentation with Spring REST Docs

Spring REST Docs can validate links in a response and generate a `links.adoc` snippet. By default, `links(...)` operates in strict mode:

- Response contains an undocumented relation: the test fails.
- Descriptor is required but the relation is missing from the response: the test fails.
- `.optional()` descriptor allows the relation to be absent.
- `.ignored()` descriptor excludes the relation from the snippet without failing the test because of that link.
- `relaxedLinks(...)` allows the response to contain additional undocumented relations.

For example:

```java
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.linkWithRel;
import static org.springframework.restdocs.hypermedia.HypermediaDocumentation.links;
import static org.springframework.restdocs.mockmvc.MockMvcRestDocumentation.document;

mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andDo(document("orders/get-order",
                links(
                        linkWithRel("self").description("Current order"),
                        linkWithRel("customer").description("Related customer"),
                        linkWithRel("cancel").description("Cancellation request").optional()
                )));
```

If a link has a `title`, REST Docs can use the title as the description when the descriptor omits one. If neither is present, the snippet cannot produce a valid description.

Strict mode is very useful for catching new relations that have not yet been documented. Use `relaxedLinks(...)` when a test intentionally documents only a subset of links; do not use relaxed mode across all endpoints if you want documentation to serve as a contract check.

## 16. Testing LinkDiscoverer across multiple hypermedia formats

`LinkDiscoverers` is a registry that selects a `LinkDiscoverer` based on media type. An API may support HAL, HAL-FORMS, or other formats; tests should choose the corresponding parser:

```java
LinkDiscoverer hal = linkDiscoverers
        .getRequiredLinkDiscovererFor(MediaTypes.HAL_JSON);

LinkDiscoverer halForms = linkDiscoverers
        .getRequiredLinkDiscovererFor(MediaTypes.HAL_FORMS_JSON);

Link self = hal.findRequiredLinkWithRel("self", halJson);
Link cancel = halForms.findRequiredLinkWithRel("self", halFormsJson);
```

HAL-FORMS extends HAL and can be identified by its own media type. If a test only needs `_links`, the HAL discoverer may suffice; if it needs to inspect templates or links within a HAL-FORMS representation, choose a discoverer supporting that media type.

If a media type has no registered discoverer, `getRequiredLinkDiscovererFor(...)` will throw an error. Check your configuration and dependencies rather than silently falling back to a parser for another format.

## 17. Structuring tests to avoid implementation coupling

A resilient relation test should verify what clients are allowed to rely on:

- The relation has the right semantics and a stable name.
- The link appears in the right state and authorization context.
- `href` is a valid URI pointing to the right resource or action.
- Important metadata such as `type`, `title`, `hreflang`, and `templated` have the right values if required by the contract.
- The response media type matches the parser.

Avoid asserting details that are not part of the contract:

- Specific local hosts/ports if they are not a public requirement.
- Property ordering inside JSON.
- Link ordering inside `_links` if clients do not depend on order.
- Object vs. array representation for a single relation if the API does not fix a serialization policy.
- Internal controller/method names.

If a route changes while the relation retains its semantics, the test should only need to check that the new href meets the contract. If a route is part of a canonical URL contract, create a separate test for the canonical URL instead of tying every relation test to a specific host.

## 18. Recommended relation test matrix

For a business resource with multiple states, you can build a matrix:

| Category | Scenario | Key assertion |
|---|---|---|
| Structure | Valid HAL response | Has `_links`, right `Content-Type`. |
| Required relations | `self`, `customer` | Relation exists and href is right. |
| Conditional relations | `cancel` when `PENDING` | Present in allowed state, absent in other states. |
| Cardinality | Multiple `alternate` links | `findLinksWithRel` returns exact link count. |
| CURIE | `acme:refund` | CURIE and compacted relation are published. |
| URI template | `search` | `templated=true`, href contains template variables. |
| Metadata | `help` | `type`, `title`, `hreflang` are right. |
| Authorization | Authorized/unauthorized user | Links reflect publishing policy. |
| Embedded | Links inside embedded items | Recursive discoverer or per-item parsing. |
| Documentation | New relation appears | REST Docs strict test requires description. |
| Content negotiation | HAL/HAL-FORMS | Matching parser and media type. |

You do not need a separate test method for every row if scenarios can be grouped with parameterized tests. What matters is that the matrix clearly captures the states and relations clients depend on.

## 19. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Checking only href without checking relation | URL is right, but semantics may be wrong. | Locate the link by relation and verify its href. |
| Hardcoding host/port in every test | Tests break across environments. | Assert the path or required URI contract. |
| Using `findRequiredLinkWithRel` for optional links | Test fails in valid states without the link. | Use `findLinkWithRel` and assert `Optional`. |
| Using `findLinkWithRel` to check cardinality | Misses duplicate links for a relation. | Use `findLinksWithRel` and assert count. |
| Assuming a single link is always an object | Test breaks if serializer uses an array. | Use `LinkDiscoverer` or test serialization policy separately. |
| Not testing state transitions | Stale links may appear after state changes. | Test the state matrix. |
| Using the wrong LinkDiscoverer | Fails to find links despite a valid response. | Select discoverer by `Content-Type`. |
| Ignoring links in embedded resources | Test confuses root links with item links. | Use `inspectEmbeddeds()` or parse each item. |
| Using REST Docs relaxed mode for all tests | New relations may go undocumented. | Use strict `links()` for core contracts. |
| Treating hidden links as authorization | Endpoint can still be called directly. | Enforce authorization at the endpoint. |

## 20. Relation testing workflow

1. Determine the media type and fetch the actual HTTP response with MockMvc or WebTestClient.
2. Assert the status code and `Content-Type`.
3. Select the `LinkDiscoverer` matching the media type.
4. Locate required relations using `findRequiredLinkWithRel(...)`.
5. Locate optional relations using `findLinkWithRel(...)` and assert `Optional`.
6. Use `findLinksWithRel(...)` when a relation can have multiple links.
7. Verify hrefs, URI templates, and metadata against the contract.
8. Repeat tests across different business states and access permissions.
9. Check links in embedded resources if the response includes `_embedded`.
10. Use Spring REST Docs strict snippets to catch undocumented relations.
11. Avoid coupling tests to hosts, JSON ordering, or internal implementation details not in the contract.

Testing relations verifies that the API advertises the right navigation capabilities at the right time. When tests verify semantics, state, hrefs, and media types rather than just comparing raw URL strings, the hypermedia contract can evolve routes or serialization while keeping clients compatible.

## References

- [Spring HATEOAS – LinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [Spring HATEOAS – LinkDiscoverers API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverers.html)
- [Spring HATEOAS – HalLinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalLinkDiscoverer.html)
- [Spring HATEOAS – Links API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Links.html)
- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring REST Docs – Hypermedia](https://docs.spring.io/spring-restdocs/reference/documenting-your-api/hypermedia.html)
