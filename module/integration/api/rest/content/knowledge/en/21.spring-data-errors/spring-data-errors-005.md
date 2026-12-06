# Custom Constraints and Cross-Field Validation

> **Chapter:** Spring Data and Errors  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs around resources, URIs, HTTP methods and statuses, with clear data contracts; practicing OpenAPI, authentication, authorization, error handling, and testing using Java/Spring or equivalent technologies.

In Spring MVC, `@NotNull`, `@Size`, and `@Email` handle **single-field** conditions well. However, some rules only hold when examining **multiple fields together**: if scheduled delivery is selected, both start and end timestamps must be present; end must follow start; the recipient must have at least one valid contact channel. Attaching individual annotations cannot express all of these relationships.

This lesson walks through building **object-level custom constraints** with Jakarta Bean Validation, wiring them to `@Valid @RequestBody` in Spring, routing errors to the right fields, and designing the HTTP error contract. At the same time, it draws a crisp line between **checking DTO consistency** and **business rules, authorization, and database concurrency correctness**. Writing a `ConstraintValidator` must never turn into a DB query step or an authorization backdoor.

## Learning Objectives

After this lesson, you will be able to:

1. Choose between `@NotNull`/`@Size`, `@AssertTrue`, or a class-level custom constraint based on the rule type.
2. Create a `@Constraint` annotation and `ConstraintValidator` with multi-field logic and no shared mutable state.
3. Attach class-level errors to the right properties via `ConstraintValidatorContext` instead of producing only hard-to-display global errors.
4. Trigger validation in the right places with `@Valid`/`@Validated` in Spring MVC, including nested DTOs.
5. Standardize `400`/`422` and Problem Details, distinguishing JSON parse errors, field validation, and `409` domain conflicts.
6. Avoid PII leaks, mass assignment, authorization bypasses, and race conditions during constraint checks.
7. Test standalone validators, MockMvc/controllers, authorization, and database invariants; practice on a separate problem.

## 1. When Must Multiple Fields Be Validated Together?

Consider `POST /api/shipments` with body:

```json
{
  "orderId": 42,
  "mode": "SCHEDULED",
  "windowStart": "2026-11-20T08:00:00Z",
  "windowEnd": "2026-11-20T10:00:00Z",
  "contactEmail": "buyer@example.test"
}
```

Example contract: `orderId` is positive; `mode` is `STANDARD` or `SCHEDULED`. `SCHEDULED` requires both timestamps and `windowEnd > windowStart`; `STANDARD` disallows sending timestamps. At least one of email or phone must have content. The caller must also be authorized for the order, and the system must not create two active shipments for one order.

| Condition | Validation Layer |
| --- | --- |
| Positive ID, valid email format, phone not too long | Field constraints: `@Positive`, `@Email`, `@Size`. |
| Time window depending on mode, at least one contact | **Class-level custom constraint** (multiple fields). |
| Order permission, `SHIPPED/CANCELLED` state | **Service + security**, based on authoritative state. |
| Only one active shipment per order | **Transaction/unique index**, guarding against concurrent requests. |

DTO validation only checks input data consistency; it **does not** replace authorization or commit-time conditions.

## 2. Pipeline and HTTP Statuses to Distinguish

```mermaid
flowchart TD
    A["POST JSON"] --> B["Security filters / MVC"]
    B --> C["Jackson + HttpMessageConverter"]
    C --> D{"Bindable to DTO?"}
    D -- "No" --> E["400: unreadable body"]
    D -- "Yes" --> F["@Valid / Bean Validation"]
    F --> G{"Constraints pass?"}
    G -- "No" --> H["Default 400 or 422 per contract"]
    G -- "Yes" --> I["Service: permissions, state, DB transaction"]
    I --> J["201 or domain error"]
```

| Situation | Appropriate Status |
| --- | --- |
| Malformed JSON/unconvertible types | **400**, typically `HttpMessageNotReadableException`. |
| Valid JSON DTO violating field/cross-field rules | **400** default in Spring MVC; may be **422** if defined by contract. |
| Unsupported `Content-Type` | **415**. |
| Unauthenticated or unauthorized | **401/403**, or **404** per hiding policy. |
| Order state no longer permits creating a shipment | **409 Conflict** per state machine. |
| Two requests race to create a shipment | **409** for specific uniqueness error, not all DB errors. |

With `@Valid @RequestBody`, Spring typically runs the converter before validation. Security may reject before the converter; method validation in some versions throws a different exception. Do not treat every `4xx` as “field validation.”

## 3. Built-In Constraints, @AssertTrue, or Custom Annotation?

Use `@NotNull`, `@Positive`, `@Size`, and `@Email` for a single field. `@AssertTrue` on a property suits tiny conditions but is hard to reuse and usually attaches errors to the synthetic property rather than the real field. A **class-level custom constraint** fits better when coordinating multiple fields, producing violations with property paths, and reusing across DTOs.

Rules requiring I/O, principal identity, DB state, or atomicity **do not belong in `ConstraintValidator`**. They must be enforced in the service/repository with proper transactions.

## 4. DTO and Field-Level Constraints First

Using Java records in Spring Boot 3:

```java
import jakarta.validation.constraints.*;
import java.time.Instant;

enum DeliveryMode {
    STANDARD, SCHEDULED
}

@ValidShipmentRequest
record ShipmentRequest(
    @NotNull @Positive Long orderId,
    @NotNull DeliveryMode mode,
    Instant windowStart,
    Instant windowEnd,
    @Email String contactEmail,
    @Size(max = 30) String contactPhone
) {}
```

Details easily missed:

- `@NotNull` is necessary because `@Positive`, `@Email`, `@Size`, and many common constraints **accept null** (so constraints can be composed).
- `@Email` only checks **email format**, not whether the address is real or owned by the user. The field may be absent if a phone is provided.
- `contactPhone` needs contract format validation (e.g., E.164 country codes) if required by the app; `@Size(max=30)` only caps length without verifying a valid number.
- `Instant` represents an absolute point in time. Clients must send an offset format like `2026-11-20T08:00:00Z`. When designing delivery systems around local time zones, you also need explicit zone/local time; do not infer it directly from `Instant`.
- `windowStart/windowEnd` are not marked `@NotNull` individually because they are **only required when mode is SCHEDULED**.

If there are nested items, e.g., `List<@Valid ShipmentItemRequest> items` with `@NotEmpty`, cascade with `@Valid`. A class-level constraint on the parent does not trigger validation of nested elements if cascading is omitted.

## 5. Creating the @ValidShipmentRequest Annotation

The annotation declares target applicability, the implementing validator, and a default message:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.*;

@Target({ ElementType.TYPE, ElementType.ANNOTATION_TYPE })
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = ShipmentRequestValidator.class)
@Documented
public @interface ValidShipmentRequest {
    String message() default "Shipment request has inconsistent fields";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Explanation:

- `@Constraint(validatedBy=...)` links the annotation to the validator class.
- `@Target(TYPE)` allows placing the constraint on a DTO/record rather than individual properties.
- `@Retention(RUNTIME)` lets the provider read metadata at runtime.
- `message` is the default message; bundle message keys can be used if the system needs i18n.
- `groups` and `payload` are standard constraint annotation members; keep the standard signature so the provider supports it.
- To apply an annotation multiple times with different configurations, design repeatability accordingly; this example is applied once.

`ShipmentRequestValidator` checks **a DTO after deserialization**. Annotations do not register Spring endpoints or check request authorization.

## 6. ConstraintValidator: Cross-Field Checks and Attaching Errors to Fields

Java/Jakarta Validation-compatible implementation:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;
import java.time.Instant;

public final class ShipmentRequestValidator
        implements ConstraintValidator<ValidShipmentRequest, ShipmentRequest> {

    @Override
    public boolean isValid(
            ShipmentRequest request,
            ConstraintValidatorContext context) {

        // Use @NotNull on the argument/field if the body must not be absent.
        // Avoid producing duplicate errors with other constraints.
        if (request == null) {
            return true;
        }

        boolean valid = true;
        context.disableDefaultConstraintViolation();

        boolean hasEmail = hasText(request.contactEmail());
        boolean hasPhone = hasText(request.contactPhone());
        if (!hasEmail && !hasPhone) {
            violation(context, "contactEmail",
                "Provide contactEmail or contactPhone");
            valid = false;
        }

        DeliveryMode mode = request.mode();

        if (mode == DeliveryMode.SCHEDULED) {
            Instant start = request.windowStart();
            Instant end = request.windowEnd();

            if (start == null) {
                violation(context, "windowStart",
                    "windowStart is required for SCHEDULED");
                valid = false;
            }
            if (end == null) {
                violation(context, "windowEnd",
                    "windowEnd is required for SCHEDULED");
                valid = false;
            }
            // Compare only when both are present: prevents NullPointerException.
            if (start != null && end != null && !end.isAfter(start)) {
                violation(context, "windowEnd",
                    "windowEnd must be after windowStart");
                valid = false;
            }
        } else if (mode == DeliveryMode.STANDARD) {
            if (request.windowStart() != null) {
                violation(context, "windowStart",
                    "windowStart is not allowed for STANDARD");
                valid = false;
            }
            if (request.windowEnd() != null) {
                violation(context, "windowEnd",
                    "windowEnd is not allowed for STANDARD");
                valid = false;
            }
        }
        // mode == null: @NotNull on the field reports a separate error.

        return valid;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static void violation(
            ConstraintValidatorContext context,
            String field, String message) {
        context.buildConstraintViolationWithTemplate(message)
            .addPropertyNode(field)
            .addConstraintViolation();
    }
}
```

### Why Is addPropertyNode Needed?

The constraint sits at the **TYPE** level; simply returning `false` with the default message causes Spring to record an `ObjectError` without a field for UI highlighting. Calling `addPropertyNode("windowEnd")` makes the provider emit a `ConstraintViolation` with the appropriate property path so Spring typically represents it as a **`FieldError`** for `windowEnd`.

If a rule genuinely has no representative field, leaving it as an object-level error is fine. Do not force every error onto a fake field; clients should support **both field errors and global errors**.

### Three Critical Implementation Rules

1. **Do not accumulate state in the validator.** Providers may cache/reuse instances; never store `currentRequest`, `errors`, or principal in instance fields. `isValid` uses local variables; thread safety is mandatory.
2. **Do not re-check formats already handled by other constraints.** Here the custom constraint checks that at least one contact has text; `@Email` checks email syntax; a separate validator can check phone format. Separating duties keeps messages clear.
3. **Do not call DB/external services in `isValid`.** You do not know whether data changed by commit time, there is no clear transaction boundary, and every request suffers added latency. Querying order state, authorization, and shipment uniqueness belongs in the service/repository.

Note: `disableDefaultConstraintViolation()` means **if returning false you must add at least one custom violation**. The code above only returns false after adding a node, avoiding a validator that emits no error information.

## 7. Conditional Fields, Nulls, and Edge Cases

| Mode | Time Window | Contact | Expected Outcome |
| --- | --- | --- | --- |
| `SCHEDULED` | Start 08:00, end 10:00 | Valid email | PASS. |
| `SCHEDULED` | Missing start or end | Non-blank phone | Error on `windowStart`/`windowEnd`. |
| `SCHEDULED` | End equal to/before start | Valid email | Error on `windowEnd`. |
| `STANDARD` | No timestamps sent | Non-blank phone | PASS. |
| `STANDARD` | Either timestamp present | Valid email | Error on corresponding field. |
| `STANDARD` | No timestamps | Email and phone blank | Contact error. |

`mode=null` is handled by `@NotNull`; the validator does not guess a mode. `"mode":"UNKNOWN"` typically causes a Jackson enum binding error **before** custom validation. `@Email` can allow null, which is why a separate check for “at least one contact has text” is required.

## 8. @Valid, @Validated, Nested DTOs, and Groups

```java
@PostMapping(path="/api/shipments", consumes="application/json")
ResponseEntity<?> create(@Valid @RequestBody ShipmentRequest input) {
    return ResponseEntity.accepted().build();
}
```

`@Valid` runs both field constraints and `@ValidShipmentRequest` after Jackson binds the DTO. The app needs a Jakarta Bean Validation provider (usually `spring-boot-starter-validation`). Omitting `@Valid` or the provider is a configuration bug easily missed if you only unit-test the validator.

Nested DTOs must cascade:

```java
record LineRequest(
    @NotNull @Positive Long productId,
    @NotNull @Min(1) Integer quantity
) {}
record BatchRequest(@NotEmpty java.util.List<@Valid LineRequest> lines) {}
```

`@Validated(CreateChecks.class)` can select groups, but makes contracts harder to follow if constraints fall outside the activated group. For create/update/PATCH with differing semantics, **separate DTOs** are usually clearer than groups. Some Spring MVC method-validation paths can throw `HandlerMethodValidationException` instead of `MethodArgumentNotValidException`; test on your exact version/configuration.

## 9. Spring Controller: Valid Input Does Not Mean Authorized to Write

```java
import jakarta.validation.Valid;
import java.net.URI;
import java.security.Principal;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

record ShipmentView(long id, String state) {}

interface ShipmentService {
    ShipmentView createAuthorized(String username, ShipmentRequest request);
}

@RestController
@RequestMapping("/api/shipments")
class ShipmentController {
    private final ShipmentService service;
    ShipmentController(ShipmentService service) { this.service = service; }

    @PostMapping(consumes=MediaType.APPLICATION_JSON_VALUE,
                 produces=MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ShipmentView> create(
            Principal principal, @Valid @RequestBody ShipmentRequest body) {
        ShipmentView created =
            service.createAuthorized(principal.getName(), body);
        return ResponseEntity.created(
            URI.create("/api/shipments/" + created.id())).body(created);
    }
}
```

This is a skeleton; Spring Security must authenticate `Principal`, and the service must check owner/tenant, order state, and transactions. The DB must guard uniqueness/concurrency; never trust `tenantId` or `ownerId` sent by the client. `201 + Location` may only be returned after resource creation succeeds.

## 10. FieldError, ObjectError, and Problem Details

`@Valid @RequestBody` typically fails with `MethodArgumentNotValidException`. `BindingResult` contains **FieldError** (such as `windowEnd` via `addPropertyNode`) and **ObjectError** (when validation applies to the whole object without a representative field).

The example contract selects `400 Bad Request` with Problem Details and an `errors[]` extension:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Request validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "errors": [
    {"field":"windowEnd","code":"INVALID_DELIVERY_WINDOW",
     "message":"Check delivery window"}
  ]
}
```

`code`/`errors` are RFC 9457 extension fields requiring a stable contract. Spring Boot 3 example:

```java
import java.net.URI;
import java.util.*;
import org.springframework.http.*;
import org.springframework.validation.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

record FieldViolation(String field, String code) {}

@RestControllerAdvice
class ApiValidationAdvice {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidDto(
            MethodArgumentNotValidException ex) {
        List<FieldViolation> errors = new ArrayList<>();

        for (FieldError e : ex.getBindingResult().getFieldErrors()) {
            errors.add(new FieldViolation(
                e.getField(), codeFor(e.getCode())));
        }
        for (ObjectError e : ex.getBindingResult().getGlobalErrors()) {
            errors.add(new FieldViolation("", codeFor(e.getCode())));
        }

        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST, "Review request fields.");
        p.setType(URI.create(
            "https://api.example.test/problems/invalid-request"));
        p.setTitle("Request validation failed");
        p.setProperty("code", "VALIDATION_FAILED");
        p.setProperty("errors", errors);
        return ResponseEntity.badRequest()
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }

    private static String codeFor(String constraint) {
        if ("ValidShipmentRequest".equals(constraint))
            return "INVALID_SHIPMENT_FIELDS";
        if ("NotNull".equals(constraint))
            return "REQUIRED_FIELD";
        return "INVALID_FIELD";
    }
}
```

In real products, split codes like `CONTACT_REQUIRED`, `WINDOW_START_REQUIRED`, and `WINDOW_INVALID_ORDER` so clients can handle them individually; never parse user-facing messages. **Do not return raw `rejectedValue`** containing PII, tokens, or sensitive JSON content. Handlers for `HttpMessageNotReadableException` (400), `HttpMediaTypeNotSupportedException` (415), permission errors (401/403), and domain errors (409) are **separate** branches—do not catch every exception and slap `VALIDATION_FAILED` on it.

## 11. Security: DTO Validation Is Not Authorization

Even a request with `orderId=999` and every field valid must still be rejected if the order belongs to another tenant. **Obtain principal/tenant from the security context**, enforce ACLs in the service/repository, and never use the request body to decide permissions.

- Deserialize into an allowlist DTO; **never bind a JPA entity** with `role`, `ownerId`, `status`, or `paid`.
- Custom validators do not query the DB or check order existence, avoiding races and existence oracles.
- Problem Details must not contain raw phone/email, access tokens, SQL queries, or stack traces.
- Limit JSON body size/depth, item counts, and validation iterations to mitigate DoS risk.
- Batch/event/admin updates must also preserve domain invariants; do not rely solely on REST DTO constraints.

When adding a new `DeliveryMode`, update the class validator; unknown mode branches must never silently allow unsafe configurations.

## 12. Concurrent Writes Need Database Constraints

Two requests that both pass `@Valid` and both read “no shipment yet” can still insert **two rows** if you only call `existsByOrderId()` before `save()`. Protect at the DB level, e.g., PostgreSQL:

```sql
CREATE UNIQUE INDEX uq_active_shipment_per_order
  ON shipments(order_id)
  WHERE state IN ('CREATED', 'PREPARING', 'IN_TRANSIT');
```

The service runs inside a transaction, translates the right kind of unique violation into **409 SHIPMENT_ALREADY_EXISTS**, and rolls back; do not turn every `DataIntegrityViolationException` into 409 because other DB errors can be 5xx. If an invariant spans multiple rows/tables, use appropriate transaction isolation, locking, or CAS.

A stale `If-Match` on a conditional update yields `412 Precondition Failed`; missing a required precondition can yield `428`. Do not confuse these HTTP preconditions with DTO validation or unique indexes.

## 13. Testing Validators, MVC, and Database

### Unit Testing the Custom Constraint

```java
import jakarta.validation.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;
import static org.assertj.core.api.Assertions.assertThat;

class ShipmentRequestValidatorTest {
    private final Validator validator = Validation
        .buildDefaultValidatorFactory().getValidator();

    @Test
    void endBeforeStartAddsWindowEndViolation() {
        var request = new ShipmentRequest(
            42L, DeliveryMode.SCHEDULED,
            Instant.parse("2026-11-20T10:00:00Z"),
            Instant.parse("2026-11-20T08:00:00Z"),
            "buyer@example.test", null);

        assertThat(validator.validate(request))
            .extracting(v -> v.getPropertyPath().toString())
            .contains("windowEnd");
    }
}
```

A Jakarta Validation provider is required on the test classpath; test lifecycles should close `ValidatorFactory` or inject `Validator` from the Spring context.

| Test | Input | Expected Outcome |
| --- | --- | --- |
| T01 | `SCHEDULED`, start < end | PASS. |
| T02/T03 | Missing start or end | Exact `windowStart`/`windowEnd` error. |
| T04 | End equal to/before start | `windowEnd` error, no NPE. |
| T05 | `STANDARD` with timestamps | Error on that field. |
| T06 | Email/phone null or blank | `CONTACT_REQUIRED`. |
| T07 | Non-empty email with invalid format | `@Email` error. |
| T08 | `mode=null` or unknown enum | `@NotNull` field error or 400 JSON binding error. |
| T09 | Broken JSON or invalid `Instant` format | 400 parse/binding; service does not run. |
| T10 | `Content-Type: text/plain` | 415 if JSON-only. |
| T11 | Caller from another tenant | 403/404, no data leaked. |
| T12 | Two requests for the same order | DB creates at most one active shipment. |
| T13 | Nested item `quantity=0` | Cascade path to item. |

### MockMvc: Validation Over Real HTTP

```java
// Skeleton: MockMvc, Mockito, Spring Security Test configured.
@Test
void invalidDeliveryWindowIsBadRequest() throws Exception {
    mvc.perform(post("/api/shipments")
            .with(user("alice")).with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
              {"orderId":42,"mode":"SCHEDULED",
               "windowStart":"2026-11-20T10:00:00Z",
               "windowEnd":"2026-11-20T08:00:00Z",
               "contactEmail":"buyer@example.test"}
              """))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
        .andExpect(jsonPath("$.errors[*].field",
            org.hamcrest.Matchers.hasItem("windowEnd")));
    verifyNoInteractions(shipmentService);
}
```

**Do not pin `errors[0]`:** violation ordering is not guaranteed. MockMvc verifies converter/`@Valid`/advice; integration tests with real DB and auth must prove `201 + Location` when valid, no side effects on rejection, and that the unique constraint wins races.

## 14. Common Mistakes

| Wrong | Right |
| --- | --- |
| `@NotNull` on timestamps for all modes | Class-level rule conditioned on `mode`. |
| Class validator just returns `false` | Use `addPropertyNode` or intentional global error. |
| Missing `@Valid` on request/nested DTO | Test via MVC to confirm validation runs. |
| Treating `@Email` as making email required | Add conditional contact requirement. |
| Validator calling DB/ACL or holding mutable state | Pure, stateless validator; I/O and permissions in service. |
| Failing to handle null `mode` | Let `@NotNull` handle it and avoid NPE. |
| Returning 409 or 422 for every body error | Distinguish 400 parse, 400/422 validation, 409 state. |
| Problem Details containing rejected PII | Safe field path and error code, no raw values. |
| Testing only controller with mocked service | Test unique constraints and auth in DB integration tests. |
| Changing groups without testing | Verify critical constraints still trigger. |

## 15. Exercise: Discount Coupons in Checkout

Design `POST /api/checkout`:

```json
{"customerId":101,"items":[{"productId":15,"quantity":2}],
 "discountType":"PERCENT","discountValue":15,
 "couponCode":"WELCOME","contactEmail":"buyer@example.test"}
```

**Illustrative rules:** `items` non-empty, each item has `quantity` 1–50. `discountType` is `NONE`/`PERCENT`/`FIXED`: `NONE` forbids coupons/non-zero discount values; `PERCENT` requires value 1–100 and `couponCode` per policy; `FIXED` requires positive value. Order totals and coupon remaining uses **cannot be trusted from the request**, so they must be verified in service/transaction.

**Tasks:** build DTOs with `List<@Valid ItemRequest>`; write `@ValidCheckoutRequest` and `ConstraintValidator`, binding errors to `discountValue/couponCode`. Design Problem Details with codes `VALIDATION_FAILED` and `COUPON_EXHAUSTED`; distinguish 400/422 inputs from 409 state conflicts. Write six unit tests, two MockMvc tests (including invalid JSON enum), and one concurrency test when a coupon has one use left.

**Acceptance criteria:** validator does not call repositories and ignores client-supplied `finalAmount`; service checks catalog, owner, and coupon; DB enforces usage count via an atomic condition. Errors must not disclose information about other buyers.

## 16. End-of-Lesson Checklist

- [ ] Single-field, cross-field, and DB-dependent rules are properly categorized.
- [ ] `@Constraint` annotation and validator are stateless and handle nulls safely.
- [ ] Violations attach to the right property paths or intentional global errors.
- [ ] `@Valid`/nested cascade/groups genuinely work through MVC.
- [ ] 400/422, 409, 401/403, and 412/428 errors are never mixed up.
- [ ] Problem Details uses safe fields/codes without leaking PII.
- [ ] Service checks authorization; DB enforces uniqueness/concurrency.
- [ ] Unit tests + MockMvc + DB integration tests + cross-tenant tests are complete.

**Conclusion:** custom constraints enforce **relationships across request fields**; `@Valid` activates them in Spring MVC. End-to-end correctness also requires an **HTTP error contract**, authorization checks, and atomic database updates.
