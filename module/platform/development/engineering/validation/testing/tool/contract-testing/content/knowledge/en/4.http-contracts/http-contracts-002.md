# Query Parameters, Repeated Parameters, and Encoding Rules

An HTTP endpoint can keep its method, path, and JSON response unchanged, yet a single misunderstanding about a query parameter between consumer and provider can break the integration. For example, the consumer searches for the keyword `C++` while the provider receives `C  ` (the letter C followed by two spaces); or the consumer sends `tag=java&tag=spring` while the provider reads only a single `tag` value. Unit tests on both sides can still stay green if each side mocks URLs according to its own assumptions.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this topic belongs to the **HTTP Contracts** chapter. The goal is to design the exact HTTP request the consumer actually sends, express expectations using Pact in Java/Spring, verify the provider, and connect contracts with Pact Broker or a Spring Cloud Contract workflow. This lesson focuses on three issues: **query parameter semantics**, **repeated parameters**, and **URI encoding/decoding rules**.

## 1. What Does the Query String Mean in an HTTP Contract?

Consider the request:

```http
GET /v1/products/search?q=coffee&tag=java&tag=spring&page=0 HTTP/1.1
Host: catalog.example
Accept: application/json
```

The query part is the string following `?` and preceding the fragment if present. Under general URI syntax, the query is a component of the URI; splitting it into `name=value` pairs by `&` is a **common web application convention**, rather than something that automatically defines the business meaning of each key.

In the example above, most HTTP frameworks represent it as:

| Key | Value after parsing | Notes |
|---|---|---|
| `q` | `coffee` | A single keyword |
| `tag` | `["java", "spring"]` | **Two values** for the same name |
| `page` | `0` | String value in HTTP; the framework may convert it to a number |

There are three layers to keep distinct when writing contract tests:

1. **Consumer's intended value**: the user searches for `C++`, selecting tags `java` and `spring`.
2. **Wire representation**: the URL may contain `q=C%2B%2B&tag=java&tag=spring`.
3. **Value the provider receives after parsing**: `q` is `C++`; `tag` is a two-element list.

The contract must protect the end-to-end behavior across those three layers. Checking a hand-written URL string is insufficient if production code uses a different URI builder or interceptor.

## 2. Distinguishing Absence, No Equals Sign, Empty Value, and the Literal "null"

The following four requests can carry different meanings:

```http
GET /v1/products/search
GET /v1/products/search?q
GET /v1/products/search?q=
GET /v1/products/search?q=null
```

| Form | Syntactic meaning | What consumer/provider must agree on |
|---|---|---|
| No `q` | Query parameter is absent | Use default, return all, or report an error? |
| `?q` | Key `q` present, no `=` sign | Parsers may treat it as an empty value |
| `?q=` | `q` present with an empty string | Allow, reject, or treat as absent? |
| `?q=null` | `q` has the **character string** `null` | Not a JSON null |

An HTTP query string **has no native JSON `null` value**. Passing a Java null variable into a URI builder may cause the parameter to be omitted or handled according to library-specific rules. Never assume it will become `q=null`.

Many libraries and servlet containers do not preserve the difference between `?q` and `?q=` in high-level parameter access APIs: both may be represented as an empty string. If the system genuinely needs to distinguish the two raw representations, explicitly agree on how raw queries are handled and test over real HTTP requests—do not rely solely on `@RequestParam`.

Another risk: in Spring MVC, `@RequestParam(defaultValue = "...")` can apply the default when the parameter is **missing or empty**. If those two cases carry different business meanings, avoid configurations that merge them unintentionally.

## 3. Repeated Parameters: One Name, Multiple Values

The request:

```http
GET /v1/products/search?tag=java&tag=spring
```

has two query pairs named `tag`. This is a **repeated query parameter** or **multi-valued parameter** style. It differs from the following representations:

```http
GET /v1/products/search?tag=java,spring
GET /v1/products/search?tag[]=java&tag[]=spring
GET /v1/products/search?tag[0]=java&tag[1]=spring
```

These forms are **not automatically equivalent**.

| Form | Common representation | What must be agreed upon |
|---|---|---|
| `tag=java&tag=spring` | Two occurrences of key `tag` | How to preserve all values, order, and duplicates |
| `tag=java,spring` | One key, one comma-separated string | Should it be split as CSV or treated as a single string? How are commas escaped? |
| `tag[]=java&tag[]=spring` | Repeated key `tag[]` | Does the provider support bracket notation? |
| `tag[0]=java&tag[1]=spring` | Two distinct keys | Does the provider accept indices and preserve order? |

When users select multiple filters, choose **one protocol convention** and use it consistently in the client, API documentation, contracts, and server.

### 3.1. Handling duplicate values

Clarify what `tag=java&tag=java` means:

- If tags form a **set**, the provider may deduplicate to `java`; order does not matter.
- If the parameter represents an **ordered list**, two identical elements may need to be preserved.
- If a key allows only **a single value**, two occurrences should be defined as an error, or governed by an explicit selection rule.

Do not assume the framework will take the "first value" or "last value": different binding mechanisms can yield different results. For important scalar parameters like `page` or `sortDirection`, it is better to define duplicate handling explicitly than to let the server decide implicitly.

### 3.2. Key ordering and value ordering are not the same

Two URLs:

```http
GET /v1/products/search?tag=java&tag=spring&q=test
GET /v1/products/search?q=test&tag=java&tag=spring
```

are usually interpreted identically by applications if the order of **key names** has no meaning. However, if the provider treats `tag` as a priority list, `tag=java&tag=spring` may differ from `tag=spring&tag=java`.

An HTTP query has a concrete character order, but ordering semantics belong to the **endpoint's contract**. When choosing matchers, enforce ordering constraints where the consumer genuinely requires them and avoid locking key positions arbitrarily. In cases where URLs are HMAC-signed, use signatures, or serve as cache keys, query ordering and normalization can also affect the byte-level representation; canonicalization rules agreed upon by all parties must be followed.

## 4. Percent-Encoding and Form Encoding

Queries can contain characters with special meaning to URIs and query parsers, so they must be encoded properly.

**Percent-encoding** replaces a byte to be encoded with `%HH`, where `HH` is two hexadecimal digits. For Unicode, characters are normally converted to UTF-8 bytes first and each necessary byte is encoded.

| Data to pass as a **value** | Safe representation in query | Why? |
|---|---|---|
| Space ` ` | `%20` | Avoid raw spaces in the URI |
| Plus `+` | `%2B` | Avoid being decoded as a space by form-style decoders |
| Ampersand `&` | `%26` | Avoid being split into a new query pair |
| Equals `=` | `%3D` | Keep it as data, not a key/value delimiter |
| Hash `#` | `%23` | Avoid starting a URI fragment |
| Percent `%` | `%25` | Avoid being parsed as the start of a `%HH` sequence |
| Question mark `?` | `%3F` | Safe when used as data in a query value |
| Letter `à` | `%C3%A0` | UTF-8 bytes `C3 A0` |
| Letter `đ` | `%C4%91` | UTF-8 bytes `C4 91` |

The table shows **safe encoding for dynamic data**; it does not assert that every character listed is forbidden in every URI position. For instance, `/` and `?` may appear under query component grammar, but encoding them when they are dynamic data reduces the chance of intermediate parsers mishandling them.

### 4.1. Why does `+` easily cause bugs?

Under general URI syntax, `+` can be an ordinary character in a query. However, when a query is parsed according to **`application/x-www-form-urlencoded`** conventions, `+` is commonly decoded as a space. Therefore:

```text
Intended value: C++
Safe query:     q=C%2B%2B
Bug-prone query: q=C++
```

If the provider uses a form-style parser, `q=C++` can turn into the string `C  `. Do not rely on `+` being "valid in a URI" to claim the value will stay intact after parsing. **Percent-encode literal plus signs as `%2B`.**

When form-encoded, spaces typically become `+`; when URI-encoded via standard percent-encoding, spaces typically become `%20`. Both representations can be equivalent **after decoding by a form-style parser**. Contracts should express the value the consumer needs to receive, and only lock byte-level representation if the protocol truly depends on it.

For example, the keyword `C++ & cà phê` can be sent as:

```http
GET /v1/products/search?q=C%2B%2B%20%26%20c%C3%A0%20ph%C3%AA
```

After parsing exactly once, `q` must equal `C++ & cà phê` verbatim.

### 4.2. Encode exactly once

Two commonly confused cases:

```text
Original data:   C++
Proper encoding: C%2B%2B
Double encoding: C%252B%252B
```

In the double-encoded case, the `%` character in `%2B` is encoded as `%25`. One round of decoding yields `C%2B%2B`, not `C++`. Decoding a second time can mask bugs or create dangerous discrepancies between proxies and the application.

Practical rules:

1. Keep business values unencoded in code.
2. Pass those values to a URI builder API designed to encode **values**.
3. Do not concatenate an already percent-encoded query string into a place where the builder will encode it again.
4. Test both the outgoing URI and the value the server receives after parsing.

### 4.3. Encoding is not just a display issue

The following two requests are **different**:

```http
GET /v1/products/search?q=a%26b
GET /v1/products/search?q=a&b
```

In the first request, the intended value of `q` is `a&b`. In the second request, `name=value` parsers usually treat `q=a` and `b` as two separate query components. Thus encoding bugs can alter **request structure**, not merely corrupt displayed keywords.

## 5. Building Requests Safely in Java/Spring

In a Spring Boot application, production code should use a URI builder with **unencoded** input data. For example, `catalog-search-consumer` needs to send multiple tags and a keyword containing plus signs.

```java
record SearchSummary(int total) {}

final class CatalogSearchClient {
    private final RestClient http;

    CatalogSearchClient(String baseUrl) {
        DefaultUriBuilderFactory factory =
            new DefaultUriBuilderFactory(baseUrl);

        factory.setEncodingMode(
            DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES
        );

        this.http = RestClient.builder()
            .uriBuilderFactory(factory)
            .build();
    }

    SearchSummary search(String term, List<String> tags) {
        return http.get()
            .uri(builder -> builder
                .path("/v1/products/search")
                .queryParam("tag", tags.toArray())
                .queryParam("q", "{term}")
                .build(Map.of("term", term)))
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(SearchSummary.class);
    }
}
```

The example uses `RestClient` from Spring Framework 6.1+; add imports, dependency configuration, input validation, and error handling per project requirements. Calling:

```java
client.search("C++", List.of("java", "spring"));
```

Purpose of the code:

- `.queryParam("tag", tags.toArray())` places each value under the same `tag` name rather than joining with commas manually.
- `.queryParam("q", "{term}")` defines a **URI template variable**.
- `.build(Map.of("term", term))` supplies the raw value `C++`.
- `TEMPLATE_AND_VALUES` on `DefaultUriBuilderFactory` strictly encodes template variable values, including literal `+` to `%2B`.

The expected request on the wire has an equivalent meaning to:

```http
GET /v1/products/search?tag=java&tag=spring&q=C%2B%2B
Accept: application/json
```

Note: detailed encoding behavior depends on the builder API and encoding mode configuration. Passing `"C++"` directly into `queryParam` everywhere does not always guarantee encoding plus signs the way the consumer intends, especially when libraries distinguish between a **URI template** and **expanded values**. In contracts, use the real configured HTTP client and verify the actual output.

### 5.1. When the tag list is empty

If `tags` is an empty list, there are at least two distinct decisions:

- **Omit the `tag` parameter**: send no tag filter.
- **Send `tag=`**: the tag is present but empty, which the server may interpret as an empty tag.

A well-designed API must specify how the consumer sends "no tags selected" and how the provider parses that case. Do not call `queryParam("tag")` with no values assuming it equals omitting `tag`; depending on usage, builders can produce a parameter without an equals sign.

### 5.2. When a tag itself contains a comma or plus sign

For example, if the tag is literally `C++` or `data,science`:

```text
tag=C%2B%2B
tag=data%2Cscience
```

Sending as repeated parameters avoids the ambiguity of CSV conventions, **only if both consumer and provider actually accept repeated parameters**. If an endpoint specifies CSV, there must be clear escaping rules for values containing commas and corresponding tests.

## 6. Spring MVC Providers Must Read All Values

A Spring MVC controller can receive multiple `tag` values:

```java
@RestController
@RequestMapping("/v1/products")
class ProductSearchController {

    @GetMapping("/search")
    SearchSummary search(
            @RequestParam(name = "tag", required = false)
            List<String> tags,
            @RequestParam(name = "q", required = false)
            String query) {

        List<String> effectiveTags =
            tags == null ? List.of() : tags;

        return searchService.search(query, effectiveTags);
    }
}
```

When binding to `List<String>`, Spring MVC can collect values from repeated parameters. However, some conversion configurations also support **splitting a single string by commas** when binding collections. Therefore, one should not infer from the `List<String>` type alone that the provider distinguishes `tag=java&tag=spring` from `tag=java,spring` in every configuration.

If you need to inspect the raw parsed list of values per key explicitly, you can use `MultiValueMap`:

```java
@GetMapping("/search/raw")
SearchSummary inspect(
        @RequestParam MultiValueMap<String, String> params) {

    List<String> tags =
        params.getOrDefault("tag", List.of());

    String query = params.getFirst("q");
    return searchService.search(query, tags);
}
```

`MultiValueMap` preserves **multiple values for the same key** at the binding layer; it does not preserve verbatim percent-encoding prior to servlet container decoding. To inspect raw query bytes/strings, test at an appropriate HTTP layer.

### 6.1. Testing the provider at the binding level

A MockMvc test can guard receiving two values:

```java
@Test
void acceptsTwoTags() throws Exception {
    mockMvc.perform(
            get("/v1/products/search")
                .param("tag", "java", "spring")
                .param("q", "C++"))
        .andExpect(status().isOk());

    verify(searchService).search(
        eq("C++"),
        eq(List.of("java", "spring")));
}
```

The example assumes the service is mocked to verify parameters reaching the controller. **MockMvc `.param()` passes already-decoded values**; this test is useful for binding, but **does not prove** how `+`, `%2B`, or Unicode travel across a real network. To verify percent-encoding, use tests that start an HTTP server and call it with the production client, or capture the outgoing HTTP request.

## 7. From Consumer Code to a Pact Interaction

In consumer-driven contract testing, contracts are written around the parameters **consumer code actually uses**. Suppose the consumer relies on two tags and the keyword `C++`; Pact must describe an interaction with the corresponding request.

Illustrative Pact JVM/JUnit 5 example:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogSearchPactTest {

    @Pact(consumer = "catalog-search-consumer")
    RequestResponsePact searchWithTwoTags(
            PactDslWithProvider pact) {

        return pact
            .given("catalog contains matching products")
            .uponReceiving(
                "a search for C++ with java and spring tags")
            .path("/v1/products/search")
            .method("GET")
            .query("tag=java&tag=spring&q=C%2B%2B")
            .willRespondWith()
            .status(200)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .integerType("total", 2))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "searchWithTwoTags")
    void searchesWithProductionClient(MockServer server) {
        CatalogSearchClient client =
            new CatalogSearchClient(server.getUrl());

        SearchSummary response = client.search(
            "C++",
            List.of("java", "spring"));

        assertEquals(2, response.total());
    }
}
```

This example uses the `.query(String)` DSL style common in Pact JVM; how matchers are configured and how queries are represented in pact files depend on the Pact version used by the project. Imports, dependencies, and provider state configuration are omitted. In real implementation, run consumer tests with the exact library version to confirm how the DSL handles repeated queries and percent-encoding.

Design points to keep in mind:

- The consumer test invokes the **real `CatalogSearchClient.search()`**, because it builds the URI being protected.
- Both occurrences of `tag` are included in expectations. Do not inadvertently collapse them into a single CSV value.
- Business data `C++` has the URI-safe representation `C%2B%2B`.
- The response describes only `total`, which this consumer test needs.
- Provider state describes the data required before provider verification, without requiring the consumer to know how the provider stores data.

### 7.1. How queries appear in the Pact specification

In Pact specification versions that support structured per-key queries, an interaction can be conceptually interpreted as:

```json
{
  "request": {
    "method": "GET",
    "path": "/v1/products/search",
    "query": {
      "tag": ["java", "spring"],
      "q": ["C++"]
    }
  }
}
```

This is an **illustration of the parsed data structure**, not an instruction to hand-edit generated pact files. Pact specification and Pact JVM versions may differ in how they store, parse, apply matching rules to, and display queries. It is best to let the library generate pacts from consumer tests and use provider verification to prove the provider meets the same expectations.

### 7.2. Matchers for query parameters

Use broad matchers only when the consumer genuinely does not depend on the exact value. For example:

- `page=0`: if the client always sends the first page in this scenario, the value `0` is part of the interaction.
- `q=C++`: use a concrete value to catch common encoding bugs.
- `tag`: count, values, and order must match the consumer's filtering behavior.
- `requestId`: can vary on each call; if it does not affect functionality, avoid locking to a fixed UUID.

If a `regex` is used to accept any string for `q`, the contract could miss `C++` turning into `C  `. Therefore, cases meant to guard encoding should have **exact value assertions** or HTTP-layer checks.

## 8. Query Variants That Should Be Tested Separately

A single "happy path" contract test is not enough to verify handling of important boundaries. Design a test matrix based on actual consumer behavior.

| ID | Business value | Expected query | Risk detected |
|---|---|---|---|
| Q1 | Single tag `java` | `tag=java` | Basic structure |
| Q2 | Two tags `java`, `spring` | `tag=java&tag=spring` | Value loss due to scalar binding |
| Q3 | Two identical tags | `tag=java&tag=java` | Unintended deduplication when order/count matters |
| Q4 | No tags | Do not send `tag` | Distinguishing absence from `tag=` |
| Q5 | Keyword `C++` | `q=C%2B%2B` | Plus sign turned into space |
| Q6 | Keyword `a&b` | `q=a%26b` | `&` interpreted as separator |
| Q7 | Keyword `cà phê` | `q=c%C3%A0%20ph%C3%AA` or equivalent form variant | UTF-8 and spaces |
| Q8 | Empty keyword | `q=` if allowed by API | Empty turned into missing/default |
| Q9 | Keyword `100%` | `q=100%25` | Percent-encoding bug |
| Q10 | Page `0` | `page=0` | `0` dropped as "falsy" or wrong default applied |

You do not need to write all ten cases if the system does not use those values. Include in the contract only scenarios the consumer depends on or edge cases carrying significant risk. Remaining cases can be covered by unit/integration tests of the URI builder, parser, and controller.

### 8.1. Testing with cURL to observe URLs

When probing a real endpoint, you can use `curl` with `--data-urlencode`:

```bash
curl -G "http://localhost:8080/v1/products/search" \
  --data-urlencode "tag=java" \
  --data-urlencode "tag=spring" \
  --data-urlencode "q=C++ & cà phê"
```

Each `--data-urlencode` adds a query pair; cURL handles encoding the value. This command is useful for exploring how the provider receives special characters. However, **cURL requests do not replace contract tests calling the production client**: if cURL encodes correctly while the application encodes incorrectly, the bug still exists.

## 9. Spring Cloud Contract and the Repeated Query Problem

Spring Cloud Contract can define requests with query parameters and generate provider tests along with stubs for the consumer. For a single parameter, a Groovy contract can describe:

```groovy
Contract.make {
    description "Search by keyword"

    request {
        method 'GET'
        urlPath('/v1/products/search') {
            queryParameters {
                parameter 'q': 'C++'
            }
        }
    }

    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body([total: 2])
    }
}
```

This is a conceptual syntax example that belongs in an appropriate Spring Cloud Contract project so the plugin generates tests and stubs. A contract should be checked against both the request matched by the provider test and the request sent by the consumer when using the stub.

For repeated parameters, verify the **version-specific DSL and matchers**: if a map/query-parameter DSL or converter overwrites duplicate keys, the contract may accidentally keep only one `tag`. Do not write two `tag` keys inside a Groovy map and assume both will be retained as two elements. Choose a multi-value construct supported by your Spring Cloud Contract version, and add provider HTTP tests to confirm all values are received.

Pact and Spring Cloud Contract may differ in how they express matchers and share artifacts, but both require agreement on: what values the consumer sends, how the provider parses them, whether filters depend on order, and which encoding rules apply to the URL.

## 10. Implications of Query Parameters for Versioning and CI/CD

Small query changes can still be **breaking changes**:

| Change at provider | Possible impact | What to check |
|---|---|---|
| Accept only `tag=java,spring` instead of repeated `tag` | Older consumers sending multi-value parameters are no longer understood | Provider verification with old pacts |
| Change `page` from 0-based to 1-based indexing | Pagination offset error or skipped data | Query `page=0` and corresponding response |
| Make `q` mandatory | Older requests missing `q` are rejected | Interaction without `q` |
| Change how `+` is parsed | Keyword `C++` searches wrongly | Interaction with `q=C%2B%2B` |
| Read only the first `tag` value | Second filter is dropped | Repeated-parameter verification |
| Change handling of `q=` | Consumers needing empty search break | Empty query case |

A consumer pipeline generates pacts from its application tests and publishes them to Pact Broker alongside the build version. The provider pipeline fetches supported pacts, verifies them against the real provider with isolated data, and publishes results. A pre-deploy step can use `can-i-deploy` to evaluate compatibility of the version being deployed with versions in the target environment.

The prerequisite is that **the contract contains the right query constraints**. Pact Broker cannot infer a dropped repeated parameter if no consumer test ever described that case.

### 10.1. Limitations of a single test type

- **Consumer unit tests** verify URI-building code, empty cases, and special characters.
- **Consumer contract tests** issue requests through the real client to the Pact mock server and produce the contract.
- **Provider verification** sends requests from the pact to the real provider and checks responses per interaction.
- **Provider HTTP integration tests** are useful when directly observing percent-decoding, multi-value binding, query normalization, or order preservation.
- **Selective E2E tests** uncover discrepancies in proxies, API gateways, CDNs, service meshes, or URL-signing systems that local mocks/providers do not reproduce.

Do not entrust all encoding risks to a single test if network layers can normalize URLs on their own.

## 11. Common Design and Testing Mistakes

**Building queries manually with string concatenation.** For example, `"/search?q=" + term` lets `&`, `#`, and `+` alter request structure. Use a URI builder with unencoded values.

**Pre-encoding and then passing into a builder.** `C%2B%2B` can turn into `C%252B%252B`. Pick a single place responsible for encoding.

**Using a scalar map to represent repeated queries.** `Map<String, String>` cannot hold two independent values for the same key. Use `MultiValueMap`, lists, or DSL-supported multi-value structures.

**Treating CSV and repeated parameters as identical.** `tag=java,spring` is split into two tags only when the API and parser explicitly define it that way.

**Arbitrarily sorting or deduplicating values.** If order or count carries meaning, calling `sorted()` or `distinct()` before sending can change business behavior.

**Asserting only `200 OK`.** A provider might return 200 yet filter incorrectly when reading only the first tag. For important cases, verify response data or business behavior proving the filter was actually applied.

**Ignoring empty and absent queries.** `q=`, omitting `q`, and `q=null` must be handled per convention; do not assume they share the same meaning.

**Testing only with MockMvc `.param()`.** It checks binding, but does not prove the client encodes URLs properly on the wire.

**Using overly broad matchers for keywords containing plus signs.** If a matcher accepts any string, the test may miss `C++` being decoded as spaces.

**Locking query key order unnecessarily.** Differences in the positions of `q` and `tag` in a URL may not affect the provider. Constrain ordering only when the protocol truly requires it, especially in value lists or request-signing flows.

## 12. Practice Exercise: Designing an Order Search Contract

A Spring consumer calls the API:

```http
GET /v1/orders?status=PAID&status=SHIPPED&keyword=R%26D&page=0
```

Business requirements:

- Filter orders whose status is `PAID` or `SHIPPED`.
- Search for the exact keyword `R&D`.
- The first page is numbered `0`.
- Omitting `status` means no status filter.
- If a status appears twice, the provider deduplicates for filtering, while the consumer must still emit the request matching the list received by its adapter.

Answer the following:

1. Is `status` a scalar, CSV, or repeated parameter?
2. Why is `keyword=R&D` wrong when searching for the string `R&D`?
3. Could `page=0` be dropped if consumer code checks `if (page > 0)`?
4. If `status` is empty, should the client send `status=` or omit the key altogether per the rules above?
5. What code must the contract test invoke to catch URI builder changes?
6. How should provider verification prepare provider state to distinguish filtering by two statuses from filtering by one status?

**Hints:** `status` is a repeated parameter. The `&` character in the keyword must be percent-encoded as `%26`; only `keyword=R%26D` preserves the full value `R&D`. `page=0` is a meaningful parameter, so it cannot simply be omitted when equal to 0 if that is a required convention. An empty status list must result in not sending the key. Consumer contract tests invoke the real HTTP adapter; provider state should seed orders with `PAID`, `SHIPPED`, and another status to prove filtering behavior.

## 13. Checklist for Finalizing Query Contracts

- [ ] Identified the exact method, path, and every query key sent by the consumer.
- [ ] Distinguished absent keys, keys without an equals sign, empty values, and the string `"null"`.
- [ ] Specified whether parameters are single-valued or multi-valued; avoided dropping duplicates.
- [ ] Determined whether the order of multiple values matters.
- [ ] Agreed on repeated, CSV, or bracket syntax; did not treat them as implicitly equivalent.
- [ ] Checked `+`, spaces, `&`, `=`, `#`, `%`, and UTF-8 data.
- [ ] Specified encoding behavior and avoided double encoding; consumer passes raw values through an appropriate builder.
- [ ] Invoked the production client in consumer contract tests, verifying the request and special values.
- [ ] Verified provider multi-value parsing/binding without dropping values.
- [ ] Selected matchers aligned with business values, especially for `C++`, repeated filters, and page `0`.
- [ ] Prepared isolated provider state data so filter results can be meaningfully tested.
- [ ] Tied contracts and verification results to build versions in CI/CD.

When designing query contracts, treat **business value, URI representation, and parsed result** as three facets of the same communication. Only when consumer and provider agree on both repeated parameters and encoding rules can Pact or Spring Cloud Contract accurately reflect how two services interact and catch integration-breaking changes in time.
