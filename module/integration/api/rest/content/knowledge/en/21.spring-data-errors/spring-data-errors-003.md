# Validating Nested Objects, Collections, and Validation Groups

## 1. Why Can @Valid on a Request Body Miss Errors?

An order creation API receives:

```json
{
  "customerId":"c-42",
  "shipping":{"receiver":"","city":"Hà Nội","postalCode":"abc"},
  "items":[{"sku":"SKU-A","quantity":2},{"sku":"","quantity":0}],
  "tags":["gift",""]
}
```

Merely putting `@NotNull` on `shipping` and `@NotEmpty` on `items` **does not validate the inner fields**. You need the right constraints for the **container, elements, and nested objects**, combined with `@Valid` to cascade.

This lesson belongs to the **Spring Data and Errors** chapter of the **INTEGRATION_API_REST** module: practicing REST with Java/Spring, HTTP statuses, data contracts, validation, security, and testing. You will learn how to validate multi-level `List`/`Map` structures, choose `@Validated` groups, return errors with field paths, and test real behavior without repeating all REST theory.


## 2. Root, Container, and Nested Values Are Three Different Levels

| Level | Example Constraint |
|---|---|
| Request root | `@Valid @RequestBody` triggers DTO validation |
| Container | `@NotEmpty @Size(max=50) List<...>` |
| Element | `List<@NotNull …>` forbids null elements |
| Nested object | `@Valid` descends into `sku`/`quantity` |
| Scalar element | `List<@NotBlank String>` forbids blank tags |

`@Valid` **does not forbid null by itself**: cascading skips null references; add `@NotNull` if the object is required. `@NotEmpty` checks that a list has elements, **not that each item is valid**.

Spring Boot 3+/Spring 6+ uses `jakarta.validation.*` and a provider like Hibernate Validator; older projects may use `javax.validation.*`. Choose version-compatible dependencies/providers.


## 3. Complete DTO for Nested Objects and Collections

Example using Java records (Java 17+) and Jakarta Validation:

```java
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

record OrderLineInput(
    @NotBlank String sku,
    @Positive int quantity
) {}

record ShippingInput(
    @NotBlank String receiver,
    @NotBlank String city,
    @NotBlank
    @Pattern(regexp = "[0-9]{5,6}")
    String postalCode
) {}

record CreateOrderInput(
    @NotBlank String customerId,

    @NotEmpty
    @Size(max = 50)
    List<@NotNull @Valid OrderLineInput> items,

    @NotNull @Valid ShippingInput shipping,

    @Size(max = 10)
    List<@NotBlank String> tags
) {}
```

These classes illustrate Java records: compatible Spring/Jackson setups can deserialize JSON into record components; Bean Validation evaluates constraints on them when triggered.

Key points:

- `@NotEmpty` applies to the **List**: null or an empty list is invalid.
- `@Size(max=50)` limits the number of elements; it **does not** check the quantity on each line.
- `List<@NotNull @Valid OrderLineInput>`: forbids null elements and cascades into `sku`/`quantity` for every element.
- `@NotNull @Valid ShippingInput`: shipping must be present, and its inner fields are validated.
- `List<@NotBlank String> tags`: every tag, if the list is sent, must contain non-whitespace text. Because `tags` lacks `@NotNull`, **the entire list can be null** under this DTO.
- `@Positive int quantity` requires a value greater than 0; use `Integer` with `@NotNull` if you must distinguish a missing field from 0 during deserialization.

**Takeaway:** read the Java types and constraints together. No single annotation replaces checking the root, list, item, and inner fields.

## 4. Triggering @Valid on Requests and Nested Relationships

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderInput input) {
        OrderView saved = orders.create(input);
        return ResponseEntity.created(
            java.net.URI.create("/api/orders/" + saved.id())
        ).body(saved);
    }
}
```

`@Valid` on `@RequestBody` triggers root validation; `@Valid` on `shipping` and `items` elements cascades into child fields. If omitted along any edge, deep constraints may not run in that MVC flow.

`OrderService`/`OrderView` are application types. In a real implementation, the service must check authentication, tenant, inventory, and idempotency; **passing validation does not mean order creation is authorized**. Successful resource creation typically returns `201 Created` with `Location`; JSON bodies and security policies must be tested.


## 5. Annotations Do Not Substitute for One Another

| Constraint | Target | Meaning |
|---|---|---|
| `@NotNull` | Reference type | Non-null |
| `@NotEmpty` | String/Collection/Map/Array | Non-null/non-empty |
| `@NotBlank` | String | Has at least one non-whitespace character |
| `@Size(min,max)` | String/collection/map/array | Valid size; **null still passes** |
| `@Positive`/`@Min(1)` | Number | Positive or ≥ 1 |
| `@Email`/`@Pattern` | String | Format check; **null can pass** |

```java
record SignupInput(
    @NotBlank @Email String email,
    @NotEmpty List<@NotBlank String> interests
) {}
```

`@Size(min=1)` or `@Email` alone is insufficient to require a field's presence. `@NotEmpty List<String>` does not forbid `[""]`; an element-level constraint is required. JSON with the wrong numeric type can be rejected by Jackson **before** Bean Validation runs.


## 6. Collection Element Constraints and Multi-Level Nesting

```java
record BatchInput(
    @NotEmpty List<@NotBlank String> orderIds,
    @Size(max=10) Set<@NotBlank String> labels,
    Map<@NotBlank String, @NotNull @Valid ShippingInput> addresses,
    List<@NotEmpty List<@NotBlank String>> lineGroups
) {}
```

- `orderIds` cannot be empty, and each ID must be non-blank; `labels` can be null since it only has `@Size`.
- `addresses` can be null if there is no field-level constraint; when the map is present, keys must have content and values must be non-null/cascaded.
- `lineGroups` requires inner lists to be non-empty and each string non-blank; making the whole container non-null requires `@NotNull`.
- `Set` can deduplicate elements during deserialization; if you want to report duplicates from JSON, use an appropriate DTO/check.

With `List<@NotNull @Valid Item>`, a violation can have path `items[1].sku`. Spring's `BindingResult` typically provides paths like this; if exposed in a public contract, standardize the format rather than relying byte-for-byte on a specific provider.

Custom generic containers may require a `ValueExtractor` if the provider does not know how to traverse them.


## 7. Absent Fields Differ from Explicit Null, Especially for PATCH

JSON `{}` and `{"shipping":null}` typically both deserialize to `shipping == null` unless the DTO tracks presence vs absence. Bean Validation **does not distinguish** these two cases automatically.

- **POST:** required fields use `@NotNull`/`@NotBlank`.
- **PATCH:** absent may mean “keep unchanged,” while null may mean “clear” depending on the contract/media type.
- A field with `@NotBlank` that is null can still pass if no presence constraint accompanies it.

For multi-field patches or JSON Merge Patch/JSON Patch, **prefer a dedicated DTO** and test null vs missing explicitly. Validation groups do not replace merge semantics, `If-Match`, or concurrent overwrite control.


## 8. Validation Groups: When the Same Type Has Multiple Contexts

Jakarta Validation checks the **`Default` group** by default. You can define groups per operation:

```java
import jakarta.validation.groups.Default;

interface OnCreate extends Default {}
interface OnPatch extends Default {}
```

Both interfaces **extend Default** intentionally: when validating `OnCreate` or `OnPatch`, constraints in `Default` are also evaluated according to group inheritance rules. If a group is simply `interface OnCreate {}`, validating `OnCreate` alone **does not implicitly run every Default constraint**.

Example shared DTO for illustration:

```java
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

record OrderDraft(
    @NotBlank(groups = OnCreate.class)
    String customerId,

    @NotEmpty(groups = OnCreate.class)
    List<@NotNull @Valid OrderLineInput> items,

    @NotNull(groups = OnCreate.class)
    @Valid ShippingInput shipping,

    @Size(max = 200) String note
) {}
```

| Property | Validate OnCreate | Validate OnPatch |
|---|---|---|
| `customerId` missing/blank | Fail | Not caught by `@NotBlank(OnCreate)` |
| `items` missing | Fail | May pass container constraint in Patch group |
| `items` present, invalid element | Fail via cascade/Default | Can still fail via cascade/Default |
| `shipping` missing | Fail | Can be skipped if patch does not change shipping |
| `shipping` present, empty city | Fail | Fail via nested constraints in Default |
| `note` over 200 chars | Fail | Fail because `@Size` belongs to Default |

**Point to watch:** `OnPatch extends Default` does not mean PATCH “is always valid when every field is absent.” If empty patches are disallowed, you need a class-level constraint or a dedicated business rule. If a field has both a Default constraint and a group-specific constraint, reason over the combined semantics rather than reading a single annotation in isolation.

### Trade-Offs of Reusing DTOs

Groups are useful when most of the schema is shared and only a few constraints differ. However, when create and patch have **different semantics**, overlapping groups, complex null/missing rules, or high data sensitivity, separate DTOs are usually clearer and less error-prone. Minimizing class count is rarely more important than an understandable API contract.

## 9. @Validated Selecting Groups in Spring MVC

`@Valid` on a parameter triggers the default group in standard cases; Spring's `@Validated` lets you specify validation groups where supported:

```java
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/order-drafts")
class OrderDraftController {
    private final OrderDraftService drafts;

    OrderDraftController(OrderDraftService drafts) {
        this.drafts = drafts;
    }

    @PostMapping
    DraftView create(
            @Validated(OnCreate.class) @RequestBody OrderDraft input) {
        return drafts.create(input);
    }

    @PatchMapping("/{id}")
    DraftView patch(
            @PathVariable String id,
            @Validated(OnPatch.class) @RequestBody OrderDraft input) {
        return drafts.patch(id, input);
    }
}
```

`OrderDraftService` and `DraftView` are application-provided. This example shows **group selection on a request body**, not a complete production PATCH pattern. Group names cannot replace authorization, atomic updates, version preconditions, or null-vs-missing distinction.

**Do not put `@Validated` on the entire controller out of habit.** In some Spring versions, the class-level annotation activates proxy-based method validation and alters the validation mechanism/exceptions for method parameters. In Spring MVC 6.1+, built-in method validation behaves differently; configuration choices should be verified with integration tests and the documentation for your specific version.

## 10. Group Inheritance and Group Sequences

If `OnCreate extends Default`, validating the OnCreate group also evaluates Default constraints per inheritance rules. If it is only `interface OnCreate {}`, do not assume Default constraints run alongside it.

`@GroupSequence` defines validation ordering:

```java
import jakarta.validation.GroupSequence;
import jakarta.validation.groups.Default;

interface ExpensiveChecks {}

@GroupSequence({Default.class, ExpensiveChecks.class})
interface OrderedChecks {}
```

`validator.validate(input, OrderedChecks.class)` runs Default first and skips subsequent groups if Default has any violation. **Do not rely on violation order within the same group**; tests should compare sets of errors.

Use group sequences when you genuinely have dependent validation phases, not by default on every DTO. DB uniqueness/authorization still belong in transactions/services; do not try to solve races inside validators alone.


## 11. @ConvertGroup Is for Cascading, Not “Choosing a Group for the Whole Request”

For nested objects, you sometimes need to validate a different group than the root. `@ConvertGroup` applies **at a cascade edge**:

```java
import jakarta.validation.Valid;
import jakarta.validation.groups.ConvertGroup;
import jakarta.validation.groups.Default;
import jakarta.validation.constraints.NotBlank;

interface CompleteAddress extends Default {}

record AddressInput(
    @NotBlank String city,
    @NotBlank(groups = CompleteAddress.class) String district
) {}

record CheckoutInput(
    @Valid
    @ConvertGroup(from = Default.class, to = CompleteAddress.class)
    AddressInput shipping
) {}
```

When root `CheckoutInput` is validated in `Default`, cascading through `shipping` converts to `CompleteAddress`, checking both city in Default (via group inheritance) and district in CompleteAddress.

Constraints on usage:

1. **`@ConvertGroup` must be placed alongside `@Valid`** or at the corresponding cascade site.
2. It only changes the group **when traversing the cascaded relationship**, not for all root fields.
3. Choose clear conversion groups and avoid confusing conversion cycles; conversion is not a mechanism to validate every possible group arbitrarily.
4. For nested `List`/`Map`, place the conversion on the corresponding element/edge according to syntax and provider support.
5. When groups also use inheritance, verify with `Validator` and real HTTP requests that the intended constraints execute.

**Most controllers do not need `@ConvertGroup`.** Use it when a nested object clearly has a distinct validation context with dedicated tests; do not use it to “patch” an over-grouped DTO.

## 12. Bean Validation Does Not Replace Business Rules and Authorization

A request with valid `sku`, `quantity`, and `postalCode` can still violate:

- `customerId` belongs to another tenant.
- SKU does not exist or is discontinued.
- Inventory changed after validation.
- Idempotency key was already used with a different body.

| Layer | Responsibility |
|---|---|
| Jackson/binding | Read body and data types |
| Bean Validation | Structural, nested/collection/group constraints |
| Service/security | Resource authorization, domain rules, tenant |
| Transaction/database | Unique/FK, race conditions, optimistic locking |
| Gateway | Transport auth, quotas, and body size |

**Never trust caller-supplied tenant/owner values.** Extract the principal from authenticated identity and scope queries and side effects in the service. A custom validator querying the DB before insert **does not guarantee uniqueness** under concurrency.


## 13. HTTP Statuses and Error Contract

| Case | Typical Status |
|---|---|
| Malformed/wrong-type JSON, failed nested/list `@Valid` | `400 Bad Request` |
| Semantic error with parseable body, if chosen by contract | `422 Unprocessable Content` |
| Business state or uniqueness conflict | `409 Conflict` |
| Stale `If-Match` | `412 Precondition Failed` |
| Missing token | `401 Unauthorized` |
| Unauthorized | `403`, or `404` per resource-hiding policy |
| Unexpected server error | `500 Internal Server Error` |

In Spring MVC, `400` is the standard response for `@Valid @RequestBody` failures; **422 is not mandatory**. An API may choose 422 for semantic errors, provided it stays consistent.

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/invalid-request",
  "title":"Invalid request",
  "status":400,
  "code":"VALIDATION_FAILED",
  "violations":[
    {"field":"shipping.receiver","code":"NotBlank"},
    {"field":"items[1].sku","code":"NotBlank"}
  ]
}
```

`code`/`violations` are **Problem Details (RFC 9457)** extensions. Violation order is not guaranteed; **do not include rejected values/PII/tokens** in the response.


## 14. Spring @RestControllerAdvice: Standardizing Nested Errors

Spring Framework 6+/Boot 3.x example using `ResponseEntityExceptionHandler` to map `MethodArgumentNotValidException`:

```java
import java.util.List;
import java.util.Map;
import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@ControllerAdvice
class ValidationErrorHandler extends ResponseEntityExceptionHandler {

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        List<Map<String, String>> violations = ex.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                "field", error.getField(),
                "code", error.getCode() == null ? "INVALID" : error.getCode()
            ))
            .toList();

        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Invalid request");
        problem.setType(java.net.URI.create(
            "https://api.example.test/problems/invalid-request"));
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("violations", violations);

        return handleExceptionInternal(
            ex, problem, headers, HttpStatus.BAD_REQUEST, request);
    }
}
```

This snippet focuses on `@Valid/@Validated @RequestBody` errors, where Spring typically throws `MethodArgumentNotValidException`. Add handling for global/object-level errors if class-level constraints exist, since `getFieldErrors()` **does not include all `ObjectError` instances**.

In Spring MVC versions supporting **built-in method validation**, constraints directly on path/query/method arguments can produce `HandlerMethodValidationException`, unlike request-body errors. Applying class-level `@Validated` on controllers can affect AOP/proxy behavior and exception types. Test each path, and avoid mapping **every** `ConstraintViolationException` to 400 because return-value/server-invariant validation failures can be 500 errors.

**Stable error codes:** providers may return `NotBlank`/`Positive` as constraint codes; for public APIs, consider mapping to a stable taxonomy (`REQUIRED`, `INVALID_FORMAT`, `OUT_OF_RANGE`) to reduce coupling to framework internals.

### Do Not Expose All Validation Details to Clients

`error.getRejectedValue()` can contain addresses, emails, tokens, or private data. Return only the required field path and error code; internal log details must be filtered/masked. Cap the number of reported violations if inputs contain thousands of elements.

## 15. Unit Testing with Jakarta Validator

Pure Bean Validation tests check how cascading and groups behave **before** involving HTTP:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Set;
import jakarta.validation.*;
import org.junit.jupiter.api.Test;

class OrderValidationTest {
    @Test
    void nestedItemsAndShippingAreValidated() {
        try (ValidatorFactory factory =
                 Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();

            CreateOrderInput input = new CreateOrderInput(
                "c-42",
                List.of(new OrderLineInput("", 0)),
                new ShippingInput("", "Hà Nội", "abc"),
                List.of("gift", "")
            );

            Set<ConstraintViolation<CreateOrderInput>> errors =
                validator.validate(input);

            assertTrue(errors.stream().anyMatch(v ->
                v.getPropertyPath().toString().contains("sku")));
            assertTrue(errors.stream().anyMatch(v ->
                v.getPropertyPath().toString().contains("quantity")));
            assertTrue(errors.stream().anyMatch(v ->
                v.getPropertyPath().toString().contains("receiver")));
            assertTrue(errors.stream().anyMatch(v ->
                v.getPropertyPath().toString().contains("postalCode")));
        }
    }
}
```

This test does not assume error ordering. With `List.of`, **you cannot include null elements** because `List.of` rejects nulls in Java; to test `List<@NotNull …>` with a null element, use a mutable list or `Arrays.asList(...)` in the fixture.

### Group Testing

```java
OrderDraft input = new OrderDraft(
    null, null, null, "Ghi chú"
);

Set<ConstraintViolation<OrderDraft>> createErrors =
    validator.validate(input, OnCreate.class);

Set<ConstraintViolation<OrderDraft>> patchErrors =
    validator.validate(input, OnPatch.class);

assertFalse(createErrors.isEmpty());
assertTrue(patchErrors.isEmpty());
```

This snippet assumes `validator` is already initialized in the test. It proves that required `OnCreate` constraints do not automatically apply to `OnPatch`; if the DTO adds other Patch or Default rules, expected outcomes must adjust to the actual contract.

## 16. MockMvc: Checking Nested JSON and HTTP Errors

Validator unit tests cannot catch bugs in Jackson, binding, filters, controller advice, or serialization. HTTP tests are necessary.

Example assertions inside a test configured with `mockMvc`, authentication, and a mocked `OrderService`:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.hasItem;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;

mockMvc.perform(post("/api/orders")
        .with(user("alice"))
        .with(csrf())
        .contentType("application/json")
        .content("""
          {
            "customerId":"c-42",
            "shipping":{
              "receiver":"","city":"Hà Nội","postalCode":"abc"
            },
            "items":[
              {"sku":"SKU-A","quantity":2},
              {"sku":"","quantity":0}
            ],
            "tags":["gift",""]
          }
          """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
        "application/problem+json"))
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.violations[*].field",
        hasItem("items[1].sku")))
    .andExpect(jsonPath("$.violations[*].field",
        hasItem("shipping.receiver")));
```

This is an excerpt, not a standalone test class. `.with(csrf())` applies when the app uses a CSRF policy matching its auth mechanism; stateless bearer REST APIs may use JWT fixtures and a different policy. The mock user `user("alice")` does not prove the real endpoint verifies JWTs or tenant permissions.

### HTTP Scenario Matrix

| Input | Expected Outcome |
|---|---|
| Missing `shipping` | 400, `shipping` field (due to `@NotNull`) |
| `shipping.receiver=""` | 400, nested field |
| `items=[]` | 400, `items` (due to `@NotEmpty`) |
| `items=[null]` | 400, null element error |
| `items[1].quantity=0` | 400, second element error |
| `tags=[""]` | 400, string element error |
| `items` longer than 50 | 400, collection size error |
| JSON quantity is object/wrong-type string | 400 at conversion step, not necessarily the same constraint violations list |
| `Content-Type: text/plain` to JSON-only handler | 415 |
| Valid request, user from another tenant | 403 or 404 per policy; **no order created** |
| Valid POST | 201 + Location, service invoked for exactly one logical operation |

Test **invalid data bodies and invalid type bodies** separately: one fails in Bean Validation, while the other can fail in Jackson before the validator receives the DTO. Ensure both share a safe error contract, even if detailed error codes differ.

## 17. Testing Groups and Cascading via HTTP

Combine Validator unit tests, MockMvc, and integration tests:

1. POST `@Validated(OnCreate.class)` missing customerId/items/shipping → 400.
2. PATCH `@Validated(OnPatch.class)` with only note → passes validation if allowed by contract.
3. PATCH with shipping having an empty receiver or an item with a blank sku → nested errors.
4. `OnPatch` extending `Default`; test proving shared constraints still run.
5. DTO with `@ConvertGroup`: target-group fields fail at the expected points.
6. `@GroupSequence`: earlier-group violation prevents later group from running.
7. HTTP error contains stable **field paths and codes**, without relying on ordering.

Do not use group tests to replace authorization/transaction testing. If method parameter validation raises a different exception than request-body validation, test that path separately.


## 18. Security and Controlling Validation Cost

- `@Size(max=50)` **only runs after parsing**: gateway/container must limit body size before accepting oversized JSON.
- Use input DTOs with **whitelisted fields**; never bind JPA entities containing `ownerId`/`role`/`isAdmin`.
- Validators do not replace tenant/ownership checks; always derive identity from auth.
- Do not echo rejectedValue, raw body, SQL, tokens, or PII into errors/logs.
- Regexes/custom validators need bounded cost; avoid per-item network/DB calls.
- Rate limit/timeout per principal/tenant since small payloads sent rapidly can still cause DoS.
- **Never allow clients to select a validation group via query/header** to bypass constraints.

Ensure failed validations produce no side effects and security failures never disclose another user's resources.


## 19. Anti-Patterns and Fixes

| Mistake | Fix |
|---|---|
| Root `@Valid` without nested cascade | `@Valid` on the exact object/element edges |
| `@NotEmpty List<Line>` assuming items are valid | `List<@NotNull @Valid Line>` |
| `@Valid` alone allowing null objects through | Add `@NotNull` on required fields |
| `@NotEmpty List<String>` to ban `[""]` | `List<@NotBlank String>` |
| `@Email` or `@Size(min=1)` to require presence | Add `@NotBlank`/`@NotNull` appropriately |
| `@Validated(SomeGroup)` skipping Default | Group inheritance/sequence and tests |
| Reusing create DTO for complex PATCH | Patch DTO with clear missing/null semantics |
| Validator checking authorization or uniqueness races | Service authorization + DB constraints |
| Returning rejected values or stack traces | Field path and stable error code |
| Asserting violation order in tests | Assert sets of errors |
| Mapping all ConstraintViolationException to 400 | Distinguish request vs server validation |
| Using Bean Validation instead of body/rate limits | Limits at gateway and security layer |


## 20. Hands-On Exercise: Order Creation Endpoint with Nested Data

### Problem Statement

An application has a controller currently accepting an entity directly:

```java
@PostMapping("/api/orders")
OrderEntity create(@RequestBody OrderEntity input) {
    return repository.save(input);
}
```

New requirements: customer is required, at least one item, each item has a non-blank `sku` and `quantity > 0`; shipping address has valid receiver/city/postalCode; tags at most 10 with no blank elements. POST order creation differs from PATCH note updates. The API must return validation responses with specific paths, leak no private data, enforce tenant authorization, and return `201 + Location`.

**Tasks:**

1. Design `CreateOrderInput`, `OrderLineInput`, and `ShippingInput` with constraints at the right levels. Explain why `@NotEmpty List<@Valid Line>` might not reject null elements.
2. Create a `@Valid @RequestBody` controller returning `ResponseEntity.created(…)`, separating DTOs from entities.
3. Add an `OnCreate`/`OnPatch` demo with shared Default constraints; test group selection via `@Validated`. Explain when a separate Patch DTO is preferable.
4. Build a Problem Details error handler whose `violations` contain at least `shipping.receiver` and `items[1].sku`.
5. Write at least six test cases: valid body; empty items; null element; invalid nested field; tags with blank string; user from another tenant.
6. Analyze where business rules “SKU in stock” and “customer belongs to current tenant” should be checked, and why `@NotBlank` is not enough.
7. Test a very large payload and prove request size/rate limits take effect **before** order creation.

### Solution Hint

A suitable DTO structure:

```java
record CreateOrderInput(
    @NotBlank String customerId,
    @NotEmpty @Size(max=50)
    List<@NotNull @Valid OrderLineInput> items,
    @NotNull @Valid ShippingInput shipping,
    @Size(max=10) List<@NotBlank String> tags
) {}
```

POST uses `@Valid @RequestBody CreateOrderInput`; if invalid, return 400 with paths; if valid, the service **still** checks tenant authorization, inventory/idempotency, and transactions. For PATCH, prefer a DTO containing only modifiable fields to avoid accidentally updating `ownerId`, `status`, or nulling out entire objects.

## 21. Release Checklist

- [ ] Entry points use `@Valid`/`@Validated` with the right groups; nested/element cascading is complete.
- [ ] Required objects have `@NotNull`; required lists have `@NotEmpty`/`@Size`.
- [ ] Type-use constraints check null elements, blank tags, and Map keys/values.
- [ ] Groups, Default inheritance, and `@ConvertGroup`/`@GroupSequence` have tests.
- [ ] PATCH separates missing vs null per contract; groups are not overused.
- [ ] Jackson errors, nested Bean Validation, and method validation have separate HTTP tests.
- [ ] Problem Details has field paths/codes without leaking rejected values, PII, or tokens.
- [ ] Service verifies tenant authorization; DB prevents races/uniqueness conflicts.
- [ ] MockMvc/Validator/integration tests cover positive/negative cases without asserting error order.
- [ ] Body size limits, rate limits, validation cost safeguards, and matching OpenAPI are in place.


## 22. Conclusion

**Validating nested REST requests must be accurate at every level:** `@NotEmpty`/`@Size` for containers, `List<@NotNull @Valid Item>` for elements and cascading, `@NotBlank`/`@Positive` for fields. `@Validated` selects groups, but requires understanding `Default`, conversion/sequences, and the limits of sharing DTOs for PATCH.

Spring MVC should return **accurate HTTP errors + safe Problem Details** with field paths while still enforcing **tenant authorization, transaction invariants, and request limits**. Test with Validator, MockMvc, and business paths so errors like `items[1].sku` are caught without masking security or system failures.


