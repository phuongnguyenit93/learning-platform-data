# Testing Client Traversal

Client traversal is the process where a client starts from a root URI, reads hypermedia links in responses, and follows relations sequentially to reach the required resource. With Spring HATEOAS, `Traverson` supports this workflow on the client side: it sends requests, discovers links by relation, expands URI templates, and converts the final representation into an object or a JSONPath value.

Testing client traversal should verify that the client actually follows the links provided by the server. A good test verifies request ordering, discovered relations, expanded query parameters, sent `Accept` headers, and properly parsed final data. `MockRestServiceServer` can simulate each HTTP response to test Traverson without starting a server; integration tests against a real server additionally verify the path through controllers, serializers, and hypermedia configuration.

## 1. How Does Client Traversal Differ from Calling URLs Directly?

A client that calls URLs directly typically knows the endpoint structure in advance:

```java
String url = baseUrl + "/orders/" + orderId + "/payments";
```

This makes the client dependent on the server's paths, parameter names, and routing rules. If the server moves payments to another service or route, the client must be updated.

Client traversal starts from the API root and uses relations:

```text
GET /api
  └── rel="orders" → GET orders link
        └── embedded order self link → GET order
              └── rel="payments" → GET payments link
```

The client only needs to know the relations it understands and the media type it supports. Concrete targets are obtained from the `href` in each response. Therefore, tests should catch the client if it constructs URLs manually or ignores relations published by the server.

## 2. Testing Components

Spring HATEOAS provides several useful APIs for client traversal:

| Component | Role in client |
| --- | --- |
| `Traverson` | Starts from the root URI and configures the media type to send in `Accept` |
| `follow(...)` | Selects a relation or JSONPath pointing to the link for the next step |
| `Hop` | Customizes a single traversal step, such as per-hop query parameters or headers |
| `withTemplateParameters(...)` | Provides values to expand URI templates |
| `toObject(...)` | Executes the traversal and converts the final response into an object or JSONPath value |
| `LinkDiscoverer` | Finds links by relation in a hypermedia representation |
| `MockRestServiceServer` | Mocks HTTP responses and verifies requests sent by Traverson |

`Traverson` resides in the `org.springframework.hateoas.client` package. Client APIs were separated from server APIs starting in Spring HATEOAS 1.0; when writing imports, use the `client` package for `Traverson`, `Hop`, and `LinkDiscoverer`.

## 3. Basic Traverson Configuration

Create a `Traverson` with a root URI and the media type to exchange:

```java
import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://api.example.test/api/"),
        MediaTypes.HAL_JSON);
```

`MediaTypes.HAL_JSON` requests the client to exchange HAL JSON representations. Traverson uses this media type as the `Accept` header when sending requests. If the API uses another media type, configure the corresponding media type and ensure the client has message converters/link discoverers that support it.

A simple traversal following the `orders` relation:

```java
String label = traverson.follow("orders")
        .toObject("$.label");
```

Traverson calls the root URI, locates the link with the `orders` relation, sends a request to that link's `href`, and then evaluates the JSONPath `$.label` on the final representation. The string `orders` is a relation published by the API, not a path name inferred by the client.

## 4. Testing LinkDiscoverer Independently

Before testing the entire HTTP chain, you can check whether the client can read relations from a HAL representation. `HalLinkDiscoverer` searches for links according to the `_links` structure:

```java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

import static org.assertj.core.api.Assertions.assertThat;

class HalLinkDiscovererTest {

    private final LinkDiscoverer discoverer = new HalLinkDiscoverer();

    @Test
    void discoversTemplatedOrdersLink() {
        String representation = """
                {
                  "_links": {
                    "orders": {
                      "href": "https://api.example.test/orders{?status}",
                      "templated": true
                    }
                  }
                }
                """;

        Link link = discoverer.findLinkWithRel("orders", representation).orElseThrow();

        assertThat(link.isTemplated()).isTrue();
        assertThat(link.getVariableNames()).containsExactly("status");
        assertThat(link.getHref()).contains("/orders");
    }
}
```

This test only checks link lookup in an existing representation. It does not send HTTP requests and does not verify that Traverson expands templates or follows links properly. Use it for simple parsing/contract errors, then test traversal at the HTTP level.

If a relation may be absent, use `findLinkWithRel(...)` to get an `Optional<Link>` and test the missing-link case. `findRequiredLinkWithRel(...)` is appropriate when the relation is mandatory in the contract of the representation under test.

## 5. Testing Traversal with MockRestServiceServer

`MockRestServiceServer` binds to a `RestTemplate`, allowing you to declare expected requests and corresponding responses. You can pass that `RestTemplate` to Traverson via `setRestOperations(...)`.

Example of testing a multi-step flow:

1. Call the API root.
2. Follow the `orders` relation and expand the variable `status=PAID`.
3. From the collection, follow the `self` link of the first element.
4. From the order, follow the `payments` relation.
5. Read `currency` from the final payments response.

```java
import java.net.URI;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class OrderTraversalClientTest {

    private static final URI API_ROOT =
            URI.create("https://api.example.test/api/");

    @Test
    void followsRelationsFromRootToPayments() {
        RestTemplate restTemplate = new RestTemplate(
                Traverson.getDefaultMessageConverters(MediaTypes.HAL_JSON));

        MockRestServiceServer server = MockRestServiceServer
                .bindTo(restTemplate)
                .build();

        server.expect(requestTo(API_ROOT.toString()))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", MediaTypes.HAL_JSON_VALUE))
                .andRespond(withSuccess("""
                        {
                          "_links": {
                            "orders": {
                              "href": "https://api.example.test/orders{?status}",
                              "templated": true
                            }
                          }
                        }
                        """, MediaTypes.HAL_JSON));

        server.expect(requestTo(
                        "https://api.example.test/orders?status=PAID"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess("""
                        {
                          "_embedded": {
                            "orders": [
                              {
                                "id": "ORD-42",
                                "_links": {
                                  "self": {
                                    "href": "https://api.example.test/orders/ORD-42"
                                  }
                                }
                              }
                            ]
                          }
                        }
                        """, MediaTypes.HAL_JSON));

        server.expect(requestTo("https://api.example.test/orders/ORD-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess("""
                        {
                          "id": "ORD-42",
                          "_links": {
                            "payments": {
                              "href": "https://api.example.test/orders/ORD-42/payments"
                            }
                          }
                        }
                        """, MediaTypes.HAL_JSON));

        server.expect(requestTo(
                        "https://api.example.test/orders/ORD-42/payments"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess("""
                        {
                          "currency": "VND",
                          "amount": 250000
                        }
                        """, MediaTypes.HAL_JSON));

        Traverson traverson = new Traverson(API_ROOT, MediaTypes.HAL_JSON)
                .setRestOperations(restTemplate);

        String currency = traverson.follow("orders")
                .withTemplateParameters(Map.of("status", "PAID"))
                .follow("$._embedded.orders[0]._links.self.href")
                .follow("payments")
                .toObject("$.currency");

        assertThat(currency).isEqualTo("VND");
        server.verify();
    }
}
```

`Traverson.getDefaultMessageConverters(MediaTypes.HAL_JSON)` provides default converters for the HAL JSON media type. `setRestOperations(...)` enables using the `RestTemplate` bound to the mock server. Expectations are declared in exact traversal order, so `server.verify()` also confirms the client sent all expected requests.

`MockRestServiceServer` replaces `RestTemplate`'s request factory to inspect requests and return mock responses in-process. It does not simulate sockets, TLS, DNS, or transport-layer network failures. If you need to test more realistic network conditions, consider a mock web server such as MockWebServer or WireMock.

The example uses Java text blocks and `Map.of(...)`, suitable for Java 15 and above. If your project uses an older Java version, replace text blocks with regular strings and `Map.of` with a mutable map.

## 6. Testing URI Template Query Parameters

The API root often publishes a templated link instead of a complete URL:

```json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/orders{?status,page,size}",
      "templated": true
    }
  }
}
```

The client provides values during traversal:

```java
String result = traverson.follow("search")
        .withTemplateParameters(Map.of(
                "status", "PAID",
                "page", 0,
                "size", 20))
        .toObject("$.label");
```

When testing, declare the expected request as the expanded URI, such as `/orders?status=PAID&page=0&size=20`. Do not assert query parameter ordering unless the contract requires that specific order; a URI can represent the same parameter set in different orders. If using `requestTo(...)` with an exact string, choose deterministic expansion and encoding or use a custom request matcher to inspect the path and query parameter set.

Make sure variable names in the map match the URI template variables published by the server. If the client sends the wrong name or omits a required value, the request may fail to expand as expected or the server may return an error. Tests should cover valid parameters, missing parameters, and values containing characters that require URL encoding.

## 7. Customizing Individual Hops with Hop

`withTemplateParameters(...)` applies a parameter map to the traversal. When each step needs different parameters or headers, use `Hop` to customize a specific relation:

```java
import static org.springframework.hateoas.client.Hop.rel;

String label = traverson
        .follow(rel("orders").withParameter("projection", "summary"))
        .toObject("$.label");
```

Multiple parameters can be attached to the same hop:

```java
String result = traverson.follow(rel("orders")
        .withParameter("status", "PAID")
        .withParameter("projection", "summary"))
        .toObject("$.label");
```

`Hop` prevents applying a single parameter map to every URI template across the entire traversal. Use it when individual relations have different variables or when you need per-step control over request headers.

## 8. Testing Headers and Authentication Per Step

Traverson lets you attach headers to a traversal using `withHeaders(...)`. `Hop` also supports per-step headers via `header(...)` or `withHeaders(...)`:

```java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(accessToken);

String label = traverson.follow("orders")
        .withHeaders(headers)
        .toObject("$.label");
```

If the API requires a header for a specific hop:

```java
String label = traverson.follow(rel("orders")
        .header("X-Tenant", "tenant-42"))
        .toObject("$.label");
```

In tests with `MockRestServiceServer`, use `.andExpect(header(...))` to verify that headers are sent on the right request. Never put real tokens in test fixtures or logs; use dummy tokens dedicated to tests.

If a token is issued only for one host, validate every server-published `href` before sending credentials. A client must not forward a bearer token to an untrusted host simply because a representation contains a link pointing there.

## 9. Using JSONPath to Select Links in Embedded Resources

Not every traversal step has a direct relation at the root level. For HAL collections, each item usually lives inside `_embedded`; the client can use JSONPath to pick an element's `self` link:

```java
record OrderView(String id, String status) {
}

EntityModel<OrderView> order = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(new ParameterizedTypeReference<EntityModel<OrderView>>() {});
```

This example requires the imports:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;
```

`follow("orders")` finds the `orders` relation; the next step uses JSONPath to extract the `self` URL of the first item; `toObject(...)` converts the final representation into `EntityModel<OrderView>`. Use `ParameterizedTypeReference` when you need to preserve generic type information that `Class<T>` cannot express.

If the collection is empty, JSONPath pointing to element `[0]` will find no link. Tests should prepare appropriate fixtures or test the empty-collection branch separately. Do not treat the first element's position as a stable business identifier; when selecting a specific item, filter by data or a relation with clear semantics.

## 10. Testing Missing Relations and Empty Collections

A traversal can fail if a response does not contain the relation requested by the client. You can check the representation beforehand with `LinkDiscoverer`:

```java
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

LinkDiscoverer discoverer = new HalLinkDiscoverer();

assertThat(discoverer.findLinkWithRel("payments", representation))
        .isEmpty();
```

In a standalone test, `representation` is the HAL JSON string of the response under test, and `assertThat` must be imported from AssertJ.

Tests should distinguish two cases:

- The relation is absent because the action is unavailable or the resource has no such relationship.
- The relation is mandatory according to the contract, but the server accidentally omitted it.

The first case may be valid domain behavior. The second is a contract bug that must be caught. Do not treat every relation as mandatory if it only appears in certain states.

With `Traverson`, missing-relation tests should verify that the client does not send a request to a guessed URL. Rather than relying on a specific exception type that might vary across versions, explicitly check for the relation before traversing or assert that no unexpected request is issued.

## 11. Testing Traversal Against a Real Server

`MockRestServiceServer` tests the client independently of the server. To verify controllers, hypermedia converters, and the client together in a Spring Boot application, you can start the application on a random port:

```java
import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderTraversalIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void traversesApplicationLinks() {
        URI root = URI.create("http://localhost:" + port + "/api/");

        Traverson traverson = new Traverson(root, MediaTypes.HAL_JSON);

        String name = traverson.follow("orders")
                .follow("$._embedded.orders[0]._links.self.href")
                .toObject("$.customerName");

        assertThat(name).isNotBlank();
    }
}
```

This test sends real HTTP requests to the application, verifying both the links actually generated by controllers and the client's ability to follow them. Test data must be seeded beforehand so the API root, collection, and items expose the corresponding relations. If the application requires authentication, configure test security and pass headers via `withHeaders(...)`.

`RANDOM_PORT` avoids port conflicts during parallel runs. Do not hardcode `localhost:8080` since the actual port is assigned by the test server via `@LocalServerPort`.

## 12. Distinguishing Client Tests from Server Tests

The two test groups serve different goals:

| Test type | Component verified | Example |
| --- | --- | --- |
| `LinkDiscoverer` unit test | How the client reads relations from payloads | Is `orders` found inside `_links`? |
| Traverson + `MockRestServiceServer` | Traversal logic and requests sent by the client | Does it follow the right link, expand templates, and send headers? |
| `MockMvc` | Controllers and server responses in Spring MVC | Does the server generate `_links` and `_embedded` properly? |
| Traverson + `RANDOM_PORT` | Client navigating the running API | Can the client go from root to the final resource over real HTTP? |

Do not use `MockMvc` as if it were an HTTP transport for `Traverson`: Traverson uses `RestOperations` to send HTTP requests. To test Traverson, use a mocked `RestOperations`/`MockRestServiceServer` or a running HTTP server. Use MockMvc separately to test the server side.

## 13. Testing Pagination Traversal

Clients typically navigate paginated collections using the `next` link rather than incrementing `page` manually:

```java
String nextPageLabel = traverson.follow("orders")
        .follow("next")
        .toObject("$.label");
```

Tests should provide an initial response containing a `next` link, a subsequent response containing the next page's data, and verify that the client sends requests to the exact `href`. When the final page lacks `next`, the client must stop instead of constructing a next-page URL manually.

If you need to collect all pages, write a loop driven by the presence of the `next` relation. Each iteration reads the new response and discovers the next link from it. Avoid computing `page + 1` in the client because pagination mechanisms may change to cursors or tokens.

## 14. Testing Error Responses and Bounded Retries

A traversal can encounter HTTP errors at any hop: `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `429 Too Many Requests`, or server errors. Client tests should specify the expected behavior for each error category.

- For `401`, the client may need to refresh credentials via its configured authentication mechanism.
- For `403`, the client should not keep retrying the same action with insufficient credentials.
- For `404`, the resource or link may have become stale; the client should return to the parent resource or re-discover state.
- For `429` or transient errors, respect `Retry-After` if present and apply bounded backoff.
- For `5xx` errors, only retry appropriate operations; do not automatically repeat commands with side effects without idempotency.

In `MockRestServiceServer`, you can configure error responses with `withStatus(...)` to test client exception/error handling. Do not write tests that merely assert an exception is thrown; verify that the client does not continue a broken traversal or issue unsafe repeat requests.

## 15. Validating URLs and Security When Following Links

Hypermedia keeps clients independent of routes, but that does not mean a client should trust every URI in a response. If an API might return links to different hosts, the client needs a policy allowing hosts/schemes before sending credentials or sensitive data.

Checks to verify:

- Only allow permitted schemes, typically HTTPS in production.
- Validate target hosts against an allow-list when credentials are sent automatically.
- Do not forward bearer tokens or cookies to untrusted origins.
- Limit hop count and request duration to avoid loops or runaway traversals.
- Never write access tokens, personal data, or sensitive query values to logs.
- Handle redirects according to the HTTP client's security policy.

Client traversal still needs timeouts, connection pools, and retry limits just like any other HTTP client. Do not let a cyclic link or a slow server hang the entire processing thread.

## 16. Common Mistakes

**Hardcoding paths instead of following relations:** tests continue passing even if the hypermedia contract breaks. Use relations from responses as the starting point for each step.

**Forgetting to configure the media type:** the client sends the wrong `Accept` header or lacks HAL converters. Initialize Traverson with the proper media type and converters.

**Using MockMvc as Traverson's HTTP transport:** the two tools operate at different layers. Use `MockRestServiceServer` or a real server for Traverson.

**Failing to declare all expected requests:** tests can miss extra or out-of-order requests. Use `MockRestServiceServer` and call `verify()`.

**Assuming query parameters always have a fixed order:** the same parameter set can be serialized in different orders. Assert query values rather than overly rigid URI strings.

**Using JSONPath to item `[0]` without fixtures:** empty collections cause the traversal to fail. Seed test data or test the empty branch separately.

**Failing to distinguish optional from required relations:** an absent link may be a valid state. Document relation semantics clearly in the contract.

**Following cross-host links and sending credentials:** can leak tokens. Verify origins before attaching authentication headers.

**Constructing the `next` link manually:** couples the client to pagination mechanics. Follow the `next` relation returned by the server and stop when it is absent.

## 17. Client Traversal Testing Checklist

- Initialize `Traverson` with the API root and proper media type.
- Verify that the `Accept` header is sent on every request.
- Use relations to discover links, not URLs constructed from internal paths.
- Test URI templates with realistic values and encoding.
- Use `Hop` when individual steps need separate parameters or headers.
- Test multi-hop traversals, including links inside `_embedded`.
- Use `LinkDiscoverer` to verify required and optional relations.
- Bind `MockRestServiceServer` to `RestTemplate` and configure HAL converters.
- Declare requests in exact order and call `server.verify()`.
- Test pagination via `next` and the final-page case.
- Test authentication errors, authorization errors, missing resources, and transient failures.
- Verify origins before forwarding credentials to cross-host links.
- Include at least one integration test against a real server when verifying the full HTTP flow.

Testing client traversal confirms that the client uses the hypermedia contract as a navigation map provided by the server. By combining `LinkDiscoverer`, `Traverson`, `MockRestServiceServer`, and integration tests on a random port, a development team can catch errors in relations, URI templates, hop ordering, media types, and security before clients become coupled to concrete endpoints.

## References

- [Spring HATEOAS Reference – Client-side support / Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Spring HATEOAS API – Traverson](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS API – Traverson.TraversalBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.TraversalBuilder.html)
- [Spring HATEOAS API – LinkDiscoverer](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [Spring HATEOAS API – Hop](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Hop.html)
- [Spring Framework Reference – MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html)
