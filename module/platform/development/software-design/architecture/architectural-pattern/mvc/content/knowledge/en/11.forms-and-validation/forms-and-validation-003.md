# Validating Data Structure at the Interface Boundary

## Objectives

The interface boundary is where external data enters the application: a user submits an HTML form, a frontend sends JSON, or a client calls an API. Data at this boundary is untrusted. It may miss fields, have wrong types, exceed limits, contain invalid formats, or be sent with an intent different from the original design.

In MVC, the Controller and framework binding/validation components are responsible for validating input data at the boundary. This check catches structural errors early and returns clear responses to the client. Business rules—such as whether a course still has seats available or whether a user is eligible to enroll—must still be enforced in the application service and Model/domain.

This lesson focuses on defining input contracts, checking types and structure, validating multiple fields, displaying errors, protecting the boundary, and testing. Examples use Java, Spring MVC, and Jakarta Bean Validation.

After completing this lesson, learners will be able to:

- Distinguish parsing/binding, structural validation, and business rules.
- Design request DTOs or form objects with clear data boundaries.
- Validate types, required fields, lengths, value ranges, and nested data.
- Handle multi-field rules without putting business logic into templates.
- Return appropriate errors for HTML forms and JSON APIs.
- Prevent mass assignment and inputs exceeding the contract scope.
- Test validation at both the object and HTTP endpoint levels.

## 1. Why Validate Data at the Boundary?

Suppose a learner submits a course registration form with these fields:

- Course code.
- Email address.
- Number of attendees.
- Start date.

The browser can check conditions such as required fields, email type, or numeric values. However, the client may disable JavaScript, use another HTTP tool, modify the HTML, or craft requests manually. Therefore, the server must independently validate all incoming external data.

Invalid data can cause many problems:

- Failing to convert strings into numbers, dates, or identifiers.
- Causing persistence errors due to column length overflow or constraint violations.
- Causing UI rendering issues when required fields are missing.
- Producing unexpected inputs for calculations.
- Allowing endpoints to process fields the client is not permitted to modify.
- Increasing load or exhausting resources if requests are overly large.

Boundary validation lets the application reject malformed data before it travels deep into processing layers. It also establishes a clear contract: clients know which fields to send, their types, limits, and how errors are returned.

### Client-Side Validation vs. Server-Side Validation

Client-side validation improves user experience by providing early feedback, such as flagging a malformed email field as the user types. Server-side validation protects the application and ensures all clients adhere to the same contract.

Both sides may check some of the same conditions, but results from the browser must never be treated as proof of valid data. The server must always re-validate.

## 2. Distinguishing Parsing, Structural Validation, and Business Rules

Input verification steps serve different purposes. Separating them helps choose the right processing location and return the right error type.

| Step | Question | Example | Typical Handling Location |
|---|---|---|---|
| Parsing / binding | Can the data be read and converted to the expected type? | `"abc"` cannot convert to integer; malformed JSON syntax | HTTP message converter, data binder, Controller boundary |
| Structural validation | Do values satisfy the input contract constraints? | Non-empty email; attendee count from 1 to 4; code at most 20 characters | Request DTO, form object, Bean Validation |
| Business rules | Is the operation valid in the current system state? | Course has open seats; registration window is open; learner not already registered | Application service, domain model, or domain service |
| Authorization | Is the caller permitted to perform this action on this resource? | Users can only edit their own profiles | Security layer and application service |

For example, `attendeeCount` might be constrained to an integer from 1 to 4. That is a structural constraint. Yet if a course has only one seat left, a request registering four people has valid types and form range but still violates business rules. Capacity rules must be checked inside the use case using current data.

Similarly, `courseCode` may have a valid format while the course does not exist or registration is closed. Do not place database queries inside validation annotations just to check system-state-dependent conditions. Keep structural checks at the boundary and business checks where the use case executes.

### Validation Is Not Authorization

A request may contain entirely valid fields while the sender still lacks permission to act. For example, a `profileId` in valid UUID format does not prove the user is allowed to edit that profile. The server must authenticate identity and check resource permissions independently of data validation.

## 3. Defining the Input Contract with a DTO or Form Object

Do not bind requests directly into persistence entities. Entities often carry internal properties such as status, creator, payment timestamp, or relationships to other objects. If clients can submit these fields, the application risks unintended data modification.

Instead, create a request DTO or form object containing only the fields permitted for that specific operation.

Example:

    public record CreateRegistrationRequest(
            String courseCode,
            String email,
            Integer attendeeCount,
            LocalDate startDate) {
    }

This DTO expresses the registration creation contract. It has no `registrationStatus`, `createdBy`, `paidAt`, or `approvedAt`, because clients must not decide those values.

### Each Operation May Need Its Own DTO

A single DTO shared across creation, updates, and administration can accumulate too many optional fields and confusing rules. It is usually better to define them per use case:

- `CreateRegistrationRequest`: fields required when creating a registration.
- `UpdateContactRequest`: fields permitted when updating contact info.
- `RegistrationResponse`: data allowed to be returned.
- `RegistrationForm`: data an HTML page needs to receive and display errors for.

There is no need to create extra classes if forms are genuinely simple and share the exact same contract. Choose a structure that limits write permissions and clarifies the intent of each request.

### Allowlisting Accepted Fields

Design DTOs using an allowlist approach: declare only the fields clients are authorized to send. Do not use a large entity and try to block a few sensitive fields with a denylist.

For JSON, the policy for undeclared fields must also be clear. Some serializer configurations ignore unknown fields; others reject the request. Whichever you choose, the application must never silently bind unknown fields into internal properties. If unknown fields should be rejected, configure the message converter/serializer and test that behavior.

## 4. Validating Single Fields with Jakarta Bean Validation

Jakarta Bean Validation provides annotations to declare common constraints. In Spring Boot, projects typically need the corresponding validation dependency for annotations to be enforced.

A request DTO can declare:

    public record CreateRegistrationRequest(
            @NotBlank
            @Size(max = 20)
            String courseCode,

            @NotBlank
            @Email
            @Size(max = 254)
            String email,

            @NotNull
            @Min(1)
            @Max(4)
            Integer attendeeCount,

            @NotNull
            @Future
            LocalDate startDate) {
    }

Meaning:

- `@NotBlank`: string must contain at least one non-whitespace character.
- `@Size(max = 20)`: limits course code length.
- `@Email`: checks email address structure using the active validator.
- `@NotNull`: field must have a value.
- `@Min` and `@Max`: bound numeric values.
- `@Future`: date must be in the future.

Points to remember:

- `@Size`, `@Min`, `@Max`, and `@Email` generally treat `null` as valid; combine with `@NotNull` or `@NotBlank` when a field is required.
- `@NotEmpty` requires a string, collection, or map to be non-empty; for whitespace-only strings, it does not replace `@NotBlank`.
- `@Positive` and `@PositiveOrZero` fit many numeric fields.
- `@DecimalMin` and `@DecimalMax` bound decimal values.
- `@Past`, `@PastOrPresent`, `@Future`, and `@FutureOrPresent` express common temporal constraints.
- `@Pattern` checks strings against a regular expression, though the pattern must match real-world rules.

Avoid overly strict regular expressions for emails or phone numbers that reject internationally valid values. Structural validation should check what the application actually needs, while verifying whether an email inbox can receive mail is a separate verification step.

### Choosing Appropriate Data Types

Use `Integer` or `Long` instead of primitive types when needing to distinguish a missing field from `0`. Primitives cannot represent `null`, so binding may produce misleading default values.

Use `LocalDate` for calendar dates and `Instant` or `OffsetDateTime` for timestamps with an offset. Choosing proper types restricts representable values and avoids manual date/time string parsing in the Controller.

For monetary amounts, use `BigDecimal` and specify scale, currency, and limits clearly. Never use `double` for monetary calculations requiring decimal accuracy.

## 5. Validating Nested Objects and Collections

Requests often contain nested structures, such as a contact address or a list of line items. To validate inner fields, enable cascading validation with `@Valid`.

Example:

    public record ContactAddress(
            @NotBlank
            @Size(max = 120)
            String street,

            @NotBlank
            @Size(max = 80)
            String city,

            @NotBlank
            @Size(max = 20)
            String postalCode) {
    }

    public record RegistrationItemRequest(
            @NotBlank
            @Size(max = 30)
            String itemCode,

            @NotNull
            @Min(1)
            @Max(4)
            Integer quantity) {
    }

    public record CreateOrderRequest(
            @NotNull
            @Valid
            ContactAddress address,

            @NotEmpty
            @Size(max = 20)
            List<@NotNull @Valid RegistrationItemRequest> items) {
    }

Here:

- `@NotNull` requires the address to be present.
- `@Valid` instructs the validator to recurse into `ContactAddress` fields.
- `@NotEmpty` requires the list to contain at least one element.
- `@Size(max = 20)` caps the number of elements so requests cannot create overly large lists.
- `@NotNull @Valid` on elements validates each item and its inner fields.

Limiting element counts and request sizes is critical. A type-valid list could still contain hundreds of thousands of elements and exhaust memory or processing time. Combine DTO limits with request body limits at the HTTP/server layer.

### Validating Collections

Beyond element count, you may need to check:

- No `null` elements.
- No duplicate codes within the same request.
- Each element has a valid quantity.
- Strings within each element do not exceed limits.
- Whether element order is meaningful.

If you need to check for duplicates or conditions spanning multiple elements, write a class-level validator or an explicit check before calling the use case. Avoid letting templates loop and check lists with complex expressions.

## 6. Validating Multi-Field Relationships

Some constraints can only be evaluated by inspecting multiple fields together. For example, end date must be after start date; payment method requires a corresponding field; or the user must provide at least one of two contact methods.

For simple conditions, an additional check property can be used:

    public record DateRangeRequest(
            @NotNull LocalDate startDate,
            @NotNull LocalDate endDate) {

        @AssertTrue(message = "End date must be on or after start date")
        public boolean isDateRangeValid() {
            return startDate == null
                    || endDate == null
                    || !endDate.isBefore(startDate);
        }
    }

The method returns `true` when either field is missing so `@NotNull` annotations report missing-field errors separately. When both fields are present, it validates the date relationship.

For more complex rules, create a dedicated class-level constraint using `@Constraint` and `ConstraintValidator`. The validator can attach errors to a specific field or as an object-level error, helping messages appear in the right place.

Do not put rules depending on the database, permissions, or system state into class-level Bean Validation. For example, checking "whether the course code exists and is still open for registration" belongs in the use case. Bean Validation is best suited for structural and consistency conditions of the request data itself.

## 7. Handling Validation in Spring MVC for HTML Forms

For server-side forms, Spring MVC can bind request data into a form object and run Bean Validation when the parameter is annotated with `@Valid`.

Example:

    public record RegistrationForm(
            @NotBlank
            @Size(max = 20)
            String courseCode,

            @NotBlank
            @Email
            @Size(max = 254)
            String email,

            @NotNull
            @Min(1)
            @Max(4)
            Integer attendeeCount) {
    }

    @Controller
    @RequestMapping("/registrations")
    public class RegistrationController {
        private final RegisterForCourse registerForCourse;

        public RegistrationController(RegisterForCourse registerForCourse) {
            this.registerForCourse = registerForCourse;
        }

        @GetMapping("/new")
        public String newForm(Model model) {
            model.addAttribute(
                    "form",
                    new RegistrationForm("", "", 1));
            return "registrations/new";
        }

        @PostMapping
        public String create(
                @Valid @ModelAttribute("form") RegistrationForm form,
                BindingResult errors,
                RedirectAttributes redirectAttributes) {

            if (errors.hasErrors()) {
                return "registrations/new";
            }

            registerForCourse.execute(
                    form.courseCode(),
                    form.email(),
                    form.attendeeCount());

            redirectAttributes.addFlashAttribute(
                    "message", "Registration succeeded");

            return "redirect:/registrations";
        }
    }

`BindingResult` must immediately follow the parameter annotated with `@Valid` or `@Validated` so the Controller receives binding and validation errors for that object.

Processing flow:

1. GET displays the form with initial data.
2. POST binds fields into `RegistrationForm`.
3. Spring performs conversion and validation.
4. If errors exist, the Controller returns the same View to display errors.
5. If data is structurally valid, the Controller invokes the use case.
6. Upon success, the application redirects and displays a notice.

Conversion errors can also appear in `BindingResult`. For instance, a user submits text in an integer field. This is a binding error, not a business error.

### Displaying Errors in Thymeleaf

A template can bind inputs to the form object and display errors next to fields:

    <form th:action="@{/registrations}"
          th:object="${form}"
          method="post">

        <label for="email">Email</label>
        <input id="email"
               type="email"
               th:field="*{email}"
               th:attr="aria-describedby='email-error'">

        <p id="email-error"
           th:if="${#fields.hasErrors('email')}"
           th:errors="*{email}">
            Invalid email
        </p>

        <label for="courseCode">Course Code</label>
        <input id="courseCode"
               type="text"
               th:field="*{courseCode}">

        <p th:if="${#fields.hasErrors('courseCode')}"
           th:errors="*{courseCode}">
            Invalid course code
        </p>

        <button type="submit">Register</button>
    </form>

`th:field` maintains the binding between the input and the form object and supports re-displaying entered values. `th:errors` displays errors attached to the field. For applications using Spring Security and sessions/cookies, keep CSRF protection enabled for state-changing forms as configured by the framework.

Attach a `label` to each input and link errors with `aria-describedby` or an equivalent mechanism. Screen reader users need to know which field has an error and how to fix it.

## 8. Handling Validation for JSON APIs

For APIs, the request body is converted into a DTO by an HTTP message converter. `@Valid` triggers Bean Validation after the body is parsed successfully.

Example:

    @RestController
    @RequestMapping("/api/registrations")
    public class RegistrationApiController {
        private final RegisterForCourse registerForCourse;

        public RegistrationApiController(RegisterForCourse registerForCourse) {
            this.registerForCourse = registerForCourse;
        }

        @PostMapping
        public ResponseEntity<RegistrationResponse> create(
                @Valid @RequestBody CreateRegistrationRequest request) {

            RegistrationResult result = registerForCourse.execute(
                    request.courseCode(),
                    request.email(),
                    request.attendeeCount());

            return ResponseEntity
                    .status(HttpStatus.CREATED)
                    .body(RegistrationResponse.from(result));
        }
    }

If the JSON is syntactically invalid or types cannot be converted, the method may not be invoked at all. Spring typically maps body read errors to `400 Bad Request`. If JSON parses successfully but violates validation annotations, Spring typically raises `MethodArgumentNotValidException` for `@Valid @RequestBody` parameters.

### Standardizing API Errors

Do not let every Controller invent a different error structure. `@RestControllerAdvice` can map validation errors into a consistent response.

Example:

    public record FieldViolation(
            String field,
            String message) {
    }

    public record ValidationErrorResponse(
            String code,
            String message,
            List<FieldViolation> violations) {
    }

    @RestControllerAdvice
    public class ApiValidationAdvice {

        @ExceptionHandler(MethodArgumentNotValidException.class)
        ResponseEntity<ValidationErrorResponse> handleValidation(
                MethodArgumentNotValidException exception) {

            List<FieldViolation> violations =
                    exception.getBindingResult()
                            .getFieldErrors()
                            .stream()
                            .map(error -> new FieldViolation(
                                    error.getField(),
                                    error.getDefaultMessage()))
                            .toList();

            ValidationErrorResponse body = new ValidationErrorResponse(
                    "VALIDATION_FAILED",
                    "Submitted data is invalid",
                    violations);

            return ResponseEntity.badRequest().body(body);
        }
    }

The response may look like:

    {
      "code": "VALIDATION_FAILED",
      "message": "Submitted data is invalid",
      "violations": [
        {
          "field": "email",
          "message": "must be a well-formed email address"
        },
        {
          "field": "attendeeCount",
          "message": "must be less than or equal to 4"
        }
      ]
    }

This is an illustrative error contract. An API may adopt Problem Details per RFC 9457 and include an extension field like `violations`. What matters is that status codes, error codes, field names, and messages are consistent and do not reveal internal details.

For JSON parse errors, `HttpMessageNotReadableException` can be handled to return another error code such as `MALFORMED_REQUEST`. For method parameter validation errors in newer Spring versions, consider `HandlerMethodValidationException` depending on controller signatures and framework version. Test both body errors and path/query parameter errors.

### 400 or 422?

Many applications use `400 Bad Request` for both parsing and structural validation errors. Some APIs choose `422 Unprocessable Content` when syntax is valid but the content fails contract validation rules. Either approach must be clearly specified and used consistently. Never force clients to guess the error category by parsing message text.

## 9. Data Normalization and Format Checking

Validation determines whether data satisfies the contract. Normalization standardizes data representation so equivalent values are processed consistently. These two steps are related but distinct.

For example, user names may have leading and trailing whitespace trimmed. Case-insensitive identifiers may be normalized according to system rules. However, not every field should be altered.

Guidelines:

- Explicitly define which fields are trimmed or normalized.
- Preserve the original value if the application needs to display it verbatim.
- Do not automatically strip characters that may carry meaning in names or addresses.
- Do not trim, change case, or transform passwords.
- Do not use overly restrictive regexes assuming every name, email, or phone number fits a simple pattern.
- Normalize before comparing or storing according to published domain rules.
- Check length/range limits after normalization if limits apply to the normalized value.

With Unicode, a string can have multiple visually equivalent encodings. If the system compares identifiers or prevents duplicates, define an appropriate normalization policy. Avoid blindly normalizing arbitrary prose text as it may alter meaning or original data.

### Checking Phone Numbers

Do not assume phone numbers always have 10 digits or start with a fixed prefix. If the product supports multiple countries, use an appropriate library and rules, storing the country code when needed. Structural validation can check length and allowed characters, while proving a phone number actually belongs to the user requires a separate verification step.

## 10. Request Limits and File Upload Validation

A request may be structurally valid yet excessively large. The HTTP boundary must enforce limits on:

- Total request body size.
- Length of each string field.
- Number of elements in collections.
- Size of each uploaded file.
- Number of files per request.
- Processing time and complexity of validation checks.

For file uploads, do not rely solely on client-sent filenames or `Content-Type` headers, as these can be spoofed. Enforce size limits, extension allowlists, actual content type verification by appropriate means, and malware scanning if product risk requires it. Store files in a location that cannot be directly executed as application code; generate storage filenames on the server instead of trusting client-supplied paths.

Do not load entire large files into memory just to inspect a few properties. Use streaming and configure resource limits at the server level.

## 11. Validation Does Not Replace Other Security Controls

Validation narrows input data but does not automatically solve all vulnerabilities.

### Preventing Mass Assignment

If a client sends extra fields like `role`, `ownerId`, `status`, or `approved`, the server must not automatically bind them into an entity. Allowlisted DTOs and setting sensitive fields from the security context or server rules prevent unauthorized data modification.

### Preventing SQL Injection

Format validation on input strings does not replace prepared statements or parameterized queries. Never concatenate request strings directly into SQL. For dynamic sorting fields, permit only column names or choices present in an allowlist.

### Preventing XSS

A string that passes validation can still contain malicious HTML or JavaScript. When rendering back into a View, escape according to context. Validation is not an output encoding mechanism.

### CSRF and Access Control

Forms using sessions/cookies require appropriate CSRF protection. Endpoints must still enforce authentication and authorization on the server. Do not treat hiding a button or validating a form field as proof that a user is authorized to act.

### Avoiding Sensitive Data in Errors

Error messages should state which field needs fixing and the rule in user-friendly terms. Avoid echoing back sensitive values, tokens, stack traces, or internal details. In server logs, avoid recording passwords, tokens, and unnecessary personal data.

## 12. Organizing Validation by Use Case

Some systems have operation groups with differing requirements. For example, creating an account requires a password; updating a profile does not necessarily require resending the password. Validation groups can be used, though one large DTO packed with optional fields should not be overused just to serve all cases.

Jakarta Bean Validation supports groups:

    public interface CreateOperation {}
    public interface UpdateOperation {}

    public record UserRequest(
            @NotBlank(groups = CreateOperation.class)
            String username,

            @NotBlank(groups = CreateOperation.class)
            @Size(min = 12, groups = CreateOperation.class)
            String password,

            @Size(max = 120, groups = {
                    CreateOperation.class,
                    UpdateOperation.class
            })
            String displayName) {
    }

Spring can activate groups via `@Validated(CreateOperation.class)` or an appropriate group at the endpoint. Be mindful of the default group and group sequences when using layered validation.

If two use cases have substantially different contracts, two separate DTOs are usually easier to read and safer. Validation groups are useful when the data structure is genuinely shared and differences lie only in a few constraints.

### Locale- or Context-Dependent Validation

Some validation messages need translation according to the user's language. Use message keys in annotations and configure a message source. Do not hardcode all messages in one language inside validators if the application requires multilingual support.

User-facing messages should be clear and show how to fix the error. Stable error codes should be kept separate from message text so clients can handle errors independently of language.

## 13. Testing Validation

Validation should be tested at two levels: DTO/validator tests and HTTP endpoint tests.

### Unit Testing DTOs

Use `jakarta.validation.Validator` to verify constraints:

    @Test
    void rejectsInvalidRegistrationInput() {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();

            CreateRegistrationRequest request =
                    new CreateRegistrationRequest(
                            "",
                            "not-an-email",
                            8,
                            LocalDate.now().minusDays(1));

            Set<ConstraintViolation<CreateRegistrationRequest>> violations =
                    validator.validate(request);

            assertFalse(violations.isEmpty());
        }
    }

This unit test verifies that DTO constraints are active. For custom validators or cross-field constraints, test both valid and invalid cases, including missing fields and boundary values.

### Testing with MockMvc

An API endpoint can be tested with an invalid JSON request:

    mockMvc.perform(post("/api/registrations")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "courseCode": "",
                  "email": "wrong",
                  "attendeeCount": 8,
                  "startDate": "2020-01-01"
                }
                """))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
        .andExpect(jsonPath("$.violations").isArray());

For HTML forms, verify:

- Invalid fields bind to the right form object.
- The View is re-rendered instead of invoking the use case.
- Valid values entered by the user are preserved.
- Errors appear next to the corresponding fields.
- Valid requests invoke the use case and redirect as designed.

### Boundary Cases to Cover

| Data | Cases to Test |
|---|---|
| Strings | `null`, empty, whitespace-only, exact limit, over limit, Unicode |
| Numbers | Missing, wrong type, negative, `0`, min/max boundary, out of range |
| Dates/times | Wrong format, missing, past/future, time zone boundaries |
| Collections | Empty, single item, maximum, over maximum, `null` element, duplicates |
| Nested objects | Missing object, missing child field, invalid child field |
| JSON | Malformed syntax, wrong type, missing field, unknown field per policy |
| Permissions | Valid ID, but caller lacks permission on the resource |

Do not test only invalid cases. Include valid cases right at the boundary to avoid rejecting permitted inputs accidentally.

## 14. Signs Validation Is in the Wrong Place

Consider refactoring when:

- Templates contain many expressions checking formats or data limits.
- Controllers manually write repetitive `if` chains to validate every field.
- Persistence entities are bound directly from request bodies.
- A validator queries the database to decide business rules.
- Client-side validation is the only place checking input.
- Validation errors are returned in different formats across endpoints.
- A single request can send unbounded collections or files.
- Error messages leak internal data or confuse users.
- Validation and authorization are merged into a single condition.

A refactoring approach:

1. List input fields and limits per contract.
2. Create a request DTO / form object containing only allowed fields.
3. Convert structural constraints into Bean Validation or appropriate validators.
4. Move business conditions to the application/domain layer.
5. Standardize error mapping for HTML and JSON.
6. Add request, collection, and file limits at the HTTP layer.
7. Write tests for DTOs, endpoints, and boundary cases.

## 15. Boundary Validation Design Process

When building a new form or endpoint, follow this sequence:

1. Identify the client and request purpose: HTML form, JSON API, or another interface.
2. List required fields, types, lengths, value ranges, and `null` conventions.
3. Create an allowlisted DTO/form object; do not bind persistence entities.
4. Identify the parsing/binding step and possible conversion errors.
5. Add constraints for single fields, nested objects, and collections.
6. Identify multi-field dependent rules; use a class-level validator when appropriate.
7. Place business rules and authorization in their responsible layers.
8. Choose an error response style suitable for HTML or API and ensure clear messages.
9. Limit request size, strings, lists, and files.
10. Test valid data, invalid data, boundary cases, and access control.

## Conclusion

Validating data structure at the interface boundary ensures the application only accepts requests matching its published contract. Parsing/binding transforms raw data into processable types; validation checks required fields, formats, lengths, ranges, and nested structures. Rules depending on business state and access permissions must be checked in the application/domain and security layers.

In MVC, the Controller coordinates binding and validation, then invokes the use case once boundary data is valid. DTOs restrict which fields clients may send; Views or API responses present errors clearly. Combining client-side checks for better UX with server-side checks to protect the application keeps data entering inner layers structured and reliable.
