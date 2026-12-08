# Designing Clear and Multilingual Error Messages

Error messages are part of the interaction contract between an MVC application and its users. When a form is invalid, a user lacks permission for an action, or the system encounters a fault, the View must explain what happened and guide the next step. A good message is specific enough for users to act on, consistent across screens, and displayable in the appropriate language.

In MVC (Model–View–Controller), the Controller receives requests and orchestrates processing; the Model or business service determines whether an operation is valid; the View presents errors in context. To support multiple languages, processing logic should emit stable error codes or typed errors, while the presentation adapter selects messages matching the locale. Thus, business rules do not depend on wording in any single language, and the same error can be rendered consistently on HTML pages or APIs.

## 1. What Makes an Error Message Clear?

A helpful message answers three questions for the user:

1. **What is wrong?** State the affected field, action, or status.
2. **Why could the action not complete?** Explain the cause in terms the user understands.
3. **What can be done next?** Suggest fixing input, rechecking, signing in, requesting permission, or retrying when appropriate.

Examples:

| Unhelpful Message | Clearer Message |
|---|---|
| Invalid data. | Enter an email address in the format `name@example.com`. |
| An error occurred. | Could not save address because the postal code requires 5 digits. |
| Failed. | This order has already been shipped and cannot be cancelled. |
| Access denied. | You do not have permission to edit this profile. Contact your manager if you need access. |
| Server error. | The service is temporarily unavailable. Please try again later. |

Messages do not need to be long. They need to be specific, accurate, and aligned with what the user can fix. Avoid blaming the user with phrases like "You entered it wrong"; describe what needs adjusting neutrally.

### 1.1. Place Errors Near Where the User Acts

For validation errors, place the message right next to the related field so users know what to change. When there are multiple errors, show an additional summary at the top of the form so users can see all issues and jump to each field.

For non-field errors—such as an expired login session or a failure to save—use a global banner at the top of the form or content area. Never attach a system error to an arbitrary field just to reuse an existing field-error widget.

### 1.2. Distinguish Fixable Errors from Support-Needed Errors

- Input data errors usually need instructions on fixing a field or changing a choice.
- Business rule errors need an explanation of current state and required conditions.
- Authentication errors need guidance to sign in again or refresh the session.
- Authorization errors should clearly state the user cannot perform the action, optionally directing them to an administrator.
- Infrastructure errors usually need a concise notice, optionally with a reference code and guidance to retry later.

Do not offer a "Retry" button for invalid input or missing permissions. Retrying helps only when the failure may be transient and resending is safe.

## 2. Classifying Errors Before Crafting Messages

An application has many error sources. Classifying them helps choose the right message, display location, and handling strategy.

| Error Group | Example | How to Respond to Users |
|---|---|---|
| Binding or request syntax | Cannot convert string to number; missing required body | State invalid data or structure; ask to resend in proper format |
| Field validation | Malformed email; password too short | Display error right beside the field with fix instructions |
| Cross-field validation | End date earlier than start date | Display a shared error for the related group of fields |
| Business rule | Shipped order cannot be cancelled | Explain current state and operation rules |
| Authentication | Not signed in or session expired | Prompt re-authentication through a secure flow |
| Authorization | User lacks permission to update resource | State insufficient permission without leaking restricted data |
| Data conflict | Record was updated elsewhere | Ask user to reload or review changes before saving |
| System error | Database timeout or unresponsive external service | Report temporary issue and provide a reference ID if needed |

HTTP status codes are signals at the protocol boundary, not the entire error payload. `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Content`, and `5xx` can be mapped to distinct messages per the API contract. Never turn every exception into "Invalid input".

### 2.1. Structural Validation vs. Business Validation

Structural validation can be checked immediately at the Controller boundary: required fields, string lengths, email format, positive quantities, or non-empty lists. Business validation requires application state and context: whether the customer is eligible to order, whether the order can be cancelled, or whether the account has sufficient quota.

Messages from both groups may appear together on a form, yet their origin must stay clear. The Controller or web framework handles binding errors; the Model and business services enforce domain conditions; an error-mapping layer translates outcomes into appropriate messages. Do not put business rules solely in JavaScript or form annotations because requests can be sent directly to the server.

### 2.2. Field Errors and Global Errors

A form can fail on multiple fields simultaneously. For instance, a shipping address lacks street name and postal code, while the chosen delivery date is no longer available. The first two bind to fields; the last applies to the entire request.

Represent both kinds distinctly:

- `fieldErrors`: list of errors containing `field`, `code`, and translated message.
- `globalErrors`: errors not tied to a single field, with their own code and message.

Do not return only one global string when the user must fix multiple fields. Likewise, do not assume each field can have at most one error; a single field can violate multiple constraints.

## 3. Separating Error Codes from Message Text

Error codes and messages serve two distinct roles:

- **Error code:** a stable identifier allowing code, logs, tests, and clients to recognize the error type.
- **Message:** human-readable prose selected by language and context.

Examples:

| Error Code | Vietnamese | English |
|---|---|---|
| `VALIDATION_EMAIL_INVALID` | Địa chỉ email chưa đúng định dạng. | Enter a valid email address. |
| `VALIDATION_REQUIRED` | Trường này không được để trống. | This field is required. |
| `ORDER_ALREADY_SHIPPED` | Đơn hàng đã được giao nên không thể hủy. | This order has been delivered and cannot be cancelled. |
| `AUTH_SESSION_EXPIRED` | Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại. | Your session has expired. Please sign in again. |
| `RESOURCE_VERSION_CONFLICT` | Dữ liệu đã được cập nhật ở nơi khác. Hãy tải lại trước khi lưu. | This item was changed elsewhere. Reload it before saving. |
| `SYSTEM_TEMPORARILY_UNAVAILABLE` | Dịch vụ đang tạm thời không khả dụng. Vui lòng thử lại sau. | The service is temporarily unavailable. Please try again later. |

Clients should inspect `code` to drive behavior—such as focusing an invalid field, starting a login flow, or showing a retry button. Never compare localized Vietnamese or English sentences, as wording can change across translations.

### 3.1. Error Codes Must Be Stable and Scoped

A good error code:

- Has clear meaning independent of any single language's phrasing.
- Does not change simply because writers refine copy.
- Has enough granularity for clients to react accurately.
- Contains no user data, secrets, or implementation details.

Avoid exposing Java exception names like `IllegalArgumentException` as public API codes. Exceptions get renamed or replaced during refactoring; public error codes belong to the application contract. Also avoid a single generic `ERROR` code for all cases, which leaves clients unable to decide recovery steps.

### 3.2. Keep Translated Messages Out of the Business Model

The business Model should express failures via typed errors, codes, or domain-meaningful results such as `OrderCannotBeCancelled`. It should not return translated Vietnamese or English sentences. If the Model holds display strings, business logic becomes coupled to a language and harder to reuse in APIs, background jobs, or other apps.

The web adapter or presentation layer receives the error code and arguments, then uses a message catalog to produce locale-appropriate text. For validation errors, the framework can hold a message key in error metadata and resolve it to prose only when building the response.

## 4. Designing a Multilingual Message Catalog

A message catalog is a collection of message keys and per-locale translations. Each meaning has one stable key; each language supplies its corresponding text.

Example layout in a Spring Boot application:

```text
src/main/resources/
├── messages.properties
├── messages_vi.properties
└── messages_en.properties
```

`messages.properties` can hold the default language or fallback keys. `messages_vi.properties` and `messages_en.properties` hold locale-specific translations. If a project picks a default language, configure and test fallback behavior explicitly rather than relying on the server OS locale.

### 4.1. Translation Examples

`messages_vi.properties`:

```properties
validation.required=Trường này không được để trống.
validation.email.invalid=Địa chỉ email chưa đúng định dạng.
validation.password.min={min} ký tự là độ dài tối thiểu của mật khẩu.
order.cancel.already-shipped=Đơn hàng {0} đã được giao nên không thể hủy.
error.validation.title=Vui lòng kiểm tra lại thông tin.
error.system.unavailable=Dịch vụ đang tạm thời không khả dụng. Vui lòng thử lại sau.
```

`messages_en.properties`:

```properties
validation.required=This field is required.
validation.email.invalid=Enter a valid email address.
validation.password.min=The password must contain at least {min} characters.
order.cancel.already-shipped=Order {0} has been delivered and cannot be cancelled.
error.validation.title=Please review the information you entered.
error.system.unavailable=The service is temporarily unavailable. Please try again later.
```

Placeholders must be clearly specified and populated with matching arguments when formatted.

Keys should be grouped by context or error category. Avoid naming keys after source-language phrasing (such as `email-sai-dinh-dang`), since keys must remain stable when copy is rewritten or new languages are added.

### 4.2. Spring Boot Configuration

In Spring Boot, message bundles can be configured in `application.properties`:

```properties
spring.messages.basename=messages
spring.messages.encoding=UTF-8
spring.messages.fallback-to-system-locale=false
```

`basename` specifies the bundle name; `encoding` specifies file character encoding; disabling system-locale fallback prevents results from shifting unexpectedly across server environments. Choose an explicit default locale and provide fallback translations for required keys.

### 4.3. Selecting the Locale for a Request

Locale can come from several sources: user profile preference, cookie/session selection, URL parameter, or the `Accept-Language` header. The application must define a clear precedence order. A common policy is:

1. Language chosen by the user and saved in their profile or session.
2. Allowed language preference in a cookie or URL.
3. Best matching language from `Accept-Language`.
4. Default application locale.

Do not support arbitrary locales sent by browsers if the application maintains only specific translations. Normalize and match against supported locales; if none match, use the defined fallback.

In Spring MVC, `LocaleResolver` or `LocaleContextResolver` determines the request locale. For APIs, select locale from `Accept-Language` and return `Content-Language` so clients know the message language. If an API does not guarantee localized messages, it can return only stable error codes for clients to translate.

### 4.4. Fallback When a Translation Is Missing

If a key is missing in the selected locale, the application needs defined fallback behavior:

- Use the default locale's translation if present.
- If still missing, display a safe generic message and log the gap so developers can add the key.
- In development or CI, treat missing required keys as check failures.

Never display raw technical keys like `order.cancel.already-shipped` to end users. Nor should you fall back to raw exception messages just because a translation was missing.

## 5. Placeholders, Plurals, and Locale-Aware Formatting

Messages often interpolate data such as field names, character limits, or counts. Use named or positional placeholders instead of manual string concatenation.

Example:

```java
String message = messageSource.getMessage(
    "order.cancel.already-shipped",
    new Object[] { orderNumber },
    locale
);
```

Do not construct sentences by concatenating fragments like `"There are " + count + " orders"`, as word order and plural rules vary across languages. For messages involving plurals, grammatical gender, or complex grammar, use pluralization mechanisms like ICU `MessageFormat` or corresponding i18n libraries. Languages can have more than just two singular/plural forms.

Dates, times, decimals, and currencies also require locale- and context-aware formatting. Locale dictates separators and date component order; time zones must come from business rules or user preferences; currency must come from the monetary value itself, never inferred solely from language.

### 5.1. Keep Placeholders Safe and Meaningful

Pass only the data needed to explain the error. Avoid inserting arbitrary user-entered text into messages unless necessary. When displaying user values, escape them when rendering HTML and never use them to build markup or SQL.

Name placeholders semantically, e.g. `{min}`, `{max}`, `{orderNumber}`. All translations of a key must preserve the same parameter set and equivalent meaning. Automated checks can catch translations missing placeholders.

## 6. Generating Error Messages in the MVC Flow

A clean structure keeps structured errors in the application layer and converts them to prose in the web adapter.

```mermaid
sequenceDiagram
    actor User as User
    participant C as Controller
    participant S as Application Service
    participant M as Business Model
    participant H as Error Handler / MessageSource
    participant V as View or API Response
    User->>C: Submit form
    C->>C: Binding and input validation
    alt Structural or validation error
        C->>H: Field errors + locale
        H->>V: Translated messages
    else Input passes validation
        C->>S: Send command
        S->>M: Execute business rules
        M-->>S: Result or domain error
        alt Business error
            S-->>C: Error code / typed exception
            C->>H: Error code + arguments + locale
            H->>V: Translated messages
        else Success
            S-->>C: Application result
            C->>V: View Model or success response
        end
    end
    V-->>User: Response in appropriate language
```

The Controller receives requests and selects responses. The service or Model expresses failures at the business level. The error handler consults the message catalog with the active locale, and the View presents the messages. The service does not need to know whether the user speaks Vietnamese or English.

### 6.1. Validation Messages in Bean Validation

Use message keys inside annotations rather than literal sentences:

```java
public record RegisterRequest(
    @NotBlank(message = "{validation.required}")
    String fullName,

    @NotBlank(message = "{validation.required}")
    @Email(message = "{validation.email.invalid}")
    String email,

    @NotBlank(message = "{validation.required}")
    @Size(min = 12, message = "{validation.password.min}")
    String password
) {}
```

Bean Validation uses message keys to look up locale-specific translations. Verify `MessageSource` and validation provider wiring so bundles resolve under the same locale policy as the rest of the application. Do not hardcode single-language text directly in annotations if the application needs multilingual support.

### 6.2. Mapping Validation Errors in Spring MVC

For APIs using `@Valid @RequestBody`, validation errors are typically raised before the Controller method body finishes. A `@RestControllerAdvice` can map `FieldError` entries into a consistent response structure:

```java
public record FieldViolation(
    String field,
    String code,
    String message
) {}

public record ApiError(
    String code,
    String message,
    List<FieldViolation> fieldErrors,
    String traceId
) {}

@RestControllerAdvice
public class ApiErrorHandler {
    private final MessageSource messages;

    public ApiErrorHandler(MessageSource messages) {
        this.messages = messages;
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> validation(
            MethodArgumentNotValidException exception) {

        Locale locale = LocaleContextHolder.getLocale();
        List<FieldViolation> violations = exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> new FieldViolation(
                error.getField(),
                error.getCode(),
                messages.getMessage(error, locale)
            ))
            .toList();

        ApiError body = new ApiError(
            "VALIDATION_FAILED",
            messages.getMessage("error.validation.title", null, locale),
            violations,
            null
        );
        return ResponseEntity.badRequest().body(body);
    }
}
```

This is a condensed example; production apps should populate `traceId` from request tracing, handle global errors, and ensure constraint error codes stay stable. `error.getCode()` may reflect constraint names like `NotBlank` or `Email`; if the API requires stable public codes, map internal constraint names to dedicated codes rather than exposing framework names directly.

For HTML forms, the Controller can return the same View with `BindingResult` so the template displays field-adjacent errors. Both HTML and APIs can share one message catalog while returning different response structures.

### 6.3. Business Errors and Exception Handlers

Suppose the Model throws `OrderAlreadyShippedException` when a user tries to cancel a shipped order. The exception or application result should carry a stable error type—optionally with the order number as an argument—not a translated sentence.

```java
@ExceptionHandler(OrderAlreadyShippedException.class)
public ResponseEntity<ApiError> orderAlreadyShipped(
        OrderAlreadyShippedException exception) {

    Locale locale = LocaleContextHolder.getLocale();
    String message = messages.getMessage(
        "order.cancel.already-shipped",
        new Object[] { exception.orderNumber() },
        locale
    );

    ApiError body = new ApiError(
        "ORDER_ALREADY_SHIPPED",
        message,
        List.of(),
        null
    );
    return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
}
```

When using exceptions, handle them at the web boundary or in a centralized mapping layer. Never let Controllers catch arbitrary exceptions and return `exception.getMessage()` to clients. Exception messages may expose technical details or restricted data.

## 7. Error Contracts for APIs and HTML Views

APIs and HTML have different presentation needs for the exact same error.

APIs should expose stable error codes, field error lists, and translated messages if the contract specifies server-side localization. Example:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Please review the information you entered.",
  "fieldErrors": [
    {
      "field": "email",
      "code": "VALIDATION_EMAIL_INVALID",
      "message": "Enter a valid email address."
    }
  ],
  "traceId": "req-7f3a"
}
```

Here, `traceId` is a non-sensitive correlation ID; never include stack traces or infrastructure info in responses. Clients can use `fieldErrors.field` to bind messages to inputs and `fieldErrors.code` to select behavior.

In server-rendered HTML, the View typically receives global errors and field errors. Templates show a global header, a summary, and inline messages beside each field. When resubmitting forms, valid user inputs should be retained so users do not retype everything.

### 7.1. Choosing Where to Localize: Server or Client?

Two common strategies exist:

- **Server returns translated messages:** fits server-rendered HTML and APIs that deliver ready-to-display user messages. The server must resolve the request locale.
- **Server returns only error codes and arguments:** fits architectures where the client owns the entire UI and message catalog and translates according to its active language.

An API can return both codes and messages. The code is the stable part for programmatic handling; the message is for display and varies by locale. Clarify whether clients are allowed to override server prose with their own translations to prevent mismatched messages.

Never return text in one language and expect the client to guess the language or reverse-translate it. Use explicit locales or error codes.

## 8. Keeping Messages Safe and Avoiding Internal Leaks

Messages must be helpful without revealing information that aids attackers or violates privacy.

| Avoid Displaying | Safer Presentation |
|---|---|
| `SQLIntegrityConstraintViolationException: duplicate key on customer_email` | This email is already in use. Sign in or use another address if permitted by account policy. |
| `Connection refused db-prod-03:5432` | The service is temporarily unavailable. Please try again later. |
| `NullPointerException at OrderService.java:87` | Unable to process the request right now. Please try again later or contact support with your reference code. |
| `User 1287 does not own order 9912` | You do not have permission to perform this action. |

Avoid revealing whether an account exists in sensitive flows like password recovery if doing so enables account enumeration. A neutral phrasing works better: "If this address is registered, further instructions will be sent."

Log technical details server-side with a correlation ID / trace ID. Avoid logging passwords, tokens, payment details, or sensitive content. The reference code sent to users should let support look up the event without exposing internal data.

### 8.1. Escape Content When Rendering

Messages using placeholders do not guarantee interpolated values are HTML-safe. If a message includes a username, order code, or client-supplied value, the template must escape it per context. Never assemble messages as arbitrary HTML or inject directly into `innerHTML`.

Do not allow translations to contain arbitrary HTML just for links or styling. If an action link is needed, have the View construct the link explicitly while keeping message text safe.

## 9. Accessibility and User Experience

Error messages must be visible, readable by assistive technologies, and clearly associated with fields.

- Pair text with color or icons; never use red outlines alone to indicate errors.
- Associate field errors via `aria-describedby` and set `aria-invalid="true"` where appropriate.
- Use semantic live regions like `role="alert"` for urgent errors or `role="status"` for less urgent updates.
- Move focus to the error summary or first invalid field after a failed form submission, per design.
- Keep reading order logical and never wipe out valid user inputs.
- Use plain language; avoid technical jargon and overly long sentences.

Example:

```html
<label for="email">Email Address</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="email-error"
>
<p id="email-error" class="field-error">
  Enter a valid email address. Example: name@example.com.
</p>
```

In multilingual apps, labels, placeholders, accessibility descriptions, and error messages must all be translated together. Never translate error messages while leaving field labels or button captions in another language.

## 10. Principles for Writing Multilingual Copy

### 10.1. Translate Meaning, Not Word-for-Word

Messages should preserve intent and clear next steps in every language. Literal word-for-word translations can sound unnatural or overly blunt. Give translators context: which field displays the message, what the user should do, whether character limits apply, and what each placeholder represents.

### 10.2. Do Not Concatenate Sentence Fragments

Never build messages by concatenating a prefix, count, and suffix, as grammatical word order differs across languages. Provide complete sentences with placeholders or use pluralization rules. For example, English has simpler singular/plural rules than several other languages; a `count == 1` check does not generalize to all locales.

### 10.3. Length and Layout

Translations can be significantly longer than the source text. Design forms, toasts, dialogs, and buttons to wrap, expand, and avoid truncation. Never set tight fixed widths on messages or assume all languages use similar character counts.

### 10.4. Consistent Terminology

Terms like "order", "profile", "account", "save", and "submit" must be used consistently across labels, hints, error messages, and help docs. Maintain a product glossary or terminology guide as message counts grow.

### 10.5. Format by Locale and Data Context

Locale determines date order, decimal separators, and number formatting. However, time zones and currency belong to data/context. For example, a user viewing a Vietnamese UI may still view transactions in USD; never switch currency to VND just because the locale is `vi-VN`.

## 11. Testing Messages and Translations

Testing should cover content, error codes, locales, and View behavior.

| Scope | What to Verify |
|---|---|
| Message catalog | Every required key has translations in all supported locales |
| Placeholders | Translations share identical parameters and lose no data when formatted |
| Locale resolution | Profile, cookie/session, `Accept-Language`, and fallback follow priority order |
| Validation | Field errors and global errors map to the right keys |
| Business errors | Stable error codes resolve to appropriate messages |
| Security | No stack traces, SQL, tokens, or sensitive data in responses |
| Accessibility | Errors link to fields and are announced by screen readers |
| Layout | Long translations do not clip or break UI layout |
| Regression | Editing prose does not alter error codes or client behavior |

Unit test example for a message source:

```java
class ErrorMessageTest {
    private final MessageSource messages = createMessageSource();

    @Test
    void resolvesVietnameseValidationMessage() {
        String message = messages.getMessage(
            "validation.email.invalid",
            null,
            Locale.forLanguageTag("vi-VN")
        );

        assertEquals("Địa chỉ email chưa đúng định dạng.", message);
    }

    @Test
    void resolvesEnglishValidationMessage() {
        String message = messages.getMessage(
            "validation.email.invalid",
            null,
            Locale.ENGLISH
        );

        assertEquals("Enter a valid email address.", message);
    }
}
```

`createMessageSource()` represents the application's bundle configuration. Beyond unit tests, run automated checks reading all keys and comparing placeholders across locales. Missing translations should fail CI rather than surface only when a user opens a rare screen.

### 11.1. Testing Locale Fallback

Test these scenarios:

- Supported locale with complete translations.
- Supported locale missing a newly added key.
- Unsupported locale.
- `Accept-Language` with multiple choices and quality values.
- User switching language while on a form showing errors.

Results must follow the published fallback policy. Never allow the server's host locale or deployment environment to dictate what language users see.

## 12. Common Mistakes

**Hardcoding message prose in Controllers or Models.** This makes copy hard to maintain and couples logic to a single language. Use error codes or message keys and resolve them in the presentation layer.

**Using message prose as the error code.** Clients end up comparing text and break whenever copy is edited or translated. Provide separate, stable error codes.

**Using one generic message for every error.** Users cannot tell whether to fix a field, sign in, request access, or retry. Classify errors and give tailored guidance.

**Returning raw exceptions or database errors to clients.** Content can leak stack traces, schemas, hostnames, or sensitive data. Map them to safe error codes and messages.

**Translating errors while forgetting labels and accessibility text.** Interfaces remain confusing when inputs, buttons, or descriptions stay in a different language. Manage all UI strings in the same i18n workflow.

**Concatenating strings and numbers into sentences.** This breaks grammar and pluralization. Use placeholders or locale-aware pluralization libraries.

**Failing to check for missing translations.** Gaps surface only in specific locales or rare branches. Validate catalogs automatically and enforce safe fallbacks.

**Putting sensitive data into placeholders.** Messages may end up in logs, screenshots, or support tickets. Display only minimal data and escape on render.

**Treating locale as currency or timezone.** UI language does not determine monetary currency or time zone of data. Track context separately for each value.

## 13. Checklist for Multilingual Error Messages

When adding a new error or validation rule, ask:

1. Does this error belong to binding, validation, business rules, authentication, authorization, conflict, or system failure?
2. What does the user need to know, and what can they do next?
3. Does the error have a stable code decoupled from prose?
4. Is the message placed next to the right field or content area?
5. Does the message key have translations in every supported locale?
6. Do placeholders preserve identical meaning and arguments across all translations?
7. Are plurals, dates/times, numbers, and currencies formatted per locale/context?
8. Are locale selection and fallback consistent between HTML and APIs?
9. Do responses avoid leaking exceptions, SQL, tokens, and sensitive data?
10. Does the View support screen readers, keyboard navigation, and longer translations?
11. Are message keys, placeholders, fallbacks, error codes, and display behavior tested?

## Conclusion

Clear error messages help users understand problems and take corrective action; multilingual support requires managing content via message keys, locales, and message catalogs rather than hardcoding text in Controllers or Models. In MVC, the application layer emits failures via stable codes or typed errors, the Controller/error handler maps them into responses per contract, and the View presents wording suited to language and context. Separating error codes from messages while controlling fallbacks, placeholders, security, and accessibility keeps application behavior consistent as copy is translated and refined independently.
