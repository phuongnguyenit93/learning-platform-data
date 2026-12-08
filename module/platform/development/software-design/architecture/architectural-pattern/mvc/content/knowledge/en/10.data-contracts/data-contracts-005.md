# Distinguishing Type Conversion, Formatting, and Validation

In an MVC web application, data crosses multiple boundaries: from URLs, forms, or JSON into the Controller; from the Controller to the application layer and Model; and from processing results out to the View or HTTP response. At each boundary, the application may need to perform type conversion, data formatting, or validity checking. These three activities are related, yet they answer three distinct questions:

- **Type conversion:** how is an input value transformed into a data type the program can process?
- **Formatting:** how is an already-typed value represented for a human reader or an exchange contract?
- **Validation:** does the value satisfy the contract conditions and business rules?

Mixing these three responsibilities easily leads to bugs such as storing money as locale-formatted strings, accepting invalid calendar dates because only a character pattern was checked, or rejecting valid data because the UI and API use different representations. Separating them clearly helps Controllers handle inputs consistently, Models protect business rules, and Views present data appropriately for users.

## 1. Three Concepts and Their Distinct Questions

Suppose a user enters the amount 1.250.000,50 into a Vietnamese form.

| Task | Question | Example |
|---|---|---|
| Type conversion (conversion/parsing) | What value does the string represent? | Parse the string per the chosen convention into BigDecimal |
| Formatting | How should the typed value be displayed? | Display BigDecimal as 1.250.000,50 ₫ |
| Validation | Is the value allowed in this context? | Amount must be greater than 0 and not exceed the limit |

Successful conversion does not imply valid data. The string -25 can be converted into the integer -25, yet negative product quantities are usually unacceptable. Similarly, the string 2026-02-31 may look like an ISO date, yet it is not a valid calendar date.

Formatting is not a business conversion either. A monetary value can be displayed with different thousand separators, currency symbols, or decimal digits depending on locale; the value stored in the Model remains a typed number free of presentation symbols.

## 2. Type Conversion: From External Representation to Data Type

HTTP transmits data as bytes, text, headers, or JSON/XML structures. The application must convert those representations into suitable types before processing.

Examples:

- Path variable "42" into long.
- Query parameter "true" into boolean.
- Form field "2026-11-19" into LocalDate.
- JSON value into BigDecimal.
- Status code "PAID" into enum PaymentStatus.

Conversion requires an explicit representation contract. If an API specifies dates in ISO yyyy-MM-dd format, clients must send that exact format. Avoid guessing dates across multiple conventions such as 03/04/2026, as it could be interpreted as March 4 or April 3.

When conversion fails, the application must report an understandable input error. Never automatically replace a malformed string with 0, the current date, or a default value that alters the meaning of the operation.

### 2.1. Choosing Appropriate Data Types

| Meaning | Suitable Java Type | Notes |
|---|---|---|
| Whole-number quantity | int, long, or appropriate integer type | Check bounds and negative values |
| Currency, exact decimals | BigDecimal | Avoid float/double for financial calculations |
| Date without time | LocalDate | Not attached to a time zone |
| Absolute point in time | Instant | Represents an instant on the timeline |
| Local date-time with zone context | ZonedDateTime or OffsetDateTime | Preserves zone or offset information |
| Value from a finite set | enum | Accept only published values |
| Identifier | UUID, long, or dedicated identifier type | Do not equate ID with access permission |

Choosing types by data meaning avoids having to infer semantics from strings across multiple layers. For example, a birth date is typically a LocalDate, while the moment a transaction is recorded is typically an Instant.

## 3. Conversion in Spring MVC

Spring MVC uses different mechanisms depending on the data source.

### 3.1. Path Variable, Query Parameter, and Form

For data bound from URLs or forms via @PathVariable, @RequestParam, and @ModelAttribute, Spring MVC uses a type conversion system based on ConversionService and WebDataBinder.

~~~java
@GetMapping("/orders/{id}")
public String detail(@PathVariable long id, Model model) {
    // Spring converts the URL segment to long before calling the handler.
    model.addAttribute("order", orderService.findOrder(id));
    return "orders/detail";
}
~~~

If the URL contains /orders/abc, Spring cannot convert abc to long. The handler is not invoked normally; Spring raises a conversion/binding error and can map that error to a 400 response or an error page according to configuration.

### 3.2. JSON Request Body

With @RequestBody, Spring MVC typically uses HttpMessageConverter; JSON is decoded by a library such as Jackson into the target DTO. This is a different conversion path from form/query binding via ConversionService.

~~~java
public record CreatePaymentRequest(
        BigDecimal amount,
        LocalDate paymentDate,
        PaymentMethod method
) {
}

@PostMapping("/payments")
public ResponseEntity<Void> create(
        @Valid @RequestBody CreatePaymentRequest request
) {
    paymentService.create(request);
    return ResponseEntity.accepted().build();
}
~~~

Jackson must be configured appropriately to decode LocalDate, enums, and other types. Malformed JSON, unparseable date strings, or values incompatible with field types can trigger a request-reading error before the Controller method is invoked. Bean Validation only checks the object after decoding and binding have successfully constructed it.

Do not assume @DateTimeFormat controls how Jackson reads dates in JSON. @DateTimeFormat primarily serves Spring MVC's formatting/conversion system for values such as query parameters and forms; JSON bodies are typically handled by Jackson and ObjectMapper configuration. For APIs, explicitly publish the JSON format and configure serializers/deserializers accordingly.

## 4. Converter and Formatter in Spring

Spring provides two commonly used abstractions for converting textual data.

### 4.1. Converter

Converter<S, T> converts a source type into a target type. It suits conversions with explicit, locale-independent rules.

~~~java
import org.springframework.core.convert.converter.Converter;
import java.util.Locale;

public final class StringToPaymentStatusConverter
        implements Converter<String, PaymentStatus> {

    @Override
    public PaymentStatus convert(String source) {
        return PaymentStatus.valueOf(source.trim().toUpperCase(Locale.ROOT));
    }
}
~~~

This Converter translates a textual status code into an enum. In a real application, if the value is not in the enum set, let the conversion error be mapped to a clear input error. Do not convert unknown values into an arbitrary valid status.

### 4.2. Formatter

Formatter<T> is bidirectional: parse(String, Locale) reads text into type T, and print(T, Locale) formats T into text. It suits data entered or viewed by users with locale-dependent conventions.

~~~java
import java.text.ParseException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;

import org.springframework.format.Formatter;

public final class LocalDateFormatter implements Formatter<LocalDate> {
    private final DateTimeFormatter formatter =
            DateTimeFormatter.ISO_LOCAL_DATE;

    @Override
    public LocalDate parse(String text, Locale locale)
            throws ParseException {
        try {
            return LocalDate.parse(text, formatter);
        } catch (DateTimeParseException ex) {
            ParseException error =
                    new ParseException("Date must be in yyyy-MM-dd format", 0);
            error.initCause(ex);
            throw error;
        }
    }

    @Override
    public String print(LocalDate object, Locale locale) {
        return formatter.format(object);
    }
}
~~~

The Formatter above uses a fixed ISO format so locale does not change the date structure. If the UI needs to display dates per locale, a locale-aware formatter can be used at the presentation layer. What matters is that the input contract and display format are clearly defined rather than implicitly shifting with server configuration.

### 4.3. Locale-Dependent Number Formatter

For a user-facing form, numbers may need to be parsed according to locale. For instance, a comma may be the decimal separator in Vietnamese conventions, whereas a dot is the decimal separator in US conventions. The Formatter below creates a separate DecimalFormat per parse/print call to avoid sharing a formatter instance that is not thread-safe under concurrent use.

~~~java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.ParseException;
import java.text.ParsePosition;
import java.util.Locale;

import org.springframework.format.Formatter;

public final class LocalizedDecimalFormatter implements Formatter<BigDecimal> {
    private DecimalFormat createFormat(Locale locale) {
        DecimalFormat format = new DecimalFormat(
                "#,##0.############################",
                DecimalFormatSymbols.getInstance(locale)
        );
        format.setParseBigDecimal(true);
        format.setMaximumFractionDigits(340);
        return format;
    }

    @Override
    public BigDecimal parse(String text, Locale locale)
            throws ParseException {
        DecimalFormat format = createFormat(locale);
        ParsePosition position = new ParsePosition(0);
        Object parsed = format.parse(text, position);

        if (!(parsed instanceof BigDecimal value)
                || position.getIndex() != text.length()) {
            int errorIndex = position.getErrorIndex() >= 0
                    ? position.getErrorIndex()
                    : position.getIndex();
            throw new ParseException("Invalid number format", errorIndex);
        }
        return value;
    }

    @Override
    public String print(BigDecimal object, Locale locale) {
        return createFormat(locale).format(object);
    }
}
~~~

This Formatter illustrates parsing and printing using the same locale. DecimalFormat can accept some grouping placements that are looser than the input rules a product desires; if the contract requires strict grouping, validate the input grammar separately. In real applications, also specify clearly whether whitespace, currency symbols, negative signs, and specific decimal digit counts are permitted. For monetary fields, keep currency code separate from numeric value; never infer currency from locale.

### 4.4. Registering Formatters in Spring MVC

Formatters can be registered through WebMvcConfigurer:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.format.FormatterRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebFormattingConfig implements WebMvcConfigurer {
    @Override
    public void addFormatters(FormatterRegistry registry) {
        registry.addFormatter(new LocalDateFormatter());
        registry.addFormatter(new LocalizedDecimalFormatter());
    }
}
~~~

Once registered, Spring MVC can use these formatters when binding date strings from sources supported by ConversionService, such as forms or query parameters. This configuration does not automatically change how Jackson decodes JSON request bodies.

## 5. Formatting: Representing Values for Readers

Formatting determines how an already-typed value is presented. A single BigDecimal value can be displayed differently depending on locale:

| Internal Value | Locale/Display Style | Display Example |
|---|---|---|
| 1234567.50 | Vietnam, number format | 1.234.567,50 |
| 1234567.50 | United States, number format | 1,234,567.50 |
| 2026-11-19 | ISO | 2026-11-19 |
| 2026-11-19 | Vietnamese locale date | 19/11/2026 |

The internal value does not change when display styling changes. If an application takes a formatted string like 1.234.567,50 ₫ and stores it in a money column, calculations and queries become difficult and error-prone across locales.

### 5.1. Formatting Numbers and Currency

Java provides NumberFormat to format numbers by locale:

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

BigDecimal amount = new BigDecimal("1234567.50");

NumberFormat vietnamese =
        NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));
vietnamese.setMinimumFractionDigits(2);
vietnamese.setMaximumFractionDigits(2);

String display = vietnamese.format(amount);
// Example: 1.234.567,50
~~~

If currency symbols are needed, use NumberFormat.getCurrencyInstance(locale) and set the appropriate Currency. Do not infer the currency solely from locale: a user in Vietnam may still transact in USD or EUR. The currency code must come from business data or the transaction contract.

### 5.2. Formatting Dates and Times

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;

LocalDate dueDate = LocalDate.of(2026, 11, 19);

DateTimeFormatter displayFormatter =
        DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                .withLocale(Locale.forLanguageTag("vi-VN"));

String displayDate = displayFormatter.format(dueDate);
~~~

Display formatting can vary with the user's language and conventions. For instants such as Instant, choose a time zone before rendering; the same instant can correspond to different dates and times across regions. Do not silently convert LocalDate into a UTC instant because a calendar date carries no time zone information.

### 5.3. Do Not Use Presentation Strings as Business Data

The following examples are common signs of mixing formatting and data:

- Storing money as "1.250.000 ₫" instead of numeric amount and currency code.
- Comparing dates as strings like "19/11/2026" instead of LocalDate.
- Sorting quantities lexicographically as strings rather than numerically.
- Using display text "Đã thanh toán" (or "Paid") as a persisted status code.

Keep data in meaningful types and format only when generating Views, emails, reports, or contract responses.

## 6. Validation: Is the Value Acceptable?

Validation checks data after it has been read and converted into appropriate types, or checks strings prior to conversion when required by the contract. There are multiple layers of conditions:

1. **Structure and presence:** required fields are present, strings are non-blank, data types are correct.
2. **Single-field limits:** length, numeric range, format, permitted value set.
3. **Cross-field relationships:** end date is not before start date, confirmation password must match.
4. **Business rules:** order quantity does not exceed stock, account has permission to transact, current state permits the operation.

Bean Validation fits constraints on DTOs or commands. Rules depending on current data, permissions, transactions, or domain state must be checked in the application service and Model. Controller checks do not replace invariant enforcement in the business layer.

### 6.1. Validation with Bean Validation

~~~java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PastOrPresent;
import java.math.BigDecimal;
import java.time.LocalDate;

public record PaymentRequest(
        @NotNull
        @DecimalMin(value = "0.01")
        BigDecimal amount,

        @NotNull
        @PastOrPresent
        LocalDate paymentDate
) {
}
~~~

This DTO requires a minimum amount of 0.01 and a payment date not in the future. These annotations run only when the application triggers Bean Validation, such as with @Valid or @Validated at the appropriate boundary.

### 6.2. Checking Multi-Field Relationships

Suppose a promotion creation form has start and end dates. Each individual date may be valid, yet the pair is invalid if the end date precedes the start date.

~~~java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;
import java.time.LocalDate;

public record PromotionRequest(
        @NotNull LocalDate startDate,
        @NotNull LocalDate endDate
) {
    @AssertTrue(message = "End date must be on or after start date")
    public boolean isDateRangeValid() {
        return startDate == null
                || endDate == null
                || !endDate.isBefore(startDate);
    }
}
~~~

This illustrates cross-field validation. For larger models, a dedicated class-level constraint can separate validation logic from the DTO. The validation method should handle null intentionally; @NotNull annotations remain responsible for reporting required fields.

### 6.3. Business Validation in the Application Layer and Model

Suppose an order request has quantity = 3. That value satisfies @Min(1), yet inventory only has one item left. The business layer must verify inventory at processing time and reject if insufficient. Do not rely solely on checking inventory when rendering the form, as stock can change before the user submits the request.

A rule that must always hold true must be protected where state transitions occur. For concurrent operations, checking and updating stock must be guarded by transactions, locks, or appropriate conditional updates.

## 7. Data Processing Sequence in an MVC Request

A typical flow for a form or API can be illustrated as follows:

~~~mermaid
flowchart TD
    A[HTTP input: text / JSON] --> B[Read and convert types]
    B --> C{Conversion succeeded?}
    C -->|No| D[Binding or parse error]
    C -->|Yes| E[Typed DTO]
    E --> F[Structural and constraint validation]
    F --> G{Valid?}
    G -->|No| H[Return input error]
    G -->|Yes| I[Application Service / Use case]
    I --> J[Check business rules]
    J --> K{Permitted?}
    K -->|No| L[Business error]
    K -->|Yes| M[Update Model / persist]
    M --> N[Projection or response DTO]
    N --> O[Format and render / serialize]
~~~

Display formatting normally belongs in the View or response creation step, after business data has been processed. For machine-to-machine APIs, response serialization follows the JSON/XML contract rather than human-friendly UI formatting.

## 8. Complete Example: Product Search Form

Suppose the user enters a keyword, minimum creation date, and page number. We create a form DTO:

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.format.annotation.DateTimeFormat;
import java.time.LocalDate;

public class ProductSearchForm {
    @NotBlank
    private String keyword;

    @Min(0)
    private int page = 0;

    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate createdAfter;

    // Getters and setters omitted.
}
~~~

Controller receives the form:

~~~java
@GetMapping("/products")
public String search(
        @Valid @ModelAttribute("search") ProductSearchForm form,
        BindingResult errors,
        Model model
) {
    if (errors.hasErrors()) {
        return "products/search";
    }

    ProductSearchCriteria criteria = new ProductSearchCriteria(
            form.getKeyword().trim(),
            form.getPage(),
            form.getCreatedAfter()
    );

    model.addAttribute("results", productService.search(criteria));
    return "products/list";
}
~~~

In this flow:

- Spring converts query/form values into int and LocalDate.
- @DateTimeFormat specifies how to parse the date for Spring MVC binding.
- Bean Validation verifies that keyword is non-blank and page is non-negative.
- The Controller normalizes boundary whitespace and builds a typed criteria object.
- The Service applies search rules, authorization, and page size limits.
- The View formats dates and numbers per locale when rendering.

If createdAfter=2026-02-31, date conversion fails before Bean Validation runs. If page=-1, number conversion succeeds but @Min(0) fails. If page is 0 and keyword is valid yet the user lacks permission to view a product group, the service must enforce the access policy.

## 9. Conversion Errors and Validation Errors Should Respond Differently

These two error types have different causes:

| Situation | Example | How to Respond |
|---|---|---|
| Parse/binding error | page=abc cannot convert to a number | Report that the field has an invalid format or type |
| Validation error | page=-1 converted to a number but is less than 0 | Report that value constraints are not satisfied |
| Business error | Ordered quantity exceeds stock | Report that the operation cannot be performed in current state |
| Permission error | User lacks permission to view resource | Return 403 or 404 per policy |

With HTML forms, binding and validation errors can be placed into BindingResult to re-render the page. With JSON APIs, body-reading errors can raise HttpMessageNotReadableException; Bean Validation errors are usually mapped by Spring via corresponding exceptions such as MethodArgumentNotValidException for @RequestBody. Applications can use @ControllerAdvice to produce a consistent error structure.

Responses should identify which field failed, provide a stable error code, and give a safe message. Do not expose stack traces, sensitive data, or parser internals in public responses.

## 10. Locale, Time Zones, and Data Contracts

Locale affects how users read and enter numbers, dates, and currencies; time zones affect how instants are represented. These factors must be explicitly declared in the contract.

### 10.1. Locale Should Not Implicitly Alter an API

A user-facing form can accept decimals formatted in the selected locale. However, public APIs should usually use a stable representation, such as JSON numbers per JSON syntax or ISO strings for dates. If the same endpoint interprets "1,234" differently depending on the Accept-Language header, clients struggle to predict outcomes.

If an API needs to accept locale-specific values, declare the locale explicitly in the contract and specify how missing or unsupported locales are handled.

### 10.2. Instants and Time Zones

- LocalDate suits calendar dates without a time component, such as birthdates or effective dates.
- Instant suits timestamps compared consistently across the entire system.
- OffsetDateTime preserves the submitted UTC offset.
- ZonedDateTime can preserve a time zone region such as Asia/Ho_Chi_Minh.

Do not use a time-zone-less date-time string for global events and implicitly interpret it in the server's time zone. Explicitly define input time zones and convert intentionally.

### 10.3. Currency and Precision

Money requires an exact numeric value and a currency code. BigDecimal suits monetary calculations better than double, though scale, rounding mode, and currency unit must still be specified. Never infer currency solely from the ₫ symbol in a display string.

With JSON, explicitly specify whether money fields are numbers or strings. If strings are chosen to avoid precision loss in certain clients, describe the allowed decimal format and parse into BigDecimal on the server. If JSON numbers are chosen, clients must still handle precision according to the contract.

## 11. Data Normalization Does Not Replace Validation

Normalization transforms equivalent representations into a consistent form, such as trimming leading/trailing spaces in search codes or normalizing case for case-insensitive codes. It does not mean silently fixing invalid data.

Examples:

- "  java  " can be trimmed to "java" per search rules.
- Enum codes can be accepted case-insensitively if the contract permits.
- An email can be syntax-checked and its domain portion normalized per appropriate rules.
- An amount "1,2,3" should not be "fixed" by stripping commas to force a valid number.

Define the normalization step at the right boundary and test it. Do not normalize data in ways that change its meaning, such as shifting an invalid calendar date to the next day or rounding money prior to rule checks.

## 12. Security During Data Conversion and Validation

Successful conversion does not prove data is safe. Validation does not replace output encoding or access control either.

- **Allowlist input fields:** use request DTOs instead of binding directly into entities containing internal fields like role, ownerId, approved, or price.
- **Resource limits:** cap request size, string length, collection element counts, page numbers, and JSON nesting depth.
- **Do not trust authoritative values from clients:** fetch prices, owners, roles, and payment states from server-side sources.
- **Enforce permissions and invariants in the business layer:** do not rely solely on DTO annotations or hidden View buttons.
- **Context-aware output encoding:** valid text data can still carry XSS payloads if injected into HTML/JavaScript without proper contextual escaping.
- **Do not log sensitive data:** parse failures are no reason to log full bodies containing passwords, tokens, or personal information.

In particular, never use display formatting as a security filter. A neatly formatted string can still hold unsafe content when rendered in another context.

## 13. Testing Conversion, Formatting, and Validation

Test the three responsibilities independently, then test integration through the Controller.

### Testing Conversion

- Properly formatted strings convert into the expected types.
- Malformed strings produce clear binding/parse errors.
- Boundary values like very large numbers, negative numbers, or leap days are handled properly.
- Enums accept only published codes.
- Locales and time zones are applied per contract.

### Testing Formatting

- Numbers display correct separators and decimal places per locale.
- Dates and times render in the right format and time zone.
- Formatting never mutates Model values.
- Formatted strings are never used in calculations or business comparisons.

### Testing Validation

- Required fields, numeric bounds, and string lengths are checked.
- Cross-field rules work for both null fields and valid values.
- Business rules are re-checked when underlying data state changes.
- Errors map into appropriate responses without leaking internal details.

### MVC Integration Testing

- Query parameters and forms bind via ConversionService/Formatter as expected.
- JSON decodes via HttpMessageConverter per the published contract.
- @Valid triggers Bean Validation after object construction succeeds.
- Parse errors and validation errors share consistent error codes or response schemas.
- The Service is not called when input fails required structural checks.

In Spring MVC, MockMvc can verify binding, validation, statuses, and responses. Converters/Formatters can be unit tested in isolation to pinpoint parsing or printing rule bugs.

## 14. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Storing formatted money as strings | Hard to calculate, sort, and query | Store exact numeric type and currency code |
| Using double for money | Binary rounding errors in calculations | Use BigDecimal with scale/rounding rules |
| Treating successful parse as valid data | Negative or out-of-range values slip through | Perform dedicated validation |
| Using regex instead of date parsing | May accept nonexistent calendar dates | Parse using real date types like LocalDate |
| Using display format as API format | Clients couple to locale and UI configuration | Publish stable API representations |
| Expecting @DateTimeFormat to handle JSON body | JSON decoding can still fail | Configure Jackson for request bodies |
| Putting all rules in DTOs | Rules bypassed when use case is called from other channels | Protect invariants in service/Model |
| Silently fixing bad input to defaults | Alters user intent without notice | Return clear errors or normalize per contract |
| Binding requests directly to entities | Mass assignment and unauthorized field updates | Use allowlisted DTOs |

## 15. Data Contract Design Checklist

Before completing an endpoint or form, confirm:

- Does each field have a data type reflecting its true meaning?
- Are input representations clearly published and stable?
- Does conversion handle parse errors without substituting dangerous defaults?
- Are JSON bodies and forms/queries using the proper decoding/binding mechanisms?
- Are Formatters locale-dependent only where genuinely required?
- Is business data kept in meaningful types rather than presentation strings?
- Are structural, boundary, cross-field, and business validations clearly layered?
- Are critical rules protected in the business layer when multiple call channels exist?
- Do error responses pinpoint invalid fields without exposing internals?
- Do tests separate conversion, formatting, validation, and MVC integration?

Type conversion, formatting, and validation are three complementary responsibilities in MVC data contracts. Conversion brings external data into types the application understands; validation decides whether data is acceptable; formatting presents values for the reader's or protocol's context. When these three steps are clearly separated, the application keeps business data accurate, provides clear error feedback, and supports locale-flexible interfaces without distorting data meaning.
