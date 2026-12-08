# Formatting Dates, Numbers, and Content by Language

In an MVC application, the View is responsible for presenting data so users easily understand it in their language and regional conventions. The same value can appear in multiple ways: May 4 may be written `04/05/2026` or `05/04/2026`; one and a half thousand may use a dot or comma as the decimal separator; currencies require appropriate codes and formatting; error messages must be expressed in the user's chosen language.

To get this right, the application must separate raw underlying data from presentation. Dates, times, quantities, and monetary amounts should be stored, transmitted, and processed using clearly typed values. Only the View converts them into strings according to the appropriate `Locale`, time zone, and message bundle. Storing pre-formatted strings as business data leads easily to bugs when switching languages, aggregating, sorting, or receiving data from another region.

## 1. Distinguishing Language, Locale, and Time Zone

These three concepts are related but not synonymous:

- **Language** determines the wording of labels, headings, instructions, and messages. For example: Vietnamese (`vi`), English (`en`).
- **Locale** represents language plus regional conventions, usually combining a language code and region code. For example: `vi-VN`, `en-US`, `en-GB`. Locale affects date, number, currency formatting, and collation rules.
- **Time zone** determines how an absolute instant in time translates to local wall-clock time. For example: `Asia/Ho_Chi_Minh`, `Europe/London`. Time zones carry historical rules and daylight saving time (DST).

Do not infer time zone solely from Locale. Two people both using `en-US` may live in different time zones. Conversely, two people in the same time zone may choose different UI languages.

In Java, Locale and time zone can be represented as follows:

```java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale britishEnglish = Locale.forLanguageTag("en-GB");

ZoneId hoChiMinh = ZoneId.of("Asia/Ho_Chi_Minh");
ZoneId london = ZoneId.of("Europe/London");
```

Use standard language/region tags and IANA time zone IDs. Avoid hardcoding rules like “Vietnam is always UTC+7” in processing code; use `ZoneId` so the time library applies accurate rules.

## 2. Selecting and Passing Locale Context in MVC

An application can resolve Locale using a product-defined precedence order. A common approach is:

1. Prefer the language preference saved in the user's profile.
2. If unavailable, inspect the browser's `Accept-Language` header.
3. If no supported language is determined, fall back to the application's default Locale.

In some products, users can choose language via URL or request parameters. Define clearly which source has highest priority and validate that the value belongs to the list of supported Locales. Never let an arbitrary parameter alter system-wide configuration.

In MVC:

- **Controller or middleware** resolves the request's Locale and time zone from user profile, application configuration, or supported headers.
- **Service and Model** process business data using canonical typed values, independent of View display strings.
- **View** receives Locale and time zone to format values, choose message bundles, and render content.
- **API contracts** should explicitly distinguish machine-readable fields from localized display strings intended for humans.

Do not store the current Locale in a mutable static variable shared across requests. Servers handle many concurrent users; each request may carry its own language and time zone. Pass context explicitly or use the framework's request-scoped mechanism.

## 3. Formatting Dates and Times

### 3.1. Choosing the Right Data Type Before Formatting

Java provides types in `java.time` for distinct temporal concepts:

| Type | Meaning | Usage example |
|---|---|---|
| `LocalDate` | Calendar date without time or time zone | Birth date, leave day |
| `LocalTime` | Clock time without date or time zone | Daily opening hours |
| `LocalDateTime` | Local date and time without an attached time zone | Appointment time understood within a known region |
| `Instant` | Absolute point on the timeline | Record creation timestamp, payment timestamp |
| `ZonedDateTime` | Date and time with a specific time zone | Meeting schedule in a particular city |

Choosing the wrong type creates subtle bugs. For instance, a birth date is a calendar date and normally uses `LocalDate`; converting it to `Instant` and shifting time zones can inadvertently push the date backward or forward. Conversely, a transaction timestamp needs an absolute point in time, making `Instant` more appropriate.

### 3.2. Storing Instants and Displaying in the User's Time Zone

An instant can be stored as an `Instant` (typically persisted in UTC), then converted to the viewer's time zone for presentation:

```java
Instant createdAt = Instant.parse("2026-11-19T08:30:00Z");
ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime localDateTime =
    createdAt.atZone(userZone);
```

When displaying, format `localDateTime` by Locale. Example using localized date-time formatting APIs:

```java
Locale locale = Locale.forLanguageTag("vi-VN");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime value =
    Instant.now().atZone(zone);

DateTimeFormatter formatter =
    DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale);

String displayText = formatter.format(value);
```

`DateTimeFormatter` instances in `java.time` are immutable and thread-safe, so fixed configurations can be reused safely. For dates without time, use `ofLocalizedDate`; for times alone, use `ofLocalizedTime`.

### 3.3. When to Use Fixed Formats?

Locale-based formatting suits human-readable UIs. In APIs, technical logs, exchange files, or machine-processed data, use standardized formats with unambiguous conventions such as ISO 8601.

For example:

- API returns calendar date: `2026-11-19`.
- API returns timestamp: `2026-11-19T08:30:00Z`.
- Vietnamese View displays the date according to Locale settings.
- Views for users in other time zones convert the instant to their zone before displaying.

Do not switch an API field from ISO to `19/11/2026` just because a user selected Vietnamese. Localized strings can be ambiguous and difficult for machines to parse.

If business requirements dictate a fixed pattern, use `DateTimeFormatter.ofPattern`, specifying both pattern and Locale explicitly:

```java
DateTimeFormatter reportDate =
    DateTimeFormatter.ofPattern("dd/MM/uuuu", locale);

String text = reportDate.format(LocalDate.of(2026, 11, 19));
```

Fixed patterns should be driven by business requirements or document specifications, not arbitrarily applied across all languages. Whenever possible, prefer library-provided localized styles.

### 3.4. Handling Date and Time Forms

When users input dates, the application must know the contract used by the form submission. For instance, an HTML `<input type="date">` field generally submits dates in ISO `yyyy-MM-dd` format, even when the browser renders the input picker in the user's regional style.

A `datetime-local` input sends local date and time without a time zone. If a user schedules a meeting, the application must know which time zone applies—for instance, from their profile or selected location. Never assume the value uses the server's time zone.

Validate that input values are valid and actually exist in that time zone. Certain local times may not exist or may occur twice during daylight saving transitions. For such cases, define clear rules or ask the user to confirm the time zone/instant.

## 4. Formatting Numbers and Percentages

### 4.1. Using Locale-Aware NumberFormat

Different regions use different thousand separators and decimal marks. Avoid manual string concatenation or replacing dots with commas via character substitution.

Java provides `NumberFormat`:

```java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale usEnglish = Locale.forLanguageTag("en-US");

NumberFormat viNumber =
    NumberFormat.getNumberInstance(vietnamese);
NumberFormat usNumber =
    NumberFormat.getNumberInstance(usEnglish);

String viText = viNumber.format(1234567.89);
String usText = usNumber.format(1234567.89);
```

Exact output depends on the Java environment's Locale data, but the two strings can differ in grouping and decimal separators. If the UI requires fixed decimal places, configure `setMinimumFractionDigits` and `setMaximumFractionDigits` per display requirements.

### 4.2. Formatting Percentages

Percentages require distinguishing stored values from display values. For example, a ratio of `0.125` can be displayed as `12,5%` depending on Locale. With `NumberFormat.getPercentInstance(locale)`, the library interprets `0.125` as 12.5 percent and automatically multiplies by 100 when formatting.

```java
NumberFormat percent =
    NumberFormat.getPercentInstance(
        Locale.forLanguageTag("vi-VN")
    );

percent.setMinimumFractionDigits(1);
percent.setMaximumFractionDigits(1);

String text = percent.format(0.125);
```

If the source data is already 12.5 instead of 0.125, do not pass it directly to the percent formatter, as it will be multiplied by 100 again. Data contracts must state explicitly whether rates are stored as fractions or percentage points.

### 4.3. Parsing User-Entered Numbers

When reading numbers from forms, parse using the Locale matching how users were instructed to enter values. For example, `1.234,56` and `1,234.56` represent the same numeric value under two different regional conventions.

```java
DecimalFormat numberFormat =
    (DecimalFormat) NumberFormat.getNumberInstance(locale);
numberFormat.setParseBigDecimal(true);

ParsePosition position = new ParsePosition(0);
BigDecimal value = (BigDecimal) numberFormat.parse(
    input.trim(), position
);

if (value == null || position.getIndex() != input.trim().length()) {
    throw new IllegalArgumentException("Invalid number");
}
```

This snippet configures the parser to return `BigDecimal`, avoiding precision loss via `double`, and checks that the entire string was parsed. `NumberFormat.parse` can accept a partial prefix if you do not check the end index, so never assume trailing characters are valid.

Do not use `double` to store or calculate money. Binary floating-point types introduce representation inaccuracies. Use `BigDecimal` with scale and rounding rules defined by business requirements.

## 5. Formatting Currency

Currency consists of both an amount and a currency unit. The number `100` alone does not tell whether it is 100 VND, 100 USD, or 100 EUR. Therefore, the Model should store the amount alongside a currency code, typically ISO 4217, rather than just a string containing a symbol.

Java example:

```java
BigDecimal amount = new BigDecimal("1234567.50");
Currency currency = Currency.getInstance("VND");

NumberFormat moneyFormat =
    NumberFormat.getCurrencyInstance(
        Locale.forLanguageTag("vi-VN")
    );

moneyFormat.setCurrency(currency);
String displayText = moneyFormat.format(amount);
```

Locale influences symbol placement, spacing, and separators. `Currency` specifies the monetary unit. Setting `Currency` on the formatter does not replace business rules for decimal precision or rounding.

For money, explicitly determine:

- Transaction currency code.
- Allowed precision for storage and calculation.
- Rounding rules for each business operation.
- How fractional digits and currency symbols appear per Locale.
- Whether users may choose a currency other than the default.

Do not infer currency code solely from Locale. A user in Vietnam might view prices in USD; an `en-US` user might transact in EUR. Locale is a presentation convention, while currency code is business data.

## 6. Localized Content and Messages

### 6.1. Externalizing Messages from Source Code

Do not hardcode UI copy inside Controllers or Views if the application must support multiple languages. Instead, use message keys and Locale-specific resource bundles.

Example resource files:

```text
messages_vi.properties
task.created=Đã tạo công việc.
validation.required=Vui lòng nhập trường này.

messages_en.properties
task.created=Task created.
validation.required=Please enter this field.
```

In Java, you can use `ResourceBundle`:

```java
Locale locale = Locale.forLanguageTag("vi-VN");
ResourceBundle messages =
    ResourceBundle.getBundle("messages", locale);

String successMessage = messages.getString("task.created");
```

Web frameworks typically offer their own message source integrated with per-request Locale resolution. Use the framework's unified mechanism to support fallbacks, caching, and testing.

### 6.2. Parameterized Messages

Messages often interpolate names, counts, or dates. Avoid concatenating sentences from fixed fragments when grammar changes across languages.

Example with `MessageFormat`:

```java
String pattern = "Hello, {0}. You have {1} new notifications.";
String message = new MessageFormat(pattern, locale)
    .format(new Object[] {"An", 3});
```

Sentence structure and parameter positions belong in each language's resource bundle so translators can reorder them freely. For pluralization, gender, honorifics, or complex grammar, use a library supporting ICU MessageFormat or an equivalent i18n solution; basic `MessageFormat` does not cover plural rules for all languages.

Dynamic values must be context-escaped when inserted into HTML. `MessageFormat` only substitutes parameters into patterns and does not protect against XSS.

### 6.3. User-Generated Content vs. Editorial Content

Not all content should be translated automatically. Distinguish among:

- **System labels and messages:** managed through translation resource bundles.
- **Editorial content:** may have language-specific versions, such as course descriptions or articles.
- **User-entered content:** typically kept in its original language; if translated, store the translation separately and clearly indicate its origin.
- **Identifiers and business codes:** keep stable and untranslated, such as order numbers, machine-readable statuses, and API keys.

If a translation for editorial content is not yet available, the application may fall back to another language per product policy. Clearly indicate or record the actual Locale of the content so users do not confuse a fallback with the original.

### 6.4. HTML Language and Accessibility

The View should declare document language via the `lang` attribute, for example:

```html
<html lang="en">
```

For right-to-left (RTL) languages, handle text direction using the `dir` attribute and avoid assuming all layouts flow left-to-right. Language and direction affect screen readers, pronunciation, and UI layout.

## 7. Data Contracts Among Controller, Model, and View

An important principle is that internal exchange data and presentation data serve different purposes.

For example, an API might return:

```json
{
  "createdAt": "2026-11-19T08:30:00Z",
  "total": "1234567.50",
  "currency": "VND"
}
```

This is an illustrative contract example. For money, using decimal strings in JSON prevents clients from converting numbers into floating-point types that risk precision loss. APIs should publish clear conventions for each field.

The View receives the timestamp, amount, and Locale, then formats them for display. If an API serves one specific UI directly, it may additionally provide display fields like `formattedTotal`, but those fields must never become the source for calculations or saving data back.

Avoid:

- Storing `"19/11/2026"` as a business date and re-parsing it when querying.
- Storing `"1.234,56"` as a quantity and using that string for arithmetic.
- Storing `"1.234.567 ₫"` as the sole monetary value.
- Using translated strings like `"Approved"` as status codes in the database.

Store typed values and stable codes; produce display strings only at the presentation boundary.

## 8. Example: Displaying Locale-Aware Order Details

Suppose the system stores order creation time as `Instant`, total as `BigDecimal`, and currency code separately. The Controller prepares data for the View using the user's Locale and time zone:

```java
public record OrderViewModel(
    String orderNumber,
    String createdAtText,
    String totalText,
    String statusText
) {}

public OrderViewModel toViewModel(
        Order order,
        Locale locale,
        ZoneId userZone,
        ResourceBundle messages) {

    DateTimeFormatter dateFormatter =
        DateTimeFormatter
            .ofLocalizedDateTime(FormatStyle.MEDIUM)
            .withLocale(locale);

    String createdAtText = dateFormatter.format(
        order.getCreatedAt().atZone(userZone)
    );

    NumberFormat currencyFormat =
        NumberFormat.getCurrencyInstance(locale);
    currencyFormat.setCurrency(
        Currency.getInstance(order.getCurrencyCode())
    );

    String totalText =
        currencyFormat.format(order.getTotal());

    String statusText = messages.getString(
        "order.status." + order.getStatus().name()
    );

    return new OrderViewModel(
        order.getOrderNumber(),
        createdAtText,
        totalText,
        statusText
    );
}
```

This snippet focuses on converting business data into presentation data. In real applications, retrieving message bundles, handling missing keys, selecting formatters, and building ViewModels are typically encapsulated in a dedicated component or the framework's i18n support.

Key takeaways to preserve:

- `Order` retains typed data and stable status codes.
- `Locale` drives formatting conventions and message language.
- `ZoneId` determines the viewer's local wall-clock time.
- The ViewModel holds display strings and is never used for reverse calculations.

## 9. Common Mistakes

### Using the Server's Default Locale

Servers may run in containers or regions different from users. Calling `Locale.getDefault()` everywhere can cause UI formatting to shift after deploying to another environment. Resolve Locale per request or user profile.

### Using the Server's Default Time Zone

Timestamps can render at wrong times when deployments move regions. Store absolute instants, determine display time zones explicitly, and convert cleanly.

### Confusing Locale with Currency

The `en-US` Locale does not mean every monetary value is USD. Store currency codes alongside amounts and configure formatters using both Locale and Currency.

### Formatting and Re-Parsing for Calculations

Human-facing strings may contain symbols, separators, or words. Never feed display strings back into calculations or queries. Keep typed values throughout the business layer.

### Testing Only One Language

A screen may look fine in `vi-VN` yet break layout with longer translations, large numbers, or right-to-left scripts. Test across multiple Locales and boundary inputs.

### Concatenating Messages Using One Language's Grammar

Sentences built from fixed fragments can fail word order or plural rules in another language. Place full sentence patterns in translation resources and use proper message formatting.

### Sharing Non-Thread-Safe Formatters Across Requests

`java.text.NumberFormat` and `DecimalFormat` are not thread-safe. Never share one mutable instance concurrently across requests. Create per-request instances or use framework-safe wrappers. `DateTimeFormatter` from `java.time` is immutable and thread-safe.

### Trusting Formatted Client Data

User-selected Locale and time zone affect presentation, but must never determine access control or bypass validation. Input data must still be checked against contracts and business rules.

## 10. Testing Localized Formatting

Test both data handling and display output. A test matrix can include:

| Case | What to verify |
|---|---|
| `vi-VN` and `en-US` | Decimal mark, grouping separator, and date order match conventions |
| Month-end dates, leap years | No date shifts during parsing/formatting |
| `Instant` in two time zones | Same instant renders different local times by `ZoneId` |
| Timestamps near DST transitions | Clear handling of missing or repeated local times in DST zones |
| Large monetary values and decimals | No precision loss; rounding rules hold |
| Currency differing from Locale | Currency symbol reflects the transaction's currency code |
| Parameterized messages | Word order, punctuation, and content are right for each language |
| Missing translation | Fallback follows policy without exposing raw internal keys |
| Long text or RTL | Layout, text direction, and readability remain intact |
| Invalid input | Parser rejects malformed strings or unexpected trailing characters |

In automated tests, pass `Locale` and `ZoneId` explicitly rather than relying on the test runner's default settings. You can verify exact formatted strings for supported JDKs and Locale data; for UI, add visual tests to catch overflow, truncation, or incorrect text direction.

## 11. Multilingual View Checklist

Before finalizing a screen, verify:

1. Locale is resolved per clear policy and restricted to supported Locales.
2. Time zone is resolved independently, not inferred solely from language.
3. Dates, times, instants, quantities, and currencies use appropriate data types.
4. Stored data and APIs maintain stable, machine-readable formats.
5. The View formats dates, times, numbers, and money using Locale and `ZoneId`.
6. System copy uses translation bundles; user content preserves its original source.
7. Parameterized messages support per-language word order and grammar rules.
8. HTML declares appropriate language and text direction.
9. Dynamic data is context-escaped on output.
10. Tests cover multiple Locales, time zones, boundary inputs, and missing translations.

## Conclusion

Formatting dates, numbers, and content by language is a major presentation responsibility of the View in MVC. Applications must keep business data typed and stable, resolve Locale and time zone per user, and format at the display boundary. When the Controller passes proper context, the Model stays independent of localized strings, and the View uses translation resources and appropriate formatters, an application can serve multiple regions while safeguarding data accuracy and API contracts.
