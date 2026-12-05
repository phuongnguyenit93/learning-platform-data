# Testing Web Parameters, Paginated JSON, and Input Limits

## Goals and Scope

A repository returning the right `Page` does not prove a paginated endpoint works properly. HTTP parameters must also be converted into query requests, data must serialize into stable JSON, and input limits must be enforced before the application hits the store.

In Spring Data Commons, `Pageable`, `Page`, `Slice`, and `Sort` describe retrieval contracts. They do not by themselves dictate the entire policy of a public API.

After this lesson, you can:

- Verify how an endpoint accepts `page`, `size`, and multiple `sort` criteria.
- Distinguish default values, input normalization, and input rejection.
- Verify JSON for the first page, last page, and empty pages.
- Protect limits on page size, pagination depth, and allowed sort fields.
- Separate controller tests, real web configuration tests, and store-specific repository tests.

The examples use Spring MVC, MockMvc, JUnit Jupiter, Mockito, and Jackson. With WebFlux, use the corresponding web test mechanism and do not impose the example's synchronous execution assumptions.

## 1. Three Contracts to Test Separately

```text
HTTP query
    |
    v
Input parsing and validation
    |
    v
Pageable / Sort
    |
    v
Service and store repository
    |
    v
Page / Slice
    |
    v
Public JSON DTO
```

The three primary contracts are:

| Contract | Questions to answer |
|---|---|
| Web input | What is used when parameters are missing? Are invalid values rejected or normalized? |
| Data-layer invocation | Does the service receive the right page index, size, and sort order? |
| JSON output | Do content, metadata, field names, and error status match the public contract? |

Mocking the repository or service helps verify the controller, but does not verify that the database executes the right query. Conversely, repository integration tests do not verify HTTP query parameter names or JSON output.

## 2. State the Policy Clearly Before Writing Assertions

The example below chooses the following application contract:

| Input | Policy |
|---|---|
| `page` | 0-based; default 0; valid from 0 to 1000 |
| `size` | Default 20; valid from 1 to 100 |
| `sort` | Repeatable up to 3 times; each value formatted as `property,direction` |
| Allowed properties | `id`, `name`, `price` |
| Direction | Accepts only exact `asc` or `desc` |
| Missing sort | Uses `id ASC` |
| Sort missing `id` | Appends `id ASC` as a tie-breaker |
| Repeated `page` or `size` | HTTP 400 |
| Repeated sort property | HTTP 400 |
| Unsupported parameter | HTTP 400 |
| Empty, negative, decimal, or overflowing numeric values | HTTP 400 |

These are decisions of the illustrative API, not the sum of Spring Data's default behaviors.

Example valid request:

```text
GET /products?page=0&size=2&sort=price,desc&sort=id,asc
```

Public sorting is also restricted to prevent clients from arbitrarily choosing internal property paths, expensive joins, or unsupported fields.

If an API chooses 1-based page numbers, explicitly document and test the conversion to 0-based internal page indexes. Never leave clients guessing from the output.

## 3. `Pageable` Resolvers Do Not Replace a Validation Policy

Spring Data provides web integration to resolve request parameters into `Pageable` and `Sort`. Projects can configure parameter names, default values, 1-based indexing, and maximum sizes.

However, distinguish carefully between:

- An absent value.
- A malformed value.
- An out-of-bounds value.
- A value replaced by a fallback.
- A value clamped to a maximum.
- A value causing the request to be rejected.

Depending on the resolver and configuration, some inputs may be normalized rather than throwing errors. Therefore, tests should not assume every oversized `size` automatically produces HTTP 400.

`@PageableDefault` provides default metadata; it does not automatically express all API validation rules. Likewise, do not assume placing a constraint directly on `Pageable` makes the framework validate every internal property according to your desired policy.

The example in this lesson uses an explicit parser to illustrate an input-rejection policy. If your project uses a custom resolver or another validation mechanism, test that exact processing path in a real context.

Do not add a second parser merely to simulate a contract different from the running endpoint.

## 4. Parser Converting Query Parameters into `Pageable`

The following parser handles only the query parameters of the illustrative endpoint. If the endpoint also accepts filters, extend the contract explicitly for those filters.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Component;
import org.springframework.util.MultiValueMap;

@Component
public class PagingQueryParser {

    private static final Set<String> PARAMETERS =
            Set.of("page", "size", "sort");

    private static final Set<String> SORT_PROPERTIES =
            Set.of("id", "name", "price");

    public Pageable parse(MultiValueMap<String, String> query) {
        for (String key : query.keySet()) {
            if (!PARAMETERS.contains(key)) {
                throw invalid(
                        "query",
                        "Unsupported query parameter");
            }
        }

        int page = integer(query, "page", 0, 0, 1000);
        int size = integer(query, "size", 20, 1, 100);

        return PageRequest.of(page, size, sort(query));
    }

    private int integer(
            MultiValueMap<String, String> query,
            String field,
            int defaultValue,
            int min,
            int max) {

        List<String> values = query.get(field);

        if (values == null) {
            return defaultValue;
        }

        if (values.size() != 1) {
            throw invalid(
                    field,
                    "Parameter must occur exactly once");
        }

        String raw = values.get(0);

        if (raw == null || !raw.matches("[0-9]+")) {
            throw invalid(
                    field,
                    "Expected an unsigned decimal integer");
        }

        final int value;

        try {
            value = Integer.parseInt(raw);
        } catch (NumberFormatException ex) {
            throw invalid(field, "Integer is out of range");
        }

        if (value < min || value > max) {
            throw invalid(
                    field,
                    "Value is outside the allowed range");
        }

        return value;
    }

    private Sort sort(MultiValueMap<String, String> query) {
        List<String> specifications =
                query.getOrDefault("sort", List.of());

        if (specifications.size() > 3) {
            throw invalid("sort", "Too many sort criteria");
        }

        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seen = new HashSet<>();

        for (String specification : specifications) {
            if (specification == null) {
                throw invalid("sort", "Invalid sort criterion");
            }

            String[] parts = specification.split(",", -1);

            if (parts.length != 2
                    || !SORT_PROPERTIES.contains(parts[0])) {
                throw invalid("sort", "Invalid sort criterion");
            }

            if (!seen.add(parts[0])) {
                throw invalid("sort", "Duplicate sort property");
            }

            Sort.Direction direction = switch (parts[1]) {
                case "asc" -> Sort.Direction.ASC;
                case "desc" -> Sort.Direction.DESC;
                default -> throw invalid(
                        "sort",
                        "Direction must be asc or desc");
            };

            orders.add(new Sort.Order(direction, parts[0]));
        }

        if (!seen.contains("id")) {
            orders.add(Sort.Order.asc("id"));
        }

        return Sort.by(orders);
    }

    private PagingInputException invalid(
            String field,
            String message) {
        return new PagingInputException(field, message);
    }
}
```

Exception class used in the snippets:

```java
public class PagingInputException extends RuntimeException {

    private final String field;

    public PagingInputException(
            String field,
            String message) {
        super(message);
        this.field = field;
    }

    public String getField() {
        return field;
    }
}
```

The parser does not call `getFirst` to silently discard repeated `page` or `size` values. It also catches integer overflow before constructing `PageRequest`.

With maximum `page` 1000 and maximum `size` 100, offset is capped at 100000. This is an illustrative limit; real thresholds should reflect the endpoint's contract and operational capacity.

If public field names differ from entity properties, map through an explicit allowlist. Never pass arbitrary client strings directly into repository property paths.

## 5. Use DTOs to Control Paginated JSON

Do not treat every serialization detail of a `Page` implementation as a stable application JSON contract.

One option is using dedicated DTOs. Projects using framework-supported paging representations also need to configure and test their chosen representation explicitly.

Example DTO types:

```java
import java.math.BigDecimal;

public record ProductRow(
        Long id,
        String name,
        BigDecimal price) {
}
```

```java
public record SortRule(
        String property,
        String direction) {
}
```

```java
import java.util.List;
import java.util.Locale;

import org.springframework.data.domain.Page;

public record PageResponse<T>(
        List<T> content,
        int number,
        int size,
        long totalElements,
        int totalPages,
        boolean first,
        boolean last,
        boolean hasNext,
        List<SortRule> sort) {

    public static <T> PageResponse<T> from(Page<T> page) {
        List<SortRule> sortRules = page.getSort().stream()
                .map(order -> new SortRule(
                        order.getProperty(),
                        order.getDirection().name()
                                .toLowerCase(Locale.ROOT)))
                .toList();

        return new PageResponse<>(
                List.copyOf(page.getContent()),
                page.getNumber(),
                page.getSize(),
                page.getTotalElements(),
                page.getTotalPages(),
                page.isFirst(),
                page.isLast(),
                page.hasNext(),
                sortRules);
    }
}
```

The DTO preserves distinct fields:

- `size`: the page size per the pagination contract.
- `content.size()`: the actual number of items on the page.
- `totalElements`: total matching elements.
- `totalPages`: corresponding total page count.

The last page may contain one item while `size` remains 2. An out-of-range page has empty `content` while `totalElements` remains greater than 0.

If the data layer returns `Slice`, do not invent a fake total element count in the DTO. Use an output contract matching the information `Slice` actually provides.

## 6. Controller and Error JSON

Service contract for the example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface ProductCatalog {
    Page<ProductRow> findPage(Pageable pageable);
}
```

Controller:

```java
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {

    private final PagingQueryParser parser;
    private final ProductCatalog catalog;

    public ProductController(
            PagingQueryParser parser,
            ProductCatalog catalog) {
        this.parser = parser;
        this.catalog = catalog;
    }

    @GetMapping("/products")
    public PageResponse<ProductRow> list(
            @RequestParam
            MultiValueMap<String, String> query) {

        return PageResponse.from(
                catalog.findPage(parser.parse(query)));
    }
}
```

Error DTO and handler:

```java
public record PagingError(
        String code,
        String field,
        String message) {
}
```

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class PagingErrorHandler {

    @ExceptionHandler(PagingInputException.class)
    public ResponseEntity<PagingError> invalidPaging(
            PagingInputException exception) {

        return ResponseEntity.badRequest().body(
                new PagingError(
                        "INVALID_PAGING",
                        exception.getField(),
                        exception.getMessage()));
    }
}
```

The handler only translates the defined input exception into HTTP 400. Do not catch all exceptions and return 400, because store access failures or programming bugs are not client parameter syntax errors.

Messages in the example do not expose database queries, stack traces, or internal persistence class names.

## 7. HTTP Test Harness Using MockMvc

The following harness sets up the controller in standalone mode to test request mapping, parser, handler, and JSON. It does not automatically load full Spring Boot configuration, security filters, or custom application resolvers.

```java
import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ProductControllerPagingTest {

    private ProductCatalog catalog;
    private MockMvc mvc;

    @BeforeEach
    void setUp() {
        catalog = mock(ProductCatalog.class);

        mvc = MockMvcBuilders.standaloneSetup(
                new ProductController(
                        new PagingQueryParser(),
                        catalog))
                .setControllerAdvice(new PagingErrorHandler())
                .build();
    }

    private ProductRow row(long id, String name, String price) {
        return new ProductRow(
                id,
                name,
                new BigDecimal(price));
    }

    private void givenPage(
            List<ProductRow> rows,
            long total) {

        when(catalog.findPage(any(Pageable.class)))
                .thenAnswer(invocation -> {
                    Pageable request = invocation.getArgument(0);

                    return new PageImpl<>(
                            rows,
                            request,
                            total);
                });
    }

    @Test
    void validRequestHasExpectedJsonAndPageable()
            throws Exception {

        givenPage(
                List.of(
                        row(105L, "Charger", "40.00"),
                        row(104L, "Hub", "30.00")),
                5);

        mvc.perform(get("/products")
                        .param("page", "0")
                        .param("size", "2")
                        .param("sort", "price,desc", "id,asc"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.content.length()").value(2))
                .andExpect(jsonPath("$.content[0].id").value(105))
                .andExpect(jsonPath("$.content[1].id").value(104))
                .andExpect(jsonPath("$.number").value(0))
                .andExpect(jsonPath("$.size").value(2))
                .andExpect(jsonPath("$.totalElements").value(5))
                .andExpect(jsonPath("$.totalPages").value(3))
                .andExpect(jsonPath("$.first").value(true))
                .andExpect(jsonPath("$.last").value(false))
                .andExpect(jsonPath("$.hasNext").value(true))
                .andExpect(jsonPath("$.sort[0].property")
                        .value("price"))
                .andExpect(jsonPath("$.sort[0].direction")
                        .value("desc"))
                .andExpect(jsonPath("$.sort[1].property")
                        .value("id"));

        ArgumentCaptor<Pageable> captured =
                ArgumentCaptor.forClass(Pageable.class);

        verify(catalog).findPage(captured.capture());

        Pageable request = captured.getValue();

        assertThat(request.getPageNumber()).isZero();
        assertThat(request.getPageSize()).isEqualTo(2);
        assertThat(request.getOffset()).isZero();
        assertThat(request.getSort().toList())
                .containsExactly(
                        Sort.Order.desc("price"),
                        Sort.Order.asc("id"));
    }
}
```

This test confirms the controller passes the right `Sort` down to the service. It does not prove the database sorted properly, because the service data is mocked.

The tests in the following sections belong to this same class.

## 8. Testing Defaults and Tie-Breaker Sort Keys

When no query parameters are present:

```java
@Test
void missingParametersUseThePublishedDefaults()
        throws Exception {

    givenPage(
            List.of(row(101L, "Cable", "10.00")),
            1);

    mvc.perform(get("/products"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.number").value(0))
            .andExpect(jsonPath("$.size").value(20))
            .andExpect(jsonPath("$.sort[0].property").value("id"))
            .andExpect(jsonPath("$.sort[0].direction").value("asc"));

    ArgumentCaptor<Pageable> captured =
            ArgumentCaptor.forClass(Pageable.class);

    verify(catalog).findPage(captured.capture());

    assertThat(captured.getValue().getPageNumber()).isZero();
    assertThat(captured.getValue().getPageSize()).isEqualTo(20);
    assertThat(captured.getValue().getSort())
            .isEqualTo(Sort.by(Sort.Order.asc("id")));
}
```

When the client sends only `sort=price,desc`, add a test confirming the final `Sort` is:

```text
price DESC, id ASC
```

When the client already sends `sort=id,desc`, the parser must keep `id DESC` without appending `id ASC` a second time.

The tie-breaker key ensures deterministic ordering when prices tie. It does not automatically create a stable snapshot if rows are inserted or deleted between paginated requests.

## 9. Testing JSON of the Last Page and Both Empty Forms

### 9.1. Partially Filled Final Page

```java
@Test
void finalPageKeepsRequestedSize()
        throws Exception {

    givenPage(
            List.of(row(105L, "Charger", "40.00")),
            5);

    mvc.perform(get("/products")
                    .param("page", "2")
                    .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(1))
            .andExpect(jsonPath("$.number").value(2))
            .andExpect(jsonPath("$.size").value(2))
            .andExpect(jsonPath("$.totalElements").value(5))
            .andExpect(jsonPath("$.totalPages").value(3))
            .andExpect(jsonPath("$.last").value(true))
            .andExpect(jsonPath("$.hasNext").value(false));
}
```

### 9.2. No Matching Data

```java
@Test
void noMatchesProduceAnEmptyArrayAndZeroTotal()
        throws Exception {

    givenPage(List.of(), 0);

    mvc.perform(get("/products")
                    .param("page", "0")
                    .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content").isArray())
            .andExpect(jsonPath("$.content.length()").value(0))
            .andExpect(jsonPath("$.totalElements").value(0))
            .andExpect(jsonPath("$.totalPages").value(0))
            .andExpect(jsonPath("$.hasNext").value(false));
}
```

### 9.3. Out-of-Range Page

```java
@Test
void pageBeyondTheEndPreservesTheNonzeroTotal()
        throws Exception {

    givenPage(List.of(), 5);

    mvc.perform(get("/products")
                    .param("page", "3")
                    .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(0))
            .andExpect(jsonPath("$.number").value(3))
            .andExpect(jsonPath("$.size").value(2))
            .andExpect(jsonPath("$.totalElements").value(5))
            .andExpect(jsonPath("$.totalPages").value(3))
            .andExpect(jsonPath("$.hasNext").value(false));
}
```

The example chooses to return HTTP 200 with a valid empty page. If your API has a different policy, test the published policy.

Do not turn all empty content into HTTP 404. Querying a list with zero matching items differs from retrieving a single nonexistent resource.

JSON should also consistently keep `content: []` rather than sometimes returning an empty array, sometimes returning `null`, or omitting the field altogether.

## 10. Testing Numeric Bounds and Format Errors

Cases to include:

| Parameter | Valid at boundaries | Invalid |
|---|---|---|
| `page` | `0`, `1000` | `-1`, `1001`, `1.5`, empty, non-numeric string |
| `size` | `1`, `100` | `0`, `-1`, `101`, `2.5`, empty |
| Both | Integer strings within allowed range | Numeric strings overflowing integer range |

You can use parameterized tests for values sharing the same expected behavior.

Additional imports:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
```

Example:

```java
@ParameterizedTest
@ValueSource(strings = {
        "-1", "1001", "1.5", "", "abc",
        "999999999999999999999999"
})
void invalidPageIsRejectedBeforeCallingTheCatalog(
        String value) throws Exception {

    mvc.perform(get("/products")
                    .param("page", value))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.code")
                    .value("INVALID_PAGING"))
            .andExpect(jsonPath("$.field").value("page"));

    verifyNoInteractions(catalog);
}

@ParameterizedTest
@ValueSource(strings = {"0", "-1", "101", "2.5", "", "abc"})
void invalidSizeIsRejectedBeforeCallingTheCatalog(
        String value) throws Exception {

    mvc.perform(get("/products")
                    .param("size", value))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                    .value("INVALID_PAGING"))
            .andExpect(jsonPath("$.field").value("size"));

    verifyNoInteractions(catalog);
}
```

Include tests that accept the exact minimum and maximum valid values, not only rejection tests. If the implementation accidentally rejects `size = 100` too, the invalid-input suite would still pass.

`verifyNoInteractions(catalog)` confirms invalid input is blocked before the data layer. Checking only HTTP 400 misses cases where the application queried the store before returning an error.

## 11. Testing Repeated Parameters and Multiple Sort Criteria

Scalar and collection parameters follow different rules:

```text
page=0&page=1
    -> error per the illustrative contract

sort=price,desc&sort=id,asc
    -> two valid sort criteria
```

Example of a repeated scalar parameter:

```java
@Test
void repeatedPageIsRejected()
        throws Exception {

    mvc.perform(get("/products")
                    .param("page", "0", "1"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.field").value("page"));

    verifyNoInteractions(catalog);
}
```

Sort tests should cover:

| Input | Expected result |
|---|---|
| `price,desc` | `price DESC` then `id ASC` |
| `name,asc` and `price,desc` | Preserves order of both criteria then appends `id ASC` |
| `id,desc` | Only `id DESC` |
| `price,asc` and `price,desc` | HTTP 400 due to duplicate property |
| Four sort values | HTTP 400 due to exceeding criteria limit |
| `price` | HTTP 400 due to missing direction |
| `price,` | HTTP 400 due to empty direction |
| `price,asc,extra` | HTTP 400 due to invalid structure |
| `price,sideways` | HTTP 400 |
| `customer.password,asc` | HTTP 400 due to disallowed property |

Under the example's strict syntax policy, `price, ASC` is also invalid. If the application intends to trim or accept case-insensitive directions, update the contract and tests accordingly.

In tests using `.param(...)`, you supply already-parsed request parameter values to MockMvc. Add tests on the real HTTP path when you want to verify URL encoding, special characters, or whether a proxy alters the query string.

## 12. Input Limits Are More Than Just Page Size

Even a small page size can produce an expensive query if the page is too deep or sorting requires heavy work.

Limits to review per endpoint:

- Maximum page size.
- Maximum page number or offset.
- Maximum number of sort criteria.
- Allowlist of supported sort properties and directions.
- Maximum filter string length.
- Maximum number of IDs in a set filter.
- Allowed query date/time range.
- Permission to use full-data export endpoints.

The example does not support `limit`, `unpaged`, or `all` as query parameters. Those parameters are rejected under the unsupported-parameter rule; clients cannot turn on unbounded queries on their own.

If a product offers an export endpoint, define and test the export's own resource contract. Never treat allowing an enormous `size` as a safe substitute.

Size limits also do not replace authorization or rate limiting. Those are distinct responsibilities and must be tested where they are actually enforced.

## 13. Test the JSON Contract Instead of Snapshotting Every Detail

A JSON test should prioritize:

- Published field names and types.
- The `content` array and item ordering.
- Metadata needed for navigation.
- How optional or null fields are represented when part of the contract.
- Absence of internal fields or unauthorized data.
- Appropriate content type and HTTP status.

Do not assert the order of keys inside a JSON object if the API makes no guarantee about key order. Conversely, element order inside `content` and sort criteria order are meaningful and must be verified.

If using snapshot tests, scope snapshots to the public contract. Snapshotting an entire entity can accidentally turn persistence fields or lazy relationships into part of the API.

For numeric data, verify field semantics. For example, an ID defined as a string should stay a string; `totalElements` should not turn into a string just for display convenience.

You can include sentinel data to catch internal field leaks. Creating and returning `ProductRow` helps constrain output, yet tests must still verify the application's actual mapping path.

## 14. Error JSON Is Also a Contract

Example input error:

```json
{
  "code": "INVALID_PAGING",
  "field": "size",
  "message": "Value is outside the allowed range"
}
```

In tests, prefer asserting `code`, `field`, and status. If `message` is localized or reworded over time, only pin exact message text when the product treats it as a mandatory contract.

Verify error responses never leak:

- Stack traces.
- Query text.
- Table names or connection details.
- Secret values from the request.
- Serialized exception objects.

Never convert database errors into input errors just to keep every response at HTTP 400. That misleads clients about retryability and hides system failures.

If the API uses a different error-body standard, unify handlers and tests around that standard rather than maintaining inconsistent error formats across the same endpoint group.

## 15. Standalone Tests Do Not Verify the Application's Real Web Configuration

The standalone MockMvc examples in this lesson test the controller together with components registered directly.

An additional test group using a real context needs to confirm:

- The right parser or argument resolver is registered.
- The right defaults and maximum sizes are loaded from the active profile.
- The right `ObjectMapper` and naming strategy are used.
- Global exception handlers actually take effect.
- Security filters, tenant context, and interceptors run.
- 0-based vs. 1-based page configuration matches the contract.
- When multiple `Pageable` parameters exist, qualifiers and parameter names do not collide.

If using `Pageable` directly in a controller, context tests must go through the resolver serving that endpoint. Constructing a `PageRequest` manually and calling the Java method skips HTTP parameter resolution.

Nor should you register a different resolver inside tests just to make tests pass while production configuration lacks the matching change.

For endpoints requiring authentication, set up an appropriate test identity. HTTP 401 or 403 blocked by security before reaching the controller does not prove the parser handles `page` or `size` properly.

## 16. Connect Web Tests with Repository Tests

The test suite can be divided into complementary groups:

| Group | Verifies |
|---|---|
| Parser unit tests | Parsing, numeric bounds, repeated parameters, allowed sort list |
| Controller tests | HTTP status, accurate service invocation, and JSON |
| Web context tests | Real resolver, mapper, handler, and filter configuration |
| Repository integration tests | Store executes filter conditions, sorting, offsets, and limits |
| Selective end-to-end flows | A real request flows through the key layers to the test backend |

A controller test using mocks must not be described as having tested store queries.

For example, the HTTP test verifies `Sort` is `price DESC, id ASC`. The repository integration test needs a fixture with two products sharing the same price to confirm the store applies the tie-breaker properly.

Similarly, the controller test preserves `totalElements = 5` from a mocked `Page`. The repository test confirms that total is computed accurately on real data, especially when queries involve joins or custom count queries.

You do not need to repeat every input combination at every layer. Place each assertion at the layer capable of catching that defect class, and maintain a few integrated flows to verify the layers connect properly.

## 17. Mistakes That Let Tests Pass While Endpoints Stay Broken

| Testing practice | Remaining gap |
|---|---|
| Calling the controller directly in Java | Does not test HTTP binding |
| Checking only HTTP 200 | JSON or `Pageable` can be wrong |
| Checking only content length | Order, page number, or total can be wrong |
| Having only oversized-value rejection tests | Valid boundary values might also be rejected |
| Using a mock returning an already-sorted list | Does not verify backend executes sorting |
| Generating expected JSON from the response object itself | Can repeat the exact same mapping bug |
| Manually supplying a default `Pageable` in tests | Skips resolver configuration |
| Checking only 400 without verifying the service | Query may already have run with dangerous input |
| Using the same expected total for all empty pages | Fails to distinguish no data from out-of-range |
| Accepting any property name from clients | Can expose internal structure or build unsupported queries |

Expected values must come from the defined contract, never computed by the same logic the test is trying to verify.

## 18. Practice Exercise

For a paginated endpoint in your application:

1. Write a contract table for `page`, `size`, `sort`, and defaults.
2. Decide explicitly whether oversized `size` is rejected or normalized.
3. Verify the first page, a middle page, and the last page at the HTTP layer.
4. Verify an empty JSON array when there are no results.
5. Verify an out-of-range page preserves total > 0 if that is your chosen contract.
6. Test negative numbers, decimals, empty values, and integer overflow.
7. Test repeated scalar parameters and multiple sort criteria.
8. Test disallowed sort properties.
9. Confirm invalid inputs never invoke the data layer.
10. Run a test group against the project's real web configuration.
11. Pair with repository integration tests on the corresponding store to confirm sorting and pagination execute properly.

After each test, identify which part of the contract it protects and which part still requires another testing layer.

## 19. Key Takeaways

A paginated endpoint must be tested from query parameters all the way to public JSON. Commons provides data abstractions, while the application owns input limits and result representation.

Reliable testing distinguishes defaults, normalization, and rejection; preserves `Page` metadata; rejects out-of-contract sorts; and verifies the real web configuration in use.

Empty results, partially filled last pages, and invalid requests are normal scenarios to design explicitly rather than ad-hoc edge exceptions.
