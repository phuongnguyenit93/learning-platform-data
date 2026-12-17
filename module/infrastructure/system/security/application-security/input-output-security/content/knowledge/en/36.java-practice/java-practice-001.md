# Bean Validation for syntactic constraints

Bean Validation is the Java standard for declaring constraints on data using annotations and validating them through a validation provider. Instead of scattering `if` statements throughout controllers, an application can explicitly describe that a field must have a value, must not be blank, must fall within a range, must have an appropriate length, or must match a syntactic pattern. The provider reads constraint metadata, executes validators, and returns a structured set of violations for the application to handle.

In the Jakarta ecosystem, the API currently uses the `jakarta.validation` package; Hibernate Validator is a popular implementation. For a Spring Boot application, the corresponding validation dependency is required and validation must be triggered at the data ingestion point, typically using `@Valid` on the request DTO. Merely declaring annotations without invoking validation still allows invalid data to pass through.

This lesson focuses on syntactic constraints: data types, required values, lengths, patterns, formats, and numeric limits. These constraints help reject contract-violating data early, but they do not prove that the data is permitted by business rules, nor do they replace parameterized queries, output encoding, or authorization. Syntactic validation must be clearly distinguished from semantic validation.

## 1. Where does Bean Validation sit in the processing flow?

A request typically passes through the following steps:

~~~text
HTTP request
    |
    v
Framework reads body
    |
    v
Deserialize JSON -> request DTO
    |
    v
Bean Validation constraints
    |
    +-- violations --> structured request error
    |
    v
Application/service logic
    |
    v
Semantic checks + authorization
    |
    v
Persistence / external systems
~~~

Bean Validation usually runs after the request body has already been deserialized into an object. Therefore, the parser and HTTP body still require limits on size, depth, and parsing time. The `@Size` annotation cannot prevent the parser from receiving a huge body if the entire body is read and converted into an object before validation runs.

Controls should be placed at the appropriate layer:

- HTTP/server: byte limits, timeouts, and framing.
- Deserializer: structural, type, and parser resource limits.
- Bean Validation: syntactic constraint checks on the created object.
- Service/domain: business rules and current state checks.
- Authorization: verifying that the caller has permission to perform the operation.
- Output layer: serializing and encoding data for the target context.

Bean Validation is not the sole filter for untrusted data. It is a structured layer placed near the application's data ingestion boundary.

## 2. Jakarta Bean Validation standard and providers

Jakarta Bean Validation defines the API, metadata, and constraint behavior. A validation provider executes the constraints. Hibernate Validator is a common provider in Java applications; some frameworks integrate a provider and automatically invoke validation at appropriate points.

Core components:

| Component | Role |
|---|---|
| Constraint annotation | Declares the condition, e.g., `@NotBlank` or `@Size` |
| Validator | Executes the constraint logic |
| Validation provider | Discovers metadata and runs validators |
| ValidatorFactory | Creates and manages `Validator` instances |
| Validator | Validates an object or value |
| ConstraintViolation | Describes a violation, property path, and message |
| MessageInterpolator | Produces a message suitable for the locale/template |
| Groups | Selects the group of constraints to run in a single validation pass |

In Jakarta EE, the API is typically provided via the Jakarta Validation dependency and the provider is configured by the runtime. With Spring Boot, the starter validation dependency usually brings the provider into the application. Dependency names and versions must match the Spring Boot/Jakarta namespace in use.

Do not mix `javax.validation` with `jakarta.validation` in the same new Jakarta application. Annotations in the two namespaces belong to different packages and do not substitute for one another. Verify framework, API, and provider versions before copying examples from older documentation.

## 3. Placing constraints on request DTOs

A request DTO describes the data a client is allowed to send. Constraints should be placed on dedicated request DTOs rather than attached directly to persistence entities that contain many internal fields.

Example:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public class CreateAccountRequest {

    @NotBlank
    @Size(min = 3, max = 32)
    @Pattern(regexp = "^[A-Za-z0-9._-]+$")
    private String username;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @NotBlank
    @Size(min = 8, max = 128)
    private String displayName;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

The annotations above declare the syntactic contract for each field. `username` must not be null/empty/whitespace-only, must have a length from 3 to 32, and may only contain characters in the allowlist. `email` must match a form accepted by the validator and not exceed the chosen length. `displayName` is length-bounded.

This is only a request contract example. A real application must decide its Unicode policy, whether length is measured in code units or code points, and which characters are permitted by the product. Do not copy patterns if the system's username rules differ.

### Why use DTOs instead of entities?

Entities often contain fields that clients must not modify directly, internal state, lazy relationships, or audit information. If a request is bound directly to an entity, clients can send unintended fields and validation can become improperly coupled to the persistence flow.

DTOs help to:

- Accept only fields permitted by the endpoint.
- Define constraints according to the endpoint's contract.
- Separate request validation from domain invariants.
- Prevent mass assignment into internal fields.
- Return errors keyed by API fields rather than database structure.

After validation, the service still needs to map the DTO to domain objects and apply business rules.

## 4. Commonly used standard constraints

| Constraint | Meaning | Notes |
|---|---|---|
| `@NotNull` | Value must not be null | Does not forbid empty strings or empty collections |
| `@NotEmpty` | Not null and not empty | Supports `CharSequence`, `Collection`, `Map`, or array per API |
| `@NotBlank` | Not null and must contain at least one non-whitespace character | Intended for `CharSequence` |
| `@Size` | Limits size/length | Supports `CharSequence`, `Collection`, `Map`, and array; null is usually valid |
| `@Pattern` | String value must match regex | null is usually valid; combine with `@NotNull`/`@NotBlank` if required |
| `@Email` | Checks email address shape | Does not prove the mailbox exists or can receive mail |
| `@Min` / `@Max` | Bounds integer values by threshold | Choose appropriate numeric type and range |
| `@DecimalMin` / `@DecimalMax` | Bounds numbers by decimal value | Has an `inclusive` option |
| `@Positive` / `@PositiveOrZero` | Number must be positive or non-negative | null is usually valid |
| `@Negative` / `@NegativeOrZero` | Number must be negative or non-positive | null is usually valid |
| `@Digits` | Limits integer and fractional digit counts | Does not replace business range checks |
| `@Past` / `@PastOrPresent` | Point in time must be in the past or not exceed the present | Must consider clock and timezone |
| `@Future` / `@FutureOrPresent` | Point in time must be in the future or not before the present | Must consider clock and timezone |

Some constraints accept `null` so they can be composed with other constraints. For example, `@Size` does not mean a field is required. If a field must have a value, combine `@NotNull`, `@NotEmpty`, or `@NotBlank` according to the data type.

### Distinguishing NotNull, NotEmpty, and NotBlank

- `@NotNull` forbids only `null`.
- `@NotEmpty` forbids `null` and values with length/size 0.
- `@NotBlank` is for strings, forbidding `null` and strings containing only whitespace.

Example:

~~~java
import java.util.List;

@NotNull
private List<String> roles;

@NotEmpty
private List<String> tags;

@NotBlank
private String displayName;
~~~

`roles` can be an empty list but must not be `null`. `tags` must have at least one element. `displayName` must contain at least one non-whitespace character.

If you want to limit the number of elements, add `@Size`. For example, `@NotEmpty` combined with `@Size(max = 20)` both requires at least one element and enforces an upper bound.

## 5. Combining multiple constraints on one field

A field often needs multiple independent conditions. Constraints are checked individually and can produce multiple violations simultaneously.

Example:

~~~java
@NotBlank
@Size(min = 3, max = 32)
@Pattern(regexp = "^[A-Za-z0-9._-]+$")
private String accountCode;
~~~

Each constraint checks one aspect:

- `@NotBlank` checks that a value is required.
- `@Size` checks length.
- `@Pattern` checks character set and shape.

Do not write one giant regex to replace all constraints when conditions can be clearly expressed with separate annotations. Separated constraints are easier to read, easier to test, and produce errors by specific cause.

Error reporting must also be considered: a value can violate multiple conditions. An API may return all errors or only the first error according to a deterministic rule. Do not rely on constraint execution order unless the application has a contract guaranteeing that order.

## 6. Patterns and regex limits

`@Pattern` uses a regular expression to check string shape. The regex should describe clear syntax, have an input length limit, and avoid constructs that can cause catastrophic backtracking.

Simple allowlist example:

~~~java
@Pattern(regexp = "^[A-Z]{2}[0-9]{6}$")
private String referenceCode;
~~~

This pattern describes two uppercase letters followed by six digits. It is suitable when the contract truly allows only ASCII in that exact format.

A few notes:

- The regex should match the entire value; use explicit anchors when needed.
- Bound length before or alongside validation to reduce regex cost.
- Avoid nested quantifiers or unnecessary backtracking.
- Do not use regex to parse HTML, JSON, URLs, or languages with nested grammars.
- Test long strings, Unicode, newlines, and boundary characters.
- If the pattern is complex, consider a dedicated parser or a linear-time custom validator.

Do not treat a regex allowlist as output encoding. A string that satisfies a pattern must still be properly encoded when rendered in HTML, JavaScript, URLs, or SQL.

## 7. Email, URLs, and formats with specific rules

Some annotations have names that sound like full validity checks, yet in practice they only verify shape at the level suited to a syntactic constraint.

### Email

`@Email` checks a syntactic email form according to the provider. It does not prove:

- That the domain exists.
- That a mail server accepts mail.
- That the mailbox belongs to the sender.
- That the address can be used for business purposes.
- That the address has not already been registered by someone else.

If email verification is needed, send a confirmation challenge or link and verify ownership. Do not use an overly restrictive hand-written regex that rejects valid email addresses according to email standards.

### URL

Jakarta Bean Validation does not define a portable built-in `@URL` among standard constraints. Some providers offer proprietary extensions, but the application must explicitly verify dependencies and semantics if used. For untrusted URLs, it is usually necessary to parse with an appropriate URL parser and inspect scheme, host, port, and origin according to purpose.

If only HTTPS websites are accepted, a syntactic constraint can check that the field is non-blank and a custom validator can check URL structure; the service must still check a host allowlist or SSRF policy if the server will fetch that URL.

### UUIDs and identifiers

If receiving a UUID as a string, a custom validator or controlled parsing via a UUID parser can be used in a conversion step. Do not merely check a pattern and assume every layer will interpret it identically. Casing, hyphen format, and canonical representation must be standardized.

## 8. Constraints on collections and container elements

Bean Validation supports constraints on elements inside collections, maps, or optional-like containers when the provider and type-use annotations are configured appropriately.

Example:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import java.util.List;

public class BulkInviteRequest {

    @NotEmpty
    @Size(max = 50)
    private List<@NotBlank @Size(max = 254) String> emails;

    @Valid
    @Size(max = 100)
    private List<InviteeRequest> invitees;
}
~~~

`emails` must have at least one element and at most 50 elements; each string must not be blank and at most 254 characters. `invitees` receives cascaded validation into each object if elements have constraints; the collection itself is also size-bounded.

Container element constraints are very useful because they check each value right at the type declaration. They help avoid writing manual loops in services just to check nulls or lengths.

However, a very large collection may already have been deserialized before validation runs. Enforce body size and parser token count limits at an earlier layer. `@Size` on a collection is an object-level contract, not a defense against parser resource exhaustion.

## 9. Cascade validation for nested objects

`@Valid` instructs the provider to continue validating the referenced object. Without `@Valid`, constraints on a nested DTO may not run when validating only the parent object.

Example:

~~~java
public class CreateOrderRequest {

    @NotBlank
    private String reference;

    @NotNull
    @Valid
    private ShippingAddress shippingAddress;
}

public class ShippingAddress {

    @NotBlank
    @Size(max = 120)
    private String street;

    @NotBlank
    @Size(max = 80)
    private String city;

    @Pattern(regexp = "^[0-9A-Z -]{3,12}$")
    private String postalCode;
}
~~~

When validating `CreateOrderRequest`, the provider checks `reference` and `shippingAddress`; `@Valid` causes it to proceed to check the fields of `ShippingAddress`.

`@NotNull` on `shippingAddress` ensures the nested object exists. `@Valid` only cascades when the object is non-null; it does not forbid `null` on its own. The two annotations serve different purposes and are frequently used together.

For graphs with cyclic references, providers have mechanisms to avoid infinite loops during cascade validation, but applications should still design DTOs as trees rather than accepting arbitrary object graphs. Do not use request DTOs to deserialize complex domain graphs.

## 10. Triggering validation in Spring MVC

In Spring MVC, the request body is typically deserialized first, and then `@Valid` triggers Bean Validation on the DTO. Example:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/accounts")
public class AccountController {

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreateAccountRequest request) {
        accountService.create(request);
        return ResponseEntity.accepted().build();
    }
}
~~~

A validation provider must be on the classpath, such as the starter validation dependency matching the Spring Boot version. If the provider is missing or `@Valid` is not placed correctly, annotations may not execute as expected.

When validation fails, Spring MVC typically translates it into `MethodArgumentNotValidException` for validated `@RequestBody` DTOs. The application should handle errors via an exception handler and return responses matching the API contract.

Do not catch all exceptions and return 200 or 500 for client data errors. Distinguish malformed JSON, Bean Validation violations, business rule violations, and server errors.

### Method parameter validation

For constraints directly on method parameters or return values, the method validation mechanism may differ from request DTO validation. In Spring, `@Validated` on the appropriate bean/class and version-appropriate method validation infrastructure are usually required. Verify the behavior of the framework in use rather than assuming `@Valid` on every parameter has the exact same effect.

## 11. Triggering validation manually

In services or tests, `Validator` can be used to check an object:

~~~java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import java.util.Set;

Validator validator = Validation
    .buildDefaultValidatorFactory()
    .getValidator();

Set<ConstraintViolation<CreateAccountRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    // Map violations to a controlled application error.
}
~~~

In a dependency-managed application, inject the framework-managed `Validator` instead of creating a new `ValidatorFactory` per request. `ValidatorFactory` is expensive to initialize and has a lifecycle; close the factory when no longer used if managing it manually.

Do not arbitrarily re-call validation at every layer. Define which boundary is responsible for validating input and which domain objects must protect their own invariants.

## 12. Custom constraints for product-specific syntax

Standard constraints may not express internal formats, such as warehouse codes, transaction codes, or identifiers with checksums. Custom constraints can be created using an annotation and a `ConstraintValidator`.

Annotation example:

~~~java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.*;

@Documented
@Constraint(validatedBy = WarehouseCodeValidator.class)
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE,
    ElementType.TYPE_USE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface WarehouseCode {

    String message() default "Invalid warehouse code format";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
~~~

Validator:

~~~java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class WarehouseCodeValidator
        implements ConstraintValidator<WarehouseCode, String> {

    @Override
    public boolean isValid(
            String value,
            ConstraintValidatorContext context) {

        if (value == null) {
            return true;
        }

        if (value.length() != 8) {
            return false;
        }

        return value.matches("^[A-Z]{3}-[0-9]{4}$");
    }
}
~~~

If the field is required, combine `@NotBlank` or `@NotNull`. The validator above only checks syntax and lets `null` pass so requiredness constraints decide separately. This keeps each constraint focused on a single responsibility.

A custom validator should be:

- Deterministic and free of side effects.
- Free of network or database calls.
- Free of file reads or external service calls.
- Bounded in processing cost.
- Explicit about handling `null` according to a defined contract.
- Configured with an appropriate message template that does not include raw input.
- Covered by unit tests for boundaries and Unicode.
- Registered with the provider/framework using an appropriate lifecycle.

Do not put business rules that depend on current state into a validator if doing so requires database or service calls. For example, checking whether a warehouse code already exists is a semantic/state check and belongs in a service with an appropriate transaction and race-condition handling.

## 13. Composed constraints for contract reuse

Multiple constraints can be combined into a custom annotation to reuse a syntactic rule.

Conceptual example:

~~~java
@NotBlank
@Size(min = 3, max = 32)
@Pattern(regexp = "^[A-Za-z0-9._-]+$")
@Constraint(validatedBy = {})
@Documented
@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.ANNOTATION_TYPE,
    ElementType.TYPE_USE
})
@Retention(RetentionPolicy.RUNTIME)
public @interface AccountName {
    String message() default "Invalid account name";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

This is a composed constraint that needs no separate validator when the component constraints already express the full condition. If a single combined violation is desired instead of multiple component errors, `@ReportAsSingleViolation` can be used.

Ensure that the `@Target` of the composed annotation is compatible with the targets of its component constraints and usage sites. Creating a reusable annotation is beneficial when multiple DTOs share the same contract. Do not create an abstraction just to wrap a single constraint without improving readability or consistency.

## 14. Validation groups and distinct flows

Some models may be used across multiple operations, with different constraints for creation and update. Validation groups allow selecting which set of constraints to run.

Example:

~~~java
public interface Create {}
public interface Update {}

public class ProfileRequest {

    @NotBlank(groups = Create.class)
    @Size(max = 80, groups = {Create.class, Update.class})
    private String displayName;

    @NotNull(groups = Update.class)
    private Long version;
}
~~~

When validating with a corresponding group, only constraints belonging to that group (and inherited groups per the rules) are applied. If no group is specified, the provider uses the `Default` group.

Groups can be useful, but overusing one DTO across many endpoints easily creates a confusing constraint matrix. If create and update contracts differ significantly, separate request DTOs are usually clearer. Check group sequences and inheritance carefully because constraint execution order/conditions can affect returned errors.

## 15. Distinguishing syntactic constraints from semantic validation

Bean Validation is well suited for conditions that can be evaluated against the values and structure of the request object. It does not replace decisions requiring system state or business context.

| Condition | Check type | Appropriate place |
|---|---|---|
| Username contains only allowed characters | Syntactic | `@Pattern` |
| Name is not blank | Syntactic | `@NotBlank` |
| String does not exceed 80 characters | Syntactic | `@Size` |
| Quantity is a positive number | Syntactic/range | `@Positive` |
| Email has a valid shape | Syntactic | `@Email` |
| Warehouse code has a fixed format | Syntactic | Custom constraint |
| Email is not already used by another account | Semantic/state | Service + repository |
| User has permission to select warehouse | Authorization/semantic | Security/service |
| Delivery date fits operational schedule | Semantic | Domain/service |
| Coupon is still valid and within quota | Semantic/state | Domain/service inside transaction |
| Filename does not overwrite an existing file | Semantic and file security | File service |
| Target URL does not access internal network | Security policy/SSRF | URL parser + network policy |

Do not query the database from a constraint to check uniqueness and treat the result as guaranteed. Two concurrent requests can both pass the validator before either writes data. Final uniqueness constraints must be enforced at the database level with conflicts handled in the service.

## 16. Null semantics and processing order

Many standard constraints are designed to ignore `null`, because requiredness is a separate condition. This enables clear composition of constraints.

Example:

~~~java
@Email
private String contactEmail;
~~~

The field can be `null`; if a value is present, its email shape is checked. If required:

~~~java
@NotBlank
@Email
@Size(max = 254)
private String contactEmail;
~~~

Do not assume the provider always runs constraints in declaration order. If a validator receives `null`, other constraints may return results according to their own semantics. For custom validators, define `null` behavior explicitly and use a separate requiredness constraint.

For interdependent conditions, a group sequence can be used to run one group before another, rather than relying on incidental annotation ordering. Model dependencies explicitly.

## 17. Data normalization and Bean Validation

Bean Validation checks the values currently held by the object. It does not automatically canonicalize Unicode, trim every string, or change letter casing. If the application normalizes before validation, it must establish consistent rules and avoid normalizing in ways that alter data meaning.

For example:

- `username` may be trimmed or Unicode-normalized according to the contract.
- `email` may need to preserve the local-part and normalize the domain per specific rules.
- An identifier may be converted to uppercase if the system defines it as case-insensitive.
- `password` should generally not be trimmed or arbitrarily normalized because doing so can alter the credential chosen by the user.

The order of canonicalization and validation depends on intent. If a pattern is applied before normalization, a value may be rejected even though its canonical form is valid; if normalized after validation, different layers may interpret it differently. Define one canonical representation and apply the same policy at every data ingestion point.

Do not use Bean Validation to encode HTML, JavaScript, or URLs. Validation decides whether a value conforms to the contract; output encoding decides how the value is represented at the sink.

## 18. Safe error messages and API responses

Constraint messages should help clients fix requests without disclosing internal implementation details. Avoid returning stack traces, class names, long internal regexes, or untrusted raw input.

Structured error response example:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "errors": [
    {
      "field": "username",
      "code": "Pattern",
      "message": "Username may only contain letters, numbers, dots, underscores, and hyphens."
    },
    {
      "field": "email",
      "code": "Email",
      "message": "Email address format is invalid."
    }
  ]
}
~~~

This is an example response; an API can use Problem Details or its own error schema. Field paths, error codes, locale, and status codes must be standardized.

Notes:

- Do not include the verbatim rejected value in responses if it could contain secrets or control characters.
- Do not return messages containing package/class names or provider details.
- Cap the number of returned violations to avoid oversized responses.
- Escape field names/messages when rendering in a UI.
- Do not log the raw request body solely to debug validation.
- Use a correlation ID to link errors with redacted logs.

Some frameworks may return default binding errors including rejected values. Inspect and customize error handlers so passwords, tokens, or sensitive data are never exposed.

## 19. Testing Bean Validation

Every constraint should have tests for valid values, invalid values, null, empty, lower bound, upper bound, and Unicode cases where relevant.

Unit test example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import org.junit.jupiter.api.*;

class CreateAccountRequestTest {

    private ValidatorFactory factory;
    private Validator validator;

    @BeforeEach
    void setUp() {
        factory = Validation.buildDefaultValidatorFactory();
        validator = factory.getValidator();
    }

    @AfterEach
    void tearDown() {
        factory.close();
    }

    @Test
    void acceptsValidAccount() {
        CreateAccountRequest request = validRequest();

        assertTrue(validator.validate(request).isEmpty());
    }

    @Test
    void rejectsBlankUsername() {
        CreateAccountRequest request = validRequest();
        request.setUsername("   ");

        assertTrue(validator.validate(request).stream()
            .anyMatch(v -> v.getPropertyPath().toString().equals("username")));
    }

    private CreateAccountRequest validRequest() {
        CreateAccountRequest request = new CreateAccountRequest();
        request.setUsername("alice_01");
        request.setEmail("alice@example.test");
        request.setDisplayName("Alice Doe");
        return request;
    }
}
~~~

This is a minimal example; real tests should close `ValidatorFactory` if created manually and populate other fields to avoid violations unrelated to the assertion. In a test suite, a shared factory or framework test context may be used.

### Recommended test matrix

| Case | Example | Expected result |
|---|---|---|
| Null | `username = null` | Rejected by requiredness constraint |
| Empty | `username = ""` | Rejected by requiredness/size constraint per contract |
| Whitespace | `username` with only spaces/tabs | Rejected by `@NotBlank` |
| Min length | exact `min` and `min - 1` | Boundaries handled accurately |
| Max length | exact `max` and `max + 1` | Exceeding max is rejected |
| Pattern | characters inside/outside allowlist | Only permitted formats accepted |
| Unicode | accented characters, combining marks | Result matches Unicode policy |
| Long regex input | String near maximum limit | Validation completes within budget |
| Nested DTO | invalid child field | `@Valid` cascade detects violation |
| Collection | list at exact `max` and `max + 1` | `@Size` applied correctly |
| Container element | one null/blank element | Type-use constraint detects it |
| Groups | create/update | Only constraints in the intended group execute |
| Controller integration | Invalid JSON request | API returns error per contract |
| Error response | Sensitive field with invalid format | Does not expose rejected value/secret |

Controller tests must verify that validation is actually triggered via `@Valid` and that a provider is present at runtime. Unit tests calling `Validator` directly do not prove that endpoints have validation wired properly.

## 20. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Declaring annotations without invoking validation | Invalid data still enters the service | Enable `@Valid` or `Validator` at the boundary |
| Using `@Size` to require a value | `null` can still be valid | Combine with `@NotNull`/`@NotBlank`/`@NotEmpty` |
| Confusing `@Email` with mailbox verification | Accepts undeliverable addresses | Use a verification flow |
| Using DTO directly as entity | Mass assignment and internal field leakage | Separate request DTOs and domain/entities |
| Calling database inside a custom validator | Side effects, latency, and race conditions | Move semantic checks to service/database |
| Complex unbounded regex | ReDoS or high CPU usage | Simple regex, input length cap, and testing |
| Using `@Valid` when nested field is null | No nested object to cascade into | Combine with `@NotNull` if required |
| Treating validation as the sole security boundary | Misses authorization, injection, and parser DoS | Maintain separate defense layers |
| Returning rejected values in errors | Leaks secrets or enables log/UI injection | Return only safe field, code, and message |
| Mixing `javax` and `jakarta` namespaces | Provider fails to recognize annotations as expected | Align versions and namespaces |

## 21. Adoption checklist

- [ ] Jakarta Validation API and compatible provider are configured for the framework.
- [ ] Requests are deserialized into endpoint-specific DTOs.
- [ ] `@Valid` or method validation mechanisms are enabled in the right places.
- [ ] Requiredness uses `@NotNull`, `@NotEmpty`, or `@NotBlank` appropriate to the data type.
- [ ] `@Size`, `@Pattern`, and numeric constraints accurately reflect the contract.
- [ ] Null semantics of each constraint are understood and tested.
- [ ] Regexes are simple, length-capped, and avoid catastrophic backtracking.
- [ ] `@Email` is not confused with email ownership/deliverability; URLs are parsed and checked under a dedicated policy.
- [ ] Collections, container elements, and nested DTOs are bounded; `@Valid` is placed correctly.
- [ ] Custom validators are deterministic, make no database/network calls, and have tests.
- [ ] Composed constraints/groups are used only when they clarify the contract.
- [ ] Syntactic validation is separated from semantic/business checks and authorization.
- [ ] Canonicalization has consistent rules before/after validation.
- [ ] Parser/body size/depth/time limits are enforced before Bean Validation.
- [ ] Error responses do not leak raw rejected values, secrets, or internal details.
- [ ] Unit tests, controller integration tests, and boundary tests are in place.

Bean Validation brings syntactic constraints into a readable, reusable, and testable contract. Place constraints on request DTOs, trigger validation at the boundary, understand null semantics, and use cascade/container validation for nested structures. Custom validators should only check syntactic conditions with deterministic cost. Questions of state, permissions, or business logic belong in the service/domain; parser limits, output encoding, and injection defenses must still be applied independently.
