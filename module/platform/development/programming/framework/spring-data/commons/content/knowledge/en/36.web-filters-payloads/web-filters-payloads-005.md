# Type Conversion, Multi-Value Parameters, and Invalid Conditions

## Objectives and Scope

A web filter often starts with strings such as `state=ACTIVE`, `minPrice=10.00`, or multiple occurrences of the same parameter. Repositories should not have to guess what those strings mean.

This lesson belongs to the **Web Filters and Payloads** chapter of the **SPRING_DATA_COMMONS** module. The focus is on converting HTTP data into typed conditions, defining multi-value semantics, and rejecting invalid conditions before reaching the data layer.

Spring Data abstractions such as repositories, Querydsl integration, and Query by Example accept conditions in different ways. Execution capabilities still depend on each store module; Commons does not provide an HTTP query language that automatically applies uniformly to every data store.

After this lesson, you will be able to:

1. Distinguish syntax errors, type conversion errors, and cross-condition relationship errors.
2. Specify how repeated parameters, scalars, and collections are interpreted.
3. Handle missing, empty, null, and unsupported values.
4. Build a typed filter along with structured error responses.
5. Properly apply MVC binding, JSON payloads, and Querydsl mechanisms.

The main examples use Java 17 or higher, Spring MVC, and `ProblemDetail` from Spring Framework 6 or higher. The code snippets are meant to be separate source units in the same package during practice.

## 1. Three Stages to Distinguish

~~~mermaid
flowchart LR
    A["Query string or payload"] --> B["Validate parameter names and value counts"]
    B --> C["Type conversion"]
    C --> D["Validate condition relationships"]
    D --> E["Typed filter"]
    E --> F["Add permitted scope"]
    F --> G["Query via store module"]
~~~

Examples:

| Input | Problem |
|---|---|
| `minPrice=ten` | Cannot be converted to a price |
| `state=UNKNOWN` | Not in the set of supported statuses |
| `minPrice=100&maxPrice=10` | Both prices have valid types, but the range is inverted |
| `available=true&available=false` | Scalar received multiple values |
| `state=ACTIVE&state=PAUSED` | Valid if the contract specifies multiple statuses |
| `supplierCost=0` | Condition name is not part of the public contract |
| `createdFrom=2026-01-01` | Missing time-of-day/offset under an offset-based contract |

Conversion only answers "can the string be converted to the target type?". Validation must also answer "are that value and combination of conditions valid for this endpoint?".

A type-valid query also does not prove the caller is allowed to read all matching records. Tenant scope or access permissions must be applied separately.

## 2. Defining the Multi-Value Contract Before Binding

Let's design an illustrative endpoint:

~~~http
GET /products/search?state=ACTIVE&state=PAUSED&minPrice=10.00&maxPrice=100.00&available=true
~~~

Permitted parameters:

| Name | Value count | Type and rules |
|---|---|---|
| `id` | 1 to 50 if present | Standard UUID format; multiple IDs mean IN |
| `state` | 1 to 50 if present | `ACTIVE`, `PAUSED`, or `ARCHIVED`; multiple values mean IN |
| `minPrice` | At most 1 | Non-negative price, up to 12 integer digits and 2 fractional digits |
| `maxPrice` | At most 1 | Same rules as minPrice |
| `createdFrom` | At most 1 | ISO-8601 instant with offset, inclusive lower bound |
| `createdBefore` | At most 1 | ISO-8601 instant with offset, exclusive upper bound |
| `available` | At most 1 | Accepts only lowercase `true` or `false` |

This is the example's policy, not a general Spring MVC default.

Additional conventions:

- Absence of a parameter means no corresponding client condition is added.
- If a parameter is present with no value or only whitespace, the request is invalid.
- Values are trimmed of leading/trailing whitespace before conversion.
- A decoded value longer than 128 characters is rejected in this example.
- Repeated scalars are rejected, even if the values are identical.
- Valid duplicate elements in a collection are deduplicated.
- If one element is invalid, the entire request is rejected; do not drop that element and query the rest.
- Unsupported parameters are rejected.

### IN Within One Field, AND Across Fields

The request:

~~~http
GET /products/search?state=ACTIVE&state=PAUSED&available=true
~~~

is interpreted as:

~~~text
(state = ACTIVE OR state = PAUSED)
AND available = true
AND mandatory server scope conditions
~~~

It does not mean a product must simultaneously have both statuses.

If `state` were a collection property on the domain, "contains any", "contains all", or "non-empty intersection" would be different choices. Do not infer the operator solely from the URL containing multiple values.

### Do Not Implicitly Treat Commas as Delimiters

The example contract uses repeated parameters:

~~~http
?state=ACTIVE&state=PAUSED
~~~

It does not accept `state=ACTIVE,PAUSED` as two statuses. If you want to support CSV, you must define its own syntax, escaping, and limits.

Do not use `Map<String, String>` if you need to preserve all values for a parameter name. `MultiValueMap<String, String>` preserves the list of values, making cardinality checks convenient.

Spring MVC supports reading multiple values and parameter maps as described in [RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html).

## 3. Missing, Empty, false, and null Are Distinct States

| Input | Meaning in the example |
|---|---|
| `available` omitted | Do not add an availability condition |
| `available=false` | Retrieve only records where availability equals false |
| `available=` | Empty value error |
| `available=null` | The string "null", not Java null; invalid |
| `state` omitted | Do not add a client state condition |
| `state=` | Empty element error |
| `state=ACTIVE&state=` | Entire request invalid |

This is why optional filters typically use the wrapper `Boolean` instead of primitive `boolean`. Null can represent "do not add a condition", while false remains a real condition.

Do not use:

~~~java
Boolean.parseBoolean(rawValue)
~~~

as a strict boolean check. That API returns false for many non-true strings, so an input typo could silently turn into a false condition. See [Boolean.parseBoolean](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Boolean.html#parseBoolean(java.lang.String)).

If the API supports filtering records where a property is null, provide an explicit operator or parameter, such as `hasDescription=false`. Do not interpret the string `"null"` as a null operator for every field.

### Do Not "Fix" Invalid Conditions into Broader Queries

If `state=UNKNOWN` is ignored, the request could turn into "no state filter". That differs completely from the client's intent.

Similarly, turning an invalid price into 0 or an invalid time range into no range can produce unexpected result sets. Only use default values when the contract explicitly specifies them.

## 4. Typed Conversion with ConversionService

Spring MVC can convert parameters directly to target types, for example:

~~~java
public Object find(
    @RequestParam("minPrice") BigDecimal minPrice
) {
    // Illustrative signature, not an endpoint implementation yet.
}
~~~

However, when you need to enforce repeated-scalar checks, unknown names, and strict formats together, you can read raw values and convert them explicitly.

`ConversionService` is Spring's type conversion API. `Converter<S, T>` lets you declare a typed rule. Converters must be safe for reuse across requests. See [Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html).

In the example, we create a dedicated conversion service for this filter:

~~~java
public enum ProductState {
    ACTIVE,
    PAUSED,
    ARCHIVED
}
~~~

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.util.UUID;

import org.springframework.core.convert.ConversionService;
import org.springframework.core.convert.support.DefaultConversionService;

public final class ProductFilterConversions {

    private ProductFilterConversions() {
    }

    public static ConversionService create() {
        DefaultConversionService service =
            new DefaultConversionService();

        service.addConverter(
            String.class,
            ProductState.class,
            ProductState::valueOf
        );

        service.addConverter(
            String.class,
            Boolean.class,
            value -> switch (value) {
                case "true" -> Boolean.TRUE;
                case "false" -> Boolean.FALSE;
                default -> throw new IllegalArgumentException(
                    "Expected true or false"
                );
            }
        );

        service.addConverter(
            String.class,
            BigDecimal.class,
            value -> {
                if (!value.matches(
                    "[0-9]{1,12}(\\.[0-9]{1,2})?"
                )) {
                    throw new IllegalArgumentException(
                        "Invalid price format"
                    );
                }
                return new BigDecimal(value);
            }
        );

        service.addConverter(
            String.class,
            Instant.class,
            value -> OffsetDateTime.parse(
                value,
                DateTimeFormatter.ISO_OFFSET_DATE_TIME
            ).toInstant()
        );

        service.addConverter(
            String.class,
            UUID.class,
            value -> {
                UUID result = UUID.fromString(value);

                if (!result.toString().equalsIgnoreCase(value)) {
                    throw new IllegalArgumentException(
                        "Expected canonical UUID form"
                    );
                }

                return result;
            }
        );

        return service;
    }
}
~~~

This conversion service is used directly by the parser in the next section. It is not registered as a global conversion configuration, since other endpoints may have different contracts for prices or booleans.

The price rule intentionally rejects decimal commas, scientific notation, and negative numbers. The two-fractional-digit limit is a choice for this illustrative endpoint, not a rule applicable to every currency.

### Instants Require Explicit Offsets

The two strings:

~~~text
2026-01-01T00:00:00Z
2026-01-01T07:00:00+07:00
~~~

represent the same instant and are normalized to `Instant`. A string without an offset cannot determine the same meaning without an additional timezone convention.

When placing a positive offset in a form-encoded query string, the `+` sign must be encoded properly, such as `%2B07:00`. If a raw plus sign is used, the decoding layer may turn it into a space.

ISO formatters are described in [DateTimeFormatter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/format/DateTimeFormatter.html).

## 5. Filter Model and Structured Errors

After conversion, the filter no longer holds arbitrary strings:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

public record ProductFilter(
    Set<UUID> ids,
    Set<ProductState> states,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    Instant createdFrom,
    Instant createdBefore,
    Boolean available
) {
    public ProductFilter {
        ids = Set.copyOf(ids);
        states = Set.copyOf(states);
    }
}
~~~

In this model:

- An empty set means the client added no membership condition.
- Null on a scalar means no corresponding condition was added.
- False on `available` must still be preserved and applied.

The model does not dictate SQL, MongoDB criteria, or Querydsl expressions. That responsibility belongs to the store module's query adapter.

We define an error that does not echo raw input values:

~~~java
public record FilterViolation(
    String parameter,
    String code,
    String message
) {
}
~~~

~~~java
import java.util.List;

public final class InvalidProductFilter extends RuntimeException {

    private final List<FilterViolation> violations;

    public InvalidProductFilter(List<FilterViolation> violations) {
        super("Invalid product filter");
        this.violations = List.copyOf(violations);
    }

    public List<FilterViolation> violations() {
        return violations;
    }
}
~~~

`code` is a stable machine-readable code for clients to handle. `message` provides a human-readable explanation. Clients should not be forced to match verbatim exception messages from conversion libraries.


## 6. Parser Validating Both Types and Condition Relationships

The parser below uses the same conversion service per element, without letting CSV splitting alter the repeated-parameter contract:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

import org.springframework.core.convert.ConversionFailedException;
import org.springframework.core.convert.ConversionService;
import org.springframework.util.MultiValueMap;

public final class ProductFilterParser {

    private static final int MAX_VALUES = 50;
    private static final int MAX_VALUE_LENGTH = 128;

    private static final Set<String> ALLOWED = Set.of(
        "id",
        "state",
        "minPrice",
        "maxPrice",
        "createdFrom",
        "createdBefore",
        "available"
    );

    private final ConversionService conversions =
        ProductFilterConversions.create();

    public ProductFilter parse(MultiValueMap<String, String> raw) {
        List<FilterViolation> errors = new ArrayList<>();

        for (String name : raw.keySet()) {
            if (!ALLOWED.contains(name)) {
                errors.add(new FilterViolation(
                    name,
                    "unknown_parameter",
                    "Unsupported filter parameter"
                ));
            }
        }

        Set<UUID> ids = many(
            raw, "id", UUID.class, errors
        );

        Set<ProductState> states = many(
            raw, "state", ProductState.class, errors
        );

        BigDecimal minPrice = single(
            raw, "minPrice", BigDecimal.class, errors
        );

        BigDecimal maxPrice = single(
            raw, "maxPrice", BigDecimal.class, errors
        );

        Instant createdFrom = single(
            raw, "createdFrom", Instant.class, errors
        );

        Instant createdBefore = single(
            raw, "createdBefore", Instant.class, errors
        );

        Boolean available = single(
            raw, "available", Boolean.class, errors
        );

        if (minPrice != null && maxPrice != null
                && minPrice.compareTo(maxPrice) > 0) {
            errors.add(new FilterViolation(
                "minPrice",
                "invalid_range",
                "minPrice must not exceed maxPrice"
            ));
        }

        if (createdFrom != null && createdBefore != null
                && !createdFrom.isBefore(createdBefore)) {
            errors.add(new FilterViolation(
                "createdFrom",
                "invalid_range",
                "createdFrom must be before createdBefore"
            ));
        }

        if (!errors.isEmpty()) {
            throw new InvalidProductFilter(errors);
        }

        return new ProductFilter(
            ids,
            states,
            minPrice,
            maxPrice,
            createdFrom,
            createdBefore,
            available
        );
    }

    private <T> T single(
        MultiValueMap<String, String> raw,
        String name,
        Class<T> target,
        List<FilterViolation> errors
    ) {
        if (!raw.containsKey(name)) {
            return null;
        }

        List<String> values = raw.get(name);

        if (values == null || values.size() != 1) {
            errors.add(new FilterViolation(
                name,
                "expected_single_value",
                "Exactly one value is required when present"
            ));
            return null;
        }

        return convert(name, values.get(0), target, errors);
    }

    private <T> Set<T> many(
        MultiValueMap<String, String> raw,
        String name,
        Class<T> target,
        List<FilterViolation> errors
    ) {
        if (!raw.containsKey(name)) {
            return Set.of();
        }

        List<String> values = raw.get(name);

        if (values == null || values.isEmpty()) {
            errors.add(new FilterViolation(
                name,
                "empty_value",
                "At least one value is required when present"
            ));
            return Set.of();
        }

        if (values.size() > MAX_VALUES) {
            errors.add(new FilterViolation(
                name,
                "too_many_values",
                "At most 50 values are allowed"
            ));
            return Set.of();
        }

        Set<T> result = new LinkedHashSet<>();

        for (int index = 0; index < values.size(); index++) {
            T converted = convert(
                name + "[" + index + "]",
                values.get(index),
                target,
                errors
            );

            if (converted != null) {
                result.add(converted);
            }
        }

        return result;
    }

    private <T> T convert(
        String parameter,
        String raw,
        Class<T> target,
        List<FilterViolation> errors
    ) {
        if (raw == null || raw.isBlank()) {
            errors.add(new FilterViolation(
                parameter,
                "empty_value",
                "A non-blank value is required"
            ));
            return null;
        }

        if (raw.length() > MAX_VALUE_LENGTH) {
            errors.add(new FilterViolation(
                parameter,
                "value_too_long",
                "Value exceeds the endpoint limit"
            ));
            return null;
        }

        try {
            T value = conversions.convert(raw.strip(), target);

            if (value == null) {
                errors.add(new FilterViolation(
                    parameter,
                    "invalid_value",
                    "Invalid value for this filter"
                ));
            }

            return value;
        } catch (ConversionFailedException exception) {
            errors.add(new FilterViolation(
                parameter,
                "invalid_value",
                "Invalid value for this filter"
            ));
            return null;
        }
    }
}
~~~

There are several important details:

1. The parser records per-element errors and never returns a partially valid filter.
2. Repeated scalars are detected before picking any value.
3. All errors are checked before constructing a result for the query layer.
4. Configuration bugs such as missing converters are not turned into input errors by an overly broad `catch RuntimeException`.
5. Value count limits are evaluated on the received values before deduplication.

Parser limits are application policies. The HTTP infrastructure still needs appropriate request, parameter count, and size limits; the parser does not replace configuring that infrastructure.

### Price Ranges and Time Ranges Have Different Bounds

The example chooses:

~~~text
minPrice <= price <= maxPrice
createdFrom <= createdAt < createdBefore
~~~

A price range with equal bounds still makes sense: finding an exact price.

A time range with an exclusive upper bound and equal bounds is considered invalid under this endpoint's policy. The parser does not automatically swap the two bounds.

Another API might choose to return an empty set for certain ranges instead of raising an error. What matters is that documentation, validator, and query follow the exact same convention.

## 7. Translating Errors into Structured HTTP Responses

The controller advice handles only the input exception produced by the example parser:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductFilterErrorAdvice {

    @ExceptionHandler(InvalidProductFilter.class)
    public ResponseEntity<ProblemDetail> invalidFilter(
        InvalidProductFilter exception
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more product filter conditions are invalid"
        );

        problem.setTitle("Bad Request");
        problem.setProperty(
            "errors",
            exception.violations()
        );

        return ResponseEntity.badRequest()
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

With the request:

~~~http
GET /products/search?state=ACTIVE&state=UNKNOWN
~~~

the response can be:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "One or more product filter conditions are invalid",
  "errors": [
    {
      "parameter": "state[1]",
      "code": "invalid_value",
      "message": "Invalid value for this filter"
    }
  ]
}
~~~

Appropriate MVC/JSON configuration is needed to render `ProblemDetail` extension properties. See [Spring MVC Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html).

This advice does not cover every error that can happen before the controller, such as malformed JSON bodies, type mismatches on other MVC arguments, or method parameter validation. If the API wants a unified error envelope, handle those categories in the global error policy.

Do not turn database errors into `400` simply because the request has filters. Syntax/condition errors belong to the client; configuration or infrastructure errors must be classified by their true cause.

## 8. Controller Queries Only After Successful Parsing

The ports below keep the example independent of JPA, MongoDB, or a specific store:

~~~java
import java.util.List;

public interface ProductSearchPort {

    List<ProductSummary> search(
        String tenantId,
        ProductFilter filter,
        int limit
    );
}
~~~

~~~java
public record ProductSummary(
    String id,
    String name
) {
}
~~~

~~~java
public interface CurrentTenant {

    String requireTenantId();
}
~~~

Controller:

~~~java
import java.util.List;

import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductSearchController {

    private final ProductFilterParser parser =
        new ProductFilterParser();

    private final ProductSearchPort products;
    private final CurrentTenant currentTenant;

    public ProductSearchController(
        ProductSearchPort products,
        CurrentTenant currentTenant
    ) {
        this.products = products;
        this.currentTenant = currentTenant;
    }

    @GetMapping(
        value = "/products/search",
        produces = "application/json"
    )
    public List<ProductSummary> search(
        @RequestParam MultiValueMap<String, String> parameters
    ) {
        ProductFilter filter = parser.parse(parameters);

        return products.search(
            currentTenant.requireTenantId(),
            filter,
            100
        );
    }
}
~~~

To run a real application, you need implementations of `ProductSearchPort`, `CurrentTenant`, and appropriate authentication/context configuration. The tenant must come from a verified server context, not an arbitrary filter parameter.

The example uses a fixed result limit of 100 to stay focused on filter conditions. It does not provide totals or pagination navigation yet. If adding `page`, `size`, or `sort`, expand the contract and process them in the proper resolver/policy rather than letting the current parser guess.

The parser is reused, while error lists and value sets are local variables per parse invocation. Never store the current request's conditions in shared fields.

## 9. Query Adapter Must Preserve Filter Semantics

The read port implementation can interpret conditions conceptually as:

~~~text
tenant = tenant from server context

AND id IN ids                         if ids is non-empty
AND state IN states                   if states is non-empty
AND price >= minPrice                 if minPrice is present
AND price <= maxPrice                 if maxPrice is present
AND createdAt >= createdFrom          if createdFrom is present
AND createdAt < createdBefore         if createdBefore is present
AND available = available             if available is non-null
~~~

This is a logical description, not directly executable SQL.

When applying boolean values, check:

~~~java
if (filter.available() != null) {
    // Add condition matching the exact true or false value.
}
~~~

If you only add the condition when `Boolean.TRUE.equals(filter.available())`, a request with `available=false` can lose its condition.

Also respect the model's empty-set convention: in this example it represents no client membership condition, not a request to execute an empty IN operator.

### Valid with No Results Differs from Invalid

A filter can be completely valid yet match no products. That case returns an empty result per the endpoint contract, not a conversion error.

Do not assume a combination like `state=ARCHIVED&available=true` is invalid unless business rules explicitly forbid it. Two conditions matching no current rows differs from a semantically invalid condition.

The adapter must use the store module's query/parameter binding APIs. Never concatenate received string values into a manual query string and assume conversion guarantees every aspect of the query.


## 10. JSON Payloads Do Not Go Through the Same Conversion Mechanism

For a JSON-based search API:

~~~http
POST /products/search
Content-Type: application/json
~~~

~~~json
{
  "states": ["ACTIVE", "PAUSED"],
  "minPrice": 10.00,
  "maxPrice": 100.00,
  "available": false
}
~~~

the body is read by an `HttpMessageConverter`. JSON deserialization and its configuration differ from a parser calling `ConversionService` on each query string.

Example request DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record ProductSearchRequest(
    @Size(min = 1, max = 50)
    Set<@NotNull UUID> ids,

    @Size(min = 1, max = 50)
    Set<@NotNull ProductState> states,

    @DecimalMin("0.00")
    @Digits(integer = 12, fraction = 2)
    BigDecimal minPrice,

    @DecimalMin("0.00")
    @Digits(integer = 12, fraction = 2)
    BigDecimal maxPrice,

    Instant createdFrom,
    Instant createdBefore,
    Boolean available
) {
}
~~~

When using `@Valid @RequestBody ProductSearchRequest request` in a handler, a Bean Validation provider and compatible JSON converter are required. Reading `Instant` also requires time support configured on the converter in use.

In the illustrative DTO:

- Collections must be non-empty if present; null is still allowed since the fields are optional.
- Null elements inside collections are rejected by validation.
- Prices are validated as non-negative and within digit limits.
- Relationships between min/max or two instants still require a cross-field validator.

With `Set`, `@Size` checks element count after deserialization has built the set, not the JSON array length prior to deduplication. If you need an upper bound on submitted elements like the query parser above, accept a `List`, validate size first, and then build a set; body size limits must also be configured in the appropriate infrastructure.

Unsupported JSON field names and duplicate JSON keys are governed by the JSON parser/converter policy. A record does not automatically guarantee unknown fields cause errors. If the contract requires rejecting them, configure and test that mechanism separately; multiple values in a payload should be represented by defined arrays.

If the contract must distinguish an omitted field from a field with JSON null, a record with ordinary nullable values is insufficient to preserve presence information. A model or mechanism that tracks presence is needed.

Do not stringify every payload field and feed it back into the query parser just to share code. Share validation/semantics on the typed model, while handling HTTP syntax in each adapter.

### Error Categories Can Occur at Different Stages

| Category | Example |
|---|---|
| Unreadable payload | Malformed JSON or value cannot convert to target type |
| Single-field constraint | Negative price or collection too large |
| Cross-field constraint | minPrice greater than maxPrice |
| Business constraint | Unsupported operator for the chosen field |
| Data scope | Caller cannot apply a condition or read a dataset |

Bean Validation typically runs after the body has been deserialized into an object. Therefore, do not expect a business constraint to handle strings that already failed in the converter earlier.

See [RequestBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html) and [Spring MVC Validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html).

### Spring Data's Projected Payload

Spring Data Web Support can also bind payloads into interface projections with `@ProjectedPayload` and JSONPath expressions, when the required dependencies are present.

Example of an interface reading source data:

~~~java
import java.util.List;

import org.springframework.data.web.JsonPath;
import org.springframework.data.web.ProjectedPayload;

@ProjectedPayload
public interface SearchPayload {

    @JsonPath("$.states")
    List<String> getStates();

    @JsonPath("$.minPrice")
    String getMinPrice();
}
~~~

This example only describes extracting values from a suitably structured payload; it does not validate statuses, prices, counts, or cross-condition relationships.

After extraction, pass data through the chosen conversion/validation steps before building a query. Having getters on a projection does not prove values satisfy the business contract.

Infrastructure registration and dependencies are described in [Spring Data Web Databinding Support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html#core.web.binding).

## 11. Querydsl: first and all Must Match Multi-Value Semantics

For stores with Querydsl integration, Spring Data can build a `Predicate` from the query string via web support. This feature requires Querydsl infrastructure and compatible domain/Q-types; it does not apply implicitly to every repository.

`QuerydslBindings` enables customization:

- `first(...)` processes a single value, taking the first value when multiple values exist.
- `all(...)` receives the values to construct a combined predicate.

Thus, using `first(...)` does not mean repeated scalars are rejected. If the contract forbids repetition, check cardinality at an appropriate point that still observes the raw request.

Example customizer for two membership properties:

~~~java
import java.util.Optional;

import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;

public final class PublicProductBindings
    implements QuerydslBinderCustomizer<QProduct> {

    @Override
    public void customize(
        QuerydslBindings bindings,
        QProduct root
    ) {
        bindings.excludeUnlistedProperties(true);
        bindings.including(root.id, root.state);

        bindings.bind(root.id)
            .all((path, values) ->
                Optional.of(path.in(values))
            );

        bindings.bind(root.state)
            .all((path, values) ->
                Optional.of(path.in(values))
            );
    }
}
~~~

`QProduct` here is the Q-type generated for the Querydsl-capable application domain. This is an illustrative alternative configuration, not a required component of the parser in section 6. When using it, attach the customizer to the actual binding, such as via `@QuerydslPredicate`'s `bindings` attribute.

Allowing a property to be bound differs from guaranteeing "unknown properties always produce 400". An allowlist restricts which paths can participate in binding, but does not replace input validation error policies.

In addition, the resolver building the predicate may run before the controller body is invoked. Do not assume a raw parameter check inside the controller body always runs before resolver conversion errors.

Method API contracts are documented in [QuerydslBindings](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/binding/QuerydslBindings.html).

### Do Not Implicitly Infer a Range from Two Values

A binding receiving two numbers could be designed as:

- Two equality values joined with OR.
- Two bounds of a range.
- An invalid combination if the property may only be specified once.

Parameter names, element counts, and bound ordering must be published. Never assume every two-element collection represents a range.

For time ranges in this lesson, distinctly named parameters `createdFrom` and `createdBefore` make the meaning clearer than relying on position in an undocumented list.

## 12. Query by Example Does Not Replace Every Filter

Query by Example fits certain needs for querying by probe properties and matchers. It does not automatically turn every filter model into a language supporting IN, ranges, and arbitrary condition groups.

Do not copy `ProductFilter` into an entity and expect:

- A set of statuses to become IN on a scalar.
- minPrice/maxPrice to automatically become two bounds on the same property.
- An internal OR group to be preserved.
- Default primitives to always be interpreted as no condition.

In particular, primitives such as boolean false may be treated as values to match, whereas nullable wrappers help preserve the "no condition" concept when designed properly.

Choose query abstractions based on store capabilities and required semantics. Review the limitations in [Spring Data Commons — Query by Example](https://docs.spring.io/spring-data/commons/reference/query-by-example.html).

## 13. Testing Valid and Invalid Requests

A converter unit test only checks single-value conversion. Also test the HTTP path to confirm repeated parameters are preserved, the advice returns the proper error, and invalid requests never call the data layer.

Example using the controller, parser, and advice from earlier sections:

~~~java
import java.util.List;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;

class ProductFilterWebTest {

    private final ProductSearchPort products =
        mock(ProductSearchPort.class);

    private MockMvc web() {
        CurrentTenant tenant = () -> "tenant-a";

        return standaloneSetup(
                new ProductSearchController(products, tenant)
            )
            .setControllerAdvice(new ProductFilterErrorAdvice())
            .build();
    }

    @Test
    void keepsSeveralStatesAndFalse() throws Exception {
        when(products.search(
                eq("tenant-a"),
                any(ProductFilter.class),
                eq(100)
            ))
            .thenReturn(List.of());

        web().perform(get("/products/search")
                .param("state", "ACTIVE", "PAUSED")
                .param("available", "false"))
            .andExpect(status().isOk());

        ArgumentCaptor<ProductFilter> captured =
            ArgumentCaptor.forClass(ProductFilter.class);

        verify(products).search(
            eq("tenant-a"),
            captured.capture(),
            eq(100)
        );

        assertEquals(
            Set.of(ProductState.ACTIVE, ProductState.PAUSED),
            captured.getValue().states()
        );

        assertEquals(
            Boolean.FALSE,
            captured.getValue().available()
        );
    }

    @Test
    void rejectsAnInvalidElementWithoutQuerying() throws Exception {
        web().perform(get("/products/search")
                .param("state", "ACTIVE", "UNKNOWN"))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON
            ))
            .andExpect(jsonPath("$.errors[0].parameter")
                .value("state[1]"))
            .andExpect(jsonPath("$.errors[0].code")
                .value("invalid_value"));

        verifyNoInteractions(products);
    }

    @Test
    void rejectsRepeatedScalar() throws Exception {
        web().perform(get("/products/search")
                .param("minPrice", "10", "20"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors[0].code")
                .value("expected_single_value"));

        verifyNoInteractions(products);
    }

    @Test
    void rejectsAnInvertedRange() throws Exception {
        web().perform(get("/products/search")
                .param("minPrice", "100")
                .param("maxPrice", "10"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.errors[0].code")
                .value("invalid_range"));

        verifyNoInteractions(products);
    }
}
~~~

This sample requires JUnit, Mockito, spring-test, JSONPath, and an appropriate JSON converter. It is practice code, not a test report run against a specific store application.

Standalone setup tests only the components passed directly into the test. It does not prove authentication, global converter configuration, or Querydsl resolvers in the full application context are working properly.

### Additional Input Matrix to Test

| Request or scenario | Result per example contract |
|---|---|
| No filters | No client conditions; server scope and result limit still apply |
| `available=false` | Preserves false condition |
| `available=maybe` | 400 |
| `state=ACTIVE,PAUSED` | 400 because the endpoint does not use CSV |
| `state=ACTIVE&state=ACTIVE` | Valid, deduplicated |
| `state=` | 400 |
| `minPrice=` | 400 |
| `minPrice=-1` | 400 |
| `minPrice=1e3` | 400 per this query endpoint's price syntax |
| `minPrice=10&maxPrice=10` | Valid, range equals a single price |
| Two equal time bounds | 400 per the example's range policy |
| Instant without offset | 400 |
| Two instants with different offsets representing the same instant | Normalized to the same instant before comparison |
| Non-canonical UUID | 400 |
| More than 50 values in a collection | 400 |
| Unsupported parameter name | 400 |
| Valid filter with no matching records | Empty result, not a conversion error |

With a real repository, verify the final predicate preserves AND/IN, time bounds, and tenant scope. Parser unit tests do not prove the query adapter applied the model correctly.

## 14. Mistakes That Easily Alter Query Semantics

| Approach | Consequence |
|---|---|
| Reading into a scalar map and dropping repeated values | Can no longer validate cardinality accurately |
| Picking the first element without documenting it | Components may interpret the request differently |
| Dropping unconvertible collection elements | Produces a different query instead of failing |
| Converting unknown booleans to false | Input errors turn into real conditions |
| Turning empty into null for every field | Can no longer distinguish missing from invalid values |
| Automatically swapping two bounds | Hides client errors and hinders diagnosis |
| Using Double for prices needing decimal precision | Can distort comparison semantics |
| Relying implicitly on server default timezone | Same request changes meaning across environments |
| Ignoring all unknown property names | Can accidentally widen filters |
| Letting clients switch tenant via query | Mixes selection conditions with authorized scope |
| Catching all RuntimeExceptions as 400 | Hides programming or configuration bugs |
| Concatenating request values into raw query strings | Bypasses the store's query binding boundaries |

Not every endpoint needs a long custom parser like the example. For simple filters, a typed request DTO and built-in binding may suffice. When using them, still identify the rules that default binding does not validate, especially repeated scalars, unknown fields, and cross-field relationships.

## 15. Hands-on Exercise

Design a data-filtering endpoint matching the capabilities of a store module:

1. List public parameter names and permitted operators.
2. Clearly mark scalars, collections, and rules for repeated parameters.
3. Document conventions for missing, empty, null, and false.
4. Choose number, enum, and instant formats that do not implicitly depend on the environment.
5. Convert each value to the target type, then validate cross-field relationships.
6. Return stable error codes and per-element error locations.
7. Ensure a single invalid element fails the request according to the chosen contract.
8. Enforce data scope from the server context independently of client filters.
9. If using Querydsl or QBE, verify actual capabilities for every operator you intend to support.
10. Test both valid requests with empty results and invalid requests.
11. Verify invalid requests do not invoke the query layer.
12. Publish value-count limits and contract evolution policies.

The principle to keep throughout is: **HTTP data is read with the right cardinality, converted to the right type, and validated semantically before becoming query conditions; repository or store capabilities never replace contracts and validation at the web boundary.**
