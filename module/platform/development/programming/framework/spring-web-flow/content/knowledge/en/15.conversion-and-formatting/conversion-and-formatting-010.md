# Comparing Legacy Conversion Mechanisms with Modern Spring Configuration

*Chapter: Conversion and Formatting · Module: SPRING_WEB_FLOW*

In a multi-step flow, form data normally arrives as HTTP strings, while Java code works with types such as LocalDate, BigDecimal, enums, or domain IDs. Spring must convert data between those two representations when binding forms, populating models, and rendering values back to views. Conversion configuration therefore directly affects how users enter dates, monetary amounts, select statuses, and receive error messages.

Older Spring applications typically relied on JavaBeans PropertyEditor, CustomDateEditor, and editor registration inside WebDataBinder. Modern Spring configuration favors ConversionService paired with Converter, GenericConverter, and Formatter. Spring still supports PropertyEditor for backward compatibility, yet ConversionService provides a clearer, type-safe, and more easily shared way to organize conversion rules. For Spring Web Flow, ensure the conversion service is configured for flow view binding as well; configuring Spring MVC alone does not automatically prove the flow builder uses the exact same rule set.

The SPRING_WEB_FLOW module focuses on modeling web journeys with states, events, transitions, and subflows, combining form binding, validation, scope management, Spring MVC integration, testing, and error recovery. This lesson focuses on comparing legacy conversion mechanisms with modern configurations so data moves across flow steps consistently, stays easy to test, and matches user locales.

After this lesson, you will be able to:

- Distinguish PropertyEditor from ConversionService, Converter, and Formatter.
- Identify where conversion is registered in Spring MVC and Spring Web Flow applications.
- Choose Converter for type conversion and Formatter for locale-dependent text formatting.
- Handle dates, decimals, enums, blank values, and binding errors.
- Incrementally migrate from legacy editors to a conversion service without unintended behavior changes.
- Test conversion in unit tests, MVC binding, and flow execution.

## 1. Where Does Conversion Appear in a Flow?

The browser sends form values over HTTP as text or request payload fields. When Spring Web Flow binds a form, those values must be converted into matching Java types. For example, the string 15/04/2026 can convert into LocalDate; 125000.50 into BigDecimal; and PAID into enum PaymentStatus.

The reverse direction matters just as much. Views must display dates, monetary amounts, and statuses in readable formats. A date may appear in day/month/year order in one locale and month/day/year in another. Internal values must remain stable while presentation adapts to the user's language and conventions.

A typical processing flow:

~~~mermaid
flowchart TD
    A[Form sends strings from browser] --> B[Spring Web Flow binds data]
    B --> C[ConversionService or PropertyEditor]
    C --> D[Typed Java model object]
    D --> E[Validation]
    E --> F{Data valid?}
    F -->|No| G[Stay on view and display errors]
    F -->|Yes| H[Transition to next state]
    H --> I[View formats values for display]
~~~

Conversion and validation are two distinct tasks. Conversion answers whether an input string can be represented as a target Java type. Validation checks whether the converted value satisfies business rules. For instance, 31/02/2026 fails immediately during date parsing; a valid date such as 10/05/2026 might still fail scheduling rules because it lies in the past.

## 2. The Legacy Mechanism: JavaBeans PropertyEditor

PropertyEditor is a JavaBeans API for converting between text and an object value. Editors are typically configured for a specific type or property. In traditional Spring MVC applications, WebDataBinder registers editors to bind request data.

Example with CustomDateEditor:

~~~java
@Controller
public class BookingController {

    @InitBinder
    public void initBinder(WebDataBinder binder) {
        SimpleDateFormat dateFormat =
                new SimpleDateFormat("dd/MM/yyyy");
        dateFormat.setLenient(false);

        binder.registerCustomEditor(
                Date.class,
                "bookingDate",
                new CustomDateEditor(dateFormat, true));
    }
}
~~~

This snippet registers an editor for the bookingDate property. The true flag allows blank strings to be treated as null. setLenient(false) requires calendar-valid dates instead of rolling over invalid dates.

PropertyEditor has several key characteristics to keep in mind:

- Its conversion API centers on setAsText and getAsText operations.
- Editors can hold state from the latest conversion, so a mutable instance must never be shared across requests or threads.
- Editors are normally registered per data type or property path on a WebDataBinder.
- Formatting and parsing rules typically live inside the editor class or binder setup.
- Reusing editors across multiple controllers, flows, and components often requires repeated registration.

In the example, SimpleDateFormat is instantiated fresh on every initBinder invocation so it is never shared between requests. Never declare a mutable SimpleDateFormat as a static field or singleton used concurrently across requests.

### Scoped Editor Registration

Spring supports registering editors inside @InitBinder methods, via PropertyEditorRegistrar, or through a WebBindingInitializer. Registration determines which binders and scopes an editor applies to. An editor registered only in a controller might not apply to a flow view configured with a separate binding mechanism.

Editors make sense when maintaining legacy apps that must stay compatible with existing rules, or when a specialized editor cannot yet be migrated. However, never put business logic, database queries, or service calls inside an editor. Editors should solely handle value conversion and formatting.

## 3. The Modern Mechanism: ConversionService

ConversionService is Spring's centralized abstraction for converting values from source types to target types. Converters are registered by type pairs so conversion rules can be reused across binding points.

Common abstractions:

| Component | Primary responsibility | When to use |
|---|---|---|
| Converter<S,T> | Converts one source type S into target type T | String to enum, ID to value object |
| ConverterFactory<S,R> | Creates converters for a family of target types sharing a base type | Enum families or types sharing conversion logic |
| GenericConverter | Converts across multiple type pairs with metadata | Rules needing source/target types and field descriptors |
| Formatter<T> | Parses text to T and prints T to text with Locale | Dates, numbers, or values formatted per locale |
| ConversionService | Looks up and executes registered converters/formatters | Shared across binding and Spring components |

Converter does not accept a Locale. It fits deterministic type conversions, such as mapping a status code string to an enum. Formatter receives Locale during parse and print, making it suitable for input/output whose textual conventions vary by region.

Example converter converting string to enum:

~~~java
public class StringToPaymentStatusConverter
        implements Converter<String, PaymentStatus> {

    @Override
    public PaymentStatus convert(String source) {
        if (source == null || source.trim().isEmpty()) {
            return null;
        }

        try {
            return PaymentStatus.valueOf(
                    source.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Unsupported payment status", ex);
        }
    }
}
~~~

This converter normalizes enum codes using Locale.ROOT, avoiding dependence on the server's default locale. It performs no database queries and holds no state across calls. For domain codes requiring database existence checks, convert the string into an ID or value object first, then let a service verify the record and access permissions.

### Formatter for Dates

Formatter fits when both locale-aware parsing and rendering are needed:

~~~java
public class LocalDateFormatter implements Formatter<LocalDate> {

    @Override
    public LocalDate parse(String text, Locale locale)
            throws ParseException {
        DateTimeFormatter formatter =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT)
                        .withLocale(locale);
        try {
            return LocalDate.parse(text, formatter);
        } catch (DateTimeParseException ex) {
            ParseException parseException =
                    new ParseException("Invalid date", 0);
            parseException.initCause(ex);
            throw parseException;
        }
    }

    @Override
    public String print(LocalDate value, Locale locale) {
        return DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT)
                .withLocale(locale)
                .format(value);
    }
}
~~~

FormatStyle.SHORT uses the locale's short date convention. Thus, the exact same LocalDate can render differently by locale. When a product requires a fixed format—for instance, a business form always using dd/MM/uuuu—use an agreed explicit pattern and test it thoroughly; never assume short locale styles are identical across countries.

For pure calendar dates, LocalDate is usually more appropriate than Date or Instant. For absolute points in time, use Instant or a timezone-aware type and explicitly determine the display time zone. Date formatting must never arbitrarily turn a calendar date into a timezone-bound instant.

## 4. Registering Conversion for Spring MVC

In Java-configured Spring MVC apps, WebMvcConfigurer lets you register converters and formatters in MVC's registry:

~~~java
@Configuration
@EnableWebMvc
public class WebMvcConfig implements WebMvcConfigurer {

    @Override
    public void addFormatters(FormatterRegistry registry) {
        registry.addConverter(
                new StringToPaymentStatusConverter());
        registry.addFormatter(
                new LocalDateFormatter());
    }
}
~~~

In XML configuration, mvc:annotation-driven can reference a declared conversion-service bean:

~~~xml
<bean id="conversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="converters">
        <set>
            <bean class="com.acme.web.StringToPaymentStatusConverter"/>
        </set>
    </property>
    <property name="formatters">
        <set>
            <bean class="com.acme.web.LocalDateFormatter"/>
        </set>
    </property>
</bean>

<mvc:annotation-driven conversion-service="conversionService"/>
~~~

These examples illustrate two configuration styles. Pick the one matching your application's configuration model. Never declare two different conversion configurations for the same rule unintentionally, or controllers may bind one way while flow views bind another.

If @InitBinder is used to register a local PropertyEditor, that editor may still apply to its binder. Audit existing editors during migration since they can intercept bound properties. Avoid letting both mechanisms attempt to convert the same field with conflicting patterns or rules.

## 5. Registering Conversion for Spring Web Flow

Spring Web Flow provides flow builder services to configure services used during flow building and execution, including the conversion service for flow view binding. Consequently, registering a converter via WebMvcConfigurer alone is not enough to conclude that Spring Web Flow view states use the same rule set.

With XML namespaces, you can declare a conversion service and attach it to the registry's flow builder services:

~~~xml
<bean id="conversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="converters">
        <set>
            <bean class="com.acme.web.StringToPaymentStatusConverter"/>
        </set>
    </property>
    <property name="formatters">
        <set>
            <bean class="com.acme.web.LocalDateFormatter"/>
        </set>
    </property>
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        conversion-service="conversionService"/>

<webflow:flow-registry
        id="flowRegistry"
        base-path="/WEB-INF/flows"
        flow-builder-services="flowBuilderServices">
    <webflow:flow-location-pattern value="/**/*-flow.xml"/>
</webflow:flow-registry>
~~~

Namespace names and bean declarations must match the Spring Web Flow version and XML setup your application uses. The core requirement is that the registry uses flow builder services configured with the conversion service. If the flow registry does not use those builder services, converters may work in MVC controllers yet fail in flow form binding.

With Java configuration, build flow builder services with the conversion service and pass those builder services into the flow definition registry. Exact builder APIs depend on your Spring Web Flow version. Architecturally, both subsystems should reference the same registered conversion service instance:

~~~java
FormattingConversionService conversionService =
        new DefaultFormattingConversionService();

conversionService.addConverter(
        new StringToPaymentStatusConverter());
conversionService.addFormatter(
        new LocalDateFormatter());

// Configure MVC to use this conversionService.
// Configure FlowBuilderServices to also receive the same instance
// via setConversionService(conversionService).
// Attach FlowBuilderServices to FlowDefinitionRegistry.
~~~

In real projects, declare the conversion service as a Spring-managed bean instead of constructing scattered instances. When MVC and Web Flow need shared rules, ensure both are wired to that exact bean. Verify bean names and actual wiring in your project configuration.

## 6. Binding in Flow Views

A flow view can declare bindable properties inside the view state's binder:

~~~xml
<view-state id="booking" view="booking/form">
    <binder>
        <binding property="bookingDate"/>
        <binding property="paymentStatus"/>
        <binding property="amount"/>
    </binder>
    <transition on="continue" to="review"/>
</view-state>
~~~

The binder defines which properties may receive data from the view. The conversion service configured on flow builder services handles converting strings to target types during binding. For instance, bookingDate converts to LocalDate, paymentStatus to enum PaymentStatus, and amount to BigDecimal.

Bind only fields users are permitted to modify. Never bind properties such as totalPrice, ownerId, paymentApproved, or system statuses merely because they exist on the domain object. Those values must be computed or determined server-side. Restricting bindings reduces mass assignment risks and clarifies the data contract between view and flow.

When using formatting annotations like DateTimeFormat or NumberFormat, verify whether the binding component handling the property reads that annotation metadata. Never assume MVC binders and Web Flow binders automatically share identical annotation support if flow builder services or view factories have been customized.

## 7. Number, Date, and Locale Formatting

Conversion bugs frequently happen when an application lacks clear text conventions. The number 1,234 can mean one thousand two hundred thirty-four or one point two three four depending on locale. Date 04/05/2026 can mean May 4 or April 5. Never rely on the JVM's default locale to interpret user input.

For monetary amounts, use BigDecimal instead of float or double whenever exact arithmetic is required. Formatters should explicitly govern decimal marks, grouping separators, and fractional digits. Never turn money into formatted strings and use those strings in internal calculations.

For dates and times, determine the semantic type before picking a formatter:

- LocalDate for calendar dates without a time of day.
- LocalDateTime for date and time without a specific time zone.
- Instant for an absolute point on the timeline.
- ZonedDateTime or OffsetDateTime when time zone or UTC offset matters.

Locale controls how text is read and rendered; time zone controls how instants are interpreted. These two concepts do not replace each other.

Empty values also need consistent rules. An optional date field may convert empty strings to null; a required field should be flagged as missing by validation. Never let converters replace empty strings with today's date or 0, as that hides missing user input.

## 8. Conversion Errors and Validation Errors

When parsing fails, binding can record a conversion error for the corresponding field. For example, a user types abc into the amount field; the system cannot convert it into BigDecimal. That is a binding/conversion error. If the user enters 0.00 and business rules require an amount greater than 0, conversion succeeds while validation fails.

| Scenario | Appropriate handling layer | Expected outcome |
|---|---|---|
| Unreadable date format | Converter/Formatter or binding error | Stay on view and display date input error |
| Optional field left blank | Binder empty/null handling rule | Assign null if the field permits it |
| Negative monetary amount | Validator or business service | Report invalid amount |
| Status code missing from enum | Converter | Report unsupported selection |
| Well-formed ID for non-existent record | Service/repository | Report data not found |
| User lacks permission to edit record | Authorization/service | Deny operation per security policy |

Never catch all conversion failures and return null. Doing so makes malformed input look like a blank field and can let the flow advance with a corrupt model. Throw proper conversion exceptions or let the binding framework record errors, then render localizable message codes.

Validation should run after binding has converted fields to Java types. When errors occur, the flow should stay on the view state or follow a designated correction branch. Transition forward only once data has converted cleanly and passed required rules.

## 9. Direct Comparison Between Legacy and Modern Mechanisms

| Criterion | PropertyEditor and CustomDateEditor | ConversionService and Formatter |
|---|---|---|
| Model | Editor converting text and objects | Service looking up converters/formatters by type |
| Common APIs | setAsText, getAsText | Converter, GenericConverter, Formatter |
| Statefulness | Editors may be mutable and stateful | Converters/Formatters should be designed stateless |
| Locale | Often configured or handled manually inside editor | Formatter receives Locale directly |
| Registration | @InitBinder, registrar, binder initializer | FormatterRegistry, ConversionService bean |
| Reuse | May require registering editor across multiple binders | Easily shared across configured components |
| Testing | Test individual editors and binders | Test converters/formatters and integration binding |
| Legacy compatibility | Fits JavaBeans-based codebases | Supports modern config while coexisting with legacy editors |

Do not treat PropertyEditor as completely obsolete. Spring still supports editors in binding for compatibility with legacy applications. The difference is that ConversionService centralizes typed conversion rules, making them easier to manage and share. During migration, review parsing, formatting, locale, empty-value handling, and error messages together to avoid unintended behavior shifts.

## 10. Migration Roadmap from Legacy Editors

A safe migration proceeds one data type at a time:

1. Locate all @InitBinder methods, PropertyEditorRegistrar, WebBindingInitializer, and CustomDateEditor registrations.
2. Document source types, target types, applicable properties, patterns, locales, null handling, and parse-failure behavior.
3. Classify rules: pure type conversions use Converter; locale-aware text formatting uses Formatter; special cases tied to a single binder can temporarily stay as local editors during transition.
4. Write reusable converters or formatters that hold no request state and do not invoke repositories.
5. Register the conversion service for Spring MVC and configure Spring Web Flow's flow builder services.
6. Run tests covering valid inputs, blank inputs, invalid formats, multiple locales, and boundary values.
7. Remove legacy editors only after confirming all required binders use the new rules.

Do not swap every Date for LocalDate in one sweep if other parts of the system still rely on Date, time zones, or legacy formats. Migrate field by field and keep boundary adapters to minimize risk.

## 11. Testing Conversion and Form Binding

Converters and Formatters should be tested independently before testing the full flow. For Converters, test valid inputs, whitespace, empty strings, and unsupported values. For Formatters, test both parsing and printing across multiple locales.

Example Formatter test:

~~~java
class LocalDateFormatterTests {

    private final LocalDateFormatter formatter =
            new LocalDateFormatter();

    @Test
    void parsesAndPrintsUsingLocale() throws Exception {
        Locale locale = Locale.UK;
        LocalDate date = formatter.parse("15/04/26", locale);

        assertEquals(
                "15/04/26",
                formatter.print(date, locale));
    }
}
~~~

Short date patterns depend on locale and JDK data, so tests should run with an explicit locale. If the application requires a fixed pattern, tests must assert that exact pattern instead of relying on FormatStyle.SHORT.

At the Spring MVC layer, test WebDataBinder or MockMvc to verify form requests actually use the registered conversion service. At the Spring Web Flow layer, launch a flow execution, submit events from a view state, and verify:

- String values bind into the expected Java types.
- Formatters receive the active locale.
- Unbound fields cannot overwrite sensitive properties.
- Conversion errors keep the user on a step where they can fix input.
- Validation executes against converted values.
- The flow transitions to the next state only when data is valid.
- Flow builder services reference the intended conversion service.

A passing converter unit test does not prove the flow registry is configured properly. You need at least one integration test exercising the flow binder to catch cases where MVC uses the converter while Web Flow lacks wiring.

## 12. Common Configuration Pitfalls

| Symptom | Possible cause | How to check |
|---|---|---|
| MVC binds properly, but flow view fails binding | Flow builder services not wired to conversion service | Check flow registry and flow-builder-services |
| Day/month interpreted in wrong order | Fixed pattern mismatch or wrong default locale | Inspect Locale and formatter rules |
| Monetary decimal separator wrong | Browser and server numeric rules disagree | Inspect locale, decimal/grouping separators, and BigDecimal |
| Editor runs in controller, not in flow | Editor registered locally via @InitBinder | Register matching rules for flow builder services |
| Blank string turns into wrong default value | Converter substitutes 0 or today for empty input | Define explicit null/empty rules |
| Invalid input silently ignored | Converter catches errors and returns null | Let binding record conversion errors |
| Two screens convert differently | MVC and Web Flow use separate conversion services or editors | Inspect wiring and integration tests |
| Tests pass but production fails | Different locale, time zone, JDK, or bean config | Specify test environments and verify runtime config |

When debugging, determine whether the request is handled by Spring MVC's binder or a flow view's binder. Then inspect the actual conversion service used by that binder, locally registered editors, the active locale, and error message codes. This pinpoints the failing layer instead of guessing at formatter changes.

## Conclusion

PropertyEditor and CustomDateEditor are familiar mechanisms in older Spring applications, usually registered per binder or property. ConversionService together with Converter and Formatter offers a cleaner modern organization for typed conversions and locale-aware formatting. Spring still supports editors for compatibility, so upgrades should follow each field's observed behavior.

With Spring Web Flow, configure the conversion service on flow builder services and keep it consistent with the rules used by Spring MVC. Test parsing, printing, locales, empty values, binding errors, and post-validation transitions. When conversion is structured properly, strongly typed data flows across states, views render consistently, and users receive actionable error messages right at the input step.
