# Locale-Based Number Formatting in Spring Web Flow

A quotation form may hold the value `1234567.89` in its Java model. Yet users in the United States typically read that number as `1,234,567.89`, users in Germany are accustomed to `1.234.567,89`, and Vietnamese interfaces usually use dots for grouping and a comma for the decimal separator. If an application always renders the same number string for everyone, forms become hard to read; if a string is parsed under the wrong locale, a monetary amount can be interpreted as an entirely different value.

In Spring Web Flow (`SPRING_WEB_FLOW`), form data passes through **data binding**: the request sends strings, Web Flow converts those strings into the model's Java types; upon rendering, the model is converted back into strings for display. **Locale-based number formatting** governs decimal separators, grouping separators, currency style, and percentages across both directions. Web Flow uses **Spring Conversion and Formatting**, so you can use `@NumberFormat`, built-in formatters, or custom formatters while sharing configuration with Spring MVC.

This lesson belongs to the **Conversion and Formatting** chapter. After completing it, you will be able to:

- Distinguish `Locale`, numeric values stored in the model, and numeric strings displayed in the form.
- Explain how decimal and grouping separators vary across locales.
- Use `@NumberFormat` with number, currency, and percent styles.
- Choose `NumberStyleFormatter`, `CurrencyStyleFormatter`, `PercentStyleFormatter`, or an appropriate pattern.
- Configure `ConversionService` so Spring MVC and Spring Web Flow share formatters.
- Select a `LocaleResolver`, understand the role of `LocaleContextHolder`, and switch user languages dynamically.
- Handle parse errors, `BigDecimal` precision, HTML inputs, and multi-locale testing.

## 1. Locale Governs How Numbers Are Read, Not the Numeric Value

`Locale` describes the language and regional conventions an application uses when presenting data. For numbers, a locale can determine:

- Decimal separator: dot `.` or comma `,`.
- Thousands grouping separator: comma, dot, space, or a special whitespace character.
- Whether the currency symbol appears before or after the number.
- Typical number of fractional digits for display styles.
- Spacing between the number and the percent/currency symbol.

For example, the same `BigDecimal("1234567.89")` value can be displayed under common conventions as follows:

| Locale | Display example | Convention |
| --- | --- | --- |
| `en-US` | `1,234,567.89` | Comma grouping, dot decimal |
| `de-DE` | `1.234.567,89` | Dot grouping, comma decimal |
| `vi-VN` | `1.234.567,89` | Common in Vietnamese interfaces |
| `fr-FR` | `1 234 567,89` | May use a narrow non-breaking space for grouping |

The strings above are **illustrative examples**. Actual output also depends on JDK/CLDR locale data, runtime version, and formatter style. Do not use display-formatted strings as a fixed inter-system data exchange format.

### Model Values and Display Strings Are Two Separate Layers

```text
Java Model
  amount = BigDecimal("1234567.89")
           |
           | Formatter.print(value, locale)
           v
View for en-US: "1,234,567.89"
View for de-DE: "1.234.567,89"
View for vi-VN: "1.234.567,89"

Request from form
  amount = user-entered string under chosen convention
           |
           | Formatter.parse(text, locale)
           v
Java Model
  amount = BigDecimal("1234567.89")
```

Locale does not turn `BigDecimal` into a different value. It only controls how strings are **printed** and **parsed** at the UI boundary. Business values must still be stored in an appropriate numeric type, never as strings with grouping separators added solely for display.

### Why Can the String `1,234` Be Dangerous?

- Under `en-US`, `1,234` normally means one thousand two hundred thirty-four.
- Under comma-decimal locales like `de-DE`, the comma represents the decimal mark; the exact same string can be interpreted as one point two three four.

If a user enters data under one locale while the server parses under another, the application can accept a syntactically valid value that is completely wrong in business terms. Therefore, **the locale used to render the form and the locale used to parse the postback must match**.

## 2. Where Does Web Flow Convert Numbers in Its Lifecycle?

A `view-state` can declare a model:

```xml
<view-state id="enterQuote"
            view="quote/edit"
            model="quoteForm">
    <binder>
        <binding property="amount" required="true" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

When a user submits the `next` event, Web Flow binds request parameters onto model properties. If the Java property is `BigDecimal` while the request sends a string, the framework needs **type conversion** to turn that string into a number. When rendering the view, the reverse direction converts the model value back into a string for display.

```mermaid
sequenceDiagram
    actor U as User
    participant V as JSP / View
    participant W as Spring Web Flow
    participant C as ConversionService
    participant M as Form model
    U->>V: Enter "1.234,50" in de-DE locale
    V->>W: POST execution URL + event next + amount
    W->>C: parse(String, BigDecimal, locale)
    C-->>W: BigDecimal("1234.50")
    W->>M: Assign amount
    W->>W: Validate model
    W-->>V: Render next step or errors
    Note over W,C: When rendering form, formatter.print() builds string for current locale
```

The process is bidirectional:

| Direction | Input | Output | Involved components |
| --- | --- | --- | --- |
| Parse/binding | Request string | Java value such as `BigDecimal`, `Integer` | `Parser`, `Formatter`, `ConversionService` |
| Print/render | Java value | Locale-formatted string for the view | `Printer`, `Formatter`, `ConversionService` |

If parsing fails, binding does not complete; Web Flow can re-render the view so the user can fix the input. The event does not proceed as it would on successful binding. This is a **type conversion** error, distinct from validation errors such as negative numbers or values exceeding allowed limits.

## 3. Choosing the Right Tool: Converter or Formatter?

Spring offers two SPIs with related but distinct purposes:

| SPI | Responsibility | Example |
| --- | --- | --- |
| `Converter<S, T>` | Converts one object type to another | `String → CurrencyCode`, `Long → CustomerId` |
| `Formatter<T>` | Prints an object to a string and parses strings by locale | `BigDecimal ↔ "1.234,50"` |

`Formatter<T>` combines two contracts:

```java
public interface Printer<T> {
    String print(T fieldValue, Locale locale);
}

public interface Parser<T> {
    T parse(String clientValue, Locale locale) throws ParseException;
}

public interface Formatter<T> extends Printer<T>, Parser<T> {
}
```

For web forms, `Formatter` is usually a better fit whenever user-entered strings must be interpreted by locale. `ConversionService` exposes a common API for Web Flow and Spring MVC to use registered converters and formatters.

### Built-in Number Formatters

| Formatter | Formatting basis | Use case |
| --- | --- | --- |
| `NumberStyleFormatter` | Based on `NumberFormat.getNumberInstance(locale)` | Quantities, weights, general decimal values |
| `CurrencyStyleFormatter` | Based on `NumberFormat.getCurrencyInstance(locale)` | Locale-based currency display |
| `PercentStyleFormatter` | Based on `NumberFormat.getPercentInstance(locale)` | Ratios and percentages |

Spring's number formatters support parsing into `BigDecimal` to preserve decimal precision instead of forcing values through `double`. This is the right choice for monetary amounts and business decimals when configured properly.

## 4. Using `@NumberFormat` on the Form Model

`@NumberFormat` lets you declare display/parse formatting directly on numeric model properties. The annotation resides in `org.springframework.format.annotation`.

```java
package com.example.quote;

import java.io.Serializable;
import java.math.BigDecimal;

import org.springframework.format.annotation.NumberFormat;

public class QuoteForm implements Serializable {

    @NumberFormat(style = NumberFormat.Style.NUMBER)
    private BigDecimal quantity;

    @NumberFormat(pattern = "#,##0.00")
    private BigDecimal unitPrice;

    @NumberFormat(style = NumberFormat.Style.PERCENT)
    private BigDecimal discountRate;

    public BigDecimal getQuantity() {
        return quantity;
    }

    public void setQuantity(BigDecimal quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }

    public BigDecimal getDiscountRate() {
        return discountRate;
    }

    public void setDiscountRate(BigDecimal discountRate) {
        this.discountRate = discountRate;
    }
}
```

Meaning:

- `quantity` uses standard locale-based numeric formatting.
- `unitPrice` uses pattern `#,##0.00`: displays at least two decimal digits with thousand grouping.
- `discountRate` uses percentage style. Model value `0.125` typically renders as `12.5%` in dot-decimal locales, or `12,5 %` under other conventions.

### Choosing Style or Pattern?

`@NumberFormat` supports both style and pattern:

```java
@NumberFormat(style = NumberFormat.Style.NUMBER)
private BigDecimal quantity;

@NumberFormat(style = NumberFormat.Style.CURRENCY)
private BigDecimal displayAmount;

@NumberFormat(style = NumberFormat.Style.PERCENT)
private BigDecimal ratio;

@NumberFormat(pattern = "#,##0.00")
private BigDecimal unitPrice;
```

| Configuration | Expected output |
| --- | --- |
| `Style.NUMBER` | Standard number formatting for the locale |
| `Style.CURRENCY` | Locale-specific currency formatting |
| `Style.PERCENT` | Locale-specific percentage formatting |
| `pattern = "#,##0.00"` | Controls digit counts and grouping structure while decimal/grouping symbols follow the locale |

Choose either `style` or `pattern` on a single annotation. When `pattern` is declared, the pattern takes precedence. The pattern `#,##0.00` uses dot and comma as `DecimalFormat` pattern syntax; at display time, the actual symbols are substituted according to the locale.

### Note on Web Flow's Expression Language

Web Flow supports both **Spring EL** and **Unified EL**. According to the Web Flow documentation, automatic generic type discovery and support for formatting annotations such as `@NumberFormat` are supported **only with Spring EL**. If an application explicitly replaces the default expression parser with Unified EL, verify annotation-based formatting behavior; do not assume that because flow expressions still evaluate, formatting annotations are necessarily applied. When formatting annotations are needed, prefer Spring EL as recommended by the Web Flow documentation.

This is easy to overlook when upgrading legacy applications: forms may still render, yet annotation-driven formatters fail to activate because the expression parser was swapped earlier.

### Do Not Confuse Fractional Ratios with Multiplied Percentages

With `PercentStyleFormatter`, models typically store ratios as fractions:

| Model value | Typical displayed string |
| --- | --- |
| `0.05` | `5%` |
| `0.125` | `12.5%` |
| `1.0` | `100%` |

If a model stores `12.5` to represent 12.5% and then applies `Style.PERCENT`, the UI could display `1,250%`. Agree on a single data contract—**store fractions or store whole percentage numbers**—and apply one convention consistently throughout.

## 5. Currency: Locale Does Not Determine Business Currency

`Style.CURRENCY` uses the currency convention of the active locale. That is convenient for personalized UIs, but requires care in multi-currency systems:

- A user selecting the `en-US` interface does not mean every monetary figure is in USD.
- An order might be priced in VND while the viewer picks an English UI.
- Changing locale must never silently alter transaction values or currency codes.

For monetary workflows, store **the numeric amount and currency code separately**, e.g., `BigDecimal amount` and `currencyCode = "VND"`. When rendering in a known currency, use a formatter aware of that currency code or a `Money` type carrying both amount and currency; do not rely solely on `Locale` to guess currency.

Illustrative model example:

```java
public class MoneyValue {
    private BigDecimal amount;
    private String currencyCode; // e.g. VND, USD, EUR

    // Getters/setters and business currency code checks.
}
```

Never use `double` for money needing decimal precision. Use `BigDecimal`, define `scale` and rounding rules in the business layer, and re-verify at commit time. A formatter only controls parsing and printing; it does not replace accounting rounding rules or foreign exchange policies.

## 6. Where Does Locale Come From?

In a Spring MVC application, `DispatcherServlet` uses a **`LocaleResolver`** to determine the request locale. Spring places the active locale into the request context; formatters can receive `Locale` directly in `print`/`parse`, or certain Web Flow factories consult `LocaleContextHolder.getLocale()` when no explicit locale is assigned.

Common choices:

| Mechanism | Locale source | When appropriate |
| --- | --- | --- |
| `AcceptHeaderLocaleResolver` | Browser `Accept-Language` header | Want to default to the browser's language |
| `CookieLocaleResolver` | Application-managed cookie | Users can pick a language and persist their choice |
| `SessionLocaleResolver` | Attribute in `HttpSession` | Language choice only needs to last for the signed-in session |
| `LocaleChangeInterceptor` | Request parameter like `?lang=vi-VN` | Allow switching locale via a UI action |

For example, when a user chooses German, subsequent requests resolve to `de-DE`; when submitting a Web Flow form, the formatter must parse the string under that same locale. If the UI renders in `de-DE` while postback parses in `en-US`, dots and commas will be misread.

### Java Locale Configuration Example

```java
@Configuration
public class WebLocaleConfiguration implements WebMvcConfigurer {

    @Bean
    public LocaleResolver localeResolver() {
        CookieLocaleResolver resolver = new CookieLocaleResolver();
        resolver.setDefaultLocale(Locale.forLanguageTag("vi-VN"));
        return resolver;
    }

    @Bean
    public LocaleChangeInterceptor localeChangeInterceptor() {
        LocaleChangeInterceptor interceptor = new LocaleChangeInterceptor();
        interceptor.setParamName("lang");
        return interceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(localeChangeInterceptor());
    }
}
```

This is an illustrative configuration for a Spring MVC application. The interceptor must be attached to the handler mapping serving flow requests; check actual mapping configuration if Web Flow URLs route through a dedicated handler mapping. With `AcceptHeaderLocaleResolver`, users cannot change locale via `setLocale` like cookie/session resolvers; choose a resolver that fits your UX requirements.

### Role of `LocaleContextHolder`

Some formatters/factories pull the locale from `LocaleContextHolder` when no fixed locale is passed. For example, Web Flow's `org.springframework.binding.format.AbstractNumberFormatFactory` uses the thread-bound locale if no explicit locale property is set.

This lets formatters honor the request's locale without hardcoding `Locale.US` or `Locale.forLanguageTag("vi-VN")` on every format call. However, when running code outside a request or on asynchronous threads, never assume the request locale context still exists; pass the `Locale` explicitly whenever work depends on it.

## 7. Bridging Spring MVC and Spring Web Flow ConversionServices

An important architectural detail: Spring MVC and Web Flow can be initialized with **different `ConversionService` instances**. When an app relies solely on default formatters, this discrepancy can go unnoticed. Once custom formatters are registered, MVC may parse cleanly while a Web Flow form throws `typeMismatch` if the two sides do not share the same configuration.

Spring Web Flow lets you configure the flow builder's `DefaultConversionService` and delegate to a Spring `FormattingConversionService`. That enables the exact same formatters to serve both MVC controllers and flow view-states.

### 7.1. Writing a Custom Formatter for Shared Rules

Example formatter for `BigDecimal` using a pattern with thousand grouping and two decimal places:

```java
package com.example.config;

import java.math.BigDecimal;
import java.text.ParseException;
import java.util.Locale;

import org.springframework.format.Formatter;
import org.springframework.format.number.NumberStyleFormatter;

public final class AmountFormatter implements Formatter<BigDecimal> {

    private final NumberStyleFormatter delegate =
            new NumberStyleFormatter("#,##0.00");

    public AmountFormatter() {
        delegate.setLenient(false);
    }

    @Override
    public String print(BigDecimal value, Locale locale) {
        return delegate.print(value, locale);
    }

    @Override
    public BigDecimal parse(String text, Locale locale) throws ParseException {
        if (text == null || text.isBlank()) {
            return null;
        }
        return (BigDecimal) delegate.parse(text.trim(), locale);
    }
}
```

`NumberStyleFormatter` parses numeric values into `BigDecimal`, avoiding precision loss from going through `double`. The formatter above is only an example for a type with a dedicated display convention; if you want individual fields to choose their own style/pattern, `@NumberFormat` is usually cleaner.

### 7.2. Registering Formatters in FormattingConversionService

```java
package com.example.config;

import org.springframework.format.FormatterRegistry;
import org.springframework.format.support.FormattingConversionServiceFactoryBean;

public class ApplicationConversionServiceFactoryBean
        extends FormattingConversionServiceFactoryBean {

    @Override
    protected void installFormatters(FormatterRegistry registry) {
        registry.addFormatter(new AmountFormatter());
    }
}
```

This class is a factory bean registering formatters. Registering a formatter globally for `BigDecimal` affects all matching `BigDecimal` properties. In applications with multiple distinct numeric rules, consider `@NumberFormat`, custom annotations, or dedicated domain types instead of applying one pattern everywhere.

### 7.3. Shared Configuration for MVC and Web Flow

```xml
<bean id="applicationConversionService"
      class="com.example.config.ApplicationConversionServiceFactoryBean" />

<!-- Spring MVC uses this FormattingConversionService -->
<mvc:annotation-driven
        conversion-service="applicationConversionService" />

<!-- Web Flow uses DefaultConversionService delegating to the same service -->
<bean id="flowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        conversion-service="flowConversionService" />
```

The flow registry must reference this `flowBuilderServices`, e.g., via the `flow-builder-services` attribute per your application's registry configuration. The XML above is the core configuration snippet, not an entire Spring context file; it requires `mvc` and `webflow` namespaces/schemas and appropriate flow registry/executor beans.

If the application already uses Java configuration, Web Flow also lets you set `ConversionService` on `FlowBuilderServices` via its builder API. Configure **one consistent source of formatting rules** so MVC forms and Web Flow forms never interpret the same string in two different ways.

## 8. Binding Formatters to Forms in a Flow

Example quotation flow:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="quoteForm" class="com.example.quote.QuoteForm" />

    <view-state id="enterQuote"
                view="quote/edit"
                model="quoteForm">
        <binder>
            <binding property="quantity" required="true" />
            <binding property="unitPrice" required="true" />
        </binder>
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="quote/review">
        <transition on="back" to="enterQuote" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" view="quote/completed" />
</flow>
```

In `QuoteForm`, `quantity` and `unitPrice` can use `@NumberFormat`. When the view renders, Spring form tags read the model and formatter to produce display values. On postback, Web Flow uses `ConversionService` to parse values per the request locale and updates the model before transitioning.

JSP example:

```jsp
<form:form method="post"
           modelAttribute="quoteForm"
           action="${flowExecutionUrl}">
    <label for="quantity">Quantity</label>
    <form:input path="quantity" id="quantity" type="text" />
    <form:errors path="quantity" />

    <label for="unitPrice">Unit price</label>
    <form:input path="unitPrice" id="unitPrice"
                type="text" inputmode="decimal" />
    <form:errors path="unitPrice" />

    <button type="submit" name="_eventId_next" value="1">
        Review
    </button>
</form:form>
```

`flowExecutionUrl` submits the form back to the active execution. For locale-formatted numeric inputs, `type="text"` paired with `inputmode="decimal"` is usually preferable when the server expects strings such as `1.234,50` or `1,234.50`. This remains untrusted input: always parse, validate, and run business checks on the server.

### Does `input type="number"` Always Use Locale Formatters?

Never assume so. Per the HTML Standard, the UI presentation of a number input can be localized, yet **the value used in markup and submitted to the server is serialized in HTML's canonical number syntax**, independent of locale. A browser may let users type a localized decimal mark and then normalize it to a dot-decimal string before submitting.

That can clash with a formatter expecting full locale strings. Pick one clear contract:

- **Localized strings:** use a text input and let Spring formatters parse using the request locale.
- **HTML-normalized numeric strings:** use `type="number"` and configure the server to accept canonical numeric syntax; never assume the request contains locale-specific grouping and decimal separators.

Never concatenate strings, replace commas with dots, or strip grouping separators in JavaScript without understanding locale. For instance, `1,234` could mean one thousand two hundred thirty-four or one point two three four depending on locale.

## 9. Distinguishing Conversion Errors from Validation Errors

When users submit a numeric form, two error categories commonly arise:

| Error category | Example | Result |
| --- | --- | --- |
| Binding/type conversion | Entering `abc` in a `BigDecimal` field | String fails to parse into a number; binding error `typeMismatch` |
| Validation | Entering `-10` where only positive numbers are allowed | Parse succeeds, but constraint/business rule rejects the value |
| Business validation | Unit price parses cleanly but exceeds allowed limit | Service/domain rejects according to business rules |

**Conversion happens before model validation.** If a string fails to parse, the validator cannot inspect it as a valid `BigDecimal`. Web Flow stays on the `view-state` and displays the binding error so the user can fix it.

### `typeMismatch` Error Messages

Web Flow maps conversion errors to message codes. You can define general messages in a message bundle:

```properties
typeMismatch=Please enter a number in the displayed format.
typeMismatch.java.math.BigDecimal=Value must be a valid decimal number.
```

Applications can declare more specific messages per model/property following the message code conventions generated by Web Flow. For instance, Web Flow docs illustrate keys like `booking.checkinDate.typeMismatch`; verify actual model/property names and lookup order when configuring your message bundles.

### Checking Value Ranges After Parsing

In a quotation form, alongside number formatting you can apply Bean Validation:

```java
@DecimalMin("0.01")
@Digits(integer = 12, fraction = 2)
@NumberFormat(pattern = "#,##0.00")
private BigDecimal unitPrice;
```

Validation annotations must be imported from the namespace matching your stack (`jakarta.validation` on modern Jakarta stacks, or `javax.validation` on older stacks). `@NumberFormat` does not replace `@DecimalMin`/`@Digits`; conversely, validation does not dictate grouping separators or display formatting.

## 10. Precision, Rounding, and Data Safety

Number formatting should affect only **UI strings**. Never use rounded display numbers to overwrite business values unless an explicit rounding policy exists.

### Use `BigDecimal` for Money and High-Precision Decimals

- Use `BigDecimal` for monetary amounts, calculated rates, or quantities requiring exact decimal precision.
- Avoid constructing from `double` when exact decimal values matter; prefer decimal strings or safely parsed inputs.
- Define `scale` and `RoundingMode` in the business layer when computing or persisting values.
- Use formatters only to control how many decimal digits are shown; never confuse display digits with stored precision.

For example, a model may hold `BigDecimal("12.3456")` while the view uses a two-decimal pattern showing `12,35` in a comma-decimal locale. That **does not mean** the model changed to `12.35`. If business rules require rounding to two decimals, the service must execute the calculation and explicit rounding policy.

### Controlling Lenient Parsing

An overly lenient parser can accept strings with misplaced grouping separators or unexpected trailing text. For critical fields, consider a formatter with strict parsing, validate the entire string, and test malformed inputs. `NumberStyleFormatter` supports `setLenient(false)`.

Do not write custom parsers that strip all dots, commas, or spaces: those characters could be the decimal separator of the active locale. Likewise, disallow hidden formatting characters, negative signs, or currency symbols outside the input contract when business rules forbid them.

## 11. Key Points When Implementing Multi-Locale Support

| Issue | Risk | Mitigation |
| --- | --- | --- |
| Different locale between GET and POST | Mis-parsed decimal/grouping marks | Use a stable `LocaleResolver` and keep locale selection consistent |
| Locale-based currency style | Displays wrong business currency | Store currency code separately and format per actual currency |
| Using `double` for money | Binary floating-point error | Use `BigDecimal` |
| Inconsistent patterns | MVC and Web Flow render differently | Share `ConversionService`/`FormatterRegistry` |
| `type="number"` with locale formatter | Submitted string follows HTML standard rather than display format | Choose a clear input contract and inspect actual request payloads |
| Overly rigid patterns | Does not adapt to locale | Let patterns control structure and locale decide decimal/grouping symbols |
| JDK/CLDR changes | Style-based output can shift across runtimes | Test on target JDK; use controlled patterns when stability is vital |
| Formatter sharing a `NumberFormat` | `NumberFormat` is not thread-safe | Create formatters/`NumberFormat` safely per call; never share mutable instances |
| Switching locale mid-wizard | Older form values may conflict with new postback conventions | Define per-request locale rules clearly and test mid-flow locale switches |

### Note on JDK 20 and Later

Spring notes that locale-style formatters can change behavior on JDK 20+ due to CLDR/locale data updates. If a UI depends strictly on an agreed pattern, declare an explicit pattern and test on the deployment JDK. Patterns still use locale-specific decimal/grouping characters; if a completely invariant machine exchange format is required, use a dedicated machine-readable format instead of UI display strings.

## 12. Testing Locale-Based Number Formatting

Do not test `print()` alone—test `parse()`, form postbacks, and binding errors too.

| Test case | Locale / data | Expectation |
| --- | --- | --- |
| Integer | `en-US`, `1234567` | Renders with locale grouping |
| Decimal | `en-US`, `1234.50` | Parses to `BigDecimal("1234.50")` |
| Comma decimal | `de-DE`, `1.234,50` | Parses to the same `1234.50` value |
| Space grouping | `fr-FR`, string with narrow space | Parser accepts the grouping character used by the locale |
| Vietnamese locale | `vi-VN` | Renders/parses per target JDK's locale data |
| Currency | `en-US`, `de-DE`, `vi-VN` | Verify symbol placement, decimals, and currency code |
| Percentage | `0.125` with percent style | Displays around 12.5% per locale |
| Invalid string | `abc`, `12,3,4` | Binding error; transition does not proceed |
| Negative input | `-10` | Parsing may succeed, business validation rejects |
| Exceeding precision | Number with many decimal places | Does not silently drop precision; check scale rules |
| Mid-step locale switch | GET in `vi-VN`, POST in `en-US` | Matches policy; does not parse under an ambiguous locale |
| MVC and Web Flow | Same form model, same locale | Both render and parse consistently when sharing service |
| HTML number input | Browser displays localized UI | Server receives HTML-normalized number string |
| Concurrent users | Two requests with two locales | Formatter never leaks locale across requests |

### Round-Trip Testing

For a `BigDecimal` value, verify:

1. `print(value, locale)` produces a locale-appropriate string.
2. `parse(renderedText, locale)` returns a value equal to the original at the required precision.
3. Different locales produce different strings while still representing the exact same value.
4. Invalid strings or mismatched locales trigger binding errors rather than turning into another valid number.

In Web Flow tests, launch the flow, send events at the `view-state`, and inspect both the model and message context; do not rely solely on standalone formatter unit tests. In MVC integration tests, confirm `LocaleResolver` actually applies the locale to requests.

## 13. Hands-On Exercise: Multilingual Quotation Wizard

Build a `quote` flow with steps `enterItems`, `review`, `confirm`:

1. Create `QuoteForm` with `quantity`, `unitPrice`, and `discountRate` using `BigDecimal`.
2. Annotate appropriately with `@NumberFormat`: `quantity` as `NUMBER`, `unitPrice` with a two-decimal pattern, and `discountRate` as `PERCENT`.
3. Configure default locale `vi-VN` and allow switching to `en-US` or `de-DE` via cookie/session and a locale change interceptor.
4. Configure a shared `FormattingConversionService` between Spring MVC and Web Flow via `flow-builder-services`.
5. Create a numeric input form displaying parse errors; test entering `1.234,50` under `de-DE` and `1,234.50` under `en-US`.
6. Compare `input type="text" inputmode="decimal"` against `input type="number"`; inspect actual submitted values in Network Form Data.
7. Enforce non-negative `unitPrice`, digit limits, and rounding policies via validation and services.
8. If quotes can be in VND or USD, store the currency code separately from UI locale; prove that changing UI language does not change the transaction currency.
9. Write round-trip tests for at least three locales, parse error tests, two concurrent users, and postbacks after switching locales.

**Self-assessment questions:**

- Why can the same `BigDecimal("1234.50")` render as two different strings?
- How does `NumberStyleFormatter` differ from `Converter<String, BigDecimal>`?
- Where does `@NumberFormat(style = CURRENCY)` get its currency conventions from, and why is it not always suitable for multi-currency transactions?
- Why must Web Flow be configured to share Spring MVC's `ConversionService` when custom formatters are used?
- When parsing fails, what errors can Web Flow show and does the transition continue?
- Why might `type="number"` be unsuitable if the server expects localized strings?
- Why are `BigDecimal` and business rounding rules more important than merely formatting two decimal places?
- What can change when the JDK updates its locale/CLDR data?

## 14. References

- [Spring Web Flow 4.0.2 Reference — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/current/reference/): how Web Flow uses Spring type conversion/formatting, configuring `flow-builder-services`, and integrating with Spring MVC.
- [Spring Web Flow 2.5.1 Reference — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): history of Conversion/Formatting integration since Web Flow 2.1 and legacy configuration.
- [Spring Framework — Spring Field Formatting](https://docs.spring.io/spring/reference/core/validation/format.html): `Formatter`, `NumberStyleFormatter`, `CurrencyStyleFormatter`, `PercentStyleFormatter`, `@NumberFormat`.
- [Spring Framework — NumberFormat API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/format/annotation/NumberFormat.html): annotation styles and patterns.
- [Spring Framework — Locale in Spring MVC](https://docs.spring.io/spring/reference/7.0/web/webmvc/mvc-servlet/localeresolver.html): `LocaleResolver`, cookie/session resolvers, and `LocaleChangeInterceptor`.
- [HTML Standard — Number state and localization](https://html.spec.whatwg.org/multipage/input.html#number-state-(type=number)): differences between how browsers present numbers and the serialized numeric values submitted.

## Key Takeaways

Locale-based number formatting is the process of **parsing request strings into model numbers and printing numbers as user-friendly strings**. Spring Web Flow leverages Spring Conversion/Formatting; `@NumberFormat` and built-in number formatters handle most needs. To keep MVC and Web Flow forms consistent, share `ConversionService` configuration, use a stable `LocaleResolver`, and test both parse and print directions. Store money in `BigDecimal`, separate currency codes from UI locale, distinguish localized text inputs from HTML-normalized numeric inputs, and let the business layer govern precision, rounding, and transaction validity.
