# Single-Field, Multi-Field, and Conditional Validation

In the **MODEL_VIEW_CONTROLLER** module, forms serve as the boundary that receives user input into the application. Incoming data may be malformed, missing required fields, contradictory across multiple fields, or incompatible with the current business state. Therefore, validating data is not just attaching one rule per input box; the application must also determine which rules apply to each field, which rules require inspecting multiple fields together, and which conditions make a field required or invalid.

This lesson belongs to the **Forms and Validation** chapter. The focus is on three levels of checks: **single-field**, **multi-field**, and **conditional**. We will distinguish validation in the browser, Controller, application service, and Model; organize error messages for HTML forms and APIs; and then implement Java Spring MVC examples with Bean Validation.

## 1. Why Are Multiple Levels of Validation Needed?

Suppose a user registers for a library membership. The form has full name, email, date of birth, password, password confirmation, and membership type. If the user selects the student membership type, the application requires a school name; if they select regular membership, the school name is not needed.

The rules do not share the same scope:

- Full name must not be blank: single-field rule.
- Email must be properly formatted: single-field rule.
- End date must be after start date: rule requiring two fields.
- Password and password confirmation must match: rule comparing two fields.
- School name is required only when membership type is student: rule depending on another field's value.
- Users cannot choose an administrator membership tier themselves: server-side security and authorization rule.

If only individual fields are checked independently, the application might accept a form whose values contradict one another. If all rules are crammed into one large method in the Controller, logic becomes duplicated and hard to reuse when the same use case is invoked from an API or background job.

A sound design identifies the rightful owner of each rule, returns errors at the right boundary, and still protects business invariants on the server side.

## 2. Distinguishing the Three Types of Validation

| Validation Type | Data Scope | Example | Typical Appropriate Location |
|---|---|---|---|
| Single-field (field-level) | One value | Well-formed email, non-blank title | Field constraint on request/form DTO or Value Object |
| Multi-field (cross-field) | Two or more values in the same object | End date after start date, password matches confirmation | Class-level constraint, validator, or dedicated logic |
| Conditional | One field alters the rules of another field | Choosing home delivery requires a shipping address | Class-level constraint, validation groups, or contextual validation |

All three types can appear simultaneously in the same form. For instance, email must match format at the field level; email and registration state may participate in a uniqueness rule at the business layer; membership type determines whether an extra field is required.

It is also necessary to distinguish **input validation** from **business rules**. Input validation checks structure and internal consistency of submitted data. Business rules may depend on the database, user permissions, or current domain state, so they must be checked inside the use case or Model even when the form itself is valid.

## 3. Single-Field Validation

Field-level validation inspects a single value independently of other fields. Common rules include:

- Required value present.
- Minimum or maximum length.
- Format of email, phone number, postal code, or identifier.
- Value within an allowed range.
- Date within a valid range.
- String contains only accepted characters.
- File has an appropriate extension, MIME type, and size.

### 3.1. Choosing Rules by Data Type

| Data Type | Common Checks | Example |
|---|---|---|
| String | Non-blank, length, pattern | Non-whitespace name, max 120 characters |
| Integer | Min/max bounds | Quantity from 1 to 500 |
| Decimal | Bounds and precision/scale | Percentage from 0 to 100 |
| Date/time | Presence, date range, not in the past if required by domain | Appointment date not before today |
| Email | Format and length | Address has valid structure |
| Enum | Only accepts a defined value | Membership type in supported list |
| File | Size, actual format, and content | PDF up to 10 MB |

Avoid using one complex regular expression for every data type. For example, checking emails with an overly strict regex can reject standard-compliant addresses. Use a proven validator for standard formats, while verifying whether an email actually works via a confirmation-code flow if business rules require it.

### 3.2. Checking Required Fields and Whitespace-Only Strings

A name field can be non-null yet contain no meaningful content:

~~~java
String name = "   ";
~~~

Required-field rules should account for `null`, empty strings, and whitespace-only strings. In Bean Validation, **@NotNull** checks only for non-null; **@NotEmpty** checks for non-null and non-empty; **@NotBlank** fits strings that must contain at least one non-whitespace character.

Example:

~~~java
public record CreateMemberRequest(
    @NotBlank
    @Size(max = 120)
    String fullName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email,

    @NotBlank
    @Size(min = 12, max = 72)
    String password
) {}
~~~

Password lengths in the example are only an illustrative policy; systems must select limits suitable for their hashing algorithm, usability, and authentication policy. Never silently truncate passwords.

### 3.3. Bounding Numbers and Lengths

For quantities, use min/max constraints instead of checking only whether the input parses as a number:

~~~java
public record AddBookCopiesRequest(
    @NotNull
    @Min(1)
    @Max(500)
    Integer quantity
) {}
~~~

Use wrapper types like `Integer` when you need to distinguish a missing field (`null`) from `0`. With the primitive type `int`, the default value `0` can obscure the fact that the client omitted the field.

For money, consider a `Money` type or `BigDecimal` instead of `double`. When using `BigDecimal`, explicitly define precision, scale, currency unit, and rounding mode. A type-valid `amount` field can still be invalid in business terms if negative or exceeding transaction limits.

### 3.4. Normalize Before or After Validation?

Some values can be safely normalized prior to validation, such as trimming leading/trailing whitespace from a name or normalizing case for case-insensitive codes. However, avoid arbitrarily mutating data in ways that alter what the user entered.

A typical pipeline:

1. Limit request size to prevent oversized inputs.
2. Bind and convert types.
3. Perform intentional normalization, such as trimming strings.
4. Check structural constraints.
5. Convert to a command or Value Object.
6. Check business rules against current state.

Make it explicit whether rules run before or after normalization. For instance, if length limits apply to the trimmed string, trim before applying that limit. For passwords, do not trim or alter case unless the authentication policy explicitly mandates it.

### 3.5. Do Not Confuse Format Validation with Real-World Verification

A well-formed email does not prove the mailbox exists. A phone number with enough digits does not prove the number belongs to the user. A calendar-valid birth date does not prove the registrant is entitled to claim that date.

Validation checks structure; verification gathers additional evidence such as email OTP, SMS OTP, identity documents, or an approval workflow. These two activities serve different purposes and should be clearly reflected in the user experience.

## 4. Multi-Field Validation

Cross-field validation reads two or more values simultaneously. Rules may involve comparisons, calculations, or checking consistency across a group of fields.

Examples:

- End date must be after start date.
- Password and password confirmation must match.
- Discount amount must not exceed original price.
- At least one of email or phone number must be provided.
- Book return date must be after borrow date.
- Allocation percentages must sum to 100%.
- Country and postal code must be compatible under that country's rules.

### 4.1. Identifying the Field That Owns the Error

A multi-field rule can attach its error to a specific field or to the entire form. For example:

- End date before start date: attach the error to `endDate` since users usually adjust that field.
- Password confirmation mismatch: attach the error to `confirmPassword`.
- Allocation percentages do not total 100%: display the error at the form or allocation-group level.
- Neither email nor phone provided: attach the error to the contact group and show a global message.

Attaching errors to the right location helps users know what to fix. Do not attach every cross-field error to an arbitrary field just to reuse an existing field-error display mechanism.

### 4.2. Example: Start Date and End Date

In a booking form, two date fields must satisfy:

- Both fields have valid formats.
- If both have values, `endDate` must be on or after `startDate`, depending on business rules.
- If one field is optional, the comparison rule must handle missing values.

A simple check function:

~~~java
boolean isValidRange(LocalDate startDate, LocalDate endDate) {
    return startDate == null
        || endDate == null
        || !endDate.isBefore(startDate);
}
~~~

This function checks only the relationship between the two dates when both are present. Requiredness of each individual field should be checked separately. This separation ensures "Start date is required" remains distinct from "End date must be after start date".

### 4.3. Example: Password Confirmation

Password confirmation usually exists solely to help users catch typing mistakes. It does not need to be saved to the database or converted into domain data.

Rule:

~~~java
boolean passwordsMatch(String password, String confirmPassword) {
    return Objects.equals(password, confirmPassword);
}
~~~

Use null-safe comparison so the validator does not throw `NullPointerException` when a field is missing. Requiredness and length constraints on `password` must still be checked independently.

### 4.4. Aggregating Multiple Values

In a budget allocation form, percentages may need to sum to 100. This is a rule over a collection rather than just a pair of fields.

~~~java
boolean totalsOneHundred(List<BigDecimal> percentages) {
    if (percentages == null || percentages.isEmpty()) {
        return false;
    }

    var total = percentages.stream()
        .filter(Objects::nonNull)
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    return total.compareTo(new BigDecimal("100")) == 0;
}
~~~

In a real implementation, decide how to handle `null` elements, scale, and rounding errors. With `BigDecimal`, use `compareTo` to compare numeric values across differing scales, rather than `equals` when you do not want `100.0` and `100.00` to differ.

## 5. Conditional Validation

Conditional validation applies when a field's rules change depending on another field's value or the request context.

Examples:

| Condition | Resulting Rule |
|---|---|
| Home delivery selected | Shipping address is required |
| Store pickup selected | Store ID is required; home address is not needed |
| Student membership selected | School name is required |
| Bank transfer payment selected | Recipient account or reference info required per contract |
| Invoice requested | Company name and tax code must be provided |
| Recurring schedule selected | End date or occurrence count must be valid |
| Business account type selected | Organization name and registration number are required |

### 5.1. Expressing Conditions as Explicit Rules

A conditional rule should be stated as a clear conditional sentence:

- If `deliveryMethod` is `HOME_DELIVERY`, then `shippingAddress` must have a value.
- If `deliveryMethod` is `STORE_PICKUP`, then `storeId` must have a value.
- If `invoiceRequired` is `true`, then `companyName` and `taxCode` are required.
- If `membershipType` is `STUDENT`, then `schoolName` is required.

This phrasing enables tests to enumerate every branch. Avoid writing a long boolean expression inside the Controller, as it is hard to read and easy to miss edge cases.

### 5.2. Do Not Rely on Hidden UI State

The View may hide or show fields based on user choices. For instance, when selecting store pickup, the form hides the shipping address and shows the store list. However, a client can send a direct request with arbitrary data.

The server must check conditional rules itself. A field being hidden in the UI does not mean the server can assume it is absent from the request. When a field does not apply, explicitly decide whether the server will ignore, reject, or clear it; never let behavior depend accidentally on the binder.

### 5.3. How Should Non-Applicable Fields Be Handled?

Three common policies exist:

1. **Ignore:** values of irrelevant fields are ignored and not persisted.
2. **Reject:** if the client sends a non-applicable field, the server returns an error because the request violates the contract.
3. **Normalize:** the server explicitly sets that field to `null` or a default value before processing.

Choose a policy suited to your API and security needs. For sensitive data or fields that could alter privileges, reject or strip them deliberately rather than silently accepting everything the client sends.

## 6. Validation Across MVC Boundaries

No single location is responsible for every type of check. Each layer validates the kinds of rules suited to its responsibility.

| Layer | Should Validate | Should Not Rely Exclusively On |
|---|---|---|
| View / browser | Fast feedback, `required`, `type`, `min`/`max`, error display | JavaScript or HTML validation as the sole defense |
| Controller / request DTO | Binding, format, size, field constraints, cross-field rules of the input contract | Stale database state or complex business permissions |
| Application Service | Use-case preconditions, contextual permissions, record existence, current state | Assuming the client already ran validation |
| Domain Model / Value Object | Invariants and valid state transitions | Raw unconverted input lacking domain semantics |
| Database | Unique, foreign key, check constraints, concurrency integrity | Assuming all business rules can be expressed in SQL |

A rule may be reinforced across multiple layers for different reasons. For instance, an email can be format-checked on the DTO, normalized into an `EmailAddress` in the domain, and protected by a unique constraint in the database. Each layer guards against a different class of failure.

### 6.1. Client-Side Validation

HTML provides attributes like `required`, `type=email`, `minlength`, `maxlength`, `min`, `max`, and `pattern`. They enable the browser to warn early without a server round trip.

JavaScript can add instant conditional checks, such as updating the address field state when switching delivery methods. Yet users can disable JavaScript, alter requests, or call the API directly. Thus, client-side validation only improves UX; the server must still re-validate.

### 6.2. Server-Side Validation

Server-side validation is the authoritative source of verification for request data. It must execute even when the request arrives from a non-browser client.

In Spring MVC, Bean Validation is typically triggered with **@Valid** or **@Validated** on the appropriate parameter. Errors are placed in `BindingResult` or converted by the framework into an error response, depending on Controller type and configuration.

### 6.3. Domain Rules Are Not Just Annotations

An annotation like `@NotBlank` suits structural constraints. However, a rule such as "do not allow bookings while the staff member is on leave" requires system data and varies with state. It fits better in an application service or domain policy.

Do not force database queries into a custom validator merely to keep all validation in one mechanism. Validators should focus on conditions evaluable from the provided data and explicit context.

## 7. Implementing Field-Level Validation with Bean Validation

The examples below use Jakarta Bean Validation in a Spring MVC application. Common annotations include:

| Annotation | Meaning |
|---|---|
| `@NotNull` | Value must not be `null` |
| `@NotEmpty` | Not `null` and not empty |
| `@NotBlank` | String must contain a non-whitespace character |
| `@Size` | Length or element count within bounds |
| `@Min` / `@Max` | Integer bounds |
| `@DecimalMin` / `@DecimalMax` | Decimal bounds |
| `@Positive` / `@PositiveOrZero` | Strictly positive or non-negative number |
| `@Email` | Basic email format check |
| `@Pattern` | Value matches a regular expression |
| `@Past` / `@PastOrPresent` | Date/instant in the past |
| `@Future` / `@FutureOrPresent` | Date/instant in the future |

Example member registration request:

~~~java
public record RegisterMemberRequest(
    @NotBlank(message = "Full name is required")
    @Size(max = 120, message = "Full name must be at most 120 characters")
    String fullName,

    @NotBlank(message = "Email is required")
    @Email(message = "Email format is invalid")
    @Size(max = 254, message = "Email is too long")
    String email,

    @NotNull(message = "Birth date is required")
    @Past(message = "Birth date must be in the past")
    LocalDate birthDate,

    @NotBlank(message = "Password is required")
    @Size(min = 12, max = 72, message = "Password must be between 12 and 72 characters")
    String password
) {}
~~~

Annotations define declarative rules. Messages can be placed in a message bundle to support multiple languages instead of hardcoding them in the DTO. Password lengths and policies must align with the authentication system.

### 7.1. Controller Handling Validation Errors

For a REST Controller:

~~~java
@PostMapping("/members")
public ResponseEntity<MemberResponse> register(
    @Valid @RequestBody RegisterMemberRequest request
) {
    var member = members.register(
        new RegisterMemberCommand(
            request.fullName(),
            request.email(),
            request.birthDate(),
            request.password()
        )
    );

    return ResponseEntity.status(HttpStatus.CREATED).body(member);
}
~~~

If the request is invalid, Spring MVC can throw `MethodArgumentNotValidException`. A centralized exception handler can convert errors into a consistent API structure:

~~~java
public record FieldViolation(
    String field,
    String code,
    String message
) {}

public record ValidationErrorResponse(
    String type,
    String title,
    List<FieldViolation> errors
) {}

@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ValidationErrorResponse> handleValidation(
        MethodArgumentNotValidException exception
    ) {
        var errors = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> new FieldViolation(
                error.getField(),
                error.getCode(),
                error.getDefaultMessage()
            ))
            .toList();

        var body = new ValidationErrorResponse(
            "validation-error",
            "Submitted data is invalid",
            errors
        );

        return ResponseEntity.badRequest().body(body);
    }
}
~~~

The example shows an illustrative structure; real applications need standardized error codes, object-level error handling, avoidance of returning sensitive input data, and message localization support. Do not let each Controller invent a different error format.

### 7.2. Controller Handling HTML Forms

With server-rendered MVC, `BindingResult` must immediately follow the validated parameter:

~~~java
@PostMapping("/members")
public String register(
    @Valid @ModelAttribute("form") RegisterMemberForm form,
    BindingResult bindingResult,
    Model model,
    RedirectAttributes redirect
) {
    if (bindingResult.hasErrors()) {
        return "members/register";
    }

    members.register(toCommand(form));
    redirect.addFlashAttribute("message", "Registration successful");
    return "redirect:/members";
}
~~~

When errors exist, return the template along with entered values and corresponding errors. Do not redirect immediately on validation failure if the form needs to retain field errors in the current request; if redirecting is required, use a purposefully designed mechanism to preserve errors and data safely.

## 8. Implementing Class-Level Cross-Field Validation

Bean Validation lets you create constraints applied to an entire class. The validator receives the whole object so it can compare multiple fields.

For example, a booking period requires an end date not before the start date.

### 8.1. Declaring the Annotation

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = ValidDateRangeValidator.class)
public @interface ValidDateRange {
    String message() default "Invalid date range";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

### 8.2. Writing the Validator

~~~java
public class ValidDateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {

    @Override
    public boolean isValid(
        BookingRequest value,
        ConstraintValidatorContext context
    ) {
        if (value == null
            || value.startDate() == null
            || value.endDate() == null) {
            return true;
        }

        if (!value.endDate().isBefore(value.startDate())) {
            return true;
        }

        context.disableDefaultConstraintViolation();
        context.buildConstraintViolationWithTemplate(
                context.getDefaultConstraintMessageTemplate()
            )
            .addPropertyNode("endDate")
            .addConstraintViolation();

        return false;
    }
}
~~~

### 8.3. Applying the Constraint to the Request

~~~java
@ValidDateRange
public record BookingRequest(
    @NotNull
    LocalDate startDate,

    @NotNull
    LocalDate endDate
) {}
~~~

The validator returns `true` when either date is `null` so `@NotNull` constraints report missing-field errors separately. When both have values but the order is wrong, the error is attached to `endDate`. This avoids producing duplicate messages for the same root cause.

The example hardcodes `BookingRequest` to focus on how the mechanism works. To reuse the validator across multiple DTOs, design the annotation with property names and use `BeanWrapper` or a shared interface; weigh type safety and maintainability accordingly.

## 9. Implementing Conditional Validation

Consider an order form with two delivery methods: `HOME_DELIVERY` and `STORE_PICKUP`. For home delivery, `shippingAddress` is required; for store pickup, `storeId` is required.

### 9.1. Input Data Model

~~~java
public enum DeliveryMethod {
    HOME_DELIVERY,
    STORE_PICKUP
}

@ValidDeliveryDetails
public record PlaceOrderRequest(
    @NotNull
    DeliveryMethod deliveryMethod,

    String shippingAddress,

    UUID storeId
) {}
~~~

### 9.2. Conditional Validator

Declare a constraint applied to the entire request:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = ValidDeliveryDetailsValidator.class)
public @interface ValidDeliveryDetails {
    String message() default "Invalid delivery details";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

~~~java
public class ValidDeliveryDetailsValidator
        implements ConstraintValidator<ValidDeliveryDetails, PlaceOrderRequest> {

    @Override
    public boolean isValid(
        PlaceOrderRequest value,
        ConstraintValidatorContext context
    ) {
        if (value == null || value.deliveryMethod() == null) {
            return true;
        }

        boolean valid = switch (value.deliveryMethod()) {
            case HOME_DELIVERY ->
                value.shippingAddress() != null
                    && !value.shippingAddress().isBlank();

            case STORE_PICKUP ->
                value.storeId() != null;
        };

        if (valid) {
            return true;
        }

        context.disableDefaultConstraintViolation();

        if (value.deliveryMethod() == DeliveryMethod.HOME_DELIVERY) {
            context.buildConstraintViolationWithTemplate(
                    "Shipping address is required"
                )
                .addPropertyNode("shippingAddress")
                .addConstraintViolation();
        } else {
            context.buildConstraintViolationWithTemplate(
                    "Please select a pickup store"
                )
                .addPropertyNode("storeId")
                .addConstraintViolation();
        }

        return false;
    }
}
~~~

When `deliveryMethod` has no value, `@NotNull` handles the error separately. The validator does not need to repeat a requiredness message for the controlling field.

### 9.3. Checking Non-Applicable Fields Too

The example above only requires the field matching the delivery method. If the contract forbids sending `shippingAddress` with `STORE_PICKUP` or `storeId` with `HOME_DELIVERY`, the validator can also check and report an error on the non-applicable field.

This depends on API design. Some APIs ignore unused fields; others want explicit, strict requests. Whichever policy you choose, implement it consistently and avoid accidentally persisting stale form values when the user changes their selection.

## 10. Conditional Validation Based on Multiple Steps or Context

Some conditional rules do not stay within a single DTO. For example, discount rate depends on customer tier and current policy; delivery date depends on inventory and shipping schedules; whether a user can change their email depends on verification status.

In those cases, distinguish:

- **Pure conditions on request data:** can be checked with a class-level validator.
- **Conditions requiring application data:** must invoke an application service or policy with data access.
- **Conditions requiring domain state:** must be checked inside the use case or Model.
- **Conditions requiring external data:** may require asynchronous checks or a separate verification workflow.

Do not let a custom Bean Validator open transactions or call multiple repositories without clear boundaries. Well-designed validators are side-effect free, easy to test, and deterministic for a given input.

### 10.1. Example: Enabling Invoicing

Suppose the request has `invoiceRequired`. When `true`, `companyName` and `taxCode` are required; when `false`, these two fields are unused.

This can be extracted into a pure policy:

~~~java
public final class InvoiceDetailsPolicy {
    public boolean isValid(PlaceOrderRequest request) {
        if (!request.invoiceRequired()) {
            return true;
        }

        return request.companyName() != null
            && !request.companyName().isBlank()
            && request.taxCode() != null
            && !request.taxCode().isBlank();
    }
}
~~~

If `taxCode` must be verified for existence in an external system, this pure policy checks only presence and structure. Verifying the tax code externally requires a dedicated application step with timeouts and external-service error handling.

### 10.2. Do Not Treat Client-Side State as Authoritative

JavaScript may toggle `required`, `disabled`, or visibility of field groups based on selections. However, the server must never trust `disabled` attributes or UI component state. Clients can remove attributes, send other values, or call endpoints directly.

Always verify conditions on the request server-side. For rules depending on database state, re-check inside the use case to avoid data changing between the time the user opened the form and when they submitted it.

## 11. Validation Groups and Evaluation Order

In some forms, you may want to split validation into groups or stages. For instance, the first step checks contact info; the next checks payment; the final step checks the entire order.

Bean Validation supports validation groups to apply different sets of constraints. Still, only use them when the workflow genuinely has multiple stages with a clear rationale. For simple forms, one transparent set of constraints is usually easier to maintain.

A sound logical order is usually:

1. **Binding:** can the data be converted to target types?
2. **Single-field structure:** are values missing, malformed, or out of range?
3. **Multi-field relationships:** are values consistent with each other?
4. **Conditional rules:** which fields are required under the current selection?
5. **Use-case rules:** does the data fit permissions and system state?
6. **Storage constraints:** will the database accept the change under concurrency?

This is a helpful mental model, not a guaranteed callback order across all frameworks. Some validators may run concurrently or in an unspecified order. If one rule depends on another rule's outcome, write it to handle `null` and invalid inputs safely.

### 11.1. Fail-Fast vs. Collect-All Errors

There are two response styles:

- **Fail-fast:** stop at the first error. Suitable when processing cannot proceed without valid foundational data or for security checks.
- **Collect-all:** gather multiple independent errors so the user can fix them in one pass. Suitable for registration forms or multi-field update forms.

Do not collect errors by executing checks with side effects. Validation should be pure and safe; if a step requires calling an external service, treat it as part of the use case with its own state and errors.

## 12. Designing Error Messages

Error messages should help users understand what is wrong and how to fix it. A message like "Invalid input" is unhelpful if the user does not know which field and value need changing.

A good error typically includes:

- The related field or field group.
- A stable error code for client handling.
- User-friendly text.
- Necessary parameter details, such as the maximum limit.
- Language matching the locale.
- No sensitive data or implementation details.

Examples:

| Error Code | Message |
|---|---|
| `REQUIRED` | Full name is required |
| `INVALID_EMAIL` | Email format is invalid |
| `DATE_RANGE_INVALID` | End date must be after start date |
| `PASSWORD_MISMATCH` | Confirmation password does not match |
| `SHIPPING_ADDRESS_REQUIRED` | Shipping address is required |
| `STORE_REQUIRED` | Please select a pickup store |

### 12.1. Field Errors vs. Global Errors

A field error attaches to a specific property, such as an invalid email format. A global error applies to the entire form or a group of rules, such as allocation percentages not summing to 100%.

For cross-field validation, you can attach the error to a representative field or create an object-level error. Choose what best fits UX and keep the structure consistent so templates or API clients render properly.

### 12.2. Do Not Include Sensitive Values in Messages

Do not echo passwords, tokens, sensitive identifiers, or the entire request in error responses. For login, a generic message may be preferable to stating that an email exists but the password is wrong, depending on account-enumeration policies.

Internal logs must also filter sensitive data. Logging entire request bodies to debug validation failures can expose passwords or personal data.

### 12.3. Internationalizing Messages

Messages should use message keys and resource bundles so they can be translated. Stable error codes are language-independent; displayed text can vary by locale.

For instance, an API can return code `PASSWORD_MISMATCH`; a Vietnamese View shows "Mật khẩu xác nhận chưa khớp", while an English View displays the corresponding message. Do not use localized sentences as logical codes that clients must compare.

## 13. Displaying Errors in HTML Forms

In server-rendered MVC, errors are typically displayed next to the field and at the top of the form when global errors exist.

~~~html
<form method="post" action="/members">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" aria-describedby="email-error" />
  <p id="email-error" class="field-error" role="alert">
    Email format is invalid
  </p>

  <button type="submit">Register</button>
</form>
~~~

This HTML illustrates an accessible structure. In real templates, the error element appears only when `BindingResult` has a corresponding error. `aria-describedby` links the field to its message; `aria-invalid="true"` can be added when the field is invalid.

UX guidelines:

- Preserve valid values entered by the user when returning the form.
- Place errors near the related fields and include an error summary at the top for long forms.
- Do not rely solely on red color; include text and accessible indicators.
- On failed submission, move focus to the summary or the first invalid field as appropriate.
- Do not clear passwords or sensitive data in the browser in a way that accidentally misleads users into thinking they were saved.
- Avoid continuously scrolling or stealing focus while the user is editing individual fields.

## 14. Validation in APIs and Error Contracts

APIs should return a stable error structure independent of Java class names or default framework messages.

Example response:

~~~json
{
  "type": "validation-error",
  "title": "Submitted data is invalid",
  "errors": [
    {
      "field": "email",
      "code": "INVALID_EMAIL",
      "message": "Email format is invalid"
    },
    {
      "field": "confirmPassword",
      "code": "PASSWORD_MISMATCH",
      "message": "Confirmation password does not match"
    }
  ]
}
~~~

In HTTP, `400 Bad Request` is commonly used for syntax or binding errors; `422 Unprocessable Content` may be chosen for syntactically valid payloads that violate validation rules. Choose one consistent convention and document it in the API contract. Do not use different status codes for the same kind of error if clients have no reason to distinguish them.

For business state conflicts—such as an email already in use or an appointment slot just booked by someone else—`409 Conflict` may be used. This reflects system state, not merely a field format error.

## 15. Security and Limits of Validation

Validation does not replace security. A request can be completely valid in format yet still unauthorized.

Key principles:

- Never trust data from the browser, including hidden fields.
- Bind only allowed fields via request DTOs to prevent mass assignment.
- Check authorization on resources and actions on the server.
- Use parameterized queries or safe ORM bindings; validation does not replace SQL injection defenses.
- Escape output according to context; valid data can still contain dangerous content if rendered unsafely.
- Enable CSRF protection for forms using cookie sessions.
- Limit request size, string length, collection size, and file size.
- Do not leak system details in errors.
- Rate-limit remote lookup endpoints such as username or verification-code checks.

### 15.1. Database-Querying Validation and Race Conditions

For example, a validator queries the database to check that an email does not already exist. Two concurrent requests may both observe the email is unused and both attempt to create accounts. Thus, pre-checking helps provide a friendly message but cannot guarantee uniqueness.

The database requires a unique constraint; the application service handles constraint violations and converts them into an appropriate business result. If a validator queries the database, avoid treating it as the guarantee of uniqueness.

### 15.2. Avoiding Leaks Through Remote Checks

An endpoint checking "is this email already registered?" can help UX, yet it also allows attackers to enumerate accounts. If providing such functionality, consider rate limiting, non-revealing messages, authentication, or alternative verification flows.

## 16. Testing Validation

Testing must verify both individual constraints and relationships across fields.

### 16.1. Single-Field Tests

- `null`, empty, and whitespace-only strings are handled properly.
- Values right at the boundary are accepted.
- Values beyond the boundary are rejected.
- Invalid formats produce the expected error code.
- Valid Unicode or special characters are not falsely rejected.

### 16.2. Multi-Field Tests

For a date range:

| `startDate` | `endDate` | Result |
|---|---|---|
| `2026-05-01` | `2026-05-03` | Valid |
| `2026-05-03` | `2026-05-01` | Invalid |
| `null` | `2026-05-03` | Required error on `startDate` |
| `2026-05-01` | `null` | Required error on `endDate` |
| `2026-05-01` | `2026-05-01` | Per rule: allowed or rejected |

For passwords:

- Matching values are accepted when other field constraints pass.
- Differing values produce an error on `confirmPassword`.
- Either value being `null` does not throw an exception.
- Error messages do not disclose password contents.

### 16.3. Conditional Tests

For delivery methods:

- `HOME_DELIVERY` with non-blank address: valid.
- `HOME_DELIVERY` with `null`/blank address: error on `shippingAddress`.
- `STORE_PICKUP` with valid `storeId`: valid.
- `STORE_PICKUP` with `null` `storeId`: error on `storeId`.
- `null` `deliveryMethod`: separate required error; validator throws no exception.
- Non-applicable fields are handled according to the defined policy.

### 16.4. Controller and Integration Tests

- Invalid requests do not invoke the mutating application service.
- HTML forms return the right template and preserve required data.
- APIs return the expected status code and error schema.
- Extra sensitive fields cannot be sent to alter owner, role, or status.
- Business rules are checked even when the request DTO is valid.
- Database constraints still protect data under concurrent requests.

Use the `Validator` API to test DTOs directly; use `MockMvc` to test binding, validation, and responses; use integration tests for unique constraints or rules requiring a database.

## 17. Common Design Mistakes

| Symptom | Consequence | Improvement |
|---|---|---|
| Using only HTML `required` and JavaScript | Direct requests bypass checks | Re-validate on the server |
| Validating only individual fields | Contradictory data across fields is accepted | Add class-level or cross-field constraints |
| Putting all validation in the Controller | Long actions, duplicated logic, hard to test | Use DTO constraints, validators, or application policies |
| Validator accesses multiple repositories directly | Hard to test, side effects, mixed responsibilities | Move state-dependent checks to the application service |
| Using `@NotNull` for required strings | Empty or whitespace-only strings pass | Use `@NotBlank` when appropriate |
| Cross-field validator does not handle `null` | Throws exception instead of returning error | Let field constraints handle requiredness and cross-field validators run when data is present |
| Hiding fields in UI without server checks | Clients can still submit invalid values | Enforce conditional rules server-side |
| Returning all errors as one generic message | Users do not know which field to fix | Return clear field errors and global errors |
| Checking only that email does not exist | Race conditions still create duplicates | Use unique constraints and handle conflicts |
| Echoing the entire request in errors | May leak passwords or personal data | Return only safe field, code, and message |
| Using overly strict regex for common data | Falsely rejects valid inputs | Use proper validators and verify when needed |
| Confusing validation with authorization | Well-formed requests from unauthorized users get processed | Check permissions separately on the server |

## 18. Validation Design Checklist

- [ ] Each field has rules suited to its data type and business meaning.
- [ ] `null`, empty, whitespace-only, and default values are distinguished.
- [ ] Lengths, counts, precision, and request sizes are bounded.
- [ ] Cross-field rules are clearly written and attach errors to the right field or form.
- [ ] Conditional rules are enforced on the server, even when UI hides/shows fields.
- [ ] Non-applicable fields have a clear policy: ignore, reject, or normalize.
- [ ] Input DTOs contain only fields clients are allowed to submit.
- [ ] Input validation is separated from business rules and authorization.
- [ ] Errors have stable codes, clear messages, and contain no sensitive data.
- [ ] Unique constraints and concurrency invariants are protected in the database.
- [ ] Tests cover boundary values, `null`, cross-field errors, each conditional branch, and direct requests.

Single-field validation catches structural errors on individual values; multi-field validation ensures data consistency across fields; conditional validation reflects rules that apply only under a specific selection or context. Placing each rule at its proper boundary and re-checking on the server keeps MVC forms both user-friendly and protective of application data integrity.
