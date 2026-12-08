# Input Data Binding and Type Conversion Errors

In a web MVC application, data sent by users usually arrives as strings in query parameters or form fields. Meanwhile, Java code works with meaningful types such as integers, dates, monetary amounts, identifiers, and domain objects. Data binding is the process of mapping data at the request boundary into Java parameters or objects; conversion is the step of transforming a value from a source type to a target type.

If binding or conversion fails, the Controller must detect the error and return an appropriate response. Users can fix the form, API clients can fix the JSON, and the system must still protect data and business rules on the server side.

This lesson focuses on data binding and type conversion errors in Spring MVC, while clarifying the differences between binding, conversion, and validation.

The Java snippets below follow Spring MVC and Jakarta Bean Validation conventions. Some imports, getters/setters, helper types, and application configuration are omitted to focus on the mechanism being explained.

## 1. Objectives

After this lesson, you will be able to:

- Explain data binding and its place in the HTTP request lifecycle.
- Distinguish between request parameter, path variable, form object, and JSON body.
- Describe the roles of ConversionService, Converter, Formatter, and WebDataBinder.
- Recognize type conversion errors and read errors from BindingResult.
- Handle missing, empty, null, whitespace-only, and malformed values.
- Configure controlled binding to mitigate mass assignment.
- Distinguish HTML form binding errors from JSON deserialization errors.
- Test conversion and binding in the Controller.

## 2. What Is Data Binding?

Data binding is the process of bringing data from an external source into types that the application can work with. In a web request, data sources may include:

- Query parameters in the URL, e.g. `/orders?page=2`.
- Path variables, e.g. `/orders/42`.
- Fields in an HTML form submitted via GET or POST.
- Headers or cookies.
- Request body content, typically JSON or XML.

For example, the browser submits a form with the following values:

~~~text
productCode=BOOK-01
quantity=3
arrivalDate=2026-12-15
~~~

On the Java side, the application expects an object structured as:

~~~java
public class CreateOrderForm {
    private String productCode;
    private Integer quantity;
    private LocalDate arrivalDate;

    // Getters and setters.
}
~~~

The framework must map the field name `productCode` to the `productCode` property, `quantity` to `Integer`, and `arrivalDate` to `LocalDate`. Mapping names and assigning values is binding; converting the string `"3"` into `Integer` or the date string into `LocalDate` is conversion.

Data binding saves the Controller from manually reading each parameter and converting types. However, binding does not verify that the user is authorized to perform the action or that the data satisfies business rules.

## 3. Where Binding Fits in the MVC Flow

A typical form-processing flow consists of these steps:

1. The router selects the Controller based on URL and HTTP method.
2. Spring MVC reads the request data.
3. `WebDataBinder` creates or prepares the target object and maps the fields.
4. `ConversionService` or `PropertyEditor` converts values into Java types.
5. Bean Validation checks declared constraints if requested.
6. The Controller reads binding and validation results.
7. The Controller invokes the use case when input data is valid.
8. The Controller chooses an appropriate View, redirect, or response.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Dispatcher as DispatcherServlet
    participant Binder as WebDataBinder
    participant Converter as ConversionService
    participant Validator as Bean Validation
    participant Controller as Controller

    User->>Browser: Submit form
    Browser->>Dispatcher: POST /orders
    Dispatcher->>Controller: Select handler method
    Dispatcher->>Binder: Prepare @ModelAttribute parameter
    Binder->>Converter: Convert String to target type
    Converter-->>Binder: Converted value or error
    Binder->>Validator: Run validation if handler requests it
    Validator-->>Binder: Add constraint errors if any
    Binder-->>Controller: Invoke handler with form and BindingResult
    Controller-->>Browser: Render error form or redirect on success
~~~

The exact order can vary depending on parameter type and request handling mechanism. For HTML forms using `@ModelAttribute`, Spring uses `WebDataBinder` to bind request parameters into the object. After binding, the validator runs if the handler requests validation; recorded conversion errors remain in `BindingResult`, and the validator may add constraint errors on the partially bound object. For a JSON body using `@RequestBody`, `HttpMessageConverter` reads and deserializes the body before Bean Validation is applied.

## 4. Ways to Receive Data in Spring MVC

Not all input data is bound the same way. Choose the annotation according to the data source and semantics.

| Annotation | Data Source | Example |
|---|---|---|
| `@RequestParam` | Query parameter or single form parameter | `page=2`, `keyword=book` |
| `@PathVariable` | Part of the URL path | `/orders/42` |
| `@ModelAttribute` | Request parameters bound into a form object | Order creation form |
| `@RequestHeader` | HTTP header | `Accept-Language` |
| `@CookieValue` | Cookie | Session cookie |
| `@RequestBody` | Request body content via `HttpMessageConverter` | JSON API |

### 4.1. `@RequestParam`

Used when the Controller needs one or a few individual parameters:

~~~java
@GetMapping("/orders")
public String list(
        @RequestParam(defaultValue = "1") int page,
        @RequestParam(required = false) String keyword,
        Model model) {

    model.addAttribute("orders", orderService.search(page, keyword));
    return "orders/list";
}
~~~

If a required parameter is missing, Spring typically throws a missing request parameter error before invoking the handler method. If the parameter is present but cannot be converted to the target type, Spring raises a parameter type mismatch error.

`defaultValue` can be used when the parameter is omitted or its value is an empty string. Therefore, choose default values according to business meaning; do not use default `0` or empty string to mask missing required data.

### 4.2. `@PathVariable`

Used to extract values from the URL:

~~~java
@GetMapping("/orders/{id}")
public String detail(@PathVariable UUID id, Model model) {
    model.addAttribute("order", orderService.getDetails(id));
    return "orders/detail";
}
~~~

If the path contains a value that cannot be converted into a `UUID`, the handler cannot receive the target type. Spring may raise `MethodArgumentTypeMismatchException`. This error occurs during argument resolution, not as a validation error of a form object.

### 4.3. `@ModelAttribute`

Used to bind multiple request parameters into an object:

~~~java
@PostMapping("/orders")
public String create(
        @ModelAttribute("form") CreateOrderForm form,
        BindingResult bindingResult) {
    // Handle binding result.
}
~~~

Spring creates or retrieves the form object, binds corresponding properties, and records conversion errors in `BindingResult`. This is the common mechanism for server-rendered HTML forms.

### 4.4. `@RequestBody`

Used when data resides in the body, typically JSON:

~~~java
@PostMapping(
    path = "/api/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<?> createApi(
        @Valid @RequestBody CreateOrderRequest request) {
    // Invoke use case and return response DTO.
    return ResponseEntity.accepted().build();
}
~~~

With `@RequestBody`, Spring uses an `HttpMessageConverter`—commonly Jackson for JSON—to deserialize the body into a Java object. If the JSON has syntax errors or a value cannot be deserialized to the target type, reading the body fails before the Controller receives a complete object.

This is an important distinction: form object binding errors are typically recorded in `BindingResult`; JSON deserialization errors are typically represented by `HttpMessageNotReadableException` and handled through an exception handler.

## 5. Conversion and Data Types

Request parameters are normally strings, whereas Java objects can hold many different types. Spring MVC uses a conversion mechanism to transform values to target types.

### 5.1. Common Conversions

| Request Value | Target Java Type | Example |
|---|---|---|
| `"25"` | `Integer` | Quantity |
| `"true"` | `Boolean` | On/off toggle |
| `"2026-12-15"` | `LocalDate` | Arrival date |
| `"10:30"` | `LocalTime` | Start time |
| `"2026-12-15T10:30:00Z"` | `Instant` | Timestamp |
| `"550e8400-e29b-41d4-a716-446655440000"` | `UUID` | Identifier |
| `"BOOK-01"` | Custom `ProductCode` type | Product code |

Standard types usually have built-in converters or formatters. For custom domain types, the application can register a converter or formatter to describe how conversion works.

### 5.2. Type Conversion Errors

Suppose a form has a `quantity` field of type `Integer`, but the request sends:

~~~text
quantity=three
~~~

The string `"three"` cannot be converted into an `Integer`. This is a binding/conversion error, not yet a business error such as quantity exceeding inventory.

Other examples:

- A date string not in a supported format.
- A UUID with invalid characters.
- An empty string sent to a numeric property (depending on binder/converter behavior).
- A value not belonging to a valid enum set.
- A numeric value outside the range of the target type.

The Controller must distinguish conversion errors from validation errors. A message like "Quantity must be an integer" fits a conversion error; a message like "Quantity must be between 1 and 100" fits a constraint error after conversion to a number has succeeded.

### 5.3. Using Wrapper Types Instead of Primitives to Distinguish Missing Data

For forms, `Integer` is often more useful than `int` when a field may not be submitted. `Integer` can be `null` to represent no value provided; `int` cannot represent `null`.

~~~java
public class QuantityForm {
    @NotNull(message = "Please enter a quantity.")
    @Min(value = 1, message = "Quantity must be greater than 0.")
    private Integer quantity;

    // Getters and setters.
}
~~~

If `int` is used, Java's default value is `0`. Then the application may struggle to distinguish an omitted field from a user actually submitting `0`. Wrapper types model the unentered state more clearly.

For JSON, behavior when a primitive property is missing also depends on deserialization configuration. Using wrapper types and appropriate constraints generally makes the contract clearer.

## 6. Distinguishing Binding, Conversion, and Validation

These concepts are related but answer different questions.

| Concept | Question | Example |
|---|---|---|
| Binding | Which property or parameter is the request value mapped to? | `productCode` into `form.productCode` |
| Conversion | Can the value be converted to the target Java type? | `"3"` to `Integer` |
| Validation | Does the converted value satisfy constraints? | `quantity` must be between 1 and 100 |
| Business rule | Is the operation allowed in the current business state? | Sufficient inventory available to place the order |

Example with `quantity`:

- Request lacks `quantity`: missing data.
- Request sends `quantity=abc`: conversion error.
- Request sends `quantity=0`: conversion succeeds, but violates `@Min(1)`.
- Request sends `quantity=5`: valid type and basic constraints, yet inventory may still be insufficient.

A well-designed application does not treat every failure as a "validation error." Proper classification helps the Controller display accurate messages and avoids putting business rules into converters.

## 7. `BindingResult` and Reading Errors

When binding a form object, Spring can store errors in `BindingResult`. The Controller must place `BindingResult` immediately after the bound parameter to receive the corresponding errors.

~~~java
@PostMapping("/bookings")
public String create(
        @Valid @ModelAttribute("form") BookingForm form,
        BindingResult errors,
        Model model) {

    if (errors.hasErrors()) {
        populateOptions(model);
        return "bookings/new";
    }

    bookingService.create(toCommand(form));
    return "redirect:/bookings";
}
~~~

`BindingResult` contains different kinds of errors:

- `FieldError`: an error attached to a specific property.
- `ObjectError`: an error applying to the entire object.
- Binding failure: an error when a value cannot be converted or bound.
- Validation failure: an error detected by a constraint or validator.

Errors can be inspected:

~~~java
if (errors.hasFieldErrors("quantity")) {
    FieldError error = errors.getFieldError("quantity");

    String code = error.getCode();
    boolean conversionFailed = error.isBindingFailure();
    Object rejectedValue = error.getRejectedValue();
}
~~~

Do not display `rejectedValue` automatically. A rejected value may contain sensitive data or user-controlled strings. Only use it when needed and always escape it when rendering.

### 7.1. Distinguishing Binding Errors from Validation Errors

A `FieldError` can carry the `typeMismatch` code when conversion fails. Validation codes typically reflect constraints such as `NotNull`, `Min`, `Size`, or `Email`.

Do not hardcode classification logic against the final rendered message text. Use Spring's message codes and error structure to map appropriate content.

### 7.2. Displaying Errors in the View

In a Thymeleaf template, use `th:field` to bind an input to a form object property and `th:errors` to display field errors. An error summary section can be built from errors in `BindingResult`. Ensure the template escapes messages and retains non-sensitive values when re-rendering the form.

## 8. Configuring `WebDataBinder`

`WebDataBinder` is the Spring MVC component that binds requests into target objects, registers editors, controls bindable properties, and adjusts binding behavior.

A binder can be configured specifically for a form object using `@InitBinder`:

~~~java
@InitBinder("form")
void configureFormBinder(WebDataBinder binder) {
    binder.setAllowedFields(
        "fullName",
        "email",
        "quantity",
        "arrivalDate",
        "note"
    );

    binder.registerCustomEditor(
        String.class,
        "note",
        new StringTrimmerEditor(true)
    );

    binder.setAutoGrowCollectionLimit(100);
}
~~~

In this example:

- `setAllowedFields` creates an allowlist of properties allowed to bind.
- `StringTrimmerEditor` strips leading and trailing whitespace; passing `true` turns an empty string after trimming into `null`.
- `setAutoGrowCollectionLimit` caps the number of elements the binder will automatically grow when binding indexed collection properties.

The form name in `@InitBinder("form")` must match the bound model attribute name. Choose a collection limit appropriate for the actual form.

When using multiple Controllers or forms, `@InitBinder` can be placed in `@ControllerAdvice` to apply intentional shared rules. Avoid registering overly broad rules that alter the behavior of unrelated forms.

## 9. Protecting Against Mass Assignment

Mass assignment happens when an application binds a request into an object with more properties than the user is permitted to modify. An attacker can send extra fields hidden from the UI to attempt modifying sensitive data.

For example, an entity might contain:

~~~java
public class UserAccount {
    private String displayName;
    private String email;
    private String role;
    private boolean active;
    private UUID ownerId;

    // Getters and setters.
}
~~~

If the Controller binds the request directly into `UserAccount`, a user could send `role=ADMIN` or `active=true` even though the form only shows name and email.

Recommended safeguards:

1. Use a dedicated request DTO or form object containing only modifiable fields.
2. Use an allowlist with `WebDataBinder` when property binding is used.
3. Do not accept `role`, `ownerId`, `approvalStatus`, or privilege values from the client when they must be determined by the server.
4. Obtain user identity from the verified authentication context.
5. Enforce permissions and business rules on the server side.
6. Do not treat hidden fields as trusted data.

A dedicated DTO is usually the primary defense; an allowlist acts as an additional control layer. Do not rely on which fields are omitted from the UI to protect data.

## 10. Missing, Empty, Null, and Whitespace Values

These states can carry different meanings and must be designed explicitly.

| Input | Possible Meaning | Decision Required |
|---|---|---|
| Parameter absent | User did not submit the field | Is it required or does it have a default value? |
| Empty string | Field was submitted without content | Treat as `null`, empty string, or error? |
| Whitespace only | User entered spaces | Trim before checking? |
| `null` in JSON | Client explicitly sent `null` | Allow clearing the current value? |
| Property omitted in JSON | Client did not mention the field | Keep existing, use default, or report missing? |

Especially for update APIs, an omitted field and a field with `null` may mean different things:

- Omitted field may mean keep the current value.
- Field with `null` may mean clear the value if the contract permits.
- An empty string may be considered invalid or normalized to `null`.

Do not leave this behavior to accidental converter defaults. Define the request contract clearly and test all cases.

### 10.1. Trimming Strings

If business logic does not distinguish leading/trailing whitespace, strings can be normalized before validation. However, not every field should be trimmed. Passwords, tokens, or data where whitespace is meaningful must follow dedicated rules.

### 10.2. Distinguishing Zero from Unentered

For required numeric fields, use `Integer` or `BigDecimal` so `null` can be represented. Then use `@NotNull` and `@Min`/`@DecimalMin` to distinguish:

- Unentered: `null`.
- Entered `0`: a real value, though it may violate the minimum bound.
- Entered negative number: successfully converted, yet violates the rule.
- Entered text: conversion error.

## 11. Dates, Numbers, and Locales

Dates and numbers can be formatted differently depending on locale. For example, a date may be `15/12/2026` or `12/15/2026`; the decimal separator may be a comma or a period.

For HTML forms, choose a format agreed upon by browser and server. For example, using an ISO date:

~~~java
public class BookingForm {
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate arrivalDate;

    // Getters and setters.
}
~~~

Input has the form `2026-12-15` and is converted into `LocalDate`. `LocalDate` is suitable for calendar dates without time or time zone. When representing an absolute point in time, consider `Instant` or `OffsetDateTime` and specify time zone rules clearly.

For numbers, `@NumberFormat` can be used for locale-aware forms:

~~~java
public class PriceForm {
    @NumberFormat(style = NumberFormat.Style.NUMBER)
    private BigDecimal amount;

    // Getters and setters.
}
~~~

Keep in mind:

- Values displayed to users may follow locale.
- API values should use a stable format, usually JSON numbers or ISO strings as defined in the contract.
- Do not use `double` or `float` for monetary calculations requiring decimal precision; consider `BigDecimal`.
- Do not guess locale from commas or periods if the contract does not specify it.
- Test with the actual locales supported by the application.

## 12. Creating Custom Converters or Formatters

When a domain type lacks a built-in conversion, a converter or formatter can be registered.

### 12.1. Converter for `ProductCode`

Suppose product codes are represented by a dedicated type:

~~~java
public record ProductCode(String value) {
    public ProductCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Product code is required");
        }
    }
}
~~~

A converter transforms the request string into `ProductCode`:

~~~java
public class StringToProductCodeConverter
        implements Converter<String, ProductCode> {

    @Override
    public ProductCode convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }

        return new ProductCode(source.trim());
    }
}
~~~

Register the converter with Spring MVC:

~~~java
@Configuration
public class WebConversionConfiguration implements WebMvcConfigurer {
    @Override
    public void addFormatters(FormatterRegistry registry) {
        registry.addConverter(new StringToProductCodeConverter());
    }
}
~~~

Converters should perform simple, deterministic transformations. Do not call the database or execute complex business logic inside a converter. For instance, resolving a SKU into a `Product` by querying a repository belongs in an application service or use case, because lookup can fail for business or infrastructure reasons.

### 12.2. How Do `Converter` and `Formatter` Differ?

| Component | Purpose | Characteristics |
|---|---|---|
| `Converter` | Converts source type to target type | Locale-agnostic |
| `Formatter` | Parses strings and prints values by locale | Suitable for user input and display |
| `PropertyEditor` | Legacy conversion mechanism, usually bound to a type or property | Stateful, so avoid using casually as a shared converter |

Use `Converter` when conversion does not depend on language/locale. Use `Formatter` when parsing and formatting depend on locale, such as dates, numbers, or currencies.

## 13. Conversion Errors in JSON APIs

For JSON, reading the body works differently from form binding.

For example, the client sends:

~~~json
{
  "productCode": "BOOK-01",
  "quantity": "three"
}
~~~

If the `quantity` property is `Integer`, Jackson cannot deserialize `"three"` into an integer under typical default settings. Spring usually throws `HttpMessageNotReadableException` before the Controller receives a complete object.

If the JSON is syntactically valid and deserializable, yet violates Bean Validation, the error can be handled via `MethodArgumentNotValidException` or `BindingResult` depending on parameter declarations.

Example of an exception handler:

~~~java
@RestControllerAdvice
public class ApiBindingExceptionHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> unreadableBody(
            HttpMessageNotReadableException exception) {
        return ResponseEntity.badRequest().body(
            new ApiError(
                "request.body.invalid",
                "Request body has invalid format or data type."
            )
        );
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<ApiError> invalidParameter(
            MethodArgumentTypeMismatchException exception) {
        return ResponseEntity.badRequest().body(
            new ApiError(
                "request.parameter.invalid",
                "A request parameter has an invalid data type."
            )
        );
    }
}
~~~

`ApiError` is an application-defined DTO:

~~~java
public record ApiError(String code, String message) {}
~~~

In a real application, handlers can be added for Bean Validation errors, binding exceptions, and business errors. Do not return raw exception messages to clients because they may contain internal details or request data.

### 13.1. Validating JSON After Deserialization

Once JSON is deserialized into a DTO, Bean Validation checks constraints:

~~~java
public record CreateOrderRequest(
    @NotBlank String productCode,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}
~~~

A request with `quantity` as integer `0` deserializes successfully but violates `@Min(1)`. This is a validation error, distinct from failing to deserialize `"three"`.

If a handler method accepts `@Valid @RequestBody` without declaring `BindingResult` immediately after it, Spring typically throws `MethodArgumentNotValidException`. If `Errors` or `BindingResult` is declared immediately after the parameter, the application can handle validation errors inside the handler method. Body deserialization errors still occur earlier and must be handled separately.

## 14. Turning Binding Errors into Clear Messages

Error messages should accurately reflect the type of issue:

| Error Code or Type | User-Facing Message |
|---|---|
| `typeMismatch` | Enter a value with the correct data type |
| `NotNull` | Please enter this field |
| `Min` / `Max` | Enter a value within the allowed range |
| `DateTimeFormat` | Enter a date in the instructed format |
| Non-existent product code | Check the product code again |
| Insufficient stock | Choose a smaller quantity |

Messages can be defined in `messages.properties` to support localization:

~~~properties
typeMismatch.form.quantity=Please enter the quantity as a whole number.
typeMismatch.form.arrivalDate=Please enter the date in year-month-day format.
NotNull.form.quantity=Please enter a quantity.
Min.form.quantity=Quantity must be greater than 0.
Max.form.quantity=Quantity must not exceed 100.
~~~

The exact message code depends on object name, field name, and `MessageCodesResolver` configuration. You can inspect `codes` inside `FieldError` when determining the right keys.

Do not display raw technical messages such as `"Failed to convert property value"` or Java class names. Map them to messages users can understand.

## 15. Testing Binding and Conversion

Tests should cover successful conversion, failed conversion, and post-conversion validation.

### 15.1. Testing a Converter

~~~java
class StringToProductCodeConverterTest {
    private final StringToProductCodeConverter converter =
        new StringToProductCodeConverter();

    @Test
    void trimsProductCode() {
        ProductCode code = converter.convert("  BOOK-01  ");

        assertEquals("BOOK-01", code.value());
    }

    @Test
    void returnsNullForBlankInput() {
        assertNull(converter.convert("   "));
    }
}
~~~

If the converter is designed to reject blank strings rather than returning `null`, tests must reflect that policy. What matters is that behavior is explicit and consistent.

### 15.2. Testing Conversion Errors in the Controller

With `MockMvc`, send a value that cannot convert to `Integer`:

~~~java
mockMvc.perform(post("/bookings")
        .param("quantity", "three"))
    .andExpect(status().isOk())
    .andExpect(view().name("bookings/new"))
    .andExpect(model().attributeHasFieldErrors(
        "form", "quantity"
    ));
~~~

This test verifies that the Controller returns the form and has an error attached to `quantity`. Set up required dependencies and reference data needed by the template in real tests.

### 15.3. Testing Validation After Conversion

~~~java
mockMvc.perform(post("/bookings")
        .param("quantity", "0"))
    .andExpect(status().isOk())
    .andExpect(view().name("bookings/new"))
    .andExpect(model().attributeHasFieldErrors(
        "form", "quantity"
    ));
~~~

Both tests produce a field error, but for different reasons: `"three"` cannot convert to `Integer`, whereas `"0"` converts successfully but violates `@Min(1)`. If you need to verify the exact error type, inspect the `FieldError` code or `bindingFailure` in `BindingResult`.

### 15.4. Testing JSON

Check at least three scenarios:

- Malformed JSON or wrong type: receives an appropriate body error response.
- Valid JSON violating constraints: receives validation errors according to contract.
- Valid JSON satisfying constraints: invokes use case and returns expected result.

Do not check only the HTTP status code. Verify error codes, affected fields, and response structure so API clients can handle responses reliably.

## 16. Common Design Mistakes

### Treating Conversion as Validation

Successfully converting `"3"` to `Integer` does not mean a quantity of 3 is allowed by business rules. Conversion determines type; validation and domain rules determine validity.

### Using Primitives for All Fields

Primitives cannot represent an unentered state. For optional or potentially missing fields, wrapper types help distinguish `null` from a default value.

### Binding Directly into Entities

This expands the surface of data clients can modify and can lead to mass assignment. Use a dedicated form DTO and an allowlist.

### Writing Query Logic Inside a Converter

Converters should transform representations, not access repositories or call external services. Keep lookups and business checks in the application layer.

### Validating Only in the Browser

Requests can be sent directly without going through the UI. Server-side binding and validation are always required.

### Displaying Raw Technical Errors

Internal conversion messages do not help users fix data and may expose system details. Use message codes to map safe messages.

### Failing to Distinguish Form Binding from JSON Deserialization

`BindingResult` for `@ModelAttribute` and `HttpMessageConverter` errors for `@RequestBody` go through different mechanisms. Handle the right exception types and response contracts.

### Not Limiting Collection Binding

Nested properties or indexed collections can create huge data structures. Set reasonable limits, validate element counts, and avoid letting clients bind unnecessary structures.

## 17. Designing Safe Binding Step by Step

When creating a new form or endpoint, follow this sequence:

1. **Identify data sources.** Query, path, form parameter, header, cookie, or JSON body.
2. **Define target types.** Use wrapper types when an unentered state needs representation.
3. **Define conversion rules.** Choose standard types, `Converter`, or `Formatter`.
4. **Define the input contract.** Use a dedicated DTO or form object.
5. **Restrict bindable fields.** Use an allowlist and avoid binding directly into entities.
6. **Classify errors.** Separate binding/conversion, Bean Validation, and business rules.
7. **Design responses.** Show field-level errors for HTML; return stable error codes for APIs.
8. **Check security.** Do not trust hidden fields, owner IDs, or client-submitted statuses.
9. **Test edge cases.** Include missing, empty, whitespace, `null`, wrong type, out-of-range, and large collections.
10. **Review locales and formats.** Use formats suited to users and the API contract.

Before finishing, ask yourself:

- Where does each piece of data come from, and what type does it bind to?
- Where will malformed strings be reported?
- Is a missing field different from an empty string or `null`?
- Is conversion doing the work of validation or business rules?
- Can clients bind sensitive fields?
- Do forms and JSON use their respective error-handling mechanisms?
- Do users receive clear messages without leaking internal details?

## 18. Conclusion

Data binding enables Spring MVC to map request data into Java parameters or objects; conversion transforms external representations into target data types. Binding and conversion establish the foundation for the Controller to work with structured data, but they do not replace validation or business rules.

When designed properly, form objects and DTOs restrict accepted data, `WebDataBinder` controls binding, `Converter` and `Formatter` handle data types, and `BindingResult` or exception handlers turn errors into clear responses. Distinguishing form errors from JSON deserialization errors, protecting against mass assignment, and testing edge cases keep the MVC flow secure, clear, and reliable.
