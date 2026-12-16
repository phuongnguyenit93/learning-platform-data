# Request Mismatch Due to Method, Path, Query, or Header

In contract testing, an HTTP interaction describes the request a consumer is expected to send and the response a provider needs to return. When the actual request differs from the contract in small details—such as using PATCH instead of PUT, adding a trailing slash to a path, sending a query parameter in repeated form, or changing a header value—tests can fail even when the endpoint still works when called manually.

Request mismatch errors usually start from **a difference between the request described in the contract and the request sent through the HTTP client, framework, or gateway**. To handle this properly, you need to determine whether the test is running on the consumer or provider side, capture the actual request, compare each component, and fix the exact place that builds the request or defines the contract.

This lesson belongs to the **Troubleshooting** chapter in the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on method, path, query, header, encoding, and mismatch reports; how to use Pact JVM and Spring Cloud Contract to produce reproducible requests; how to distinguish a consumer sending the wrong request from a misconfigured provider route/configuration; and how to add tests so the bug does not return.

## 1. Understand request mismatch on each side

Before reading logs, determine which direction the test is verifying.

### 1.1. Consumer test with the Pact mock server

In a consumer test, Pact creates a mock server based on the interactions defined by the consumer. The consumer client sends a request to the mock server. If the request does not match, the mock server cannot find a corresponding interaction and typically returns an error or records an unexpected request.

Example expected contract:

```http
GET /api/products/sku-42?locale=vi
Accept: application/json
```

But the client sends:

```http
GET /api/products/sku-42?locale=vi-VN
Accept: application/json
```

The two requests look similar, but the query value differs. The consumer test must fail because the contract specifies `locale=vi`.

### 1.2. Provider verification

In provider verification, the Pact verifier takes interactions from the Pact and replays requests to the real provider or the provider's test target. The provider does not send requests to a mock server; the verifier sends the request described by the contract. Then the verifier compares the response returned by the provider against the response expectations.

If the provider route does not accept the replayed path/method, the result may be 404/405 or an unexpected response. The report typically shows **a response mismatch after the contract request was sent**. Do not confuse this error with the consumer client sending the wrong request in a consumer test.

### 1.3. Spring Cloud Contract

Spring Cloud Contract generates provider tests from the contract DSL. The generated test sends a request according to the declared method/path/query/headers and checks the response. If the test receives 404/405 or the wrong response, compare the generated request with the Spring controller mapping, context path, servlet filters, and test configuration.

| Test type | Who sends the request? | What a request mismatch usually means |
|---|---|---|
| Pact consumer test | Consumer client sends to the Pact mock server | Consumer request differs from the defined interaction |
| Pact provider verification | Pact verifier sends the request from the Pact to the provider | Provider does not handle the contract request as expected, or target/configuration is wrong |
| Spring Cloud Contract generated test | Generated test sends the request to the provider test context | Provider route/handler or contract test setup does not match |
| Manual curl/Postman | Tester sends the request | Does not prove the client in the test sends the same thing |

Explicitly note the test layer before fixing anything. If you confuse the direction, the team might change the contract to legitimize a consumer bug or modify the client even though the provider mapping is the actual root cause.

## 2. Step-by-step diagnostic workflow

When receiving a mismatch error, use a reproducible workflow:

1. Identify the consumer/provider, interaction description, and test framework.
2. Extract the expected contract request from the Pact/SCC report.
3. Extract the actual request from the mock server, HTTP client log, or provider access log.
4. Compare the **method** first.
5. Compare the **path**, context path, trailing slash, and encoding.
6. Compare **query parameters**, including duplicates, missing, and empty values.
7. Compare **headers**, especially `Content-Type`, `Accept`, `Authorization`, and custom headers.
8. Check whether redirects, proxies, gateways, or base URLs transform the request.
9. Reproduce with a minimal request, then fix the source creating the request or the contract.
10. Re-run the specific interaction and related suite.

| Component | Contract | Actual request | Result |
|---|---|---|---|
| Method | GET | GET | Match |
| Path | /api/products/sku-42 | /api/products/sku-42/ | Possible mismatch |
| Query | locale=vi | locale=vi-VN | Mismatch |
| Accept | application/json | application/json | Match |
| Authorization | Bearer token | Header missing | Mismatch if required by contract |

Do not modify both the contract and the client simultaneously before knowing the exact difference. If you change multiple things at once, the test may turn green while the root cause remains.

## 3. Method: GET, POST, PUT, PATCH, DELETE

The HTTP method is part of request identity. Methods cannot be substituted for one another merely because they share the same path.

| Method | Common semantics | Common errors |
|---|---|---|
| GET | Read a resource | Client sends POST due to a default wrapper |
| POST | Create a resource or execute a command | Client sends PUT while provider only maps POST |
| PUT | Replace a resource per API semantics | Client uses PATCH for partial update |
| PATCH | Partial update | Gateway or mock only supports PUT |
| DELETE | Delete or mark as deleted | Client sends POST with an action path |
| HEAD | Retrieve headers like GET without response body | Test expects GET but client uses HEAD |
| OPTIONS | Discover capabilities / CORS preflight | Browser sends OPTIONS before the actual request |

### 3.1. Reading the method in a mismatch report

If the report says expected GET but received POST, check:

- Annotations on the Spring client: `@GetExchange`, `@PostExchange`, `@GetMapping`, or `@PostMapping`.
- Feign method annotations.
- WebClient method builder.
- `RestTemplate`/`RestClient` calls.
- Whether a wrapper or interceptor overrides the method.
- Whether a redirect from a proxy/gateway changes the method.
- Whether the test fixture calls the intended client method or the wrong endpoint.

Spring HTTP Interface example:

```java
@HttpExchange("/api/products")
interface ProductClient {

    @GetExchange("/{sku}")
    Product getProduct(
        @PathVariable String sku,
        @RequestParam String locale
    );
}
```

If the actual client uses `@PostExchange` due to copying a method by mistake, the Pact mock server will receive POST and fail to match the GET interaction.

### 3.2. Do not swap PUT and PATCH just to make the test green

PUT typically describes replacing a representation; PATCH typically describes a partial change. Changing the method can alter idempotency, validation, auditing, and side effects. Fix it according to the agreed API semantics rather than choosing a method merely because the current provider route happens to accept it.

### 3.3. Checking method changes across proxies/redirects

Certain redirect statuses can cause a client to change the HTTP method or handle the body differently depending on the status and HTTP client. If the initial request is correct but the provider access log shows a different method, check HTTP-to-HTTPS redirects, redirects from an old base path, reverse proxy rewrites, client redirect policies, and HTTP client configuration.

## 4. Path: base path, path variables, and trailing slash

Path mismatches are a common error group in Spring applications.

Contract:

```http
GET /api/v1/orders/ord-100
```

Actual request:

```http
GET /v1/orders/ord-100
```

The cause may be a missing `/api` context path, or a base URL that already includes the prefix while the client appends it again.

### 4.1. Distinguishing base URL, context path, and mapping

An endpoint can be composed from multiple layers:

```text
HTTP request path
  = reverse-proxy prefix
  + servlet context path
  + controller class mapping
  + method mapping
  + path variable
```

Example:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    @GetMapping("/{orderId}")
    OrderDto get(@PathVariable String orderId) {
        // ...
    }
}
```

If Spring Boot also configures `server.servlet.context-path=/platform`, the external path might be `/platform/api/v1/orders/ord-100`. If a proxy strips `/platform` before forwarding, the internal request has a different path. The contract must describe the exact boundary seen by the consumer; the provider test target must reproduce that exact boundary.

### 4.2. Trailing slash

`/orders/ord-100` and `/orders/ord-100/` may be handled similarly or differently by a framework depending on configuration and version. Do not assume Spring always ignores trailing slashes. Pact path matching should be treated as a specific path contract; if multiple forms should be accepted, use an appropriate matcher and verify that the API truly supports both.

If the client adds a trailing slash on its own, decide what the canonical path is and intentionally fix either the client or the provider mapping. Do not use an overly broad regex like `/orders/.+` if it could accept invalid paths.

### 4.3. Path variables and encoding

Suppose an SKU contains slashes, spaces, or Unicode characters. Path variables must be encoded properly. `sku/A` cannot always be treated as a single segment; slashes can split path segments.

Questions to check:

- Does the client encode path variables before assembling the URL, or does the framework encode them automatically?
- Is double encoding happening, such as `%2F` becoming `%252F`?
- Does the provider/proxy decode `%2F` into a slash before routing?
- Are Unicode characters consistently UTF-8 encoded?
- Are `%`, `+`, or `#` treated as URL syntax?

For identifiers that may contain special characters, prefer an explicit encoding convention and test representative values. If an identifier contains slashes, consider designing the endpoint to use a query parameter or request body instead of stuffing it into a single path segment.

## 5. Query parameters: names, values, duplicates, and empty values

Query strings easily cause mismatches because many clients auto-encode, drop empty values, or serialize collections according to their own conventions.

Contract:

```http
GET /api/products?category=books&locale=vi&page=0
```

Actual request:

```http
GET /api/products?locale=vi&category=books&page=0
```

Query parameter order usually has no significance to HTTP servers, and Pact processes queries by parameter structure rather than requiring the entire query string to always appear in the same order. However, **names, occurrence counts, and values** still must match according to the contract/matching rules.

### 5.1. Missing vs. empty

The following forms are not necessarily equivalent:

```text
?search
?search=
(no search parameter)
?search=null
```

- Parameter present without an equals sign.
- Parameter present with an empty string.
- Parameter completely absent.
- Parameter with the literal string `null`.

Spring binding can map these differently depending on parameter types, default values, and converters. The contract should define the exact case the consumer uses.

### 5.2. Duplicate query parameters

Example:

```http
GET /api/products?tag=java&tag=spring
```

A client might serialize this as:

```http
GET /api/products?tag=java,spring
```

The two forms have different semantics. Spring can bind repeated query parameters into a `List` depending on the declaration; a comma-separated string requires different converter/configuration behavior. If the API supports multiple values, agree on the representation and write the Pact/SCC example in the exact form.

### 5.3. Query parameter order and matching

Do not write custom assertions comparing raw query strings by order if the API does not require ordering. At the same time, do not delete query matchers just to ignore errors. Use purposeful matching rules:

- Exact values for filters with important semantics.
- Type/regex matchers for dynamic values with a clear format.
- Explicit array/list expectations for repeated parameters.
- Optional parameters only when the API genuinely permits omission.

### 5.4. Default values and serialization

A Spring controller might declare:

```java
@GetMapping("/products")
List<ProductDto> search(
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(defaultValue = "20") int size,
    @RequestParam(required = false) String category
) {
    // ...
}
```

If the consumer omits `page`, the provider still uses `0`. However, a contract interaction might explicitly require `page=0`. Both requests yield the same result in the current implementation, but they are not the same request contract. Decide which behavior the contract protects: must the client send the explicit parameter, or must the provider support omission/defaults.

## 6. URL encoding and delimiters

Query parameter values must be encoded according to URL rules. For example, a search term `C++ & Java` concatenated manually can split at `&` or have `+` interpreted as a space in form-style decoding.

Use a URI builder instead of string concatenation:

```java
URI uri = UriComponentsBuilder
    .fromUriString(baseUrl)
    .path("/api/products")
    .queryParam("search", "C++ & Java")
    .queryParam("locale", "vi")
    .build()
    .encode()
    .toUri();
```

Exact encoding behavior also depends on the client/framework and where the URI is built. Avoid double encoding: if the input is already `%2F` and the builder encodes `%`, the result can become `%252F`.

When debugging, log both the logical URI before serialization and the actual raw request target sent on the wire. Do not log queries containing tokens, emails, or sensitive data in plaintext.

## 7. Headers: names, values, and differences across request layers

HTTP header names are case-insensitive under HTTP semantics. Therefore `Accept` and `accept` are normally the same header name. However, header **values** may have their own matching rules and should not be assumed to be case-insensitive as well.

| Header | Role | Common mismatch |
|---|---|---|
| Accept | Response format accepted by consumer | `application/json` vs. `application/xml` |
| Content-Type | Request body format | Missing header or different media type |
| Authorization | Credentials | Token not added in test |
| X-Tenant-Id | Tenant context | Header skipped by interceptor |
| Accept-Language | Locale | `vi` vs. `vi-VN` |
| API-Version | Version routing | Incorrect version header |
| Idempotency-Key | Duplicate processing prevention | Test does not generate key or key changes |

### 7.1. Content-Type and charset

`application/json` and `application/json; charset=UTF-8` can be handled compatibly by frameworks in many cases, though matchers may be configured specifically. Determine whether the contract needs to verify the media type or the entire header value.

Do not lock the charset if the consumer does not depend on it; conversely, if the provider requires a specific media type version or content encoding, the contract needs to express that.

### 7.2. Accept and content negotiation

A client might send:

```http
Accept: application/json
```

or:

```http
Accept: application/json, application/problem+json
```

A provider using content negotiation might return standard JSON or Problem Details depending on the request. If the contract only describes `application/json`, the test must send the matching header. If the client accepts multiple media types, define expectations precise enough not to produce false positives.

### 7.3. Dynamic headers: Authorization, trace ID, date

Some headers change on every request: bearer tokens, trace/correlation IDs, request timestamps, nonces/signatures, and session cookies.

Do not lock real tokens or specific timestamps in a Pact. You can use regex/type matchers for the format or configure appropriate mock auth. However, if provider behavior depends on tenant/role/scope, the test must ensure the auth header reflects the exact permissions being verified.

### 7.4. Headers added or removed by interceptors

In Spring, a request interceptor can add headers after the client method is called:

```java
@Bean
ClientHttpRequestInterceptor tenantHeader(String tenantId) {
    return (request, body, execution) -> {
        request.getHeaders().set("X-Tenant-Id", tenantId);
        return execution.execute(request, body);
    };
}
```

If a Pact test builds a client differently from the production bean, the interceptor might not be registered. Conversely, the test context might add a default header that production does not have. Test the exact client bean configuration used by the application.

## 8. Authorization and cookies

A request mismatch can be caused by a missing or differently formatted `Authorization` header:

```http
Authorization: Bearer test-token
```

In a Pact consumer test, do not write real tokens into Pact files. Use dummy test tokens or a matcher for the appropriate prefix/format, while verifying auth behavior with dedicated tests. Provider verification can use fixture tokens or an auth test profile, but must not accidentally disable all security filters if authorization is part of the contract.

Cookies also need to be checked in the right form:

```http
Cookie: session=abc123
```

The `Cookie` header can contain multiple cookies serialized according to specific rules. Do not confuse cookies with query parameters or the `Set-Cookie` response header. If a consumer uses a session-based flow, separate interaction setups may be needed to establish cookie state.

## 9. Pact JVM: declaring requests explicitly

Consumer Pact example using the Pact JVM DSL:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact getProduct(PactDslWithProvider builder) {
    return builder
        .given("product sku-42 exists")
        .uponReceiving("a request for product sku-42 in Vietnamese")
            .method("GET")
            .path("/api/products/sku-42")
            .query("locale=vi")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("sku", "sku-42")
                .stringValue("name", "Keyboard"))
        .toPact();
}
```

This is a simplified example; imports, annotations, and the test extension depend on the Pact JVM version. The contract explicitly specifies method, path, query, and header. The consumer test must invoke the application's real client pointing at the mock server, rather than constructing an equivalent request in separate code and assuming the client was tested.

### 9.1. Query parameters with multiple values

If the API expects multiple repeated tags, declare the expectation suitable for the Pact DSL version in use, such as a list/value-collection query structure. Avoid collapsing into a comma-separated string if the server actually receives two separate parameters.

For parameters with business ordering, determine whether the API treats order as significant. Query parameter order in the URL and the order of values within a parameter list are two different issues.

### 9.2. Matching rules for dynamic paths

For path variables, you can use an exact example or a path matcher as supported by the Pact JVM version. For example, a specific interaction uses `/api/products/sku-42`; if the consumer calls multiple SKUs, the matcher needs to describe the valid SKU format and the provider state must create the corresponding resource. Do not replace an exact path with a regex so broad that it accepts the wrong endpoint.

### 9.3. Reading unexpected requests from the Pact mock server

When a consumer test fails, look for the expected interaction description, expected method/path/query/headers, actual request, unmatched interactions, and which requests had no matching interaction.

If the client retries automatically, an interaction may be invoked multiple times. In that case, the mismatch might appear on the second retry request rather than the first. Logs should preserve request sequence or correlation IDs to identify this.

## 10. Spring Cloud Contract: declaring requests in the DSL

A simple Groovy contract:

```groovy
Contract.make {
    description "search products by category and locale"

    request {
        method GET()
        urlPath("/api/products") {
            queryParameters {
                parameter("category", "books")
                parameter("locale", "vi")
            }
        }
        headers {
            accept(applicationJson())
            header("X-Tenant-Id", "tenant-10")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            items: [
                [sku: "book-42", name: "Testing"]
            ]
        )
    }
}
```

Exact DSL syntax must be verified against the Spring Cloud Contract version in use. The contract specifies the required query parameters and headers. The plugin generates provider tests to send the corresponding request to the Spring application.

### 10.1. Query parameter matchers

For dynamic values, SCC supports matchers depending on the DSL version. Only use regex/type matchers when the consumer accepts the entire domain of values. If `locale` only supports `vi` and `en`, an arbitrary string matcher is too broad; use enum validation or dedicated test cases.

### 10.2. Header matchers

The `X-Tenant-Id` header may be part of tenant isolation. If the provider needs the tenant header to select data, omitting the header from the contract can cause the generated test to run in the default tenant and fail to verify real behavior. Conversely, do not lock random trace IDs with equality if those values do not affect consumer behavior.

## 11. Spring client and server: configuration points that often drift

### 11.1. RestClient/WebClient base URL

A client might configure a base URL containing a prefix:

```java
WebClient client = WebClient.builder()
    .baseUrl("https://catalog.example.test/api")
    .build();
```

If the method also calls `uri("/api/products")`, the path may become `/api/api/products` depending on how the URI is resolved. Use a consistent convention: either the base URL holds the host/context prefix or the request path holds the prefix, without accidentally duplicating both.

### 11.2. Feign path composition

Feign can combine `url`, class-level paths, and method-level paths. Inspect all three layers. Leading or trailing slashes in annotations may be normalized differently depending on the client version. Log the final URL before sending the request.

### 11.3. Spring MVC path mapping

Provider mappings can combine class and method:

```java
@RestController
@RequestMapping("/api/v1")
class ProductController {

    @GetMapping("/products/{sku}")
    ProductDto get(@PathVariable String sku,
                   @RequestParam String locale) {
        // ...
    }
}
```

The true request is `/api/v1/products/{sku}?locale=...` within the application boundary, unless a context path or proxy adds or strips a prefix. If the Pact verifier target drops the context path, tests may receive 404 even when the production gateway routes correctly; if the target adds the prefix twice, the result is also wrong.

### 11.4. Security filters and CORS

Provider verification running via MockMvc or a real server can trigger different security filters. Missing CSRF tokens can cause 403 on POST/PUT/PATCH; missing auth headers can cause 401; CORS preflight OPTIONS can appear in browsers but not in server-to-server clients.

Do not disable security filters just to make Pact tests green if the consumer must actually send auth/CSRF headers. Configure the provider state and request contract according to the published API behavior.

## 12. Reproducing request mismatches with curl

Once you have both expected and actual requests, reproduce each one against the same provider environment.

Expected example:

```bash
curl -i -X GET 'http://localhost:8080/api/products/sku-42?locale=vi' -H 'Accept: application/json' -H 'X-Tenant-Id: tenant-10'
```

Actual example currently sent by the client:

```bash
curl -i -X GET 'http://localhost:8080/api/products/sku-42?locale=vi-VN' -H 'Accept: application/json'
```

These two commands make the differences in query and tenant header clear. However, curl is only a manual reproduction tool; the consumer Pact test must still run through the real client bean to verify interceptors, URI builders, and serialization.

Never copy production tokens into command history or CI logs. Use dummy/sandbox credentials and redact sensitive headers.

## 13. Reading logs and mismatch reports effectively

A useful report typically includes the interaction description, expected request, actual request (consumer mock server) or provider response (provider verification), applied matching rules, the specific mismatched path/query/header, provider state, and provider build version.

| Report | Interpretation | First thing to check |
|---|---|---|
| Expected GET, received POST | Method mismatch | Check client annotation/method builder |
| Expected /api/items, received /items | Path prefix mismatch | Check base URL/context path/proxy |
| Expected query locale=vi, received locale=vi-VN | Query value mismatch | Check defaults/locale mapping |
| Expected repeated tag, received comma-separated string | Collection serialization mismatch | Standardize query representation |
| Expected Accept, header missing | Client/interceptor setup | Check bean/test context |
| Expected tenant header, received different tenant | Tenant routing/context mismatch | Check tenant resolver |
| Provider returns 404 for replayed request | Provider route/state/target mismatch | Check mapping, context path, provider state |
| Provider returns 401/403 | Authentication/authorization/CSRF | Check security setup and contract headers |

### 13.1. Distinguishing unexpected request from missing interaction

- **Unexpected request:** the consumer sent a request that matches no interaction.
- **Missing interaction:** the contract has an interaction, but the consumer did not send that request during the test.
- **Unused interaction:** the mock server has an interaction that was not called when the test finished.
- **Provider response mismatch:** the provider received the replayed request, but the response did not satisfy the contract.

These four situations require different fixes. If the test fails to call the client method because a business branch did not execute, loosening a path matcher will not solve a missing interaction.

## 14. Component-by-component request comparison checklist

| Component | Verification question | Common pitfalls |
|---|---|---|
| Method | Are GET/POST/PUT/PATCH/DELETE identical? | Wrong wrapper/client annotation |
| Scheme/host | Does the request reach the right mock/provider target? | HTTP/HTTPS, port, redirect |
| Base path | Are context/gateway prefixes right? | Duplicated or missing prefix |
| Path | Are segments, variables, and trailing slash identical? | Trailing slash, encode/decode |
| Query name | Do names match API binding? | `pageSize` vs. `page-size` |
| Query value | Are empty/default/locale values right? | `vi` vs. `vi-VN` |
| Query multiplicity | Are duplicate values in the right format? | `tag=a&tag=b` vs. `tag=a,b` |
| Encoding | Are space, plus, ampersand, Unicode encoded properly? | Double encoding |
| Header name | Is the header present? | Interceptor not running |
| Header value | Is the value/format right? | Accept list, bearer prefix, tenant |
| Content-Type | Is the body media type right? | JSON vs. form/multipart |
| Body | Are serialization and fields right? | Jackson naming/date/number format |
| Redirect | Does the client follow redirects and change method? | 301/302/307/308 |
| Retry | Are unexpected multiple requests sent? | Retry interceptor |
| Security | Do auth/CSRF/filters block the request? | 401/403 instead of contract response |
| Provider state | Is data/tenant/auth context prepared? | 404 or empty response |

## 15. Avoid editing the contract to hide client bugs

A bad reflex is seeing the consumer send `locale=vi-VN` when Pact expects `locale=vi`, and changing Pact to match any string. That makes the test green while potentially bypassing a real API constraint.

Before changing the contract, ask:

- Does the API actually accept the actual value?
- Is the consumer sending the wrong value per API conventions?
- Does the provider support both forms?
- Do the different values change business behavior?
- Is this an overly strict contract expectation or a client bug?
- Is migration/versioning needed if consumer and provider are already released?

If the provider supports both `vi` and `vi-VN` with equivalent semantics, you can expand the contract with an appropriate matcher or additional interaction. If the provider only supports `vi`, fix the consumer's locale mapping.

Similarly, do not relax a path regex from `/orders/[0-9]+` to `/.*` just to accept a wrong path. Matchers must describe the request domain allowed by the API.

## 16. Designing clear interactions to reduce false mismatches

An interaction should focus on one meaningful request scenario: one method/path, necessary query parameters, headers affecting behavior, body if any, explicit provider state, and response expectation.

| Scenario | Request difference | Expectation |
|---|---|---|
| Get default product | No locale | Use published default locale |
| Get Vietnamese product | `locale=vi` | Localized response |
| Get English product | `locale=en` | Localized response |
| Tenant A | `X-Tenant-Id: tenant-a` | Tenant A data |
| Tenant B | `X-Tenant-Id: tenant-b` | Tenant B data |

You do not need an interaction for every possible query/header combination. Pick values the consumer actually uses and important boundaries.

## 17. Debugging Java/Spring layers

When a request does not match, trace the request from the caller down to the wire:

```text
Business service
  -> API client interface
  -> URI builder / request factory
  -> client interceptor / filter
  -> HTTP client serialization
  -> mock server or provider target
  -> reverse proxy / gateway
  -> Spring filter chain
  -> controller mapping
```

Check each point:

1. Does the business service call the right client method?
2. Do client annotations/builders have the right method/path?
3. Are base URL and path prefix duplicated?
4. Does the query builder encode and serialize lists properly?
5. Do interceptors add/modify headers?
6. Does the HTTP client redirect/retry?
7. Does the mock server receive the exact request target?
8. If it is a provider test, do proxy/context path/security alter routing?
9. Does the provider state create the right tenant/resource?
10. Is a response mismatch caused by request routing or business response?

### 17.1. Using selective logging

In Spring `WebClient`, you can add a filter/logging in the test profile to record method, URI, and non-sensitive headers. For `RestClient`/`RestTemplate`, use an interceptor. Never log full `Authorization`, `Cookie`, API keys, or bodies containing PII.

If you need to log raw wire requests, use HTTP client logging in the test environment and redact before saving artifacts. Logging the encoded URI helps detect differences that object-level logging misses.

## 18. Complete example: finding and fixing a query/header mismatch

Scenario: the Pact interaction expects:

```http
GET /api/products?category=books&locale=vi
Accept: application/json
X-Tenant-Id: tenant-10
```

Consumer client:

```java
interface ProductClient {

    @GetExchange("/api/products")
    List<ProductDto> search(
        @RequestParam String category,
        @RequestParam(defaultValue = "vi-VN") String locale
    );
}
```

The client currently uses default locale `vi-VN` and lacks the tenant interceptor in the test context. The mock server records:

```http
GET /api/products?category=books&locale=vi-VN
Accept: application/json
```

There are two independent mismatches: `locale` expected `vi` but actual was `vi-VN`; header `X-Tenant-Id` is missing.

Fix the client/configuration according to the API contract, for example:

```java
interface ProductClient {

    @GetExchange("/api/products")
    List<ProductDto> search(
        @RequestParam String category,
        @RequestParam String locale
    );
}
```

The test context needs to inject the tenant interceptor/tenant context properly. Do not hardcode the tenant header in the test if the production client reads the tenant from the request context; instead, set up a context fixture to verify the same mechanism.

After fixing, the test must call the real `ProductClient`, send the request to the Pact mock server, and confirm the interaction matches. Merely running curl with the fixed request does not prove the consumer code was fixed.

## 19. When provider verification reports 404 or 405

| Status | Common meaning | What to investigate |
|---|---|---|
| 404 | Route/resource not found or provider state did not create data | Context path, controller mapping, path variable, state handler |
| 405 | Path exists but method is not supported | GET/POST/PUT/PATCH mapping |
| 400 | Request missing/invalid per binding/validation | Query/header/body format |
| 401 | Unauthenticated | Authorization/token setup |
| 403 | Authenticated but unauthorized, or CSRF | Role/tenant/CSRF filter |
| 415 | Unsupported Content-Type | Request Content-Type |
| 406 | No response representation matching Accept | Content negotiation |
| 301/302/307/308 | Redirect | Base URL, scheme, proxy, redirect policy |

The status code is only a clue, not the final conclusion. For example, 404 can happen because the provider state failed to create a row even when the path mapping is correct; 403 can be caused by CSRF rather than role authorization. Read the response body/server logs and actual request target before fixing.

## 20. Exercise: classifying request mismatches

### Scenario A — Different method

Contract expects GET, client sends POST.

**Conclusion:** check the annotation/client method and wrappers. Only change the contract if the API is genuinely designed as POST.

### Scenario B — Path with trailing slash

Contract is `/orders/ord-100`, actual is `/orders/ord-100/`.

**Conclusion:** identify the canonical path and routing behavior of the framework/proxy. Fix the client or intentionally support both; do not relax matchers arbitrarily.

### Scenario C — Repeated query parameter

Contract requires `tag=java&tag=spring`, client sends `tag=java,spring`.

**Conclusion:** the two serialization forms have different semantics. Align collection binding and fix the URI builder/client.

### Scenario D — Query dropped when empty

Contract requires `search=`, client omits the parameter.

**Conclusion:** determine whether the API distinguishes empty from missing. Adjust the client or contract according to published behavior.

### Scenario E — Missing tenant header

Provider returns default tenant data, contract requires a specific tenant.

**Conclusion:** check the interceptor, tenant context, and test configuration. Do not remove the header from the contract if tenant routing is behavior the consumer relies on.

### Scenario F — Different Accept header

Contract requires `application/json`, client sends `application/json, application/problem+json`.

**Conclusion:** check content negotiation and matchers. If the provider supports both, the contract can describe the accepted domain; otherwise, fix the `Accept` header.

### Scenario G — Provider returns 404 during verification

Pact verifier replays the request with the right method/path, but the provider cannot find the resource.

**Conclusion:** check the provider state fixture, database isolation, and target context path. This may be a state mismatch rather than a consumer request mismatch.

## 21. Checklist before concluding a request mismatch

- [ ] Clearly identified whether running a consumer Pact test, provider verification, or SCC generated test.
- [ ] Recorded the interaction description and provider/consumer versions.
- [ ] Captured expected request and actual request from the same run.
- [ ] Method matches exactly.
- [ ] Base URL, scheme, port, and context path are correct.
- [ ] Path segments, path variables, and trailing slash are right.
- [ ] URL encoding is neither missing nor double-encoded.
- [ ] Query names, values, missing/empty, and duplicate values are right.
- [ ] Query collection representation is consistent between client and provider.
- [ ] Required header names/values are present and semantically accurate.
- [ ] Content-Type and Accept align with content negotiation.
- [ ] Authorization/cookies use safe fixtures containing no real secrets.
- [ ] Interceptors/filters in the test context match the application mechanism under test.
- [ ] Redirects/retries/proxies do not unexpectedly transform the request.
- [ ] Provider state creates the right resource/tenant before verification.
- [ ] 404/405/401/403/415/406 are investigated by root cause, not guessed solely from status.
- [ ] Matchers are strict enough to protect the API without locking unnecessary dynamic data.
- [ ] Contract is not relaxed just to hide a consumer bug.
- [ ] Reproduced via the real client bean, not just curl.
- [ ] Re-ran the related interaction and suite to confirm no unexpected/missing requests remain.

## Conclusion

Request mismatches in contract testing usually arise from differences between the described request and the sent request: method, path, query, or headers. Distinguish consumer tests using the Pact mock server (where the consumer sends the request) from provider verification (where the verifier replays the request into the provider), because the same outward error can reside on opposite sides.

With Java/Spring, trace the request from client annotations and URI builders through interceptors, HTTP clients, proxies, and controller mappings. Compare every component, paying attention to context paths, trailing slashes, URL encoding, duplicate/empty query values, `Accept`/`Content-Type`, tenant/auth headers, and security filters. Once the root cause is identified, fix the appropriate client, provider mapping, or contract according to agreed API semantics; keep tests running through real clients and reproducible provider states. This turns a mismatch report into concrete evidence for fixing bugs rather than relaxing matchers and inadvertently hiding integration defects.
