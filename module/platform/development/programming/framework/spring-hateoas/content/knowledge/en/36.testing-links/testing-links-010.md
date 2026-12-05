# Golden response tests for Spring HATEOAS

An API with hypermedia returns more than data. A representation also includes link relations, URIs, embedded resources, pagination metadata, and sometimes affordances. When a serializer or assembler change accidentally drops the **self** link, alters a relation, or changes the HAL structure, service unit tests can still pass while real clients break.

A **golden response test** checks the complete HTTP representation by comparing the current response against an approved reference response. With Spring HATEOAS, this approach catches unintended changes in HAL JSON while preserving the contract clients depend on.

This lesson builds a golden response test for the **GET /orders/{id}** endpoint using MockMvc and JSONAssert, then extends it to collections, pagination, link relations, content negotiation, and permission-dependent responses.

## 1. What is a golden response test?

A golden response test is also known as a snapshot test or approval test. The test stores a sample response verified to be correct. On each run, the application produces a fresh response and compares it against the reference fixture.

Example reference response for an order:

~~~json
{
  "id": 42,
  "status": "PAID",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test:8443/orders/42"
    },
    "customer": {
      "href": "https://api.example.test:8443/customers/7"
    }
  }
}
~~~

The golden test checks whether the current response has the same structure and contract values as the fixture. If an assembler accidentally omits the customer link, changes the self relation, alters the data type of total, or adds an unexpected field, the test reports a difference.

Golden response tests are well suited for protecting serialization contracts. They do not replace business-logic unit tests, authorization tests, or individual link-relation tests. Combine testing levels so you both detect response-wide regressions and pinpoint the exact cause when a failure occurs.

## 2. Why does hypermedia need golden response tests?

A HATEOAS response has many parts that clients may rely on:

- Data fields such as id, status, and total.
- Link relations such as self, next, search, and customer.
- Target URIs inside the href property.
- The _embedded structure of collections.
- Pagination metadata inside page.
- Affordance or template metadata when supported by the media type.

A seemingly minor change can break clients. For example:

| Unintended change | Impact on clients |
|---|---|
| Removing the self link | Clients lose the canonical URI to revisit the resource |
| Changing relation customer to client | Clients cannot find the link under the old relation |
| Changing href from /customers/7 to an internal URI | Clients cannot reach the resource |
| Changing _embedded.orders to _embedded.orderList | Clients cannot locate the collection |
| Dropping the next link | Clients cannot continue paging |
| Renaming page.totalElements to another field | Clients lose pagination metadata |
| Serializing monetary amounts as strings | Clients may fail to parse the old numeric type |

Golden response tests protect the entire representation. Focused tests remain essential to express key requirements clearly, such as ensuring the self link points to the exact item or next preserves filters.

## 3. Where should golden fixtures be stored?

Store reference responses in test resources, separate from production source code.

A common layout:

~~~text
src/
└── test/
    ├── java/
    │   └── com/example/orders/
    │       └── OrderControllerGoldenTest.java
    └── resources/
        └── golden/
            └── orders/
                ├── order-42.hal.json
                ├── orders-page-0.hal.json
                └── orders-empty.hal.json
~~~

Fixture names should reflect the endpoint and scenario. For example, **order-42.hal.json** describes a single order detail response; **orders-page-0.hal.json** describes the first page; **orders-empty.hal.json** describes an empty search result.

Do not store fixtures in production resource directories. Fixtures are test data and should be managed alongside tests so reviewers can clearly see contract changes in pull requests.

For responses that vary by role or media type, create separate fixtures whose names reflect the condition:

~~~text
golden/
├── orders/
│   ├── order-42-anonymous.hal.json
│   ├── order-42-customer.hal.json
│   └── order-42-admin.hal.json
└── forms/
    └── order-search.hal-forms.json
~~~

Only create multiple fixtures when responses genuinely have different contracts. Do not duplicate fixtures for cases that only differ in data without contract significance.

## 4. Preparing deterministic test data

Golden tests are only trustworthy when inputs are reproducible. Avoid letting responses depend on random data or the current wall-clock time.

An order fixture should use fixed data:

~~~java
Order order = new Order(
    42L,
    OrderStatus.PAID,
    new BigDecimal("1250000"),
    Instant.parse("2026-01-15T08:30:00Z"),
    new Customer(7L, "Nguyen Van An")
);
~~~

Values such as IDs, status, amounts, and timestamps must be controlled. If a service generates timestamps using the current clock, inject a Clock and supply Clock.fixed(...) in tests.

Example:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T08:30:00Z"),
    ZoneOffset.UTC
);
~~~

With mocked repositories or services, configure them to return the exact same objects on every run. With integration tests using a test database, seed fixture data via scripts or factories with fixed values.

Avoid including in golden responses:

- Random UUIDs generated anew on every test run.
- Timestamps taken from Instant.now().
- Request IDs or trace IDs that change per run.
- Data depending on unspecified ordering.
- Random host or port values when links are serialized as absolute URIs.

If a varying field is part of the contract and needs verification, make it deterministic through a clock, fixture, or test configuration instead of ignoring that field.

## 5. Stabilizing host, scheme, and port in links

Spring HATEOAS can generate absolute links from the current HTTP request. Consequently, responses may contain host, scheme, and port.

If tests run across different environments, links may vary:

~~~text
http://localhost/orders/42
https://test-host/orders/42
https://api.example.test:8443/orders/42
~~~

If href is part of the contract, fix the request context to produce consistent URIs. With MockMvc, you can use a request post-processor:

~~~java
MockHttpServletRequestBuilder request = get("/orders/42")
    .with(servletRequest -> {
        servletRequest.setScheme("https");
        servletRequest.setServerName("api.example.test");
        servletRequest.setServerPort(8443);
        return servletRequest;
    })
    .accept(MediaTypes.HAL_JSON);
~~~

Then the fixture can use the standard host:

~~~text
https://api.example.test:8443/orders/42
~~~

If the API contract intentionally uses relative URIs, the fixture should contain relative URIs and tests should configure link generation accordingly. Do not normalize away or ignore all hrefs just to make tests pass, because then the golden test stops protecting links.

In environments with a reverse proxy, forwarded headers can affect generated URIs. Write dedicated tests verifying the external scheme, host, and prefix that clients actually observe.

## 6. Creating a golden fixture for a HAL response

Example file **src/test/resources/golden/orders/order-42.hal.json**:

~~~json
{
  "id": 42,
  "status": "PAID",
  "total": 1250000,
  "createdAt": "2026-01-15T08:30:00Z",
  "_links": {
    "self": {
      "href": "https://api.example.test:8443/orders/42"
    },
    "customer": {
      "href": "https://api.example.test:8443/customers/7"
    }
  }
}
~~~

Fixtures should contain only public representation fields. Do not include internal data such as entity versions, unpublished database keys, or debug details in fixtures.

The fixture's JSON structure must match the media type returned by the endpoint. If the endpoint returns HAL JSON, the test must send **Accept: application/hal+json** and assert a HAL-compatible content type.

## 7. Comparing JSON with JSONAssert

Do not compare JSON responses using plain string equality:

~~~java
assertThat(actual).isEqualTo(expected);
~~~

String comparison is sensitive to whitespace, line breaks, and JSON field order. Two JSON objects can be structurally equivalent while having different key ordering.

JSONAssert compares JSON structure. With **JSONCompareMode.STRICT**, tests require fields to match, disallow extra fields, and preserve array element order; JSON object key order is not a deciding factor.

Example:

~~~java
JSONAssert.assertEquals(
    expectedJson,
    actualJson,
    JSONCompareMode.STRICT
);
~~~

Strict mode is appropriate when a fixture represents the complete response contract. If one part of a response is allowed to be extensible, use a custom comparator or focused assertions for that specific field instead of switching the entire test to an overly permissive mode.

## 8. Writing a golden response test with MockMvc

MockMvc runs requests through the Spring MVC pipeline inside the test environment. It can verify controllers, assemblers, message converters, and content negotiation without opening a real HTTP port.

Example test:

~~~java
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.io.InputStream;
import java.math.BigDecimal;
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.skyscreamer.jsonassert.JSONAssert;
import org.skyscreamer.jsonassert.JSONCompareMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.core.io.ClassPathResource;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.util.StreamUtils;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerGoldenTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsGoldenHalRepresentationForOrder42() throws Exception {
        when(orderService.getById(42L)).thenReturn(orderFixture());

        MvcResult result = mockMvc.perform(
                get("/orders/42")
                    .with(request -> {
                        request.setScheme("https");
                        request.setServerName("api.example.test");
                        request.setServerPort(8443);
                        return request;
                    })
                    .accept(MediaTypes.HAL_JSON)
            )
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON
            ))
            .andReturn();

        String actualJson = result.getResponse()
            .getContentAsString(UTF_8);

        ClassPathResource fixture = new ClassPathResource(
            "golden/orders/order-42.hal.json"
        );

        String expectedJson;
        try (InputStream input = fixture.getInputStream()) {
            expectedJson = StreamUtils.copyToString(input, UTF_8);
        }

        JSONAssert.assertEquals(
            expectedJson,
            actualJson,
            JSONCompareMode.STRICT
        );
    }

    private Order orderFixture() {
        return new Order(
            42L,
            OrderStatus.PAID,
            new BigDecimal("1250000"),
            Instant.parse("2026-01-15T08:30:00Z"),
            new Customer(7L, "Nguyen Van An")
        );
    }
}
~~~

In a slice test, register the controller, assembler, and related dependencies via test configuration. If the goal is to also verify Spring Boot auto-configuration, you can use **@SpringBootTest** combined with **@AutoConfigureMockMvc**.

The golden test above verifies the complete response. When a field or link changes, JSONAssert pinpoints the differing location so reviewers can evaluate whether the change was intentional.

## 9. Combining golden tests with link-relation assertions

Golden fixtures are great for detecting whole-response changes, while dedicated assertions clearly document important hypermedia behavior.

Example:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value("https://api.example.test:8443/orders/42"))
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

Things to verify:

- The self link points to the current resource.
- The customer link relation appears only when the order has a customer.
- The payment link appears only when permitted by the workflow.
- The cancel link does not appear once the order is completed.
- The search link is marked templated: true if href contains a URI template.
- The next link appears only when a next page exists.

These assertions verify semantics. A golden fixture tells you that a response changed, whereas relation assertions explain why that change is invalid.

## 10. Golden tests for collection responses

HAL collections add _embedded and collection-level links. Example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.test:8443/orders/42"
          }
        }
      },
      {
        "id": 43,
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.test:8443/orders/43"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test:8443/orders"
    },
    "search": {
      "href": "https://api.example.test:8443/orders{?status,page,size}",
      "templated": true
    }
  }
}
~~~

Collection golden tests must verify both the _embedded structure and collection-level links. Do not confuse each item's self link with the collection's self link.

If item order is part of the contract, the fixture should maintain that order and compare arrays in strict mode. If order is unspecified, tests can compare by ID or use an appropriate comparator; do not accidentally ignore ordering when the API promises sorted results.

## 11. Golden tests for PagedModel

Paged responses add pagination metadata and navigation links.

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.test:8443/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test:8443/orders?page=0&size=1&sort=id,asc"
    },
    "next": {
      "href": "https://api.example.test:8443/orders?page=1&size=1&sort=id,asc"
    }
  },
  "page": {
    "size": 1,
    "totalElements": 2,
    "totalPages": 2,
    "number": 0
  }
}
~~~

Fixtures must use a fixed dataset so totalElements, totalPages, and the next link do not change across runs.

Key assertions:

~~~java
.andExpect(jsonPath("$.page.number").value(0))
.andExpect(jsonPath("$.page.size").value(1))
.andExpect(jsonPath("$.page.totalElements").value(2))
.andExpect(jsonPath("$._links.next.href").exists());
~~~

For the last page, include a fixture or focused test confirming that next no longer exists. For the first page, check prev behavior according to the API contract. If the endpoint accepts filters and sorting, navigation links must retain those query parameters.

## 12. Golden tests for search templates and affordances

The search link is an important part of the hypermedia contract. Example:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.test:8443/orders{?status,customer,page,size,sort}",
      "templated": true
    }
  }
}
~~~

Tests should verify the relation, URI template, and metadata:

~~~java
mockMvc.perform(
        get("/orders")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.href").exists())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(org.hamcrest.Matchers.containsString("{?status")));
~~~

If the API supports HAL-FORMS, templates may be serialized inside _templates. HAL-FORMS golden fixtures should be kept separate from HAL JSON because their representation structures and media types differ.

Do not merely assert that href contains an arbitrary string. Confirm the important variables clients need to use and verify the link has the right relation.

## 13. Handling dynamic values in golden responses

Some fields can vary by request or environment:

- Absolute URIs containing host and port.
- System-generated timestamps.
- Auto-generated IDs.
- Correlation IDs.
- Data-dependent pagination values.
- Links appearing only for a specific role or tenant.

There are three strategies:

**1. Fix inputs and environment.** This is the preferred choice. Use fixed IDs, a fixed clock, fixed host/port, database fixtures, and deterministic principals.

**2. Normalize only non-contract fields.** If a value is genuinely not part of the contract, you can parse the JSON and replace that value with a placeholder before comparing. Normalize only the specific field; never strip entire _links or href entries.

**3. Use a custom comparator.** When a field must be checked by pattern rather than an exact value, a custom comparator can validate URI format, timestamp syntax, or regex patterns. The comparator must still catch meaningful contract changes.

For example, if a correlation ID is not content published for client consumption, you can exclude that specific field from comparison. However, if href changes from a public host to an internal host, that is a contract bug to catch, not noise to ignore.

## 14. Golden responses by user permissions

Links can change depending on authorization. For example:

- Customers see only self, customer, and payment links.
- Support agents additionally see the refund link.
- Administrators additionally see the audit link.

If responses vary by role, write tests with fixed principals and separate fixtures for each contract to protect.

~~~java
mockMvc.perform(
        get("/orders/42")
            .with(user("support-agent").roles("SUPPORT"))
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.refund.href").exists());
~~~

Tests for customers can assert that the refund link is not published when the contract requires hiding that capability:

~~~java
.andExpect(jsonPath("$._links.refund").doesNotExist());
~~~

Hiding a link does not replace permission checks on the target endpoint. Golden responses only verify the representation returned to a specific principal; dedicated authorization tests are needed to confirm users cannot directly invoke unauthorized actions.

## 15. Golden tests for content negotiation

An endpoint can support multiple media types. Tests must send the right Accept header and assert the response Content-Type.

HAL example:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON
    ));
~~~

If the endpoint supports additional representations, create separate tests for each media type. Do not share a HAL fixture for plain JSON or HAL-FORMS responses.

When a client sends an unsupported media type, tests can verify 406 Not Acceptable according to the application's content negotiation setup.

## 16. When to use golden tests vs. focused tests?

Both test styles serve different purposes:

| Criterion | Golden response | Focused assertion |
|---|---|---|
| Scope | Entire representation | One field, link, or rule |
| Detects added/removed fields | Yes | Only when asserted |
| Detects changed link relations | Yes | Yes if testing that relation |
| Explains assertion intent | Often less specific | Explicit |
| Fixture maintenance | Must update when contract changes | Typically less work |
| Best suited for | Contract regressions, serialization | Specific business and hypermedia rules |

A balanced strategy combines golden tests for representative responses with focused tests for critical conditions. There is no need to snapshot every endpoint and every filter combination; too many fixtures make updates expensive.

## 17. Updating golden fixtures when the contract changes

When a golden test fails, do not blindly copy the new response into the fixture. Determine the cause first:

1. Read the diff to see which field, relation, or href changed.
2. Check whether the change was requested by the task or API design.
3. Confirm whether the change is compatible with existing clients.
4. Update contract documentation and focused tests if semantics changed.
5. Update the fixture only after reviewers approve the change.
6. Re-run tests to confirm the new fixture reflects the approved contract.

Updating a fixture alongside code in the same pull request helps reviewers see HTTP contract changes clearly. Never update a fixture just to turn the build green without understanding why the response changed.

If the new response only differs in timestamps or host because of an unstable test environment, fix data seeding or the request context to make the test deterministic rather than updating the fixture with random values.

## 18. Avoiding overly brittle golden tests

Golden tests can become hard to maintain if they compare details meaningless to clients.

Ways to reduce brittleness:

- Compare JSON structurally rather than as raw strings.
- Keep fixtures small, covering only representative responses.
- Fix the clock, IDs, host, port, and database state.
- Exclude stack traces, debug data, or request IDs from public representations.
- Use custom comparators only for fields that are genuinely dynamic.
- Do not ignore entire _links or _embedded sections.
- Test key relations and URIs separately.
- Preserve array ordering when ordering is part of the contract.
- Separate fixtures by media type and role when responses truly differ.

Avoid using an overly permissive comparison mode for all fixtures. If tests allow arbitrary extra or missing fields, they can miss client-breaking changes.

## 19. Testing errors and responses without links

Golden tests are not limited to success responses. You can store fixtures for errors using Problem Details or your API's custom error format if that structure is a public contract.

Cases worth testing:

| Case | What to verify |
|---|---|
| Item does not exist | Status 404 and accurate error representation |
| Unauthorized | Status 403 or 404 policy, no forbidden links leaked |
| Empty collection | _embedded absent or empty per serializer contract |
| Last page | No next link |
| Unavailable action | No affordance or action link published |
| Unsupported Accept | Status 406 per configuration |

There is no need to create fixtures for every internal technical error. Only golden-test error representations that clients are expected to parse and handle.

## 20. Workflow for building golden response tests

When protecting a Spring HATEOAS contract with golden response tests, follow this sequence:

1. Select a representative endpoint and specific media type.
2. Create deterministic test data.
3. Fix the clock, host, scheme, and port if they affect the response.
4. Call the endpoint through MockMvc with the appropriate Accept header.
5. Verify HTTP status and Content-Type.
6. Read the response body and the JSON fixture from test resources.
7. Compare structure using JSONAssert or JSONUnit.
8. Add focused assertions for critical relations, hrefs, embedded resources, and page metadata.
9. Create separate fixtures by role or media type when contracts differ.
10. Review every fixture diff before accepting changes.
11. Re-run tests to confirm the new representation stays stable across multiple runs.

Golden response tests protect the exact representation clients receive. Combining MockMvc, deterministic JSON fixtures, structural comparison, and link-relation assertions lets this test suite catch unintended changes in Spring HATEOAS data, URIs, and hypermedia controls early.

## References

- [Spring Framework – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS Reference – Hypermedia support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [JSONAssert — JSON comparison library](https://github.com/skyscreamer/JSONassert)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
