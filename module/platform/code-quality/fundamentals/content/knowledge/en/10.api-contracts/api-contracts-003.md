# Preconditions and How to Report Invalid Input

A reliable API must make clear **what must be true before an operation can be performed**. If a caller sends a negative quantity, leaves an identifier blank, or uses the wrong data type, the API must reject it with a consistent message. If a request is structurally valid but the order is already cancelled, the issue lies in **business state**, not input syntax. Distinguishing and responding to these cases is part of the **API contract**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we examine the properties that make source code **reliable, understandable, and easy to change**. A clear API contract helps callers know how to use it, providers know what they must guarantee, and development teams have a solid basis for testing when requirements change.

This lesson focuses on **preconditions**, how to validate them at the right boundary, how to represent invalid input, and the trade-offs in error-response design.

## 1. What Are Preconditions?

**Preconditions** are conditions that must be satisfied **before an operation can be executed according to the contract**.

For example, an order creation API requires:

- The product code must be present and properly formatted.
- The quantity must be an integer from 1 to 100.
- The requester must have an authenticated identity and sufficient permissions.
- The product must still be available for sale.
- If the API requires a specific resource version, that version must match.

These conditions all affect whether the operation runs, yet **belong to different categories**. Categorizing them helps return accurate results:

| Precondition Category | Question | Example | When Unmet |
| --- | --- | --- | --- |
| **Data contract** | Does the request have valid shape, types, and value ranges? | Quantity 1 to 100; code must not be blank. | Report invalid input so the caller can fix it. |
| **Authentication and authorization** | Who is calling, and are they allowed to do this? | User is permitted to create orders for the corresponding account. | Reject according to the security contract. |
| **Business preconditions** | Does the current state allow the operation? | Product is on sale; purchase limit is still active. | Return a business rejection or conflict outcome. |
| **Concurrency / version conditions** | Is the data still at the version the caller relied on? | `If-Match` header must match the current ETag. | Reject update according to the conditional contract. |
| **Dependency availability** | Does the system have enough information and capability to execute? | Data store returns reliable results. | Report a technical/dependency error if unable to verify. |

In **Design by Contract** thinking, preconditions describe requirements for the caller; **postconditions** describe what the provider guarantees after the operation succeeds; **invariants** are conditions that must continue to hold across relevant states.

For example:

- Precondition: order quantity is greater than 0.
- Postcondition on successful order creation: returns the identifier of the created order per contract.
- Invariant: order data must not contradict the system's state rules.

Do not equate every precondition with an `if` statement. Rules can involve data, permissions, state, transactions, or a boundary between services.

## 2. Running Example: Order Creation Contract

Suppose a hypothetical API has the endpoint:

~~~http
POST /orders
Content-Type: application/json
Authorization: Bearer <access-token>
~~~

A valid request:

~~~json
{
  "productCode": "SKU-42",
  "quantity": 3,
  "note": "Deliver during office hours"
}
~~~

To avoid ambiguity, the **example contract** specifies:

| Field | Required? | Valid Conditions | Invalid Examples |
| --- | --- | --- | --- |
| productCode | Yes | String of 3–20 characters, containing only uppercase letters A–Z, digits 0–9, and hyphens. | null, empty string, "sku 42". |
| quantity | Yes | Integer from **1 to 100**, inclusive. | null, 0, -2, 101, string "three". |
| note | No | May be omitted or null; if a string is provided, maximum length 200 **Unicode code points**. | String longer than 200 code points. |

Additional operational rules:

1. The caller must be authenticated and authorized per the system contract.
2. The product is on sale and can fulfill the requested quantity.
3. A data-valid request **does not guarantee** order creation will succeed: inventory and state can change.
4. Creating an order has side effects. The system needs an appropriate policy when clients resend requests or lose responses.

The values **3–20**, **1–100**, and **200** are hypothetical rules for this lesson, not mandatory standards for every API.

## 3. Distinguishing Unparseable, Invalid, and Business-Rejected Requests

Consider these requests:

**Case A — Unparseable JSON:**

~~~json
{"productCode": "SKU-42", "quantity":
~~~

This is a data syntax error. The JSON parser cannot yet build a valid request object to pass to field validation steps.

**Case B — Valid JSON but wrong type:**

~~~json
{"productCode": "SKU-42", "quantity": "three"}
~~~

If the contract only accepts integers, the decoding/type-mapping layer will reject it. Business code cannot assume it received an object whose `quantity` is an integer.

**Case C — Valid JSON and types, but out-of-domain values:**

~~~json
{"productCode": "sku 42", "quantity": -2}
~~~

The data can be mapped into an object, yet **violates published preconditions**.

**Case D — Valid request, business state does not allow it:**

~~~json
{"productCode": "SKU-42", "quantity": 3}
~~~

If the product is discontinued or inventory cannot fulfill it, the rejection stems from **business state or rules**, not from a mistyped JSON field.

**Case E — Valid request, dependency timed out:** The inventory store does not return a result. There is no basis to conclude "out of stock"; the system must keep infrastructure failure status separate.

What matters is **not turning one error category into another** merely because both prevent the request from succeeding.

## 4. Checking Preconditions at the Right Boundary

An understandable processing flow can be illustrated as follows:

~~~mermaid
flowchart TD
    A["Receive request"] --> B{"Authenticated and authorized per contract?"}
    B -- "No" --> C["Reject per security policy"]
    B -- "Yes" --> D{"Parse and map request?"}
    D -- "No" --> E["Report format / type error"]
    D -- "Yes" --> F{"Fields meet preconditions?"}
    F -- "No" --> G["Report validation errors"]
    F -- "Yes" --> H{"Business state allows it?"}
    H -- "No" --> I["Report business rejection"]
    H -- "Yes" --> J["Execute operation safely"]
    J --> K["Return result per contract"]
~~~

The diagram only illustrates the **required responsibilities**; actual execution order also depends on middleware, frameworks, and security policies. In some APIs, checking request structure happens before part of authorization. Avoid letting that ordering leak data the caller is not permitted to know.

**Common boundaries:**

- **HTTP boundary:** content type, valid JSON, request size limits, data types, and binding errors.
- **Request validation:** required fields, lengths, numeric ranges, formats, cross-field consistency.
- **Authorization:** identity and permissions from trusted sources; do not take roles from self-declared client payloads.
- **Domain/application service:** state rules, quotas, validity of state transitions.
- **Persistence/transaction:** invariants that must hold under concurrent updates, even when data changed after the read step.

Validating input in a Controller does not mean business invariants can be skipped. A service can be invoked from HTTP, a job, or a message consumer; important boundaries must be protected where the rules are owned.

## 5. Java 17 Example: Representing Validation Errors Clearly

The example below has no HTTP framework dependency. It takes a **successfully decoded object** and returns a list of violations. To compile separately, place each public type in its corresponding Java file.

### Request and Violation Data Types

~~~java
public record CreateOrderRequest(
        String productCode,
        Integer quantity,
        String note) {
}
~~~

Choosing **Integer** instead of **int** allows distinguishing an omitted/null `quantity` field from the number **0** after JSON mapping. The binding layer must have a matching contract to preserve this distinction.

~~~java
public record FieldViolation(
        String field,
        String code,
        String message) {
}
~~~

Each violation contains:

- **field:** relative path to the field with the error.
- **code:** stable machine code for client handling.
- **message:** human-readable explanation for developers or users.

### Side-Effect-Free Validator

~~~java
import java.util.ArrayList;
import java.util.List;

public final class CreateOrderValidator {
    private CreateOrderValidator() {
    }

    public static List<FieldViolation> validate(CreateOrderRequest request) {
        if (request == null) {
            return List.of(new FieldViolation(
                    "$", "REQUIRED", "Request body is required"));
        }

        List<FieldViolation> errors = new ArrayList<>();

        String code = request.productCode();
        if (code == null || code.isBlank()) {
            errors.add(new FieldViolation(
                    "productCode", "REQUIRED",
                    "Product code is required"));
        } else if (!code.matches("[A-Z0-9-]{3,20}")) {
            errors.add(new FieldViolation(
                    "productCode", "INVALID_FORMAT",
                    "Use 3–20 uppercase letters, digits or hyphens"));
        }

        Integer quantity = request.quantity();
        if (quantity == null) {
            errors.add(new FieldViolation(
                    "quantity", "REQUIRED",
                    "Quantity is required"));
        } else if (quantity < 1 || quantity > 100) {
            errors.add(new FieldViolation(
                    "quantity", "OUT_OF_RANGE",
                    "Quantity must be between 1 and 100"));
        }

        String note = request.note();
        if (note != null && note.codePointCount(0, note.length()) > 200) {
            errors.add(new FieldViolation(
                    "note", "TOO_LONG",
                    "Note must not exceed 200 Unicode code points"));
        }

        return List.copyOf(errors);
    }
}
~~~

Notable properties of this implementation:

1. **No database queries or messaging** inside data validation; it checks only deterministic rules on the request.
2. **Does not stop at the first error** in cases where multiple independent errors can be returned at once, helping callers fix them in one pass.
3. **Distinguishes error codes** `REQUIRED`, `INVALID_FORMAT`, `OUT_OF_RANGE`, and `TOO_LONG`; clients do not need to parse wording in `message`.
4. **Does not auto-correct data**: `"sku-42"` is rejected rather than silently uppercased. If the contract wants normalization, it must be explicitly documented and separately tested.
5. **Does not assume UTF-16 length equals visible character count**: here the contract specifies code points and the code uses `codePointCount`. Unicode grapheme clusters are a different concept; if a product counts visible characters, a different rule is needed.

**Example limitation:** The validator only runs once data has been decoded into `CreateOrderRequest`. Broken JSON or `quantity` as the string `"three"` must be caught and mapped at the HTTP/binding layer. Permission checks, inventory, and transactions also lie outside this class.

## 6. How Should Invalid Input Be Reported?

A good response must help the caller **pinpoint the cause and fix the right place**, while not leaking internal details.

The following example uses HTTP **400 Bad Request** for field validation errors under the hypothetical contract:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
~~~

~~~json
{
  "code": "INVALID_REQUEST",
  "message": "The request contains invalid fields.",
  "requestId": "req-8f1a",
  "errors": [
    {
      "field": "productCode",
      "code": "INVALID_FORMAT",
      "message": "Product code must be 3–20 characters and contain only A–Z, 0–9, or hyphens."
    },
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be between 1 and 100."
    }
  ]
}
~~~

Here:

- **HTTP status** indicates the protocol-level outcome category.
- Top-level **code** indicates a stable problem category.
- **errors[]** allows reporting field-level errors, including multiple errors.
- **requestId** supports correlation with server-side logs and traces.
- **message** is clear enough for users without containing stack traces, SQL, or internal configuration.

Not every API needs this exact structure. You can use the **Problem Details for HTTP APIs** format, with content type **application/problem+json**, or a custom published error schema. What matters is **consistency across the entire contract**, especially for error codes that clients handle programmatically.

### Why Must Machine Codes and Messages Be Separated?

Suppose the client wants to display custom guidance for the `quantity` field:

- Do not write logic like "if message contains *must be between* then highlight the quantity box."
- Check **field = quantity** and **code = OUT_OF_RANGE**.
- `message` can be translated into Vietnamese, English, or reworded without breaking caller logic.

A machine code published in an API is part of the contract; it should not be changed arbitrarily just because prose is edited.

## 7. Choosing HTTP Statuses Based on Failure Nature

The table below provides **common design guidelines**, not a strict one-to-one rule for every API:

| Situation | Commonly Suitable HTTP Status | Points to Note |
| --- | --- | --- |
| Malformed JSON, missing required field, data violates request contract | **400 Bad Request** | Provide parse or field-specific error. |
| Syntactically and type-valid content that cannot be processed per specified semantics | **422 Unprocessable Content** | Can be chosen for semantic validation if the API defines it consistently. |
| Action conflicts with current state, e.g., updating a cancelled order | **409 Conflict** | State the conflicting rule/state. |
| Missing valid authentication credentials | **401 Unauthorized** | Follow appropriate authentication schemes and challenge header requirements. |
| Authenticated but insufficient permissions | **403 Forbidden** | Avoid leaking sensitive resource details. |
| Resource not found per contract | **404 Not Found** | Some security policies may choose 404 to avoid revealing resource existence. |
| Payload exceeds size limit | **413 Content Too Large** | Size limits should be published or accompanied by appropriate feedback. |
| Unsupported media type | **415 Unsupported Media Type** | E.g., endpoint accepts only JSON but client sends another format. |
| HTTP condition such as `If-Match` does not match | **412 Precondition Failed** | Pertains to conditional requests, distinct from JSON field validation errors. |
| Server requires a conditional header before processing | **428 Precondition Required** | Used when the contract requires HTTP preconditions, e.g., protecting concurrent updates. |
| Dependency temporarily unavailable | **503 Service Unavailable** | Do not report as an input error. |
| Unhandled server-side error | **500 Internal Server Error** | Return a generic message, keep technical details in logs. |

For **HTTP conditional request preconditions** such as `If-Match`, 412 has a specific meaning. Do not use 412 for every missing required field just because they are also "preconditions" in a business sense.

**400 or 422?** An API may choose 400 for all input field errors or distinguish 400 (syntax/type) from 422 (syntactically valid but semantically unprocessable). Both choices must be **documented and applied consistently**. Avoid returning 400 at one endpoint and 422 at another for the exact same missing `quantity` error without an intentional design reason.

## 8. When to Return One Error vs. Multiple Errors?

Two common approaches:

| Approach | Advantages | Limitations |
| --- | --- | --- |
| **Fail fast**: stop at the first error | Simple, avoids continuing costly or unsafe checks. | Users may have to resubmit multiple times to fix all invalid fields. |
| **Collect errors**: accumulate multiple violations | Convenient for forms, lets users fix multiple fields at once. | Must control ordering, complexity, and error count; not every check is safe to continue after. |

For example, `productCode` and `quantity` are independent: returning both errors makes sense. But if `quantity` cannot be parsed as a number, you must not continue using that value to calculate prices or access inventory.

A sensible policy can be:

1. Fail fast when a request cannot be parsed, exceeds limits, or lacks permissions.
2. For fields that parsed successfully, collect independent data errors.
3. Only after the data contract is valid should rules with side effects or dependency access run.
4. Cap the number of returned violations to avoid oversized responses when a payload contains thousands of items.

Keep **error ordering stable** if clients depend on it; even better, clients should rely on `field`/`code` rather than element position in the array.

## 9. Easily Overlooked Issues When Designing Validation

### Missing Fields, Null, and Default Values

These three payloads can have different meanings:

~~~json
{}
~~~

~~~json
{"quantity": null}
~~~

~~~json
{"quantity": 0}
~~~

If `quantity` is required and must be from 1 to 100, all three cases are invalid, yet their **causes** differ. Depending on the framework, an omitted field and `null` may map to the same value; determine whether the contract needs to distinguish them.

Do not use primitive `int` and implicitly treat `0` as what the user sent if the binding layer defaults missing fields to `0` when the application needs to tell them apart.

### Empty Strings, Whitespace, and Normalization

Values `""`, `"   "`, `"SKU-42"`, and `"sku-42"` are not necessarily equivalent. If lowercase variants or leading/trailing whitespace are accepted, normalization rules must be published and applied consistently.

Automatically trimming whitespace, changing case, or stripping diacritics can alter identifiers. Do not just "fix it to pass validation" without examining data semantics.

### Cross-Field Validation

A contract may state: if `deliveryMethod` is `HOME_DELIVERY`, then `deliveryAddress` must be present; if `PICKUP`, then delivery address is not required. This is a cross-field constraint and cannot rely solely on single-field annotations.

It can be expressed as a rule:

~~~text
if deliveryMethod == HOME_DELIVERY:
    deliveryAddress is required
else if deliveryMethod == PICKUP:
    pickupLocationId is required
~~~

Avoid duplicating the same rule inconsistently across Controller, Service, and persistence layers. Each boundary can re-verify what it needs to protect, yet the **specification and primary owner** must be clear.

### Resource Limits

Validating a single field's length does not replace total request size limits, JSON nesting depth limits, or array element count limits. A request containing millions of elements can cause memory pressure before the validator is ever called. The HTTP/parser boundary needs appropriate resource limits to prevent overload.

## 10. Preconditions Must Be Enforced Before Side Effects

Consider the wrong order:

~~~java
// WRONG: writes data first and checks preconditions afterward.
orderRepository.create(request);

if (request.quantity() == null || request.quantity() <= 0) {
    throw new IllegalArgumentException("Invalid quantity");
}
~~~

If the update has already committed, throwing an exception does not automatically roll back the data. For order creation, the semantically correct workflow must be:

~~~text
1. Decode request
2. Validate data contract
3. Verify authorization
4. Check business rules at the appropriate boundary
5. Persist data within transaction/invariants
6. Return clear result or error
~~~

An illustrative snippet at the request-handling layer:

~~~java
List<FieldViolation> errors = CreateOrderValidator.validate(request);

if (!errors.isEmpty()) {
    // Controller converts the error list into HTTP 400 per API schema.
    throw new InvalidRequestException(errors);
}

// From here, the request can be passed to the use case.
// State rules and transactions are still handled at the business layer.
return orderService.create(request);
~~~

In this snippet, **InvalidRequestException** and **orderService** are hypothetical application components; the example focuses on the order of responsibilities, not a specific HTTP framework.

### Pre-Checking Is Not Enough Under Concurrency

Suppose inventory only has 1 item left and two valid requests concurrently ask to buy 1. Both may read the remaining count as 1. Therefore:

- Request validation ensures `quantity` is valid.
- Checking inventory before writing helps provide early feedback.
- **Atomic updates or proper transactions** are what protect the invariant against overselling under contention.

Thus, do not call every stock conflict "invalid input": it can occur even when the payload is completely valid.

## 11. Security in Error Reporting

Messages need enough information to fix the request, yet can pose risks if they expose data outside the caller's access rights.

For example, in an order lookup API, responses to unauthorized callers should not inadvertently confirm "this order belongs to customer B." The system may choose a generic response according to security policy.

Some practical principles:

- **Do not return stack traces**, internal paths, SQL queries, or credentials in responses.
- **Do not echo sensitive input data** in errors: passwords, tokens, card numbers, or private content.
- **Attach a request ID** to investigate without exposing technical details externally.
- **Enforce authorization at the trust boundary** and restrict error details about resources the caller may not view.
- **Limit error size** and be cautious when logging client-supplied data.
- **Keep error codes stable**; descriptive messages may change without breaking clients.

Some APIs need to return a generic error externally even though the internal system logs the exact cause. That is a sound design decision when protecting privacy or preventing resource enumeration.

## 12. Testing the Precondition Contract

Do not merely check that the validator "runs." Tests must prove that **valid input paths are accepted** and **invalid paths are rejected with the right details**.

JUnit 5 example for the Java validator in section 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class CreateOrderValidatorTest {
    @Test
    void reportsIndependentFieldErrors() {
        var request = new CreateOrderRequest("sku 42", -2, null);

        List<FieldViolation> errors = CreateOrderValidator.validate(request);

        assertEquals(List.of("productCode", "quantity"),
                errors.stream().map(FieldViolation::field).toList());
        assertEquals("INVALID_FORMAT", errors.get(0).code());
        assertEquals("OUT_OF_RANGE", errors.get(1).code());
    }

    @Test
    void acceptsInclusiveQuantityBoundaries() {
        assertTrue(CreateOrderValidator.validate(
                new CreateOrderRequest("SKU-42", 1, null)).isEmpty());

        assertTrue(CreateOrderValidator.validate(
                new CreateOrderRequest("SKU-42", 100, "")).isEmpty());
    }

    @Test
    void rejectsQuantityOutsideBoundaries() {
        assertEquals("OUT_OF_RANGE",
                CreateOrderValidator.validate(
                        new CreateOrderRequest("SKU-42", 0, null))
                        .get(0).code());

        assertEquals("OUT_OF_RANGE",
                CreateOrderValidator.validate(
                        new CreateOrderRequest("SKU-42", 101, null))
                        .get(0).code());
    }

    @Test
    void missingQuantityIsDifferentFromOutOfRange() {
        var errors = CreateOrderValidator.validate(
                new CreateOrderRequest("SKU-42", null, null));

        assertEquals("REQUIRED", errors.get(0).code());
        assertEquals("quantity", errors.get(0).field());
    }

    @Test
    void rejectsOversizedOptionalNote() {
        var errors = CreateOrderValidator.validate(
                new CreateOrderRequest("SKU-42", 3, "x".repeat(201)));

        assertEquals("note", errors.get(0).field());
        assertEquals("TOO_LONG", errors.get(0).code());
    }

    @Test
    void nullBodyIsRejected() {
        var errors = CreateOrderValidator.validate(null);

        assertEquals("$", errors.get(0).field());
        assertEquals("REQUIRED", errors.get(0).code());
    }
}
~~~

These tests verify pure Java logic. **They do not yet prove the HTTP contract**, because parsing, content type, authentication, and error mapping live in other layers.

### Cases to Verify at the API Level

| Case | What to Verify |
| --- | --- |
| Truncated JSON | Rejected at the parse layer; order creation use case does not run. |
| `quantity` is a string instead of an integer | Appropriate type error response; no silent coercion if contract forbids it. |
| Missing or null `productCode` | Correct error code/field; order is not persisted. |
| `quantity` = 0, 1, 100, 101 | Boundaries are accurately distinguished. |
| Insufficient permissions | Responds per security policy without leaking business details. |
| Discontinued product | Appropriate business rejection response, not a request syntax error. |
| DB timeout | System/dependency error response; do not conclude out of stock. |
| Client resends create-order request | Handled per published deduplication/idempotency policy. |
| Unsupported `Content-Type` | Appropriate protocol response; business logic is not invoked. |
| Oversized request | Blocked by resource limit and returns appropriate error. |

For behaviors with side effects, verify both **call counts** and **data state after failure**, not just status codes. Under concurrency, appropriate integration tests are needed to protect persistence invariants.

## 13. Changing Preconditions Is a Contract Change

Suppose v1 allows `quantity` from 1 to 100. Later, the product wants a maximum limit of 20.

This is not just editing a constant in the validator. Clients that previously sent `quantity = 50` will now be rejected. Therefore, **tightening the input domain can be a backward-incompatible change**.

Changes worth evaluating:

| Change | Potential Impact |
| --- | --- |
| Adding a **required** field | Old clients not sending that field may fail. |
| Adding an **optional** field | Usually more compatible, but needs clear default rules. |
| Lowering `quantity` limit from 100 to 20 | Previously valid requests become invalid. |
| Renaming error code `INVALID_FORMAT` to `BAD_CODE` | Clients relying on the old code may misbehave. |
| Changing 400 to 422 for the same field | Clients branching on HTTP status need updating. |
| Changing the meaning of `null` vs. omitted field | Can break partial-update or defaulting logic. |

When changing, review **OpenAPI/JSON Schema or contract docs**, request/response examples, consumer tests, and an appropriate versioning/migration policy. Never assume every client will update simultaneously.

**A maintainable API has clear conditions and deliberate changes**, so both provider and caller know when coordination is required.

## 14. Checklist for Reviewing Preconditions and Error Responses

Before releasing an endpoint, check:

1. **Is the data contract explicit?** Are types, required/optional, null, value ranges, lengths, and cross-field rules documented?
2. **Are parse errors distinguished from validation errors?** Is mistyped data rejected at the right boundary?
3. **Are business rejections distinguished from technical failures?** Are timeouts prevented from turning into "out of stock"?
4. **Are permissions checked from a trusted source?** Could error details expose resources outside access scope?
5. **Are responses machine-readable?** Are HTTP statuses, `code`, `field`, and `message` stable and documented?
6. **Are multiple independent errors handled sensibly?** Avoid running dangerous steps when prior data is invalid.
7. **Are side effects protected?** Invalid requests do not write data; concurrent updates preserve invariants.
8. **Are boundary tests in place?** Validator tests and HTTP/binding/authorization tests at appropriate levels.
9. **Is compatibility considered?** Could adding constraints or changing codes/statuses break old clients?

A small endpoint does not necessarily need a multi-layer validation framework. What must be ensured is that **important preconditions have clear enforcement points and failure behavior is predictable**.

## 15. Practice Scenarios

### Scenario A — Wrong Data Type

Client sends:

~~~json
{"productCode": "SKU-42", "quantity": "5"}
~~~

**Question:** Should the API automatically convert `"5"` to the number `5`?

**Hint:** It depends on the contract. If `quantity` is defined as a JSON number, silent coercion can mask integration bugs; reject it explicitly. If the API intentionally accepts numeric strings, document and test the conversion rule.

### Scenario B — Out of Range

Client sends `quantity = 0` and blank `productCode`. The validator returns only the error for `quantity` and stops.

**Question:** Should both errors be returned?

**Hint:** For two independent fields, collecting both can reduce resubmissions. Do not proceed to query the DB or create an order just to find additional errors.

### Scenario C — Valid Request, Out-of-Stock Product

Client sends properly formatted `productCode`, `quantity = 3`; inventory only has 1 left.

**Question:** Is this an input error or a business rejection? Should `INVALID_FORMAT` be returned?

**Hint:** This is a business state issue when inventory data is reliable. Return a conflict or rejection per contract; `INVALID_FORMAT` does not reflect the real cause.

### Scenario D — Checking Permissions After Returning Detailed Errors

The API returns "Order 4821 belongs to customer B" to someone without access to that order.

**Question:** Why is the response inappropriate even though it is clear?

**Hint:** It can leak private information. Authenticate/authorize and design error messages appropriate to the permission level, while logging detailed diagnostic info server-side when needed.

### Scenario E — Adding a Required Field

The new version requires **deliveryAddress**, while old clients only send `productCode` and `quantity`.

**Question:** Can you change the validator directly and treat this as an internal refactor?

**Hint:** No. The request contract changes and old clients may fail. Consider migration options, justified defaults, or a versioning strategy, along with compatibility tests.

---

**Key Takeaways:** Preconditions specify **what inputs, permissions, and states must hold before an operation is valid**. Check them at the right boundary, separate bad data from business rejections and infrastructure errors, and return responses that are **clear, stable, and safe**. An API with an understandable contract helps parties integrate correctly, test thoroughly, and change with lower risk.
