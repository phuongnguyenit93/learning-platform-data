# Integrating Spring's Type Conversion and Formatting Mechanism

A multi-step journey in **Spring Web Flow (SWF)** typically starts from an HTTP form: the browser sends only strings such as `"2026-12-15"`, `"2"`, or `"A12"`, while the Java model uses `LocalDate`, `Integer`, or a domain type `RoomCode`. As the flow navigates from an input `view-state` to a review `view-state`, those values must be accurately converted and rendered back in the proper format. If a Spring MVC controller and a Web Flow use **two different conversion rule sets**, the exact same string might succeed at one endpoint and fail at the other.

This lesson belongs to the **Conversion and Formatting** chapter of the `SPRING_WEB_FLOW` module. The focus is connecting **Spring Core ConversionService**, **Spring Formatting/FormatterRegistry**, and Web Flow's **Spring Binding ConversionService**, applicable to form binding, validation, states/transitions, Spring MVC integration, and preserving data across requests. Examples are based on Spring MVC and Web Flow 3.x (Java 17/Spring Framework 6); when using SWF 2.x or 4.x, check the APIs, namespaces, and configuration corresponding to that version line.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **type conversion** (`Converter`), **formatting** (`Formatter`), **binding**, and **validation**.
2. Trace the path of a `String` value in an HTTP request to a Java property and the reverse direction from Java to HTML.
3. Use `@DateTimeFormat`, `@NumberFormat`, `Converter`, `Formatter`, and `FormatterRegistrar` appropriately.
4. Configure **a shared Spring FormattingConversionService** for Spring MVC and Spring Web Flow via the `DefaultConversionService` bridge class.
5. Handle `typeMismatch` errors, asymmetric parse/print behavior, locale differences, or unregistered converters.
6. Write conversion tests and flow tests to confirm that invalid user input remains on the current step while valid data is preserved across states.

## 2. Real-World Processing Chain from Form to Flow

Suppose a booking flow consists of:

~~~mermaid
stateDiagram-v2
    [*] --> details
    details --> review: next
    review --> details: back
    review --> finished: confirm
    finished --> [*]
~~~

At `details`, the form has three fields:

| Form field | Submitted HTTP value | Target Java type | Meaning |
| --- | --- | --- | --- |
| `checkInDate` | `2026-12-15` | `LocalDate` | Check-in date |
| `guests` | `2` | `Integer` | Number of guests |
| `roomCode` | `a12` | `RoomCode` | Room code normalized to `A12` |

Overall processing flow:

~~~mermaid
flowchart TD
    A["HTTP POST: String parameters"] --> B["Web Flow receives event next"]
    B --> C["Binder checks allowed fields"]
    C --> D["ConversionService: parse String into Java type"]
    D --> E{"Conversion/binding error?"}
    E -->|"Yes"| F["Attach error messages; stay in view-state per config"]
    E -->|"No"| G["Validation: constraints + business rules"]
    G --> H{"Data valid?"}
    H -->|"No"| F
    H -->|"Yes"| I["Transition to review"]
    I --> J["FormattingConversionService: print Java value"]
    J --> K["Render view / form"]
~~~

The diagram illustrates the role of each mechanism. Exact step ordering depends on `view-state` configuration, actions, and validation policies. **A flow never automatically transitions to the next state merely because a string parsed successfully**: conversion only checks representation, while validation and business rules decide whether the data can be accepted.

## 3. Four Concepts to Distinguish

| Mechanism | Question answered | Common APIs | Example |
| --- | --- | --- | --- |
| **Binding** | Which property should a request string be mapped to? | Web Flow binder, Spring `DataBinder` | `checkInDate` → `booking.checkInDate` |
| **Conversion** | How is an object of type A converted to type B? | `Converter<S,T>`, `ConverterFactory`, `GenericConverter` | `String` → `RoomCode` |
| **Formatting** | How is a value **parsed/printed** by field type and locale? | `Formatter<T>`, `Printer`, `Parser` | `"15/12/2026"` ↔ date, locale-dependent |
| **Validation** | Is the typed value valid? | Bean Validation, `Validator`, service | Disallow past dates; guests between 1–4 |

A converter can turn `"2"` into the integer `2`. That does not guarantee the customer is allowed to book for 2 guests, or that a room is available. Validation and business logic must enforce those checks.

### 3.1. `Converter<S,T>` for General-Purpose Conversion

The `org.springframework.core.convert.converter.Converter<S,T>` interface has one core method:

~~~java
public interface Converter<S, T> {
    T convert(S source);
}
~~~

It is suitable when the conversion rule between two types is **locale-independent**, such as `String` → business code value, `Long` → internal identifier, or `String` → enum from a defined value set.

### 3.2. `Formatter<T>` for the User Interface

`org.springframework.format.Formatter<T>` combines both directions:

~~~java
public interface Formatter<T> extends Printer<T>, Parser<T> {
    // print(T value, Locale locale) -> String
    // parse(String text, Locale locale) -> T
}
~~~

It fits human-facing representations: dates, numbers, currency, percentages, or domain types that need to be rendered back into forms. The key feature is **bidirectional parse/print** and support for `Locale`.

### 3.3. `ConversionService` and `FormatterRegistry`

`org.springframework.core.convert.ConversionService` provides lookup and conversion APIs, such as `canConvert` and `convert`. `FormattingConversionService` is both a `ConversionService` and an implementation of `FormatterRegistry` for registering formatters, converters, and annotation rules. Configuring it in one place allows MVC and Web Flow to share the same rules.

`FormatterRegistrar` is a grouping point for registering multiple converters/formatters; `AnnotationFormatterFactory` is used when custom formatting annotations are needed, such as an annotation specifying how postal codes are interpreted per field.

## 4. Integration Architecture: Two Similarly Named ConversionServices

An easy mistake when reading the API:

| Component | Package | Role |
| --- | --- | --- |
| Spring ConversionService | `org.springframework.core.convert.ConversionService` | Spring's general type conversion API |
| FormattingConversionService | `org.springframework.format.support.FormattingConversionService` | Spring conversion + formatters, serving binding/formatting |
| Web Flow ConversionService | `org.springframework.binding.convert.service.ConversionService` | Conversion contract used by FlowBuilderServices/Web Flow |
| Web Flow DefaultConversionService | `org.springframework.binding.convert.service.DefaultConversionService` | Web Flow class that can **delegate** to a Spring ConversionService |

The names look similar, yet **they must not be treated as the same interface**. According to the Spring Web Flow reference, since SWF 2.1, most conversion relies on Spring's mechanism. By default Web Flow creates Spring Binding's `DefaultConversionService`, delegating general type conversion to an underlying Spring `FormattingConversionService`; Spring MVC also has its own conversion service. **When adding custom formatters, you must configure them explicitly so both sides share the same rules**.

~~~mermaid
flowchart TD
    R["HTTP form + Web Flow view-state"] --> W["Web Flow Binder"]
    M["Spring MVC Controller / DataBinder"] --> MC["MVC ConversionService"]
    W --> WF["Web Flow DefaultConversionService"]
    WF --> C["applicationConversionService"]
    MC --> C
    C --> F["Custom Formatter / Converter"]
    C --> D["Default formatters: date, number, enum..."]
~~~

The desired architecture is **the same `applicationConversionService`** or a registry holding the exact same converters/formatters so both paths stay consistent. Merely implementing `WebMvcConfigurer.addFormatters` in a Spring Boot application **does not prove** Web Flow is using the same instance; you must verify the wiring in `FlowBuilderServices`.

## 5. Multi-Step Model Example with Explicit Java Types

Suppose we have an immutable type representing a room code; the code consists of one letter followed by two digits:

~~~java
package com.example.booking;

import java.util.Locale;

public record RoomCode(String value) {
    public RoomCode {
        if (value == null || !value.matches("[A-Z][0-9]{2}")) {
            throw new IllegalArgumentException("Room code must match format A12");
        }
    }
}
~~~

The example uses a Java `record`, fitting the Java 17+ baseline of Spring Framework 6/SWF 3. For SWF 2.5 applications running on Java 8, replace the `record` with a regular immutable class.

Form model:

~~~java
package com.example.booking;

import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.format.annotation.NumberFormat;

public class BookingForm {
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate checkInDate;

    @NumberFormat(pattern = "#,##0")
    private Integer guests;

    private RoomCode roomCode;

    public LocalDate getCheckInDate() { return checkInDate; }
    public void setCheckInDate(LocalDate value) { this.checkInDate = value; }

    public Integer getGuests() { return guests; }
    public void setGuests(Integer value) { this.guests = value; }

    public RoomCode getRoomCode() { return roomCode; }
    public void setRoomCode(RoomCode value) { this.roomCode = value; }
}
~~~

The annotations express **formatting**, not business validity. `@DateTimeFormat(iso = ISO.DATE)` uses ISO representation such as `2026-12-15`. `@NumberFormat(pattern = "#,##0")` enables a number formatter with locale-aware grouping separators; users in different locales may see different grouping symbols. Only use controlled patterns and test with real locales.

Keep in mind:

- `LocalDate` represents a **calendar date** without a timezone; daily room booking may fit well, whereas an exact check-in instant involving timezones requires a different design.
- `Integer` can be `null` when the field is left blank; validation is required for requiredness and range.
- `RoomCode` is a simple domain type. Whether the room exists, is available, or belongs to the user's permissions is a **service** decision and should not query the database inside a formatter.

## 6. Building a Custom Bidirectional Formatter

A formatter for `RoomCode` accepts `a12` or ` A12 `, normalizes to uppercase, and prints `A12`:

~~~java
package com.example.booking;

import java.text.ParseException;
import java.util.Locale;
import org.springframework.format.Formatter;

public final class RoomCodeFormatter implements Formatter<RoomCode> {
    @Override
    public RoomCode parse(String text, Locale locale) throws ParseException {
        String normalized = text.trim().toUpperCase(Locale.ROOT);
        if (!normalized.matches("[A-Z][0-9]{2}")) {
            throw new ParseException("Room code must match format A12", 0);
        }
        return new RoomCode(normalized);
    }

    @Override
    public String print(RoomCode value, Locale locale) {
        return value.value();
    }
}
~~~

The formatter **shares no mutable state** and uses `Locale.ROOT` when normalizing technical codes to avoid locale-sensitive case issues such as Turkish casing. Do not use `Locale.ROOT` for everything: for human-displayed monetary amounts or dates, the request's `locale` often must be respected.

Because the formatter implements both `parse` and `print`, input received from the form and the representation rendered on the review page follow the same rules:

| Input | `parse` | `print` | Expectation |
| --- | --- | --- | --- |
| `a12` | `RoomCode("A12")` | `A12` | Valid |
| ` A12 ` | `RoomCode("A12")` | `A12` | Valid, normalized |
| `B07` | `RoomCode("B07")` | `B07` | Valid |
| `12A` | `ParseException` | — | Records binding/formatting error |
| `B999` | `ParseException` | — | Records error due to wrong format |

An important testing principle is **round-trip**: for valid values, `parse(print(value, locale), locale)` must preserve the meaning of `value`. This symmetry is especially critical for multi-step forms where data is rendered and then re-submitted.

## 7. Registering Formatters in Spring FormattingConversionService

There are two options:

- **Shared type-based rule:** register `RoomCodeFormatter` for every `RoomCode` field.
- **Annotation-based rule:** use `@DateTimeFormat` or `@NumberFormat` on specific fields; create an `AnnotationFormatterFactory` if the project needs custom formatting annotations.

A **shared XML configuration example for MVC and SWF** illustrates the exact integration point:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:mvc="http://www.springframework.org/schema/mvc"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/mvc
         https://www.springframework.org/schema/mvc/spring-mvc.xsd
         http://www.springframework.org/schema/webflow-config
         https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <!-- Shared Spring conversion + formatter -->
    <bean id="applicationConversionService"
          class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
        <property name="formatters">
            <set>
                <bean class="com.example.booking.RoomCodeFormatter"/>
            </set>
        </property>
    </bean>

    <!-- Spring MVC binding and formatters -->
    <mvc:annotation-driven conversion-service="applicationConversionService"/>

    <!-- Web Flow registry using configured FlowBuilderServices -->
    <webflow:flow-registry id="flowRegistry"
                           flow-builder-services="flowBuilderServices">
        <webflow:flow-location path="/WEB-INF/flows/booking/booking.xml"/>
    </webflow:flow-registry>

    <webflow:flow-builder-services id="flowBuilderServices"
         conversion-service="webFlowConversionService"/>

    <!-- Adapter from Web Flow conversion API to Spring ConversionService -->
    <bean id="webFlowConversionService"
          class="org.springframework.binding.convert.service.DefaultConversionService">
        <constructor-arg ref="applicationConversionService"/>
    </bean>
</beans>
~~~

The example assumes the application already has `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, `ViewResolver`, Spring Security if needed, and actual views configured. It presents **the relevant conversion configuration snippet** and is not sufficient for a standalone Web Flow application to boot on its own. If your project uses Java Config/`AbstractFlowConfiguration` or Spring Boot, configure the equivalent beans using the API for your exact version and avoid duplicate MVC configuration registration.

### 7.1. Why Not Pass Spring ConversionService Directly into Web Flow?

In XML, the `conversion-service` attribute of `webflow:flow-builder-services` expects Web Flow's **Spring Binding ConversionService** contract. `applicationConversionService` is a Spring Core `ConversionService`. `org.springframework.binding.convert.service.DefaultConversionService` has a constructor accepting a Spring Core `ConversionService` to **delegate** to it. That explains why the `webFlowConversionService` bean is needed as a bridge in the example.

If you attempt to pass the wrong interface, the application may fail on context load, fail with a bean type mismatch, or fall back to different default conversion rules. Bean names do not determine the API type: inspect the **Java type that `FlowBuilderServices` actually requires**.

### 7.2. If the Project Uses Spring Boot and `WebMvcConfigurer`

In plain Spring MVC, you can register a formatter via:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.format.FormatterRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class MvcFormattingConfiguration implements WebMvcConfigurer {
    @Override
    public void addFormatters(FormatterRegistry registry) {
        registry.addFormatter(new RoomCodeFormatter());
    }
}
~~~

This snippet is useful for customizing the **MVC ConversionService**. However, **do not treat this as the full SWF configuration**: if Web Flow builds its own conversion service, a formatter registered in MVC might not be present in the flow. When unified logic is required, explicitly configure a shared Spring `FormattingConversionService` and bridge it in `FlowBuilderServices` as in the XML example, or ensure both registries are populated through the same `FormatterRegistrar` and test it.

### 7.3. Grouping Multiple Rules with FormatterRegistrar

~~~java
import org.springframework.format.FormatterRegistrar;
import org.springframework.format.FormatterRegistry;

public final class BookingFormatters implements FormatterRegistrar {
    @Override
    public void registerFormatters(FormatterRegistry registry) {
        registry.addFormatter(new RoomCodeFormatter());
        // Additional formatters/converters for the booking module can be registered here.
    }
}
~~~

A `FormatterRegistrar` lets you install a consistent conversion suite across multiple configurations, reducing drift when maintaining an app with both MVC controllers and flows. If multiple registration mechanisms are used together, verify which rule takes precedence when they apply to the same type pair.

## 8. Connecting to view-state and Binding

In a flow defining a `BookingForm` model:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.BookingForm"/>

    <view-state id="details" view="booking/details" model="booking">
        <binder>
            <binding property="checkInDate" required="true"/>
            <binding property="guests" required="true"/>
            <binding property="roomCode" required="true"/>
        </binder>

        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="details"/>
        <transition on="confirm" to="finished">
            <evaluate expression="bookingService.confirm(booking)"/>
        </transition>
    </view-state>

    <end-state id="finished" view="booking/done"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

This is an **illustrative flow definition**; classes, the `bookingService` bean, views, and registry/executor configuration must be supplied. The service must still verify permissions, room availability, transactions, and duplicate submissions before persisting.

In the example:

1. When the form submits `roomCode=a12`, the binder looks up property `booking.roomCode` of type `RoomCode`.
2. Web Flow invokes the configured conversion service; `RoomCodeFormatter.parse` creates `RoomCode("A12")`.
3. `checkInDate=2026-12-15` is formatted via `@DateTimeFormat(iso = ISO.DATE)`; `guests` is parsed according to numeric configuration.
4. If a parse error occurs or a required field is missing, Web Flow collects binding errors; depending on `view-state` configuration, the user remains on the screen to correct them.
5. If validation succeeds, the `next` event leads to `review`. On render, the formatter prints `RoomCode("A12")` as `A12`.
6. `back` returns to `details` without needing to parse `"A12"` into `RoomCode` again if the model already holds the object in the flow. However, whenever the client re-submits fields, the binder runs conversion again.

`<binder>` creates a **list of allowed bindable fields**; beyond conversion, this also prevents mass assignment. Never let clients bind properties like `ownerId`, `price`, `approved`, or `role`. Conversion only transforms types; it does not verify that a user is permitted to modify an attribute.

## 9. Conversion in Actions, Expressions, and Input/Output

Type conversion does not happen only during form submission. Within a flow it also appears in:

| Location | Example | Key point |
| --- | --- | --- |
| Request binding | `String` from form → `LocalDate` | Relies on property type, annotations, and formatters |
| Flow input | Parameter passed into a flow or subflow | Verify declared type and actual runtime value |
| `<evaluate>` result | Return value from service placed into model/scope | May require `result-type` or conversion when types differ |
| View rendering | `RoomCode` → string `A12` | Needs locale-aware formatter/printer |
| Service invocation via expression | Expression needs argument coercion to Java types | Must understand conversion service and expression errors |

Example of declaring a typed flow input:

~~~xml
<input name="guestCount" type="java.lang.Integer" required="true"/>
~~~

Or specifying a type for an evaluate result when needed:

~~~xml
<evaluate expression="bookingService.findAvailableRooms(booking)"
          result="flowScope.rooms"/>
~~~

The `evaluate` element supports result and result-type attributes per the SWF version schema. Do not try to stuff all conversions into EL expressions by calling manual static parsers; it is better to register converters/formatters at the framework level for reusability and testability.

**Distinction from flow scope:** `flowScope` holds converted objects across states for the execution lifecycle, whereas the conversion service is a shared application component. Do not store formatters, mutable locale resolvers, or custom service instances inside each user's `flowScope`.

## 10. Dates, Numbers, and Locale: Common Sources of Bugs

### 10.1. ISO Dates vs. Locally Displayed Dates

For example, HTML `<input type="date">` normally submits dates in ISO format `yyyy-MM-dd` (the form value submitted by the browser), even if the UI displays it according to the OS language. `@DateTimeFormat(iso = ISO.DATE)` on a `LocalDate` field is a clear fit for this HTML value.

If the application uses a text input formatted as `dd/MM/uuuu`, you must use a formatter or annotation with an explicitly defined pattern. **Do not mix** a control sending ISO with a formatter expecting local-style dates without a consistent rule.

When handling **instants** with timezones, `LocalDateTime` does not carry a timezone itself. Choose `OffsetDateTime`/`ZonedDateTime` or UTC standards when business logic requires exact points in time and explicit timezone rules. Conversion alone does not solve enterprise timezone logic.

### 10.2. Numbers and Grouping/Decimal Separators

| Sample locale | Common string | Risk |
| --- | --- | --- |
| `en_US` | `1,234.50` | Uses comma for grouping and dot for decimal |
| `de_DE` | `1.234,50` | Roles of dot and comma are swapped |
| `vi_VN` | May use `1.234,50` depending on formatter/CLDR/JDK | Must be tested on production JDK and locale |

Never use naive `String.replace(",", ".")` for arbitrary money/number values: strings with grouping separators can be severely misinterpreted. For data exchanged **between systems**, use canonical representations such as JSON numbers or consistent decimal strings; for **user-facing forms**, use a formatter with a well-defined locale.

Locale-based formatting patterns can change across JDK/CLDR updates; for data requiring cross-environment stability, use **ISO or explicit patterns** and run regression tests after JDK upgrades.

### 10.3. Where Is Locale Chosen?

Spring MVC typically resolves the locale via `LocaleResolver` or `LocaleContextResolver`. When a Spring Formatter is called, the request locale can affect `parse`/`print`. In Web Flow, verify how the view integration propagates the locale; do not assume every request in the same execution always uses the same locale.

If a user switches languages mid-flow, fields already stored as Java objects keep their values; only **how they are re-printed** may change. An important test: a value formatted in locale A must not be misparsed as locale B if an older form is submitted after a locale change.

## 11. Conversion, Validation, and Error Messages

When `checkInDate=not-a-date`, conversion fails to produce a `LocalDate`. When `checkInDate=2026-12-15` falls on a blocked date, conversion still succeeds, but **validation or business rules** must reject it.

| Scenario | Detection layer | Expected outcome |
| --- | --- | --- |
| `guests=abc` | Conversion (`String` → `Integer`) | Type mismatch error, form does not advance |
| `roomCode=C123` | `RoomCodeFormatter.parse` | Parse error, returns to input screen |
| `guests=0` | Bean/business validation | Invalid even though it converted to number 0 |
| `checkInDate` before allowed date | Validation | Clear message stating the date rule |
| Room no longer available | Service/database | Does not confirm even though room code format is valid |
| Client sends `ownerId=someoneElse` | Binder allowlist / authorization | Sensitive field not bound; service verifies authorization |

For good error reporting:

1. Configure the application's message bundle, including messages for required fields, type mismatches, and business errors.
2. Preserve **the original input value and corresponding message** when conversion fails; avoid forcing the user to re-enter the entire form.
3. When binding fails, do not invoke business confirmation actions.
4. Do not expose stack traces or sensitive internal details in user-facing errors.
5. Check which fields are bound/validated on the `next` event; events like `cancel` can use `bind="false"` to avoid requiring conversion on unrelated data.

**Note:** `@DateTimeFormat` and `@NumberFormat` are formatting annotations and **do not replace** `@NotNull`, `@Min`, `@Max`, or custom validators. In SWF 3+/Spring 6, Bean Validation belongs to the `jakarta.validation.*` namespace; on SWF 2.5/Spring 5 applications you will usually see `javax.validation.*`.

## 12. Guide to Standalone Conversion Service Testing

Before wiring Web Flow, test parse and print rules directly:

~~~java
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.format.support.DefaultFormattingConversionService;

import static org.junit.jupiter.api.Assertions.*;

class RoomCodeFormattingTest {
    @Test
    void parsesAndPrintsTheSameRoomCode() {
        var conversion = new DefaultFormattingConversionService();
        conversion.addFormatter(new RoomCodeFormatter());

        RoomCode code = conversion.convert(" a12 ", RoomCode.class);

        assertNotNull(code);
        assertEquals("A12", code.value());
        assertEquals("A12", conversion.convert(code, String.class));
    }

    @Test
    void rejectsAnInvalidRoomCode() {
        var conversion = new DefaultFormattingConversionService();
        conversion.addFormatter(new RoomCodeFormatter());

        assertThrows(RuntimeException.class,
            () -> conversion.convert("room 1234", RoomCode.class));
    }
}
~~~

This example targets **JUnit Jupiter** and Java 17. The exception type is asserted against `RuntimeException` to avoid coupling to how Spring wraps `ParseException`; in a real project, verify the specific exception, message, and binding error codes produced by your Spring version.

Testing `Formatter` separately with a locale:

~~~java
import java.util.Locale;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RoomCodeFormatterTest {
    @Test
    void roundTrip() throws Exception {
        var formatter = new RoomCodeFormatter();
        RoomCode original = formatter.parse(" b07 ", Locale.forLanguageTag("vi-VN"));
        String text = formatter.print(original, Locale.forLanguageTag("vi-VN"));
        RoomCode restored = formatter.parse(text, Locale.forLanguageTag("vi-VN"));

        assertEquals(original, restored);
        assertEquals("B07", text);
    }
}
~~~

Then add tests for `@DateTimeFormat(ISO.DATE)` and `@NumberFormat` across the application's locales. For dates, include **leap years, non-existent dates, empty values, and malformed formats**.

## 13. Integration Testing with Spring MVC and Web Flow

Standalone converter tests **do not prove the converter is registered** in both integrations. You also need to test:

| Test layer | Action | Evidence needed |
| --- | --- | --- |
| Formatter unit | Parse/print `a12` and `B07` | No errors, consistent results |
| Conversion service unit | `convert(" a12 ", RoomCode.class)` | Registry accepted the formatter |
| Spring MVC integration | Send `roomCode=a12` to controller/form | MVC binds to `RoomCode("A12")` |
| Web Flow integration | POST `_eventId=next` at `details` | Web Flow binds into `BookingForm` with the same result |
| Validation | Send `guests=0` | Does not reach `review` if rule forbids it |
| Conversion error | Send `roomCode=123` or invalid date | Remains on form with error message |
| View round-trip | `details` → `review` → `back` | Room code and date do not get distorted |
| Locale | Try `vi-VN` and `en-US` | Dates/numbers handled per intended format |
| Session/flow | Pause and resume flow within same execution | Converted objects remain valid, tabs do not mix |

A Web Flow test suite should load a context containing the exact `flowRegistry`, `flowBuilderServices`, and `webFlowConversionService`; an MVC test suite should include `applicationConversionService`. If Spring Boot auto-configuration creates a separate MVC conversion service, integration tests must explicitly verify **which bean is being used**.

Example manual browser test script:

1. Open `/booking` and select `15/12/2026` in the UI if displayed locally; inspect the actual format sent in the request body.
2. Submit `roomCode=a12`; the review page must display `A12`.
3. Click `back`; the form still displays the correct date, guest count, and room code.
4. Submit an invalid date or invalid room code; the flow does not execute business confirmation and shows an understandable error.
5. Try two tabs/flow executions; draft data from the two journeys must not mix.

## 14. Common Issues and Diagnostics

| Symptom | Common cause | How to inspect |
| --- | --- | --- |
| MVC accepts `roomCode` but flow reports type mismatch | Formatter only registered in MVC | Check `flow-builder-services` and `DefaultConversionService` bridge |
| Application context fails to start | Confused Spring Core `ConversionService` with Spring Binding `ConversionService` | Check bean type, constructor, namespace, and stack trace |
| `ClassNotFoundException` on `jakarta`/`javax` | Mixed Java EE/Jakarta versions | Audit Spring/SWF/Servlet/Validation dependency tree |
| Fails to parse `LocalDate` | Missing formatter, wrong pattern, browser sends unexpected ISO | Inspect HTTP payload and `@DateTimeFormat` annotation |
| Month/day swapped in date | Locale changed or input pattern mismatch | Test locales, use explicit ISO/patterns |
| Number `1,234` means different values across environments | Different locale, DecimalFormat, or JDK/CLDR | Log locale/JDK, test round-trip |
| `parse` succeeds but view prints wrongly | Only one-way converter registered | Use bidirectional formatter or add reverse converter |
| `cancel` event also fails parsing unrelated fields | Binder/validation still running on transition | Check `bind="false"`/`validate="false"` semantics |
| Model saves but loses values on review | Wrong scope/flow execution or view rendering | Check `flowScope`, view-state, model binding |
| Arbitrary string resolves to sensitive entity | Converter calls repository and bypasses permissions | Move permission checks and entity loading to service |
| Failures after JDK upgrade | Localized date/number behavior changed | Test formatters per locale; prefer explicit ISO/patterns |

### 14.1. Avoid Three Quick-Fix Anti-Patterns

**First:** do not manually parse the same field across multiple controllers/flows with `LocalDate.parse(...)` using inconsistent patterns. Register a shared rule and test it.

**Second:** do not “fix” errors by turning all form properties into `String` and converting deeply inside uncontrolled service code. This makes field-level error display hard and forces business services to deal with UI syntax.

**Third:** never let a converter decide **access permissions, room pricing, payment status, or business validity** solely from client input. A formatter can verify `RoomCode("A12")` is syntactically valid; only a service decides whether the account is allowed to book room `A12`.

## 15. Practice Exercises

### Exercise A — Classify Responsibilities

Given a form with `checkInDate`, `guests`, `roomCode`, `ownerId`, assign each task to the right layer:

1. Parse date `2026-12-15` into `LocalDate`.
2. Prevent receiving `ownerId` sent by the client.
3. Check `guests >= 1`.
4. Determine whether the signed-in user is permitted to book the room.
5. Print `RoomCode("B07")` as `B07` when rendering the form.

**Answers:** (1) conversion/formatting; (2) binding allowlist; (3) validation; (4) authorization in service; (5) formatter `print`.

### Exercise B — Configure Both Conversion Services Yourself

Write configuration so Spring MVC and Web Flow share `applicationConversionService` with `RoomCodeFormatter`. Prove it with two integration tests sending `roomCode=a12` through:

- an MVC controller using `@ModelAttribute`;
- Web Flow `details` upon receiving event `next`.

**Acceptance criteria:** both produce `RoomCode("A12")`; submitting `roomCode=xx` returns a field-level error without transitioning states or starting business processing.

### Exercise C — Test Locale Differences

Add a `BigDecimal` deposit field and evaluate `@NumberFormat` with `en-US` and `vi-VN`. Compare rendered values, submitted strings, parse results, and verify whether exact numeric precision is preserved. Do not use a formatter in place of pricing rules or let the client dictate prices.

### Exercise D — Diagnosing a Framework Upgrade Issue

A Spring 5/SWF 2.5 app used `javax.validation` and a custom `PropertyEditor`. After upgrading to Spring 6/SWF 3, MVC forms still work, but Web Flow converts types incorrectly.

Check in order: JDK/Spring/SWF/Jakarta versions; MVC conversion service bean; Web Flow `DefaultConversionService` bean; formatter/converter registration; binding allowlist; validation provider; integration tests. Avoid assuming that merely switching the `javax` namespace to `jakarta` completes the migration of all conversion rules.

## 16. Checklist Before Taking Conversion to Production Flows

- [ ] Identified target Java type for every form field.
- [ ] Clearly separated binding, conversion, formatting, validation, and authorization.
- [ ] Chose `Converter` for general conversion and `Formatter` for user-facing parse/print.
- [ ] Declared `@DateTimeFormat`/`@NumberFormat` matching field types and actual HTTP payloads.
- [ ] Established a consistent locale policy and tested supported locales and JDKs.
- [ ] MVC and Web Flow share conversion rules via an appropriate bridge.
- [ ] Did not confuse `org.springframework.core.convert.ConversionService` with Spring Binding's conversion service interface.
- [ ] `view-state` binder only accepts allowed fields and handles parse errors properly.
- [ ] Sensitive transitions enforce validation and service/business rules before committing.
- [ ] `flowScope` only holds necessary journey data; data does not bleed between sessions/tabs.
- [ ] Have parse/print/round-trip unit tests and integration tests across both MVC and Web Flow.
- [ ] Type conversion failures never trigger business commits or leak sensitive data.

## 17. References

1. [Spring Web Flow 3.0.2 — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — section **13.6**, especially configuring `DefaultConversionService` to delegate to Spring `FormattingConversionService`, legacy named converters, and annotation formatting.
2. [Spring Web Flow 3.0.2 — System Setup](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — section **18.3.7** on `FlowBuilderServices` and custom conversion services.
3. [Spring Framework — Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) — `ConversionService`, `Converter`, `ConverterFactory`, `GenericConverter`.
4. [Spring Framework — Spring Field Formatting](https://docs.spring.io/spring-framework/reference/core/validation/format.html) — `Formatter`, `FormatterRegistry`, annotations, locale rules, and `FormatterRegistrar`.
5. [Spring Boot — Servlet Web Applications / Spring MVC Conversion Service](https://docs.spring.io/spring-boot/reference/web/servlet.html) — `WebMvcConfigurer.addFormatters`, MVC conversion service, and format configuration.
6. [Spring Web Flow 2.5.1 — Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — reference for older integrations when migrating.

**Key takeaway:** Form data is merely `String` at the HTTP boundary; Spring `FormattingConversionService` supplies reusable conversion and formatting rules. Spring Web Flow has **its own conversion service layer** for integration, so it must be explicitly wired to Spring MVC's service when controller forms and flow forms need consistent behavior. Conversion ensures data has the right **type**; validation and services decide whether data is **accepted and persisted**.
