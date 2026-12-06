# Custom Converters and Formatters in Spring Web Flow

## 1. Problem Statement and Learning Objectives

In **Spring Web Flow (SWF)**, multi-step web journeys are modeled with `state`, `event`, `transition`, and `subflow`. `view-state` screens can bind form data onto a model, validate inputs, and retain the model in `flowScope` across subsequent steps. However, browsers typically submit **character strings**, whereas the domain model uses `Integer`, `LocalDate`, enums, or custom types like `AirportCode` and `FlightDate`.

For example, a user enters airport code `han` and departure date `25/11/2026`. The model has two properties:

```java
private AirportCode origin;
private FlightDate departureDate;
```

Without configured conversions, the binder cannot know on its own that `"han"` should become `AirportCode("HAN")`, or which date format applies to the current language. The system also needs the **reverse direction**: from Java objects back to strings to re-render the form when validation fails or when the user navigates back to an earlier step.

This lesson belongs to the **Conversion and Formatting** chapter and focuses on implementing **custom Converters and Formatters** in Spring Web Flow using Spring's Conversion/Formatting infrastructure and wiring them properly to Web Flow.

After this lesson, you will be able to:

1. Distinguish the roles of `Converter<S, T>`, `Formatter<T>`, `Printer<T>`, `Parser<T>`, and `ConversionService`.
2. Write converters for value objects and `Locale`-aware formatters, verifying bidirectional parse/print behavior.
3. Configure a `FormattingConversionService` shared with Spring MVC, then **wrap it with** Spring Binding's `DefaultConversionService` for Web Flow.
4. Distinguish conversion errors, field-required errors, and Bean Validation errors in the postback lifecycle.
5. Understand the limitations of legacy `<binding converter="...">` attributes and plan a sensible migration.
6. Test units, integrations, multiple locales, form postbacks, and invalid-data scenarios.

## 2. Where Does Conversion Sit in the Postback Lifecycle?

Suppose a `flightSearch` flow pauses at `view-state id="enterFlight"` with `model="flightSearch"`. The UI has `<form:input path="origin" />` and `<form:input path="departureDate" />`.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant F as Spring Web Flow
    participant C as Conversion / Formatting
    participant M as flightSearch model
    participant V as Validator + View
    U->>B: Enter "han", "25/11/2026"
    B->>F: POST + _eventId_next + form fields
    F->>C: Look up converter / formatter by property type
    C->>M: AirportCode("HAN"), FlightDate(LocalDate)
    F->>V: Check required + validation
    alt Conversion or validation error
        V-->>B: Re-render form with field messages
    else Valid
        F->>F: transition next -> review
        F-->>B: Display review step
    end
    B->>F: Go back to entry screen
    F->>C: Print Java types to String
    C-->>B: "HAN", "25/11/2026"
```

Step by step:

- **Before binding:** Web Flow receives the request along with the event; the `model` attribute identifies the form object in scope.
- **During binding:** Web Flow locates property paths allowed to be modified. Request `String` data is converted to the matching Java type via the conversion service.
- **When parsing fails:** The binder records an error; transitions requiring successful binding normally do not fire and the form re-renders with messages so the user can fix the input.
- **When parsing succeeds:** The model receives the converted value. Configured validation checks the content, such as whether the date is in the future.
- **When rendering:** Model values must be formatted/printed into Strings for text fields according to the target locale and format.

Do not treat **conversion** and **validation** as the same task:

| Layer | Question | Example error |
|---|---|---|
| Binding/property | Is this field allowed to be assigned onto the model? | Request sends `admin=true` but binder does not allow `admin`. |
| Conversion/parsing | Can this text be converted into the target type? | `departureDate=tomorrow` does not match the format. |
| Required check | Was a required field sent with an appropriate value? | `origin=` or missing `origin`. |
| Validation | Does the converted value satisfy business rules? | Departure date is syntactically valid but lies in the past. |
| Transition/action | Is the event allowed to follow that branch? | Event `next` must not reach `review` when the form is invalid. |

`@NotNull`, `@Future`, or custom validators cannot replace a parser for dates or value objects. Conversely, a parser accepting `25/11/2020` does not mean that date is eligible for ticket booking.

## 3. Choosing Converter or Formatter?

Both mechanisms live in **Spring Type Conversion and Formatting**, but they solve different problems.

| API | Package | Input/output | When to use |
|---|---|---|---|
| `Converter<S, T>` | `org.springframework.core.convert.converter` | One source object → one target object | Rule-based type conversion: String → AirportCode, String → custom enum, Entity ID → value object. |
| `ConverterFactory<S, R>` | Same package | Factory providing converters for a family of target types | Shared logic applying to multiple subtypes of a base type. |
| `GenericConverter` | `org.springframework.core.convert.converter` | Multiple type pairs, with type descriptors | Generic types, collections, or complex conversion rules. |
| `Printer<T>` | `org.springframework.format` | T + Locale → String | Displaying an object according to locale. |
| `Parser<T>` | `org.springframework.format` | String + Locale → T | Reading form input according to locale. |
| `Formatter<T>` | `org.springframework.format` | Combines Printer and Parser | Forms with both display and input directions, especially dates, numbers, currency, or custom presentations. |

### When to Choose Which?

- **Converter** fits when the representation is locale-independent and well-defined. For example, airport code `HAN` is always `HAN`, regardless of whether the browser uses Vietnamese or English.
- **Formatter** fits when **the display string can vary by `Locale`**, or when both parse and print directions for a type should be managed together. For instance, date `25/11/2026` in a Vietnamese UI and `2026-11-25` in ISO format for another UI.
- With `Converter<String, AirportCode>`, if a form also needs to render an `AirportCode` back to a string, provide a **reverse converter** or use a formatter instead. A single converter by default describes only **one direction**.
- For standard fields like `LocalDate` or `BigDecimal`, consider `@DateTimeFormat`/`@NumberFormat` or built-in formatters before writing new code. A custom formatter registered for an **entire type** can affect many screens.

A `Formatter<T>` is also normally registered into `FormattingConversionService` so the application can use it within the conversion pipeline; developers do not call `parse()`/`print()` manually on every postback.

## 4. Designing the Model and Value Objects for a Flight Booking Example

Suppose the model holds an origin airport code and departure date. Rather than leaving both as Strings, we use two value objects to centralize type rules.

### 4.1. The `AirportCode` Type

```java
package com.example.flight;

import java.io.Serializable;

public record AirportCode(String value) implements Serializable {
    public AirportCode {
        if (value == null || !value.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Airport code must be exactly three A-Z letters");
        }
    }
}
```

- Using a record keeps the object immutable; in Spring Web Flow 3.x/4.x, Java 17+ is an appropriate baseline for this example.
- Pattern `[A-Z]{3}` checks **syntax** only. Code `ZZZ` matches the regex but is not a bookable airport. Checking existence and permissions belongs in a service/validator.
- If flow executions are stored in sessions/snapshots, keep objects lightweight and serializable, avoiding heavy resources.

### 4.2. The `FlightDate` Type

```java
package com.example.flight;

import java.io.Serializable;
import java.time.LocalDate;
import java.util.Objects;

public record FlightDate(LocalDate value) implements Serializable {
    public FlightDate {
        Objects.requireNonNull(value, "Departure date must not be null");
    }
}
```

We use `LocalDate` because the domain concept is a **calendar date**, not an instant with a timezone. If business logic requires takeoff times, timezones, or instants, pick another Java type such as `ZonedDateTime`/`Instant` and specify the timezone explicitly rather than mixing concepts.

### 4.3. Java Bean for Binding

```java
package com.example.flight;

import java.io.Serializable;
import jakarta.validation.constraints.NotNull;

public class FlightSearchForm implements Serializable {
    private static final long serialVersionUID = 1L;

    @NotNull
    private AirportCode origin;

    @NotNull
    private FlightDate departureDate;

    public AirportCode getOrigin() {
        return origin;
    }

    public void setOrigin(AirportCode origin) {
        this.origin = origin;
    }

    public FlightDate getDepartureDate() {
        return departureDate;
    }

    public void setDepartureDate(FlightDate departureDate) {
        this.departureDate = departureDate;
    }
}
```

This sample code assumes Spring Web Flow 3.x/4.x and Jakarta Bean Validation. For `@NotNull` to be enforced, the flow must be properly wired to a validator; placing annotations on the model alone does not guarantee every setup invokes validation automatically.

## 5. Creating Custom Converters for Airport Codes

### 5.1. Converter from HTTP String to Object

```java
package com.example.flight;

import java.util.Locale;
import org.springframework.core.convert.converter.Converter;

public final class StringToAirportCodeConverter
        implements Converter<String, AirportCode> {

    @Override
    public AirportCode convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }
        String normalized = source.trim().toUpperCase(Locale.ROOT);
        return new AirportCode(normalized);
    }
}
```

How to read this:

1. `source` is the value submitted by the browser, such as `han` or ` HAN `.
2. `trim()` removes surrounding whitespace; `toUpperCase(Locale.ROOT)` normalizes technical codes consistently regardless of user locale.
3. `new AirportCode(normalized)` enforces three letters. Otherwise, `IllegalArgumentException` is wrapped by the conversion/binding layer into an appropriate type conversion error.
4. Returning `null` on blank input lets the required/validation layer handle missing values. This is **this example's policy**; another system might choose to reject empty strings inside the converter itself.

Do not query the database inside a converter just to verify whether a code is valid in business terms. Converters should be simple, pure, cache-friendly, and free of side effects. If a code is used to access protected resources, services/validators must check authorization before executing the operation.

### 5.2. Converter from Object Back to String

```java
package com.example.flight;

import org.springframework.core.convert.converter.Converter;

public final class AirportCodeToStringConverter
        implements Converter<AirportCode, String> {

    @Override
    public String convert(AirportCode source) {
        return source == null ? "" : source.value();
    }
}
```

This converter is important when a view needs to render `AirportCode("HAN")` back as `"HAN"`. Without the output direction, the application might render an unintended `toString()` output or fail to find a conversion path.

### 5.3. Converter Design Guidelines

- For identifiers, normalize in one place with tests; do not let controller A accept `han` while flow B only accepts `HAN`.
- If a converter is registered application-wide, define its input contract clearly. Never silently "repair" invalid data into something else (e.g., truncating a four-letter code to three letters), as that hides user mistakes.
- Do not inject security context or request-scoped stateful services into singleton converters without clear design justification.
- Input can be crafted by users, so avoid expensive regexes, unbounded numbers, unrestricted parsing, and error messages leaking internals.
- Only keep a `Converter` when the conversion rule is **locale-independent**; if user input/display varies by language, use a `Formatter`.

## 6. Creating a Custom Locale-Aware Formatter

### 6.1. Why Does Formatter Differ from Converter?

A form may display the departure date as `25/11/2026` in a Vietnamese UI, yet use `2026-11-25` in another interface. For the exact same `FlightDate(LocalDate.of(2026, 11, 25))`, **two strings can differ** based on `Locale`; with a standard `Converter` `convert(String)` API, we have no `Locale` parameter.

`Formatter<T>` provides two methods:

```java
String print(T object, Locale locale);
T parse(String text, Locale locale) throws ParseException;
```

- `print` handles model → String during rendering.
- `parse` handles String → model during postback.
- `Locale` represents the language/region supplied by the web infrastructure during formatting; never read a mutable static variable to determine the locale.

### 6.2. Illustrative Formatter for `FlightDate`

To make verification clear, the example intentionally defines two formats: Vietnamese locale uses `dd/MM/yyyy`, while other locales use ISO `yyyy-MM-dd`. This is an **illustrative application convention**, not a rule that all non-Vietnamese locales must use ISO.

```java
package com.example.flight;

import java.text.ParseException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;
import org.springframework.format.Formatter;

public final class FlightDateFormatter implements Formatter<FlightDate> {

    @Override
    public String print(FlightDate object, Locale locale) {
        return dateFormatter(locale).format(object.value());
    }

    @Override
    public FlightDate parse(String text, Locale locale) throws ParseException {
        if (text == null || text.isBlank()) {
            return null;
        }
        try {
            LocalDate date = LocalDate.parse(text.trim(), dateFormatter(locale));
            return new FlightDate(date);
        } catch (DateTimeParseException ex) {
            ParseException parseException = new ParseException(
                "Invalid date or wrong format",
                Math.max(0, ex.getErrorIndex())
            );
            parseException.initCause(ex);
            throw parseException;
        }
    }

    private DateTimeFormatter dateFormatter(Locale locale) {
        String pattern = "vi".equals(locale.getLanguage())
                ? "dd/MM/uuuu"
                : "uuuu-MM-dd";

        return DateTimeFormatter.ofPattern(pattern, locale)
                .withResolverStyle(ResolverStyle.STRICT);
    }
}
```

**Design choices explained:**

- `DateTimeFormatter` is immutable and thread-safe, suitable for a singleton formatter shared across requests.
- `uuuu` denotes the ISO calendar year, fitting strict resolution; using `yyyy` in a strict pattern may require an era field. User-facing labels can still say `dd/MM/yyyy`.
- `ResolverStyle.STRICT` rejects impossible calendar dates like `31/02/2026`.
- Parse failures are translated into `ParseException` with a cause, allowing the binding layer to recognize formatting mistakes without confusing them with business errors.
- `Locale.ROOT` was used for airport codes because they are technical codes; the date formatter takes `locale` because display policies vary by language.
- `parse("")` returns `null` per this example's policy; whether the field is required is decided by the binder/validator.

This date formatter uses only `LocalDate`, so it **does not perform timezone conversions**. If the model truly stores instants like `Instant`, determine the user's timezone before printing/parsing and handle DST transitions if applicable.

### 6.3. Be Careful with Fixed-Format HTML Inputs

HTML `<input type="date">` submits dates in ISO format `yyyy-MM-dd`, regardless of how the browser renders the date locally. Therefore, our example formatter using `dd/MM/uuuu` for Vietnamese is **unsuitable if bound directly** to `type="date"` without adjusting the parse contract.

For HTML date/time inputs, stick to the browser's canonical format, e.g., `@DateTimeFormat(iso = DateTimeFormat.ISO.DATE)` on a `LocalDate` field or a custom formatter expecting ISO at submission time. The formatter illustrated here targets **text fields** accepting localized formats.

This is a frequent real-world cause of “the date looks right on screen, but the server rejects the format”: the display format the developer assumes the browser sends differs from the actual value in the request payload.

## 7. Registering Converters and Formatters in Spring

### 7.1. Spring Framework's `FormattingConversionService`

Spring provides `org.springframework.core.convert.ConversionService` and `FormatterRegistry`. An implementation such as `DefaultFormattingConversionService` or a bean created via `FormattingConversionServiceFactoryBean` can register shared `Converter` and `Formatter` instances.

Plain Java example for testing:

```java
import org.springframework.format.support.DefaultFormattingConversionService;

DefaultFormattingConversionService applicationConversionService =
        new DefaultFormattingConversionService();

applicationConversionService.addConverter(
        new StringToAirportCodeConverter());
applicationConversionService.addConverter(
        new AirportCodeToStringConverter());
applicationConversionService.addFormatterForFieldType(
        FlightDate.class, new FlightDateFormatter());
```

Calling `addFormatterForFieldType(FlightDate.class, ...)` applies the formatter to properties of type `FlightDate` in this conversion service. For converters, Spring selects matching source/target pairs.

Registration can be done via `FormattingConversionServiceFactoryBean` in XML, or via `FormatterRegistry`/`FormatterRegistrar` in Java configuration. Most importantly, **apply the same registration logic to the exact conversion services that MVC and Web Flow actually use**.

### 7.2. Web Flow's Key Detail: Two ConversionService Interfaces

Be sure to distinguish:

```text
org.springframework.core.convert.ConversionService
    ↳ Spring Framework's ConversionService
    ↳ FormatterRegistry / FormattingConversionService registers Formatters

org.springframework.binding.convert.ConversionService
    ↳ Spring Binding / Web Flow's ConversionService
    ↳ org.springframework.binding.convert.service.DefaultConversionService
         ↳ can take a Spring ConversionService as its delegate
```

The `conversion-service` attribute on **Web Flow's `flow-builder-services`** expects an abstraction from **Spring Binding**. Hence creating a `FormattingConversionServiceFactoryBean` and pointing `<webflow:flow-builder-services conversion-service="...">` **directly** to it is a type configuration error in the versions covered in this lesson.

The pattern documented in the reference guide is:

1. Register converters/formatters into **Spring's `FormattingConversionService`**.
2. Create **Web Flow's `DefaultConversionService`** with the Spring conversion service as its delegate.
3. Pass **Web Flow's `DefaultConversionService`** into `flow-builder-services`.
4. Attach `flow-builder-services` to the `flow-registry` building the flows that need those converters/formatters.
5. If other Spring MVC controllers are used, configure `mvc:annotation-driven` with the same Spring conversion service.

**This is the central takeaway of the lesson.** The two `ConversionService` names look nearly identical yet differ in interface and purpose. A bean merely “named `conversionService`” does not prove the application is wired to the right subsystem.

### 7.3. Spring XML: Sharing One Spring FormattingConversionService Across MVC and Web Flow

The XML snippet below is a **Spring application context configuration fragment**. A complete file must declare `beans`, `mvc`, `webflow` namespaces and `xsi:schemaLocation` matching your chosen versions.

```xml
<!-- 1) Spring Framework conversion + formatting -->
<bean id="applicationConversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="converters">
        <set>
            <bean class="com.example.flight.StringToAirportCodeConverter" />
            <bean class="com.example.flight.AirportCodeToStringConverter" />
        </set>
    </property>
    <property name="formatters">
        <set>
            <bean class="com.example.flight.FlightDateFormatter" />
        </set>
    </property>
</bean>

<!-- 2) Spring MVC uses the same converters/formatters -->
<mvc:annotation-driven conversion-service="applicationConversionService" />

<!-- 3) Spring Binding adapter: DO NOT point the Spring bean directly into Web Flow -->
<bean id="webFlowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<!-- 4) FlowBuilderServices accepts the Web Flow adapter -->
<webflow:flow-builder-services id="flowBuilderServices"
                               conversion-service="webFlowConversionService" />

<!-- 5) Registry uses this exact builder services bean -->
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
        id="flight-search"
        path="/WEB-INF/flows/flight-search/flight-search.xml" />
</webflow:flow-registry>
```

**Two common mistakes:**

- Configuring only `<mvc:annotation-driven conversion-service="applicationConversionService" />` and assuming Web Flow automatically uses the same bean. Per the SWF reference, Web Flow creates its own default conversion service; it must be explicitly bridged through the adapter above.
- Defining a new `webFlowConversionService` while `flowRegistry` is actually built using a different `flowBuilderServices`. The converter fails to run due to wiring, not because of `parse()` logic.

If Spring MVC configuration lives in a `DispatcherServlet` **child WebApplicationContext** while the flow registry is created in the **root ApplicationContext**, verify bean visibility. The root context generally cannot see beans declared only in a child context. Place the conversion service where both the registry and MVC can access it, or share registration logic across properly configured beans.

### 7.4. Java Configuration: Same Principle, Different Bean Creation

In Spring Java config, you can create the Spring conversion service using `DefaultFormattingConversionService`:

```java
@Bean("applicationConversionService")
public DefaultFormattingConversionService applicationConversionService() {
    DefaultFormattingConversionService service =
            new DefaultFormattingConversionService();

    service.addConverter(new StringToAirportCodeConverter());
    service.addConverter(new AirportCodeToStringConverter());
    service.addFormatterForFieldType(
            FlightDate.class, new FlightDateFormatter());

    return service;
}

@Bean("webFlowConversionService")
public org.springframework.binding.convert.ConversionService
webFlowConversionService(
        @Qualifier("applicationConversionService")
        org.springframework.core.convert.ConversionService springConversionService) {
    return new org.springframework.binding.convert.service.DefaultConversionService(
            springConversionService);
}
```

This is a **method fragment inside a `@Configuration` class**, requiring imports for `@Bean`, `@Qualifier`, and the relevant Spring types. You can import `org.springframework.binding.convert.service.DefaultConversionService` to use the shorter class name; just distinguish it from Spring Framework's `org.springframework.format.support.DefaultFormattingConversionService`.

For Spring Web Flow's builders, connect `webFlowConversionService` to `FlowBuilderServices`, and connect `FlowBuilderServices` to `FlowDefinitionRegistry`. Exact API calls depend on whether the project uses `AbstractFlowConfiguration`, custom builders, or XML config. Conceptual example per the reference:

```java
@Bean
public FlowBuilderServices flowBuilderServices(
        org.springframework.binding.convert.ConversionService webFlowConversionService) {
    return getFlowBuilderServicesBuilder()
            .setConversionService(webFlowConversionService)
            .build();
}
```

The `getFlowBuilderServicesBuilder()` call assumes the configuration class uses SWF's builder support, such as extending `AbstractFlowConfiguration`. When multiple `FlowDefinitionRegistry` beans exist, wire the right builder services to the registry serving flows with forms. Never define a new bean with no consumer.

### 7.5. When to Use `WebMvcConfigurer.addFormatters`?

In modern Spring MVC applications, `WebMvcConfigurer.addFormatters(FormatterRegistry)` is the standard way to register formatters for **MVC**. However, that callback **does not automatically prove** Web Flow is using the exact same conversion service.

If you intend to share rules between MVC and Web Flow:

- Identify the actual Spring `ConversionService` instance used by MVC.
- Reuse that exact instance (or the same explicitly configured registration logic) to build Web Flow's `DefaultConversionService`.
- Verify conversion behavior in a flow test, not just controller tests.

## 8. Practical Flow XML and Form

### 8.1. Flow Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterFlight">

    <var name="flightSearch" class="com.example.flight.FlightSearchForm" />

    <view-state id="enterFlight"
                view="flight/enterFlight"
                model="flightSearch">
        <binder>
            <binding property="origin" required="true" />
            <binding property="departureDate" required="true" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="flight/review">
        <transition on="back" to="enterFlight" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Key things to note:

- `model="flightSearch"` points to the Java bean instantiated via `<var>` and kept in `flowScope` so the review screen can read it.
- `<binder>` acts as an allowlist for the two properties permitted to bind on this screen; converters/formatters are resolved by **property type** via the wired conversion service.
- `required="true"` checks for required values during binding; `@NotNull` requires a properly wired validator to enforce all constraints.
- `transition on="next"` performs binding/validation by default when configured before changing states.
- `bind="false"` on `cancel` allows leaving the form without conversion/validation errors blocking navigation.
- `review` does not need to bind new form values; it renders the existing typed model and exposes a `back` event for editing.

Note: `confirm -> completed` illustrates navigation only. In a real booking application, confirmation logic must verify prices/availability/permissions, guard against duplicate submissions, and persist data within an appropriately transacted service.

### 8.2. JSP View with Spring MVC Form Tags

Assuming the app integrates Spring MVC, has a view resolver pointing to templates, and exposes `flowExecutionUrl` in the view context:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           modelAttribute="flightSearch"
           action="${flowExecutionUrl}">

    <label for="origin">Origin airport (3 letters)</label>
    <form:input path="origin" id="origin" />
    <form:errors path="origin" cssClass="error" />

    <label for="departureDate">Departure date</label>
    <form:input path="departureDate" id="departureDate" type="text" />
    <form:errors path="departureDate" cssClass="error" />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel" formnovalidate>Cancel</button>
</form:form>
```

With a Vietnamese locale, the sample formatter renders dates as `dd/MM/yyyy`; with other locales, as ISO. Input `type="text"` is chosen intentionally because the app controls the string format. If switched to `type="date"`, the formatter must be updated to follow the ISO contract submitted by browsers.

A production form should also include a CSRF token when application security requires it, configured `FlowHandlerMapping`/`FlowHandlerAdapter`, and an explicit locale resolution mechanism.

### 8.3. Expected Outcome of a Postback

```text
HTTP POST (locale=vi-VN)
    _eventId_next=
    origin=han
    departureDate=25/11/2026

Spring ConversionService
    "han"        -> AirportCode("HAN")
    "25/11/2026" -> FlightDate(LocalDate(2026, 11, 25))

flowScope.flightSearch
    origin        = AirportCode("HAN")
    departureDate = FlightDate(2026-11-25)

Next event
    bind OK -> validate OK -> review
```

If the user submits `origin=HAN1` or `departureDate=31/02/2026`, the parser/converter rejects it and the view displays errors; never reset `flightSearch` to a brand-new object on every `on-render`, or the user's entered input will be lost.

## 9. Testing Converters and Formatters Standalone

### 9.1. Airport Code Converter Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class AirportCodeConverterTest {
    private final StringToAirportCodeConverter toCode =
            new StringToAirportCodeConverter();
    private final AirportCodeToStringConverter toText =
            new AirportCodeToStringConverter();

    @Test
    void normalizeAndRoundTrip() {
        AirportCode code = toCode.convert(" han ");
        assertEquals(new AirportCode("HAN"), code);
        assertEquals("HAN", toText.convert(code));
    }

    @Test
    void rejectsInvalidCode() {
        assertThrows(IllegalArgumentException.class,
                () -> toCode.convert("HANOI"));
    }

    @Test
    void blankValueIsMissing() {
        assertNull(toCode.convert(" "));
    }
}
```

This test suite verifies **converter-specific logic**. It does not prove Spring selects the converter inside a flow; conversion registry tests and web/flow tests in the next sections are still needed.

### 9.2. Formatter Tests with Two Locales

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.LocalDate;
import java.text.ParseException;
import java.util.Locale;
import org.junit.jupiter.api.Test;

class FlightDateFormatterTest {
    private final FlightDateFormatter formatter = new FlightDateFormatter();

    @Test
    void vietnameseRoundTrip() throws ParseException {
        Locale vi = Locale.forLanguageTag("vi-VN");
        FlightDate date = new FlightDate(LocalDate.of(2026, 11, 25));

        assertEquals("25/11/2026", formatter.print(date, vi));
        assertEquals(date, formatter.parse("25/11/2026", vi));
    }

    @Test
    void otherLocaleUsesIsoFormat() throws ParseException {
        FlightDate date = new FlightDate(LocalDate.of(2026, 11, 25));

        assertEquals("2026-11-25", formatter.print(date, Locale.US));
        assertEquals(date, formatter.parse("2026-11-25", Locale.US));
    }

    @Test
    void rejectsInvalidCalendarDate() {
        Locale vi = Locale.forLanguageTag("vi-VN");

        assertThrows(ParseException.class,
                () -> formatter.parse("31/02/2026", vi));
    }
}
```

Multi-locale testing is mandatory because `Formatter` accepts a `Locale` argument. Testing only Vietnamese could miss bugs in the ISO fallback or missing-locale cases. For currency formatters, also test separators, currency symbols, `BigDecimal` precision, and rounding policies.

### 9.3. Testing the Real Spring ConversionService

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.LocalDate;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.context.i18n.LocaleContextHolder;
import org.springframework.format.support.DefaultFormattingConversionService;

class FlightConversionRegistrationTest {

    @Test
    void registryConvertsBothDirections() {
        var service = new DefaultFormattingConversionService();
        service.addConverter(new StringToAirportCodeConverter());
        service.addConverter(new AirportCodeToStringConverter());
        service.addFormatterForFieldType(
                FlightDate.class, new FlightDateFormatter());

        LocaleContextHolder.setLocale(Locale.forLanguageTag("vi-VN"));
        try {
            assertEquals(new AirportCode("HAN"),
                    service.convert("han", AirportCode.class));
            assertEquals("HAN",
                    service.convert(new AirportCode("HAN"), String.class));

            FlightDate date =
                    new FlightDate(LocalDate.of(2026, 11, 25));
            assertEquals(date,
                    service.convert("25/11/2026", FlightDate.class));
            assertEquals("25/11/2026",
                    service.convert(date, String.class));
        } finally {
            LocaleContextHolder.resetLocaleContext();
        }
    }
}
```

This tests **Spring Framework's `FormattingConversionService`**, not all of SWF. It confirms registration, target types, and locale behavior. Always reset `LocaleContextHolder` after calling `setLocale(...)` so other tests running on the same thread are not polluted.

### 9.4. Testing Web Flow's Adapter

With the same Spring conversion service:

```java
import org.springframework.binding.convert.service.DefaultConversionService;
import org.springframework.format.support.DefaultFormattingConversionService;

DefaultFormattingConversionService springService =
        new DefaultFormattingConversionService();
springService.addConverter(new StringToAirportCodeConverter());
springService.addConverter(new AirportCodeToStringConverter());
springService.addFormatterForFieldType(
        FlightDate.class, new FlightDateFormatter());

DefaultConversionService webFlowService =
        new DefaultConversionService(springService);

// A minimal conversion through Web Flow's abstraction:
AirportCode code = (AirportCode) webFlowService.executeConversion(
        "han", AirportCode.class);
```

The expectation is `code.value()` equals `"HAN"`. Depending on version and configuration, the API may offer several overloads; this example uses Spring Binding's `executeConversion(Object, Class<?>)`. Run this test against **the exact JARs used by your project**.

Next, verify that `FlowBuilderServices` in the application context actually references `webFlowConversionService`, and that `flowRegistry` uses that builder. Merely creating the adapter in a unit test without wiring it into the flow leaves real postbacks failing with conversion errors.

## 10. Web Flow Integration Tests and Invalid Data Scenarios

A meaningful flow/web test should launch the flow, obtain a real execution URL, send a POST with session state, and inspect the model, active state, and validation errors.

| Case | Request / action | Expected result |
|---|---|---|
| C01 | `origin=han` | Becomes `AirportCode("HAN")`. |
| C02 | `origin= HAN ` | Trims whitespace, normalizes to `HAN`. |
| C03 | `origin=HANOI` | Conversion error; stays on entry screen. |
| C04 | `departureDate=25/11/2026`, locale vi-VN | Becomes `FlightDate(2026-11-25)`. |
| C05 | `departureDate=2026-11-25`, locale vi-VN | Per sample formatter, format error, does not advance to review. |
| C06 | `departureDate=31/02/2026`, locale vi-VN | Parse error for non-existent date. |
| C07 | `departureDate=25/11/2020`, locale vi-VN | Parses successfully; future-date business validation rejects if configured. |
| C08 | `origin=` or blank field | Required/Bean Validation error if configured; does not change state. |
| C09 | Submit extra `role=ADMIN` | Property outside `<binder>` is not bound. |
| C10 | `cancel` event with invalid date | Still transitions to `cancelled` because `bind="false"`. |
| C11 | Enter `review` then `back` | Re-renders `HAN` and date in proper locale; `flowScope` preserves typed objects. |
| C12 | Two sessions with different locales | Formatter applies each request's locale without leaking shared state. |

Add an end-to-end test where the user submits a valid form, goes to review, navigates back to edit the date, and continues. That proves **Converter/Formatter, binding, scope, and transitions** work together; standalone `convert()` unit tests are not enough.

### 10.1. Recognizing Conversion Errors

When parsing fails:

- The framework may record field errors such as `typeMismatch` or other message codes depending on binder/version/validator.
- With Spring JSP form tags, `<form:errors path="departureDate" />` renders errors next to the field when the view is properly integrated.
- Never assume the model setter received the invalid value; the typed property may keep its old value or `null`.
- On re-render, verify that **the user's recently typed raw input** is preserved via the binding error context rather than only reading the typed object's getter.
- Never expose stack traces to users; server logs should capture enough cause and context for diagnostics.

Sample error classification table:

| Symptom | Layer to inspect | Possible cause |
|---|---|---|
| `ConverterNotFoundException` or `ConverterNotFound` | Registration / target type | Type pair not registered, or flow uses a different conversion service. |
| `ConversionFailedException` | Converter/formatter | Input fails pattern, invalid enum, or out-of-range value. |
| Form displays `AirportCode[value=HAN]` | Print direction / reverse converter | Only String → AirportCode exists; missing AirportCode → String. |
| Date displays in unexpected format | Locale resolution / formatter registration | MVC and Web Flow use two different services, wrong locale, or default formatter overrides it. |
| Validation does not run | Validator / flow transition | Bean Validation not integrated, or event uses `validate="false"`. |
| Cancel button blocked on invalid input | Binding policy | Cancel transition missing `bind="false"` on a view-state with a model. |
| Unit tests pass but web postback fails | Wiring/JSF/MVC integration | Test did not load the actual flow registry, handlers, or views. |

## 11. Formatters for Dates, Numbers, and Money: Business Considerations

### 11.1. Dates and Times

- `LocalDate` represents a calendar date without a timezone; fits birth dates and calendar booking dates.
- `Instant` represents an absolute point in time; printing it for users requires knowing their `ZoneId`.
- `LocalDateTime` contains no timezone and is insufficient to identify a unique instant across regions.
- `DateTimeFormatter` is immutable and thread-safe. Avoid sharing mutable `SimpleDateFormat` instances across requests without synchronization.
- When using `@DateTimeFormat(iso = DateTimeFormat.ISO.DATE)` on `LocalDate`, verify the annotation formatter is registered on the active conversion service. Annotation-based and global formatters can take different precedence depending on context; test on your real Spring version.

### 11.2. Numbers and Currency

- Rendered numeric strings can be `1,234.50` or `1.234,50` depending on locale.
- For money, use `BigDecimal` whenever decimal precision matters; never use `double` and expect exact arithmetic.
- Locale determines symbols and separators, yet **does not determine the business currency**. Users in the same locale might pay in USD, VND, or EUR; include an explicit currency code in the model.
- A formatter must never decide final prices or exchange rates; business services must verify amounts and financial details.
- With `@NumberFormat`, check patterns/styles and locales; do not apply a grouping-separator pattern to values submitted by HTML `<input type="number">`, which expects canonical formatting.
- For very large integers, bound input length to prevent excessive CPU usage during parsing and formatting.

### 11.3. Keep Formatting Separate from Business Logic

Converters and formatters should only convert types—never write to databases, send emails, or update booking states. If conversion needs service access (e.g., ID → entity), carefully weigh lookup cost, authorization, transactions, caching, and "not found" errors. Many applications prefer **binding IDs/value objects and invoking services in actions** after validation to minimize side effects and enforce authorization cleanly.

## 12. Legacy Named Converters and Migration

In documentation from older Spring Web Flow lines, you may see:

```xml
<view-state id="enterBookingDetails" model="booking">
    <binder>
        <binding property="checkinDate"
                 converter="shortDate"
                 required="true" />
    </binder>
</view-state>
```

This **named converter** mechanism uses a converter ID inside `<binding>`, belonging to the legacy **Spring Binding ConversionService**. SWF 3.x/4.x docs still explain it for background and migration, explicitly marking it as **deprecated** and recommending Spring type conversion/formatting instead.

Specifically:

- `<binding converter="shortDate">` is **not** a way to reference a Spring Framework `Formatter` bean name from the newer `ConversionService`.
- Named converters in Spring Binding are not automatically converted into `org.springframework.core.convert.ConversionService` converters.
- Converters implementing `org.springframework.binding.convert.converters.Converter` can be adapted along certain paths, but named converters have specialized handling. When upgrading, check bytecode/APIs and your exact Web Flow version.
- Do not copy `addConverter("shortDate", ...)` from older books into a modern Spring service and treat it as equivalent to `FormatterRegistry.addFormatterForFieldType(...)`.
- For specific date types, prefer `@DateTimeFormat` or a properly registered `Formatter<LocalDate>` / `Formatter<ValueObject>`; for technical code value objects, prefer `Converter<String, T>` and its reverse direction.

A migration strategy:

1. Inventory every named converter referenced across all `view-state` definitions.
2. Identify the **model type** and **format** of each binding, including locale and display direction.
3. Implement equivalent Spring converters/formatters without arbitrarily changing legacy data rules.
4. Register them in `FormattingConversionService`, wrap in the Web Flow adapter, and wire `flowBuilderServices`.
5. Run regression tests with identical valid/invalid input sets, multiple locales, and back/refresh flows.
6. Remove the legacy converter configuration only after live flows pass verification.

**Note when using JSF:** in Spring Faces/JSF integrations, the `Faces lifecycle` has its own conversion/validation and JSF `Converter`s (under `jakarta.faces.convert` in the Jakarta generation). Never assume Spring MVC formatter configurations automatically apply to `h:inputText` or PrimeFaces components. Distinguish conversion inside the **JSF component tree** from conversion in **Web Flow action/model binding**.

## 13. Safe Practices When Writing Converters and Formatters

### 13.1. Do Not Turn Converters into Authorization Checks

Suppose the browser sends `accountId=123`. A `String → Account` converter querying the database directly can create a false impression that “because the account exists, it is valid.” In reality:

- Clients can tamper with IDs.
- An account's existence does not mean the current user may access it.
- Every bind triggers database queries, creating unnecessary N+1/latency overhead.
- On error, the UI struggles to separate invalid parse format from access denied.

It is usually safer and cleaner to bind syntactically valid IDs/value objects, then have a service enforce authorization/ownership before loading the account or executing a transaction.

### 13.2. Be Careful with Global Formatters

A `Formatter<LocalDate>` registered application-wide affects **every `LocalDate` field** using that conversion service unless overridden by field-level/annotation rules. If only one field uses `dd/MM/yyyy`, consider:

- `@DateTimeFormat(pattern = "dd/MM/yyyy")` on that specific field.
- A dedicated value object like `FlightDate` with `Formatter<FlightDate>` as shown in this lesson.
- A custom annotation formatter using `AnnotationFormatterFactory` if several fields need specialized formatting without changing Java types.

Keep conversion rules consistent across forms, REST APIs, and batch imports, or intentionally isolate conversion services by context to avoid breaking unrelated endpoints.

### 13.3. Conversion and Validation Are Two Separate Barriers

- **Conversion:** can the string become the required type?
- **Validation:** does the typed value satisfy business rules, ranges, and access requirements?
- **Binder allowlist:** which properties is the client permitted to update?
- **Security/CSRF:** is the request genuinely from an authorized valid session?
- **Service transactions/idempotency:** are writes accurate, consistent, and protected from duplicate submission?

A converter returning a syntactically valid object cannot guarantee any of the remaining layers.

## 14. Hands-On Exercise

### Assignment

Design a consultation scheduling flow with the model:

```java
class ConsultationForm {
    private ConsultantCode consultantCode;
    private ConsultationDate consultationDate;
    private BigDecimal estimatedBudget;
    // getters, setters
}
```

Requirements:

1. Create an immutable `ConsultantCode` with syntax `CT-1234`, case-insensitive on request input. Write `Converter<String, ConsultantCode>` and `Converter<ConsultantCode, String>`.
2. Create `ConsultationDate` wrapping `LocalDate`. Write a `Formatter<ConsultationDate>` supporting two locales: `vi-VN` accepts `dd/MM/yyyy`, and another locale accepts `yyyy-MM-dd`.
3. Initialize a Spring `FormattingConversionService` containing the converters and formatter; write tests proving round-trip `String → object → String`.
4. Create Web Flow's `DefaultConversionService` delegating to the Spring conversion service; wire it to `flow-builder-services` and the registry.
5. Create `view-state id="enterConsultation" model="consultationForm"` with a `<binder>` allowing only the three fields, a `next` event, and `cancel` with `bind="false"`.
6. Write JSP `<form:input>` fields for all three properties, with `<form:errors>` and a `_eventId_next` submit button.
7. Submit an invalid consultant code, a non-existent date, a negative budget, and an unexpected parameter `approved=true` to verify conversion, validation, and binder allowlisting.
8. Navigate from entry to review and back; verify Strings print in the right locale and the typed model remains intact.

### Self-Check Questions

- Why does `Converter<S, T>` represent only one direction, whereas `Formatter<T>` includes both parse and print?
- Why does Web Flow need `org.springframework.binding.convert.ConversionService` even though Spring already provides `org.springframework.core.convert.ConversionService`?
- Why might a converter configured in Spring MVC work for controllers yet fail inside a flow?
- When should you avoid registering `Formatter<LocalDate>` globally for all fields?
- Why does returning `null` from a parser on blank input not replace required/validation checks?
- Why is `<binding converter="custom">` from older documentation not equivalent to a modern Spring `Converter` bean?
- What is the difference between `type="date"` and `type="text"` regarding the format submitted by browsers?

A complete solution must include evidence from **unit tests + conversion registry tests + flow/web postback tests**. Testing the converter class in isolation does not prove the real application context wired the conversion service properly.

## 15. Implementation Checklist and Takeaways

| Check | Expected status |
|---|---|
| Model uses explicit types instead of leaving everything as String | DTO/value objects have proper constructors and getters/setters |
| Converter works in one direction and reverse converter exists when rendering is needed | Tested String → T and T → String |
| Formatter defines an explicit locale policy | Tested print/parse in at least two locales and on invalid inputs |
| Registered in Spring FormattingConversionService | Conversion service test verifies target type pairs |
| Web Flow DefaultConversionService delegates to the Spring service | Verified wiring in Spring context |
| FlowRegistry uses that FlowBuilderServices bean | Tested real flow XML, not only unit tests |
| Binder allows only intended fields | Tested extra parameters cannot alter model |
| Conversion errors render next to fields | Tested invalid text and preservation of user input |
| Validation runs after conversion | Tested past dates and invalid business values |
| UI and browser submit consistent formats | Checked `type="text"`/`type="date"` |
| Spring MVC and JSF use their respective conversion layers | Have integration tests per view stack |
| Back/cancel/locale/session tests pass | No lost flow/model or blocked Cancel due to conversion |

**Main takeaway:** Custom conversion in Spring Web Flow requires three clear layers: **Java `Converter/Formatter` → Spring `FormattingConversionService` → Web Flow `DefaultConversionService`**. When adding Spring MVC, supply the same Spring conversion service to MVC and attach it to the `FlowBuilderServices` used by your flow registry. Use `Formatter` when strings depend on locale; use `Converter` for stable rule-based type mappings. Verifying both directions alongside real postback tests prevents forms that render properly yet bind incorrectly or lose data on back navigation.

## 16. References

1. [Spring Web Flow 3.0.x Reference Guide — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_performing_type_conversion) — conversion/formatting, bridging Web Flow's service with Spring MVC, legacy named converters.
2. [Spring Web Flow 4.0.x Reference Guide — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/#_performing_type_conversion) — conversion concepts and configuration in the SWF 4 line.
3. [Spring Web Flow 3.0.1 Javadoc — DefaultConversionService](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/convert/service/DefaultConversionService.html) — constructor accepting a Spring ConversionService as delegate.
4. [Spring Web Flow Current Javadoc — DefaultConversionService](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/binding/convert/service/DefaultConversionService.html) — Spring Binding conversion abstraction and delegation.
5. [Spring Framework Reference — Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) — `Converter`, `ConverterFactory`, `GenericConverter`, and `ConversionService`.
6. [Spring Framework Reference — Field Formatting](https://docs.spring.io/spring-framework/reference/core/validation/format.html) — `Printer`, `Parser`, `Formatter`, registry, and `Locale`.
7. [Spring Framework Reference — MVC Type Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/conversion.html) — configuring conversion services, formatters/converters, and handling HTML date inputs.
