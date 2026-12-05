# Testing custom endpoints with valid, missing, and invalid inputs

A custom Actuator endpoint may return the right result when invoked directly in Java yet fail over HTTP because parameter names were not preserved during compilation, a required parameter is missing, or an input string cannot convert to the expected type. Input testing must exercise Actuator's mapping and conversion layer in addition to business logic.

This lesson uses Spring Boot 3.5, Spring MVC, JUnit Jupiter, and `TestRestTemplate` as its baseline. The goal is testing three input groups—valid, missing, and wrong type—while confirming rejected inputs never reach the service. Write operations and path selectors are shown as extensions of the same approach.

## 1. Understand Actuator's conversion boundary

A request passes through several layers:

```text
HTTP request
    |
    v
Access permissions and endpoint mapping
    |
    v
Extract values from query / JSON / selector
    |
    v
Check required parameters and convert types
    |
    v
Invoke operation method
    |
    v
Business validation and call service
    |
    v
Build HTTP response
```

For custom endpoints, operation parameters are required by default. You can use a suitable nullable annotation to mark optional parameters. If a required parameter is missing or cannot convert to the target type, Actuator does not call the operation method and returns HTTP 400 on the corresponding HTTP path. [Spring Boot: Receiving Input](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom.receiving-input).

HTTP 400 is not the only evidence to verify. When the goal is preventing bad input from mutating the system, verify whether the business service was invoked or not.

Also distinguish input errors from 401/403 authorization errors, 404 routing errors, and server errors. A request blocked by security never exercises the type converter merely because it carries an invalid query.

## 2. Define a clear input contract

Suppose there is an endpoint reading pool capacity:

```text
GET /actuator/capacity
```

Operation contract:

| Parameter | Java type | Required? | Meaning in example |
|---|---|---|---|
| `pool` | `String` | Yes | Name of the pool to read. |
| `maxEntries` | `int` | Yes | Entry limit to read, validated by business rules at the appropriate layer. |
| `includeInactive` | `Boolean` nullable | No | Defaults to `false` in operation code if omitted. |

A valid request:

```http
GET /actuator/capacity?pool=orders&maxEntries=3&includeInactive=true
```

Questions to answer before writing tests:

- Which default applies when an optional parameter is omitted?
- Are empty strings accepted?
- Do zero, negative numbers, or overly large numbers have business constraints?
- How are unknown or repeated parameters handled?
- Is invalid input guaranteed not to invoke the service?
- Which callers are allowed to use the endpoint?

“Convertible to `int`” and “valid by business rules” are two different things. The converter accepts `-1` as a valid `int`, yet business logic may still forbid it.

## 3. Sample operation and backing service

Illustrative business interface:

```java
import java.util.Map;

public interface CapacityReader {

    Map<String, Object> read(
            String pool,
            int maxEntries,
            boolean includeInactive);
}
```

Endpoint adapter:

```java
import java.util.Map;

import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.lang.Nullable;

@Endpoint(id = "capacity")
public final class CapacityEndpoint {

    private final CapacityReader reader;

    public CapacityEndpoint(CapacityReader reader) {
        this.reader = reader;
    }

    @ReadOperation
    public Map<String, Object> read(
            String pool,
            int maxEntries,
            @Nullable Boolean includeInactive) {
        return reader.read(
                pool,
                maxEntries,
                Boolean.TRUE.equals(includeInactive));
    }
}
```

`@Nullable Boolean` allows distinguishing an absent input value. Operation code explicitly normalizes to `false` unless `true`; Actuator does not guess `false` as a default for arbitrary parameters.

The endpoint must be registered as a Spring bean, such as via a `@Bean` method in app configuration. The integration test sample below uses `@Import` to register the endpoint class directly. If the application already defines this bean, maintain one consistent registration rather than creating a duplicate endpoint ID.

The example does not yet constrain the valid domain of `maxEntries`. That intentionally separates binding tests from business validation tests; production deployments need an appropriate resource-bounding policy.

## 4. Preserve parameter names during compilation

Actuator needs names like `pool` and `maxEntries` to map inputs into operations. Java endpoints must be compiled with `-parameters`. Using the Spring Boot Maven parent or Gradle plugin properly typically configures this, yet custom builds must verify it. [Spring Boot: Custom Endpoint Parameters](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom.receiving-input).

Illustrative Maven compiler configuration when a project needs it explicitly:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

Do not treat debug symbols as a reliable substitute for the parameter-names contract. If binding fails only in the CI artifact, compare how the real endpoint is compiled rather than only how the IDE compiles tests.

Actuator's technology-neutral operations are not ordinary MVC controllers. Do not add `@RequestParam` or `@RequestBody` assuming all `@RestController` binding rules apply identically.

## 5. Minimal test case matrix

| Group | Illustrative input | Expected operation behavior in lesson |
|---|---|---|
| All parameters present | `pool=orders&maxEntries=3&includeInactive=true` | 200; service receives `orders`, 3, true. |
| Optional omitted | `pool=orders&maxEntries=3` | 200; service receives `false` for last arg. |
| Missing pool | `maxEntries=3` | 400; service not called. |
| Missing maxEntries | `pool=orders` | 400; service not called. |
| Missing both required | No query string | 400; service not called. |
| Invalid integer | `maxEntries=abc` | 400; service not called. |
| Int overflow | `maxEntries=2147483648` | 400; service not called. |
| Invalid boolean | `includeInactive=maybe` | 400; service not called. |

All invalid examples keep the remaining parameters valid to isolate the cause. If a request both omits `pool` and passes an invalid `maxEntries`, HTTP 400 does not indicate which branch was actually tested.

Do not assume every boolean string besides `true`/`false` is rejected. Conversion services may accept other representations per their rules. Pick a value clearly outside the contract to test, and define custom validation if the API requires a stricter boolean format.

## 6. Integration test over real HTTP

This requires Actuator, web, and `spring-boot-starter-test` from the matching Spring Boot version. Place the test in a package where `@SpringBootApplication` is found, or specify the application class on `@SpringBootTest`.

The sample below assumes the HTTP caller is permitted to call the read endpoint under test config. If the project enables security, send valid HTTP credentials; do not disable all filters just to make binding tests pass.

```java
import java.net.URI;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.server.port=0",
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=capacity",
                "management.endpoint.capacity.access=read-only"
        })
@Import(CapacityEndpoint.class)
@Execution(ExecutionMode.SAME_THREAD)
class CapacityEndpointBindingHttpTest {

    @Autowired
    TestRestTemplate http;

    @LocalManagementPort
    int managementPort;

    @MockitoBean
    CapacityReader reader;

    @Test
    void bindsValidParameters() {
        given(reader.read("orders", 3, true))
                .willReturn(Map.of("pool", "orders", "available", 7));

        ResponseEntity<JsonNode> response = http.getForEntity(
                endpoint("?pool=orders&maxEntries=3&includeInactive=true"),
                JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("pool").asText())
                .isEqualTo("orders");
        assertThat(response.getBody().path("available").asInt())
                .isEqualTo(7);
        verify(reader).read("orders", 3, true);
    }

    @Test
    void appliesDefaultWhenOptionalParameterIsAbsent() {
        given(reader.read("orders", 3, false))
                .willReturn(Map.of("pool", "orders", "available", 7));

        ResponseEntity<JsonNode> response = http.getForEntity(
                endpoint("?pool=orders&maxEntries=3"),
                JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        verify(reader).read("orders", 3, false);
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "",
            "?pool=orders",
            "?maxEntries=3"
    })
    void rejectsMissingRequiredParameters(String query) {
        ResponseEntity<String> response = http.getForEntity(
                endpoint(query), String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.BAD_REQUEST);
        verifyNoInteractions(reader);
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "?pool=orders&maxEntries=abc",
            "?pool=orders&maxEntries=2147483648",
            "?pool=orders&maxEntries=3&includeInactive=maybe"
    })
    void rejectsValuesThatCannotBeConverted(String query) {
        ResponseEntity<String> response = http.getForEntity(
                endpoint(query), String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.BAD_REQUEST);
        verifyNoInteractions(reader);
    }

    private URI endpoint(String query) {
        return URI.create("http://127.0.0.1:"
                + managementPort + "/actuator/capacity" + query);
    }
}
```

`@MockitoBean` replaces or registers the service bean in the test context. The real endpoint adapter still executes, so mocking does not bypass the binding layer under test. If multiple beans of the same type exist, specify the exact bean or qualifier. [Spring Framework: MockitoBean](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html).

Invalid-input cases read responses as strings to check status without locking down error body schemas. Error bodies can be shaped by error handlers or server config. The primary goal is HTTP 400 and zero service invocations.

Each test needs a clean mock per framework reset rules. Do not run tests concurrently if they share mocks or application state without isolation.

## 7. Why is calling Java directly not enough?

A call like the following bypasses query-to-int conversion:

```java
endpoint.read("orders", 3, true);
```

The Java compiler already enforces argument types on direct calls. This does not test `maxEntries=abc`, parameter-name metadata, HTTP routing, or endpoint exposure.

Unit tests remain useful for:

- Which default an operation maps an absent optional parameter to.
- Ensuring the service receives the resolved arguments.
- Ensuring business errors are handled by the adapter as designed.

Integration tests must traverse real requests to verify the remaining layers. Do not build a fake controller accepting query params in place of the endpoint and conclude Actuator bound properly.

## 8. Distinguishing missing, empty, null, and wrong type

These inputs are not equivalent:

```text
No query key pool
pool=
pool=%20%20
```

A required `String` parameter states that a value must be present in binding; it does not create a business rule “cannot be empty or whitespace-only.” Inspect how transport and converters represent edge cases, then enforce an explicit policy.

Similarly, in JSON:

```json
{}
```

differs from:

```json
{
  "pool": null
}
```

and differs from:

```json
{
  "pool": ""
}
```

Do not lump all three into a single test named “missing” if they require distinct contracts. For primitives like `int`, missing, `null`, and unconvertible values must all be tested via the real input path; do not assume a primitive defaults to `0` from HTTP just because Java fields default to `0`.

For numbers, separate further:

- Unparseable as an integer.
- Out of `int` range.
- Parseable yet violating business domain, such as negative or exceeding allowed cap.

Only the first two belong to the lesson's type-conversion tests. The last requires validation rules implemented and tested separately.

## 9. Business validation is not automatic from the operation signature

For example, business rules might specify:

```text
pool must be in the supported list
maxEntries must be between 1 and 100
```

A `String` and an `int` in the signature do not express these two constraints. Add validation in the adapter or service per design and define how errors map to HTTP.

Do not assume throwing `IllegalArgumentException` from a service always produces HTTP 400 like binding errors. A business exception thrown inside an operation follows a different path than Actuator rejecting input before calling the method. Error mapping needs explicit testing.

If using Bean Validation, method validation, converters, or web-specific extensions, verify they actually apply to the bean and invocation path. Do not assume every MVC controller annotation works identically on a technology-neutral `@Endpoint`.

Validation tests should also assert side effects:

- Were external dependencies called?
- Was state modified before detecting invalid input?
- Do error details leak resource names or sensitive contents?

A 400 returned after configuration was already mutated violates the “reject with no side effects” contract.

## 10. Extending to @WriteOperation and JSON bodies

A write operation can accept simple parameters from top-level JSON properties:

```java
@WriteOperation
public Map<String, Object> configure(
        String pool,
        int maxEntries,
        @Nullable Boolean includeInactive) {
    // Call service to update configuration per designed contract.
    return Map.of("accepted", true);
}
```

This illustrates mapping, not a complete business implementation. Matching request:

```http
POST /actuator/capacity
Content-Type: application/json

{
  "pool": "orders",
  "maxEntries": 3,
  "includeInactive": true
}
```

Do not wrap fields inside a nested `request` object expecting it to flatten into operation parameters automatically. Technology-neutral custom endpoints do not arbitrarily bind complex DTOs like MVC controllers; adhere to input types supported by Actuator. [Spring Boot: Custom Endpoint Input](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom.receiving-input).

A write matrix should add:

| Case | Assertion goal |
|---|---|
| JSON with all fields, valid types | Operation invoked with right args and returns contract status/body. |
| Missing required field | 400, mutating service not invoked. |
| Numeric field is invalid string | 400, no side effects. |
| Malformed JSON syntax | Rejected before business logic via HTTP parser path. |
| Unsupported Content-Type | Media type error per actual mapping, not mislabeled as wrong arg type. |
| Missing permissions or invalid CSRF | Security error, tested separately from binding. |

For void operations, writes may return HTTP 204 instead of 200 per Actuator response conventions. Base assertions on the signature and contract rather than hard-coding one status for every operation.

When testing POST over real HTTP, `@WithMockUser` on the test thread does not authenticate network requests. Supply credentials, tokens or sessions, and valid CSRF. Never disable all security to mask an authorization failure in tests.

## 11. Extending to path selectors

Suppose an operation has a selector parameter:

```java
@ReadOperation
public Map<String, Object> read(
        @Selector String pool,
        int maxEntries) {
    return reader.read(pool, maxEntries, false);
}
```

The request path could be:

```text
GET /actuator/capacity/orders?maxEntries=3
```

Here `pool` comes from the path segment. Omitting `orders` can fail route matching for that operation, which differs from omitting a query parameter on a matched route.

Therefore, distinguish:

- Path missing selector: test routing and endpoint path matching.
- Required query missing after route matched: test binding.
- Selector value needs conversion yet cannot convert: test corresponding converter.

If the endpoint has multiple operations or fallback handlers, confirm status on missing path segments against actual mappings. Do not assume every flavor of “missing parameter” returns 400.

## 12. Boundary cases driven by the real contract

Beyond the core matrix, pick cases with real risk:

- Duplicate query parameters.
- Unknown parameters ignored or rejected.
- Whitespace, Unicode, or characters needing URL encoding.
- Numbers at `int` bounds or business domain edges.
- Enum parameters or custom types with converters.
- Explicit `null` for optional parameters in JSON.
- Multiple invalid inputs at once and error-reporting policy.

Do not assume extra parameters are rejected automatically. If strict input is required by contract, implement and test enforcement explicitly. Similarly, flexible conversion support is not automatically a bug unless the API mandates a narrower format.

When constructing URLs from non-fixed data, use a URI builder or proper encoding utilities. String concatenation suits only known ASCII queries in samples. Characters like `&`, `+`, or `/` alter request semantics if unencoded in the wrong position.

If using custom converters, unit-test the converter itself and keep a couple of HTTP tests proving the converter is registered for the endpoint. A generic converter bean is not automatically picked up the way you expect if endpoints use dedicated conversion configuration.

## 13. Making assertions strong and stable

A solid assertion for valid input verifies both response output and the arguments received by the service. Returning 200 while calling the service with wrong defaults is still a bug.

A solid assertion for missing or invalid input requires:

```text
Correct HTTP status per contract
+
No side-effecting service invocation
+
No unauthorized leakage of internal details
```

Avoid locking down verbatim framework exception messages unless they are a committed public API. Messages can evolve across versions while status and rejection behavior stay right.

If the application defines a dedicated error envelope on this path, assert stable error codes and required fields. First confirm that error handler actually handles Actuator endpoints; a `@ControllerAdvice` for business controllers is not automatic proof for every endpoint infrastructure.

Do not write assertions accepting 400, 404, and 500 together just to reduce test failures. Those statuses denote distinct failure classes needing separate diagnosis.

## 14. Diagnosing unexpected test behavior

| Symptom | Where to check |
|---|---|
| Even valid input is rejected | Were parameter names preserved, right query/body, right type, and exact casing? |
| 404 instead of 400 | Does endpoint exist, exposed, right management port, and selector route? |
| 401/403 instead of 400 | Did request include required permissions and CSRF? |
| Wrong type yet service still called | Did it actually traverse Actuator binding; does converter accept that value? |
| Absent optional input fails | Were nullable annotation and wrapper type used properly? |
| Passes alone, fails in suite | Mock interactions or leftover state from other tests, parallelism, context cache. |
| POST always fails despite right fields | HTTP method, Content-Type, JSON shape, and security. |
| Fails binding only in CI artifact | Does the real endpoint compiler config preserve parameter names? |
| 200 yet empty body | Did operation or service return null, missing stub, or different return type? |

Start every diagnosis with the actual request and response status. Do not alter the implementation to accept bad input just because a test hit the wrong path or port.

## 15. Check your understanding

**Why doesn't a direct method test taking `int` cover `maxEntries=abc`?**

Because Java calls bypass HTTP input extraction and type conversion. You must send requests through the real endpoint to test that boundary.

**Is a `Boolean` parameter automatically optional just because it is a wrapper type?**

Do not assume so. Use a nullable annotation recognized by Actuator for your version and define defaults explicitly in code.

**Is a 400 response enough to prove there were no side effects?**

No. Verify the service or mutated state. An error thrown post-invocation differs from rejection prior to invocation.

**Is `-1` an `int` type-conversion error?**

No. It parses cleanly as an `int`. Whether `-1` is permitted belongs to business validation.

**Is a missing path selector always identical to a missing required query parameter?**

No. A missing path segment can fail route matching; a missing query on a selected operation is a distinct binding error.

**Should framework error response bodies be asserted as fixed strings across versions?**

Generally no, unless explicitly managed as an application contract. Prefer status codes, stable error codes, and proof the business layer was not invoked.

Input testing for custom Actuator endpoints must bridge parameter contracts to live requests. Keeping mapping errors, conversion errors, and business errors distinct lets your suite pinpoint the broken layer while ensuring rejected data never slips quietly into administrative operations.