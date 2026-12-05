# Testing Filter Limits, Field Scopes, and Data Contracts

## 1. Testing What Clients and the Data Layer Actually Observe

In the **Web Filters and Payloads** chapter of the **SPRING_DATA_COMMONS** module, a properly working endpoint requires more than just receiving a `Predicate`, DTO, or projection.

You must verify simultaneously:

- Do filters have the published semantics, cardinality, and scope?
- Which fields are permitted to be filtered, sorted, written, or returned?
- Are invalid requests handled per contract before mutating data?
- Are tenant isolation, ownership, and mandatory server conditions preserved when requests omit or fail filters?
- Do output JSON and pagination metadata match the schema clients rely on?

A unit test calling the controller directly bypasses HTTP mapping, argument resolvers, message converters, and MVC validation. `MockMvc` passes through `DispatcherServlet` in a simulated Servlet environment and is suitable for verifying those steps; see the [MockMvc overview](https://docs.spring.io/spring-framework/reference/testing/mockmvc/overview.html).

This lesson uses Java 17, Spring MVC, Boot 3.5, and Commons 3.5. Snippets with a real repository use JPA as a concrete example. For other data modules, keep the testing goals and adapt fixtures, transactions, and query mechanisms to that module.

The illustrative tests serve as acceptance criteria for an API implementing the described policies. They do not claim that behaviors such as rejecting unknown keys or returning business error codes are provided automatically by Spring Data.

## 2. Write the Contract Before Writing Assertions

### 2.1. GET List Contract

Suppose `GET /products` has the following policy:

| Component | Example contract |
| --- | --- |
| `name` | Single value, 1 to 64 characters, case-insensitive substring search |
| `status` | Up to 20 repeated values, each `ACTIVE` or `ARCHIVED`; multiple values mean `in` |
| Opened filter keys | `name`, `status` |
| Other control keys | `page`, `size`, `sort` |
| Unpublished keys | Rejected with `400`, not silently ignored |
| `page` | Non-negative integer, 0-based |
| `size` | 1 to 100; exceeding returns `400` |
| Sort | Only `id`, `name`, `price`; at most two `Sort.Order` entries |
| Data scope | Always includes a server-resolved tenant condition |
| Response | `content` and `page` metadata; each element has only `id`, `name`, `price`, `status` |

The numbers 64, 20, and 100 are choices of this lesson's API, not universal defaults of Commons.

In this example, the number of `status` values is counted by how many values the request sends, including duplicates. This decision prevents deduplication from inadvertently skewing limit policies.

### 2.2. POST Creation Contract

Suppose `POST /products` receives JSON:

```json
{
  "name": "Keyboard Mini",
  "price": 100000.00,
  "tags": ["office", "compact"]
}
```

The example's policy:

| Component | Contract |
| --- | --- |
| `name` | Required, non-whitespace, max 80 characters |
| `price` | Required, non-negative |
| `tags` | Required, max 8 elements; each element has a length limit |
| Writable fields | Only `name`, `price`, `tags` |
| Server-managed fields | ID, tenant, initial status, and auditing metadata |
| Out-of-contract JSON fields | Rejected with `400` in the example configuration |
| Invalid requests | Must not create or modify data |

Never reuse a single field list for everything. A returned field is not necessarily writable; a sortable field is not necessarily filterable.

### 2.3. Error Contract

Example filter-limit error:

```json
{
  "code": "INVALID_QUERY",
  "message": "Invalid query parameter",
  "fieldErrors": [
    {
      "field": "status",
      "code": "TOO_MANY_VALUES"
    }
  ]
}
```

The example uses `INVALID_BODY` for invalid payloads. These are application-designed codes that the exception handler must implement.

Assert status codes, error codes, and relevant fields. Do not lock tests onto full localized prose messages or internal exception strings if they are not part of the public contract.

## 3. Distinguishing Four Field Scopes

| Scope | Typically involved mechanisms | What to prove |
| --- | --- | --- |
| Filterable fields | `QuerydslBindings` and query parameter validation policy | Only published paths participate in the predicate |
| Sortable fields | `Pageable`/`Sort` resolver and separate sort validation | No internal paths leak via `sort` |
| Writable fields | Request DTO, projection/form binding, mapper, and service | Clients cannot alter tenant, ID, or auditing |
| Returned fields | Response DTO/projection and serializer | JSON contains no out-of-schema fields |

The `QuerydslBindings` allowlist controls building predicates from paths. It does not automatically protect sort, request bodies, or output JSON.

In the Commons 3.5 builder, unavailable paths can be ignored. Therefore, to test that `tenantId=8` must return `400`, the application needs a separate request-key validation policy. See [QuerydslPredicateBuilder](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslPredicateBuilder.java).

Similarly, `maxPageSize` on the resolver may clamp the resolved value instead of rejecting the request. If the contract requires `size=101` to return `400`, inspect the input value before only seeing the resolver-normalized value.

For form/model binding, `WebDataBinder.setAllowedFields(...)` belongs to that binding path. Do not assume it also filters JSON fields read by Jackson. Spring recommends dedicated input models and controlling bound fields; see [model design in the InitBinder documentation](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-initbinder.html).

## 4. Test Data Must Be Able to Distinguish Bugs

An overly uniform dataset can let a broken filter still return the expected row count.

Use this fixture:

| ID | Tenant | Name | Price | Status | Internal note |
| --- | --- | --- | --- | --- | --- |
| 41 | 7 | Keyboard Mini | 100000 | ACTIVE | NOTE-41 |
| 42 | 7 | Mouse Pro | 200000 | ARCHIVED | NOTE-42 |
| 51 | 8 | Keyboard Mini | 100000 | ACTIVE | NOTE-51 |
| 52 | 8 | Desk | 300000 | ACTIVE | NOTE-52 |

This design helps catch:

- Missing name condition: `name=key` would also return product 42.
- Missing tenant condition: product 51 has the same name and status as 41 so it would leak in.
- Broken multi-status handling: a two-status request might lose product 42.
- Field leakage: internal note values are distinct so they are recognizable in responses.
- Wrong total metadata: tenant 7 has two products, while the entire store has four.

Use a deterministic sort order, such as `id ASC`, whenever assertions depend on order. For tests caring only about the result set, compare sets of IDs rather than arbitrary store ordering.

## 5. Choosing the Test Level Based on What Needs Proof

| Test level | Suitable for | Does not prove on its own |
| --- | --- | --- |
| Policy/mapper unit test | Value-count limits, lengths, cardinality, and field mapping | Actual resolvers, conversions, and serializers |
| `@WebMvcTest` with mock collaborators | HTTP status, DTO validation, and error schema in web slice | Repository metadata and predicate execution in store |
| `@SpringBootTest` + `@AutoConfigureMockMvc` + real repository | Binding through MVC, execution conditions, tenant, and output JSON | Reverse proxy or real HTTP container limits |
| HTTP test via real server | URI/body limits, URL decoding, and deployment config | Automatic transaction rollback across client and server |

`@WebMvcTest` limits which components are loaded. When testing Querydsl bindings, ensure required customizers, Q-types, and metadata are present; do not assume a default web slice includes the full repository setup. See [WebMvcTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/web/servlet/WebMvcTest.html).

`@SpringBootTest` combined with `@AutoConfigureMockMvc` lets you exercise the application context with simulated requests. When switching to a real server on `RANDOM_PORT`, client and server may run in different transactions; transaction annotations on tests do not automatically roll back writes committed by the server. Details are in [Boot testing documentation](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

## 6. MockMvc Integration Test Skeleton

Assume the application already has:

- A `ProductRepository` supporting the queries under test.
- A `Product` domain with the fixture constructor below and matching JPA mapping.
- `ProductStatus` containing `ACTIVE`, `ARCHIVED`.
- An application interface `TenantScope` with `Long requiredTenantId()`.
- Endpoints and error handlers implementing the section 2 contract.

The test uses a dedicated initially empty database with transaction rollback per synchronous test. The domain constructor in the example is a fixture convention and must be adapted to your project's entity.

```java
package example.catalog;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;
import java.util.List;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Transactional
@Import(ProductWebContractTest.FixedTenant.class)
@WithMockUser(authorities = {"products:read", "products:write"})
class ProductWebContractTest {

    @Autowired MockMvc mvc;
    @Autowired ProductRepository repository;
    @Autowired EntityManager entityManager;

    @BeforeEach
    void seed() {
        repository.saveAll(List.of(
                new Product(41L, 7L, "Keyboard Mini",
                        new BigDecimal("100000"), ProductStatus.ACTIVE,
                        "NOTE-41"),
                new Product(42L, 7L, "Mouse Pro",
                        new BigDecimal("200000"), ProductStatus.ARCHIVED,
                        "NOTE-42"),
                new Product(51L, 8L, "Keyboard Mini",
                        new BigDecimal("100000"), ProductStatus.ACTIVE,
                        "NOTE-51"),
                new Product(52L, 8L, "Desk",
                        new BigDecimal("300000"), ProductStatus.ACTIVE,
                        "NOTE-52")));

        entityManager.flush();
        entityManager.clear();
    }

    @Test
    void nameFilterKeepsTenantScope() throws Exception {
        mvc.perform(get("/products")
                        .param("name", "key")
                        .param("sort", "id,asc"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content.length()").value(1))
                .andExpect(jsonPath("$.content[0].id").value(41))
                .andExpect(jsonPath("$.page.totalElements").value(1));
    }

    @Test
    void emptyFilterStillKeepsTenantScope() throws Exception {
        mvc.perform(get("/products").param("sort", "id,asc"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content.length()").value(2))
                .andExpect(jsonPath("$.content[0].id").value(41))
                .andExpect(jsonPath("$.content[1].id").value(42))
                .andExpect(jsonPath("$.page.totalElements").value(2));
    }

    @Test
    void clientCannotSelectAnotherTenant() throws Exception {
        mvc.perform(get("/products").param("tenantId", "8"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedTenant {

        @Bean
        @Primary
        TenantScope fixedTenantScope() {
            return () -> 7L;
        }
    }
}
```

`flush` and `clear` ensure queries run against synchronized database state rather than merely reading objects cached in the persistence context.

The fixed tenant bean verifies whether the service enforces the tenant condition. It **does not test** how the application derives the tenant from the logged-in identity; a separate test is needed for that step. `@WithMockUser` provides identity and authorities in tests and does not create tenant policies on its own.

Do not mock the repository to return exactly two rows for the tests above and conclude the tenant predicate is correct. To prove filters are actually executed, you need a real repository and data capable of exposing mistakes.

## 7. Testing Filter Limits Right at the Boundary

The following methods can be added to the section 6 test class, along with JUnit parameterized test imports and matching matchers.

### 7.1. Name Length and Empty Values

```java
@ParameterizedTest
@CsvSource({"64,200", "65,400"})
void nameLengthBoundary(int length, int expectedStatus) throws Exception {
    mvc.perform(get("/products").param("name", "a".repeat(length)))
            .andExpect(status().is(expectedStatus));
}

@Test
void blankNameIsRejectedInsteadOfRemovingTheFilter() throws Exception {
    mvc.perform(get("/products").param("name", ""))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
}

@Test
void repeatedNameIsRejectedByTheApiContract() throws Exception {
    mvc.perform(get("/products").param("name", "key", "mouse"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
}
```

Additional imports:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
```

The `400` assertions here verify the chosen API policy. Framework defaults might ignore an empty value or `first(...)` bindings might use only the first value; therefore, tests must prove the request validation layer prevents those behaviors from overriding the contract.

Also add whitespace-only cases per the API's normalization rules. `""`, `" "`, and an empty element inside a repeated parameter list do not necessarily take the exact same processing branch.

### 7.2. Multiple Status Values

```java
@Test
void twentyStatusValuesAreAccepted() throws Exception {
    String[] values = java.util.stream.IntStream.range(0, 20)
            .mapToObj(i -> i % 2 == 0 ? "ACTIVE" : "ARCHIVED")
            .toArray(String[]::new);

    mvc.perform(get("/products")
                    .param("status", values)
                    .param("sort", "id,asc"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(2))
            .andExpect(jsonPath("$.content[0].id").value(41))
            .andExpect(jsonPath("$.content[1].id").value(42));
}

@Test
void twentyOneStatusValuesAreRejected() throws Exception {
    String[] values = java.util.Collections.nCopies(21, "ACTIVE")
            .toArray(String[]::new);

    mvc.perform(get("/products").param("status", values))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_QUERY"))
            .andExpect(jsonPath("$.fieldErrors[0].field").value("status"));
}
```

The fixture includes both statuses in tenant 7. Thus, the first test verifies `in` semantics, not merely that HTTP returns `200`.

If the error handler may return multiple errors in non-deterministic order, replace the first-element assertion with checking the set of error fields. Avoid creating brittle dependencies on error array order when the contract does not specify one.

Also add an invalid enum case, such as `status=UNKNOWN`. It tests type conversion and error handling, distinct from a valid filter that finds no matching records.

### 7.3. Page Size and Sort Require Separate Tests

```java
@Test
void pageSizeAboveTheContractIsRejected() throws Exception {
    mvc.perform(get("/products").param("size", "101"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
}

@Test
void internalSortFieldIsRejected() throws Exception {
    mvc.perform(get("/products").param("sort", "internalNote,asc"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
}

@Test
void aSingleSortParameterCannotHideThreeOrders() throws Exception {
    mvc.perform(get("/products").param("sort", "id,name,price,asc"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
}
```

A single `sort` parameter can contain multiple properties. A limit of two `Sort.Order` entries must check the actual order count, not just how many times the `sort` key appears.

Add cases for `size=1`, `size=100`, `size=0`, `page=-1`, numeric overflow, and multiple values on parameters required to be single-valued. Each case needs a clear expectation: reject or normalize. This lesson chooses rejecting out-of-contract values.

### 7.4. Enforce Limits Before the Protected Step

If value counting only runs inside the controller body after `@QuerydslPredicate` has already converted the entire request, it fails to bound the cost of the binding step itself.

For limits meant to protect binding, place the policy at an appropriate point before argument resolution, such as an interceptor or filter designed for the endpoint. Also verify that out-of-limit requests never reach the query step or mutate data.

You can use mock collaborators in web tests or query counters in integration environments to observe this. Do not rely on a tight timing assertion on a developer machine as sole proof.

## 8. Testing Writable Field Scope of JSON Payloads

### 8.1. The Request DTO Must Reflect Exact Writable Fields

Example DTO for the POST contract:

```java
package example.catalog;

import java.math.BigDecimal;
import java.util.List;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateProductRequest(
        @NotBlank @Size(max = 80) String name,
        @NotNull @DecimalMin("0.00") BigDecimal price,
        @NotNull @Size(max = 8)
        List<@NotBlank @Size(max = 24) String> tags) {
}
```

The controller method must trigger validation, for example with `@Valid @RequestBody CreateProductRequest request`, backed by a compatible Bean Validation provider. MVC supports validation for `@RequestBody`; see [RequestBody documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html).

Omitting `tenantId` from the DTO helps separate client-written data from server-managed data. However, omitting a field from the DTO does not automatically prove requests with extra fields will be rejected.

With the standard Jackson 2 path in Boot 3.5, one configuration option for rejecting unknown properties is:

```yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true
```

The application must still use the right mapper without annotations or custom converters overriding that policy. Jackson feature configuration via properties is applied by [Boot's JacksonAutoConfiguration](https://raw.githubusercontent.com/spring-projects/spring-boot/v3.5.0/spring-boot-project/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/jackson/JacksonAutoConfiguration.java).

Tests must load the same actual policy as the application. Enabling the feature only in tests to make assertions pass while client-facing configuration differs leads to false conclusions.

### 8.2. Test Each Server-Managed Field Independently

A payload sending six forbidden fields simultaneously might be rejected because of just one field. That does not prove the other five fields are protected too.

Add to the test class:

```java
@Autowired
com.fasterxml.jackson.databind.ObjectMapper objectMapper;

static java.util.stream.Stream<org.junit.jupiter.params.provider.Arguments>
serverManagedFields() {
    return java.util.stream.Stream.of(
            org.junit.jupiter.params.provider.Arguments.of("id", 9001L),
            org.junit.jupiter.params.provider.Arguments.of("tenantId", 8L),
            org.junit.jupiter.params.provider.Arguments.of("status", "ARCHIVED"),
            org.junit.jupiter.params.provider.Arguments.of(
                    "internalNote", "CLIENT-NOTE"),
            org.junit.jupiter.params.provider.Arguments.of("createdBy", "client"),
            org.junit.jupiter.params.provider.Arguments.of(
                    "createdDate", "2026-01-01T00:00:00Z"));
}

@ParameterizedTest
@org.junit.jupiter.params.provider.MethodSource("serverManagedFields")
void serverManagedFieldsCannotBeWritten(
        String field, Object value) throws Exception {

    long before = repository.count();

    var body = objectMapper.createObjectNode();
    body.put("name", "New Keyboard");
    body.put("price", 150000);
    body.putArray("tags").add("office");
    body.set(field, objectMapper.valueToTree(value));

    mvc.perform(post("/products")
                    .with(csrf())
                    .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
                    .content(objectMapper.writeValueAsBytes(body)))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_BODY"));

    org.assertj.core.api.Assertions.assertThat(repository.count())
            .isEqualTo(before);
}
```

Additional static imports:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
```

Values supplied for each field are chosen to fit normal data types. Intentionally sending a nonsensical type might only detect a type conversion error rather than proving the field itself is disallowed.

`csrf()` supports tests where Spring Security and CSRF are active. It allows the request to reach the step under test; never mistake a `403` CSRF error for payload validation working. See [testing CSRF with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html).

### 8.3. Testing Validation Boundaries and Post-Request State

Minimum matrix for the DTO:

| Input | Expected per contract |
| --- | --- |
| `name` missing, null, or whitespace-only | `400 INVALID_BODY` |
| 80-character name | Valid if remaining fields are valid |
| 81-character name | `400 INVALID_BODY` |
| Negative `price` | `400 INVALID_BODY` |
| `price` equal to 0 | Valid |
| `tags` with 8 valid elements | Valid |
| `tags` with 9 elements | `400 INVALID_BODY` |
| An empty tag or one longer than 24 characters | `400 INVALID_BODY` |
| Malformed JSON | `400` per published error schema |

After a rejected request, verify row counts and critical fields remained unchanged. For update endpoints, an unchanged row count can still hide a wrongful update; re-read the target record.

After a valid creation request, take the ID from the response, re-read the record, and verify server-assigned tenant, correct initial status, and accurate writable fields. If auditing is enabled, verify auditor and timestamp fields per configured mechanism rather than comparing exactly against an uncontrolled system clock.

Declaring `BigDecimal` does not guarantee all JSON strings are rejected: Jackson may have coercion rules. If the contract requires a JSON number and forbids numeric strings, configure coercion appropriately and test both forms.

## 9. Payload Projections and Collections Need Separate Test Suites

### 9.1. Supported JSONPaths Must Be Tested Over HTTP

Example payload-reading interface:

```java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.web.JsonPath;
import org.springframework.data.web.ProjectedPayload;

@ProjectedPayload
public interface ProductPayload {

    @JsonPath({"$.name", "$.product.name"})
    String getName();

    @JsonPath({"$.price", "$.product.price"})
    BigDecimal getPrice();

    @JsonPath({"$.tags", "$.product.tags"})
    List<String> getTags();
}
```

The example illustrates two data shapes. Compatible JSONPath dependencies and converters for your version are required; see [Commons web databinding](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/core-extensions-web.html).

For an endpoint actually using this projection, verify:

- Both flat and nested payloads pass the right values into the business command.
- Missing paths, null paths, and wrong-type paths are handled per contract.
- When both locations appear together, precedence or ambiguity rejection rules are explicitly enforced.
- An unrelated object like `audit.name` does not accidentally alter the product name.
- Fields outside getters are never forwarded into domain writes.
- Collection limits are still enforced on the payload-processing path.

Overly broad JSONPath expressions such as `$..name` can read names in multiple locations. If the contract only supports two specific locations, tests must prove data outside those two locations does not alter business values.

Do not assume projection getters automatically run all validation. If the application relies on constraints on projections or proxies, verify those constraints actually run. An alternative is reading the projection and constructing a command with explicit validation before writing.

Jackson DTO unknown-property settings also do not prove JSONPath projections reject extra fields: the two payload-reading paths use different mechanisms.

### 9.2. Distinguishing Collection Binding from Request Parameters vs. JSON Arrays

For projections bound from request/form parameters, keys like `tags[0]`, `tags[1]` can go through `ProxyingHandlerMethodArgumentResolver` and `MapDataBinder`.

Current Commons documentation describes a default limit of 1024 elements for collection-like binding and the `spring.data.web.projection.collection-limit` property, configured via `spring.properties` or a system property. Check against the exact version supporting that feature; do not assume every patch release of a Commons line has the exact same mechanism.

This limit belongs to that binding path and does not replace `@Size(max = 8)` on arrays in JSON DTOs or byte limits on the whole request.

When your version supports it and the application sets a collection limit of 8, the test suite should cover:

| Form/projection input shape | Purpose |
| --- | --- |
| Contiguous indices from 0 to 6 | Below-boundary case |
| Contiguous indices from 0 to 7 | Exact-boundary case |
| Index 8 present | Out-of-bounds collection case |
| Single key `tags[8]` sent alone | Catches counting based only on submitted key count |
| Nested collections | Checks limits on the structure the binder actually allocates |

Under a rejection policy, out-of-bounds cases must return a clearly handled input error, write no partial data, and never surface as an unexpected server error.

The property is read by the resolver per version-specific rules and usually needs to exist before resolver/context initialization. Do not assume adding a similar name to `@SpringBootTest(properties = ...)` is always equivalent to a Spring property or JVM system property read by that component.

When testing different limit settings, account for context caching and resetting shared configuration. Tests must prove the limit is actually enforced, not merely that a config string was declared.

## 10. Verifying Exact Output Fields and Metadata

Checking only that one secret field is absent fails to catch new internal fields added later. For a response with a closed schema, asserting the exact field set is much stronger.

Additional imports:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;
```

Using the `objectMapper` injected into the test class:

```java
@Test
void responseContainsOnlyThePublishedFields() throws Exception {
    String json = mvc.perform(get("/products")
                    .param("page", "0")
                    .param("size", "1")
                    .param("sort", "id,asc"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.content.length()").value(1))
            .andExpect(jsonPath("$.content[0].id").value(41))
            .andExpect(jsonPath("$.content[0].price").isNumber())
            .andExpect(jsonPath("$.content[0].status").isString())
            .andExpect(jsonPath("$.page.number").value(0))
            .andExpect(jsonPath("$.page.size").value(1))
            .andExpect(jsonPath("$.page.totalElements").value(2))
            .andExpect(jsonPath("$.page.totalPages").value(2))
            .andReturn()
            .getResponse()
            .getContentAsString(StandardCharsets.UTF_8);

    JsonNode root = objectMapper.readTree(json);

    assertThat(fieldNames(root))
            .containsExactlyInAnyOrder("content", "page");

    assertThat(fieldNames(root.path("page")))
            .containsExactlyInAnyOrder(
                    "size", "number", "totalElements", "totalPages");

    for (JsonNode product : root.path("content")) {
        assertThat(fieldNames(product))
                .containsExactlyInAnyOrder(
                        "id", "name", "price", "status");
    }
}

private static Set<String> fieldNames(JsonNode node) {
    assertThat(node.isObject()).isTrue();

    Set<String> fields = new HashSet<>();
    node.fieldNames().forEachRemaining(fields::add);
    return fields;
}
```

Asserting that content has one item ensures the field-set check does not degrade into an empty loop that always passes.

Total metadata must reflect the tenant-scoped dataset, not the entire store total. With tenant 7 having two products and page size 1, total pages is 2. An endpoint returning the right first record while counting totals across all tenants still violates the contract.

If the API intentionally allows adding compatible fields, adjust the schema policy accordingly. Do not use a closed schema merely because tests are easy to write; the choice must come from the data contract.

Also verify:

- Pages with no results preserve array types and proper metadata.
- Which page-numbering convention requests use and which responses use.
- Sort and filters do not let other tenants' data leak into metadata or content.
- Responses from DTOs, projections, or `VIA_DTO` mode actually match the published shape.
- Error payloads do not leak internal notes, queries, or stack traces outside the contract.

Changing pagination schemas must be treated as a client communication change. Identical Java return types do not guarantee runtime JSON remains unchanged.

## 11. Error Contracts Must Be Tested Independently

A useful error matrix:

| Case | What to assert |
| --- | --- |
| Unpublished query key | Status and `INVALID_QUERY`; no unintended search executed |
| Malformed enum or number | Input error, not turned into an empty filter |
| Too many values | Exact limit, exact error field |
| Malformed JSON or invalid field | Body error code per contract, no data created |
| Missing authorization | Real authentication/authorization policy; not confused with validation |
| Valid search with no results | `200` with empty page per contract, distinct from invalid request |
| Store unreachable | Appropriate operational error; not mapped to "no data" |

For application errors, you can add assertions:

```java
.andExpect(jsonPath("$.code").value("INVALID_QUERY"))
.andExpect(jsonPath("$.message").isString())
.andExpect(jsonPath("$.trace").doesNotExist())
```

Do not assert only `is4xxClientError()` across all cases. If a payload request is blocked by CSRF with `403`, that test has not tested body validation. If a wrong URL returns `404`, it has not tested filter limits either.

Requests using `@WithMockUser` in examples focus on endpoint logic. Another group of tests is needed to verify real access control, including unauthenticated callers, missing authorities, and deriving the tenant from the principal. [Spring Security documentation on identity in MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html) describes mechanisms supporting these tests.

Avoid catching every exception and turning it into the same `400`. That can hide programming bugs, connection failures, or mapping errors under the guise of an invalid request.

## 12. Limits That Need Testing Outside MockMvc

`MockMvc.param(...)` injects parameters into a simulated request; it does not prove a reverse proxy or container enforces limits on actual URIs.

Similarly, passing a prebuilt byte array into `MockMvc.content(...)` does not prove body read limits on a live HTTP transport.

| Limit | Required test level |
| --- | --- |
| Filter value count and decoded length | HTTP application test, plus pre-binding policy check if needed |
| Total URI/query string length | Request through real server/container or matching deployment path |
| Body byte count | Real HTTP through the component responsible for enforcing the limit |
| Deeply nested JSON | Actual parser and config, not just DTO validation |
| Projection/form collections | Matching resolver/binder in the exact target version |
| Arrays in JSON DTOs | Message converter alongside collection validation |
| Sort order count, page size | Application resolver and policy |
| Query cost or count limits | Integration against store and representative data |

Codes like `413` for oversized bodies or `414` for overly long URIs must be documented per deployment configuration. They are not behaviors guaranteed automatically by Commons for every endpoint.

When testing limits, use sizes immediately below the boundary, at the boundary, and one unit over. There is no need to allocate massive payloads just to test a small limit.

Also distinguish:

- String length in units used by Java or the validator.
- Character counts per business conventions.
- UTF-8 byte length on the wire.

The `"a".repeat(...)` tests in this lesson intentionally use ASCII to establish simple clear boundaries. APIs accepting Vietnamese text from users should add Unicode, combining diacritics, and normalization rules if they affect the contract.

## 13. Maintaining Tests as Domains and Versions Change

A small change in an entity can alter the web surface if the API relies on broad bindings. Therefore, whenever adding new fields, renaming aliases, or changing customizers, re-verify affected contracts.

Several valuable additional checks:

- Reordering `status` values while keeping the same set does not change the result set under deterministic sorting.
- Expanding the filtered status set may expand results within the tenant, without introducing another tenant's records.
- Adding a valid `AND` condition never widens the full result set.
- Changing non-writable fields in requests must not alter server-managed data.
- Adding an internal field to the domain must not automatically expose it in closed responses.

For result-set relationship checks, compare the full set or a well-controlled scope. Comparing only the first page can mislead because pagination shifts records across pages.

If integration tests run on a different database than production, identify cases that must be re-verified on the real engine: string comparison, sorting, nulls, numeric precision, and Querydsl operations that stores translate differently. Commons provides abstractions, not identical physical behavior across all backends.

After upgrading versions, maintain a clear separation between:

1. Behavior the framework actually supports in that version.
2. Policies the application explicitly adds.
3. The contract published to clients.

A failing test may indicate configuration is no longer loaded, mappers changed, resolvers normalize differently, or customizers are no longer selected as before. Never update assertions to match new output before confirming whether the change aligns with the contract.

## 14. Completion Criteria for a Test Suite

A test suite can be considered sufficient for its chosen scope when it demonstrates the following outcomes:

| Scope | Required evidence |
| --- | --- |
| Filters | Both semantic correctness and format-error cases, not just HTTP success |
| Limits | Below-boundary, exact-boundary, and over-boundary cases at the enforcing component |
| Field scopes | Separates filter, sort, write input, and output |
| Tenant | Other tenants have records easily matching filters; both content and totals are scoped |
| Payloads | Missing/null/wrong-type/extra-field cases alongside valid cases |
| Data impact | Rejected requests neither create nor mutate out-of-contract data |
| JSON | Asserts fields, data types, metadata, and errors per chosen schema |
| Environment | Tests load the actual resolvers, converters, customizers, and policies under test |

A solid test suite clarifies what the API accepts, what it rejects, and what data may cross each boundary. Only when those boundaries are tested with requests and data capable of exposing bugs are Spring Data Commons web abstractions used reliably in the context of real repositories and data stores.
