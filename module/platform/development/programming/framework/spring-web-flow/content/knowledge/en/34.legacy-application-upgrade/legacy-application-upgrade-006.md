# Auditing Legacy Converters and Spring Formatting Mechanisms

## Lesson Objectives

In long-lived Spring Web Flow applications, data conversion logic may be scattered across many places: Spring Binding converters, named converters in XML, `PropertyEditor`s, `@InitBinder`, Spring MVC formatters, and `flow-builder-services` configuration. When upgrading, merely replacing one converter class or adding a formatter to MVC does not guarantee that a `view-state` binds data differently.

Spring Web Flow has used **Spring's type conversion and field formatting system** for almost all conversion needs since version 2.1. Even so, legacy mechanisms still exist for backward compatibility. This lesson helps you inventory and migrate each converter type along its actual execution path, keeping the application working throughout the upgrade.

After this lesson, you will be able to:

1. Distinguish `org.springframework.binding.convert.converters.Converter` from `org.springframework.core.convert.converter.Converter`.
2. Identify legacy converters adapted to Spring `GenericConverter` versus **named converters** still running via the legacy mechanism.
3. Understand why a `converter="..."` attribute on `<binding>` is a signal requiring audit.
4. Distinguish `Converter`, `ConverterFactory`, `GenericConverter`, `Formatter`, and `PropertyEditor`.
5. Bridge a `FormattingConversionService` used in Spring MVC with Spring Binding's `DefaultConversionService` in Web Flow.
6. Migrate locale-aware string formatting logic to `Formatter`, annotations, or dedicated value types.
7. Retain legacy converters during a transition phase without accidentally registering them into the wrong registry.
8. Plan testing and removal of named converters once equivalent behavior is confirmed.

## 1. Context: From Legacy Conversion Mechanisms to Spring Type Conversion

In older Web Flow versions, data binding could rely on `java.beans.PropertyEditor` and Spring Binding's own converter mechanism. When Spring introduced `core.convert` and field formatting, Web Flow gradually moved toward sharing the same mechanism with Spring MVC.

According to Spring Web Flow documentation, starting from version **2.1**, Web Flow uses Spring's type conversion and formatting system for nearly all conversion needs. This allows Spring MVC and Web Flow to share converters and formatters. However, certain legacy APIs were retained so existing applications can upgrade incrementally.

### Mechanisms That May Coexist in a Legacy Application

| Mechanism | Representative API | Common Location | Upgrade Status |
| --- | --- | --- | --- |
| Spring Binding converter | `org.springframework.binding.convert.converters.Converter` | `DefaultConversionService` subclass | Unnamed converters can still be adapted into Spring type conversion |
| Named Spring Binding converter | `addConverter("id", converter)` | `<binding converter="id"/>` | Backward-compatible, deprecated; outside Spring type conversion |
| Spring core converter | `org.springframework.core.convert.converter.Converter` | `ConversionService`/`ConverterRegistry` | Recommended mechanism for object-to-object conversion |
| Spring formatter | `org.springframework.format.Formatter` | `FormattingConversionService` | Recommended mechanism for locale-aware string parsing/printing |
| `PropertyEditor` | `java.beans.PropertyEditor` | `PropertyEditorRegistrar`, `@InitBinder`, `FormAction` | Legacy API; check registration scope and thread safety |
| Formatting annotations | `@DateTimeFormat`, `@NumberFormat` | Model fields/properties | Used with a configured Spring formatting service |

**Key point:** not every converter in the Spring Binding package was removed. The documentation sharply distinguishes converters registered without a name from converters registered with an ID. Named converters are the exception that is not adapted into Spring type conversion.

## 2. Distinguishing Two Interfaces Named `Converter`

A common source of confusion is that both Spring Binding and Spring Framework define an interface named `Converter`, but their packages, signatures, and registration differ.

### 2.1. Legacy Spring Binding Converter

Suppose the application has a simple value object:

```java
public record CustomerCode(String value) {
    public CustomerCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Customer code is required");
        }
    }
}
```

```java
import org.springframework.binding.convert.converters.Converter;

public class LegacyStringToCustomerCodeConverter implements Converter {

    @Override
    public Class<?> getSourceClass() {
        return String.class;
    }

    @Override
    public Class<?> getTargetClass() {
        return CustomerCode.class;
    }

    @Override
    public Object convertSourceToTargetClass(
            Object source, Class<?> targetClass) {
        if (source == null) {
            return null;
        }
        String value = source.toString().trim();
        return value.isEmpty() ? null : new CustomerCode(value);
    }
}
```

This is the Spring Binding API:

- `getSourceClass()` declares the input type.
- `getTargetClass()` declares the target type.
- `convertSourceToTargetClass(...)` performs the conversion.
- A converter can declare an interface or abstract class as the source type to accept matching subtypes.

A one-way converter can implement `Converter`. If reverse conversion is needed, Spring Binding provides the `TwoWayConverter` interface. Do not assume every legacy converter can format back to a string.

### 2.2. Spring Framework Converter

```java
import org.springframework.core.convert.converter.Converter;

public class StringToCustomerCodeConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }
        return new CustomerCode(source.trim());
    }
}
```

This is the Spring Core API:

- Source and target types are declared using generics.
- The method is `convert(S source)`.
- The converter is registered with Spring's `ConverterRegistry`/`ConversionService`.
- This is general object-to-object conversion; it does not provide locale-based formatting on its own.

### Quick Comparison

| Criterion | Spring Binding `Converter` | Spring Core `Converter<S,T>` |
| --- | --- | --- |
| Package | `org.springframework.binding.convert.converters` | `org.springframework.core.convert.converter` |
| Signature | `convertSourceToTargetClass(Object, Class<?>)` | `convert(S)` |
| Type declaration | `getSourceClass()` and `getTargetClass()` | Generics `S`, `T` |
| Registration | Spring Binding `DefaultConversionService` | Spring `ConverterRegistry` |
| Web Flow compatibility | Adapter exists for unnamed registration | Direct Spring type conversion mechanism |
| Recommendation for new code | Keep temporarily only for compatibility | Should use |

**Do not swap imports mechanically.** A class may stop compiling or have mismatched method signatures after changing imports, or the converter may end up registered in a different service than the one `view-state` uses.

## 3. Two Legacy Converter Registration Styles With Different Behavior

This is the most critical distinction when inventorying an application.

### 3.1. Registering an Unnamed Legacy Converter

Spring Web Flow documentation states that a converter of type `org.springframework.binding.convert.converters.Converter` registered via `addConverter(converter)` can continue to be used. Web Flow adapts it into a Spring `GenericConverter` and registers it with Spring's `org.springframework.core.convert.ConversionService`.

```java
import org.springframework.binding.convert.service.DefaultConversionService;
import org.springframework.binding.convert.converters.Converter;

public class LegacyAwareConversionService extends DefaultConversionService {

    public LegacyAwareConversionService() {
        addConverter(new LegacyStringToCustomerCodeConverter());
    }
}
```

In this example, `LegacyStringToCustomerCodeConverter` implements the legacy Spring Binding interface. Calling `addConverter(converter)` passes no ID; the converter is adapted to participate in source/target type-pair conversion.

This is a **compatibility bridge**, not a reason to keep writing new converters with the old API. When modifying logic, prefer migrating to a Spring Core `Converter` or `Formatter`.

### 3.2. Registering a Named Converter

A legacy application may contain:

```java
import org.springframework.binding.convert.service.DefaultConversionService;

public class ApplicationConversionService
        extends DefaultConversionService {

    public ApplicationConversionService() {
        addDefaultConverters();
        addDefaultAliases();
        addConverter("customerCode", new LegacyStringToCustomerCodeConverter());
    }
}
```

And in a flow:

```xml
<view-state id="editCustomer" model="customer">
    <binder>
        <binding property="customerCode"
                 required="true"
                 converter="customerCode" />
    </binder>
</view-state>
```

Here `converter="customerCode"` references a **named converter**. Per Web Flow documentation:

- Named converters are not supported by Spring type conversion.
- This converter is not adapted into Spring's `ConversionService`.
- The legacy mechanism still runs along its own separate path for backward compatibility.
- The named converter mechanism is deprecated, and applications are advised to migrate to Spring type conversion/formatting.

In other words, a flow might still work via a named converter while Spring MVC already uses a new formatter. In that state, the same data type may be parsed differently depending on whether a request flows through MVC or Web Flow.

### 3.3. Do Not Confuse `addConverter` With `addConverter(id, ...)`

| Call | Meaning | Conversion Path |
| --- | --- | --- |
| `addConverter(legacyConverter)` | Registers an unnamed legacy converter | Adapted into Spring type conversion |
| `addConverter("customerCode", legacyConverter)` | Registers a converter by ID | Legacy named converter path |
| `registry.addConverter(springConverter)` | Registers a Spring Core converter | Spring type conversion |
| `registry.addFormatter(formatter)` | Registers a Spring formatter | Spring type conversion + formatting |

Seeing `addConverter` in source code is not enough. Check which overload is called and whether a matching `converter="..."` attribute exists in XML.

## 4. Spring Binding's `DefaultConversionService` Is Not Spring's `ConversionService`

Two classes share nearly identical names in different packages:

```java
// Spring Binding / Web Flow
org.springframework.binding.convert.service.DefaultConversionService

// Spring Framework
org.springframework.core.convert.support.DefaultConversionService
```

Do not confuse these two imports.

### Role of Spring Binding `DefaultConversionService`

Spring Binding provides an adapter/service for Web Flow. Since Web Flow 2.1, most conversions delegate to Spring type conversion. Its constructor accepts a Spring `org.springframework.core.convert.ConversionService` as a delegate:

```java
org.springframework.binding.convert.service.DefaultConversionService(
        org.springframework.core.convert.ConversionService delegate)
```

Thus, when configuring Web Flow:

```xml
<bean id="webFlowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>
```

`webFlowConversionService` is the Spring Binding–layer service; `applicationConversionService` is the real Spring conversion service containing your new converters and formatters. The wrapper integrates Web Flow with Spring Binding's API while delegating standard conversions to Spring Framework.

### Where Do Default Converters Come From?

API documentation notes that since Web Flow 2.1, `DefaultConversionService.addDefaultConverters()` no longer registers default Spring Binding converters. Default conversions rely on Spring type conversion. Therefore:

- You do not need to copy an old converter list into every flow.
- Do not assume Spring Binding's `DefaultConversionService` maintains a standalone default set like in very old applications.
- When a conversion is missing, inspect the Spring delegate and its registered formatters/converters.
- Also check aliases if the app uses type names in expressions or legacy mappings.

## 5. Inventory the Application Before Editing

Before upgrading, list every conversion registration and usage site. The goal is to know which converters are still needed, which duplicate Spring defaults, and which still run along a deprecated path.

### 5.1. Keywords to Search in Code and XML

| Keyword | What to Inspect |
| --- | --- |
| `org.springframework.binding.convert.converters.Converter` | Do classes still implement the legacy converter? |
| `org.springframework.binding.convert.service.DefaultConversionService` | Are there custom subclasses or beans? |
| `addConverter(` | Is the ID overload or unnamed overload being called? |
| `converter="` | Do any bindings depend on named converters? |
| `PropertyEditorSupport` | Are there custom editors with mutable state? |
| `PropertyEditorRegistrar` | Are editors registered in MVC, `FormAction`, or binders? |
| `registerCustomEditors` | Is there legacy conversion logic needing migration? |
| `@InitBinder` | Which editors/formatters are MVC controllers configuring? |
| `@DateTimeFormat`, `@NumberFormat` | Are annotations recognized by the active service? |
| `FormattingConversionServiceFactoryBean` | Is a shared formatter service already configured? |
| `mvc:annotation-driven` | Which conversion-service bean does MVC use? |
| `flow-builder-services` | Which conversion service does Web Flow use? |

Example search across a repository using ripgrep:

```bash
rg -n "binding\.convert\.converters\.Converter|addConverter\(|converter=\"|PropertyEditorSupport|PropertyEditorRegistrar|registerCustomEditors|@InitBinder|@DateTimeFormat|FormattingConversionServiceFactoryBean|flow-builder-services" .
```

If the repository is large, narrow the scope to application source and config directories. During the inventory, inspect not only where converters are declared, but also **where they are used**: flow XMLs, form models, controllers, and test fixtures.

### 5.2. Build an Inventory Table

| Converter/Editor | Source → Target | Registration Site | Usage Site | Priority |
| --- | --- | --- | --- | --- |
| `StringToCustomerCodeConverter` | `String` → `CustomerCode` | Binding service, unnamed | `customerCode` | Keep temporarily, then migrate |
| `LegacyDateEditor` | `String` ↔ `Date` | `@InitBinder` | MVC forms | Migrate to formatter |
| `money` named converter | `String` → `Money` | `addConverter("money", ...)` | `<binding converter="money"/>` | High, deprecated |
| `StringToStatusConverter` | `String` → `Status` | Spring core registry | MVC and Web Flow | Keep, test |
| `LocalDateFormatter` | `String` ↔ `LocalDate` | `FormattingConversionService` | Date fields | Keep, standardize registration |

Also note:

- Which locales are used?
- Is the pattern fixed or locale-dependent?
- Is an empty value parsed as `null`, an empty string, or an error?
- Is parsing case-sensitive?
- Is whitespace trimmed?
- Which binding error is produced on parse failure?
- Does the view need to print the object back into a string?
- Does the converter query a database or depend on request/user state?

These are differences that can alter post-upgrade behavior even when both versions compile.

## 6. Choosing the Right New Abstraction for Your Needs

Spring has a unified `ConversionService` system, yet its abstractions serve different goals.

| Abstraction | Conversion | Locale | Example |
| --- | --- | --- | --- |
| `Converter<S,T>` | Object → object | No locale parameter | `String` → `CustomerCode` |
| `ConverterFactory<S,R>` | One source type to a family of target types | No | `String` → various enums |
| `GenericConverter` | Multiple source/target pairs; can inspect metadata | Not directly | Collections/maps or complex conversions |
| `Formatter<T>` | String ↔ object | Yes | `20/05/2026` ↔ `LocalDate` |
| `AnnotationFormatterFactory<A>` | Annotation-driven formatter | Yes | Fields with custom patterns |
| `PropertyEditor` | String ↔ object via JavaBeans API | No standard locale contract | Legacy API |

### 6.1. Use `Converter` for Object-to-Object Conversion

```java
import org.springframework.core.convert.converter.Converter;

public class StringToCustomerCodeConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        if (source == null || source.isBlank()) {
            return null;
        }
        return new CustomerCode(source.trim());
    }
}
```

Use `Converter` when the logic only needs the input and output types—for example, parsing an identifier, converting an ID to a value object, or mapping an enum.

If the conversion depends on the current user, database, locale, or request state, consider decoupling that logic from the converter. A converter should be deterministic, easy to test, and stateless across requests.

### 6.2. Use `Formatter` for Input/Display Values

```java
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.text.ParseException;
import java.time.LocalDate;
import java.util.Locale;

import org.springframework.format.Formatter;

public class LocalDateDmyFormatter implements Formatter<LocalDate> {

    private DateTimeFormatter formatter(Locale locale) {
        return DateTimeFormatter.ofPattern("dd/MM/uuuu", locale)
                .withResolverStyle(ResolverStyle.STRICT);
    }

    @Override
    public LocalDate parse(String text, Locale locale)
            throws ParseException {
        if (text == null || text.isBlank()) {
            return null;
        }
        try {
            return LocalDate.parse(text, formatter(locale));
        } catch (DateTimeParseException ex) {
            ParseException parseException =
                    new ParseException("Invalid date", 0);
            parseException.initCause(ex);
            throw parseException;
        }
    }

    @Override
    public String print(LocalDate value, Locale locale) {
        return value == null ? "" : formatter(locale).format(value);
    }
}
```

`Formatter` fits web forms well because it handles both directions:

- `parse`: turns user-submitted text into an object.
- `print`: turns a model object into display text.

`DateTimeFormatter` is immutable and thread-safe. If using `SimpleDateFormat` inside a singleton formatter, create a fresh instance per invocation or ensure thread safety; never share a mutable `SimpleDateFormat` across requests.

### 6.3. Use `@DateTimeFormat` for Fields With Explicit Patterns

```java
public class BookingForm {

    @DateTimeFormat(pattern = "dd/MM/uuuu")
    private LocalDate checkinDate;

    // Getter/setter
}
```

Annotations work well when formatting is metadata on the property itself. They let MVC and Web Flow apply identical rules if both use an annotation-aware conversion service.

Do not rely on annotations if Web Flow's active conversion service is not wired to Spring's formatting service or if the app uses an expression parser that lacks full support for formatting annotations.

### 6.4. Use `GenericConverter` When Metadata Is Required

`GenericConverter` fits cases where a converter handles multiple type pairs or needs to inspect a field's `TypeDescriptor`, such as annotation metadata. Do not pick it merely because its API is more general; simpler `Converter` and `Formatter` implementations are easier to understand and test.

## 7. Migrating Named Converters to Spring ConversionService

Suppose a legacy application has:

```xml
<view-state id="editCustomer" model="customer">
    <binder>
        <binding property="customerCode"
                 required="true"
                 converter="customerCode" />
    </binder>
</view-state>
```

And the converter is registered with:

```java
addConverter("customerCode", new StringToCustomerCodeConverter());
```

Migrate in steps:

1. Identify the converter's real source and target types.
2. Implement a Spring Core `Converter<String, CustomerCode>` or `Formatter<CustomerCode>` as appropriate.
3. Register it in the `FormattingConversionService`/`ConversionService` used by Web Flow.
4. Remove the `converter="customerCode"` attribute from `<binding>`.
5. Preserve `required`, binder allowlists, and other validations as before.
6. Test parsing, printing, empty values, errors, and locales.

Updated XML after migration:

```xml
<view-state id="editCustomer" model="customer">
    <binder>
        <binding property="customerCode" required="true" />
    </binder>
</view-state>
```

Spring selects converters by source/target type rather than an XML converter ID. Therefore, if one target type requires different formats per field, use metadata-driven annotations/formatters or separate value objects to distinguish their semantics.

### When Different Fields Require Different Formats

Suppose `invoiceDate` uses `dd/MM/uuuu`, while `birthDate` uses another format. Legacy named converters could let two bindings call two different converter IDs. When moving to Spring formatting, consider:

- `@DateTimeFormat(pattern=...)` on each field.
- `AnnotationFormatterFactory` if a custom annotation is needed.
- Two separate value objects if they genuinely carry distinct semantics.
- A shared `Formatter` if formats match.

Do not register two converters for the same source/target types hoping Spring will guess which field wants which. You need metadata or an explicit selection rule.

## 8. Sharing the Conversion Service Between Spring MVC and Web Flow

This is a configuration step frequently missed during upgrades.

### 8.1. Why Configuring MVC Alone Is Not Enough

Spring MVC can create a `FormattingConversionService` via `<mvc:annotation-driven/>`. Spring Web Flow also has its own `DefaultConversionService` delegating to a `FormattingConversionService`. By default, Web Flow's instance is not necessarily the same instance as MVC's.

Before custom formatters are registered, this difference may stay hidden. Once you add a custom formatter to MVC, controllers may bind cleanly while a `view-state` still reports `typeMismatch`.

### 8.2. Shared XML Configuration

```xml
<bean id="applicationConversionService"
      class="com.example.config.ApplicationConversionServiceFactoryBean" />

<mvc:annotation-driven
        conversion-service="applicationConversionService" />

<bean id="webFlowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        conversion-service="webFlowConversionService" />

<webflow:flow-registry
        id="flowRegistry"
        flow-builder-services="flowBuilderServices">
    <webflow:flow-location
            path="/WEB-INF/flows/customer/customer.xml" />
</webflow:flow-registry>
```

Roles:

- `applicationConversionService`: Spring formatting/conversion service holding new formatters and converters.
- `mvc:annotation-driven`: configures Spring MVC to use that service.
- `webFlowConversionService`: Spring Binding wrapper delegating to the same service.
- `flow-builder-services`: supplies the wrapper during flow building.
- `flow-registry`: must reference that exact `flowBuilderServices`.

This is an illustrative config; the app must declare matching XML namespaces/schemas and verify only one registry actually serves those flows.

### 8.3. Creating a Factory Bean to Register Formatters

```java
import org.springframework.format.FormatterRegistry;
import org.springframework.format.datetime.standard.DateTimeFormatterRegistrar;
import org.springframework.format.support.FormattingConversionServiceFactoryBean;

public class ApplicationConversionServiceFactoryBean
        extends FormattingConversionServiceFactoryBean {

    @Override
    protected void installFormatters(FormatterRegistry registry) {
        DateTimeFormatterRegistrar registrar =
                new DateTimeFormatterRegistrar();
        registrar.setUseIsoFormat(true);
        registrar.registerFormatters(registry);

        registry.addFormatter(new LocalDateDmyFormatter());
        registry.addConverter(new StringToCustomerCodeConverter());
    }
}
```

In this example:

- `DateTimeFormatterRegistrar` registers formatters for `java.time` types.
- `LocalDateDmyFormatter` serves fields with a custom date format.
- `StringToCustomerCodeConverter` is a Spring Core converter.

If `LocalDateDmyFormatter` and a default formatter both target `LocalDate`, define explicit precedence and registration order for your Spring version. In general, avoid registering conflicting formatters for the same type pair and relying on accidental ordering.

### 8.4. Keeping a Legacy Spring Binding Converter During Transition

If an old converter cannot be rewritten immediately, the Web Flow wrapper can register an unnamed legacy converter via the adapter:

```java
import org.springframework.binding.convert.service.DefaultConversionService;

public class TransitionalWebFlowConversionService
        extends DefaultConversionService {

    public TransitionalWebFlowConversionService(
            org.springframework.core.convert.ConversionService delegate) {
        super(delegate);
        addConverter(new LegacyStringToCustomerCodeConverter());
    }
}
```

Bean XML:

```xml
<bean id="webFlowConversionService"
      class="com.example.config.TransitionalWebFlowConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>
```

`LegacyStringToCustomerCodeConverter` must implement `org.springframework.binding.convert.converters.Converter`. Calling `addConverter(legacyConverter)` without an ID adapts it into Spring type conversion. This provides a temporary way to retain an unmigrated converter while sharing the Spring delegate.

Do not call:

```java
addConverter("customerCode", new LegacyStringToCustomerCodeConverter());
```

if the goal is bringing the converter into Spring type conversion. The overload taking an ID keeps running under the legacy named converter path.

### 8.5. Can New Formatters and Legacy Converters Coexist?

Yes. Web Flow docs allow:

- Registering new Spring `Formatter`s in `applicationConversionService`.
- Registering unnamed legacy Spring Binding converters in `webFlowConversionService`.

This supports incremental migration. However, track every remaining legacy converter and set a removal target; otherwise, the compatibility bridge can harden into permanent technical debt.

## 9. Migrating `PropertyEditor` and `@InitBinder`

A legacy app might use:

```java
public class CustomerCodeEditor extends PropertyEditorSupport {

    @Override
    public void setAsText(String text) {
        setValue(new CustomerCode(text.trim()));
    }

    @Override
    public String getAsText() {
        CustomerCode value = (CustomerCode) getValue();
        return value == null ? "" : value.value();
    }
}
```

In Spring MVC, the editor may be registered via `@InitBinder`:

```java
@InitBinder
public void initBinder(WebDataBinder binder) {
    binder.registerCustomEditor(
            CustomerCode.class, new CustomerCodeEditor());
}
```

This editor is registered for that binder/controller. It does not automatically become a Spring Web Flow converter.

### Why Migrate to `Formatter`?

`PropertyEditor` is a legacy JavaBeans API:

- Converts through mutable internal state on the editor.
- Is typically stateful and should not be shared across requests.
- Lacks a standard `Locale` parameter in its contract.
- Registration can be tied to specific controllers or binders.

`Formatter<T>` cleanly separates `parse` and `print`, accepts `Locale`, and registers into a shared conversion service.

### Migration Paths

| Legacy PropertyEditor | Replacement Direction |
| --- | --- |
| `setAsText(String)` | `Formatter.parse(String, Locale)` or `Converter.convert(String)` |
| `getAsText()` | `Formatter.print(T, Locale)` |
| Date/time patterns | `DateTimeFormatter`/`@DateTimeFormat` |
| Enum/value object parsing | Spring Core `Converter` |
| Locale-dependent formatting | Spring `Formatter` |
| Editor needing annotation metadata | `AnnotationFormatterFactory` |

Do not delete `@InitBinder` until confirming all controllers use the new formatters. You can retain an editor for a special endpoint during transition, but test MVC and Web Flow paths separately.

### The Case of Web Flow's `FormAction`

The `FormAction` API still exposes hooks to register `PropertyEditor`s on the data binder it creates. This is a specialized legacy extension point. If the application still uses `FormAction` or custom actions relying on `PropertyEditorRegistry`, inventory them separately; do not assume swapping the conversion service automatically eliminates editors used inside legacy actions.

For new code, prefer the shared Spring conversion/formatting service. If a `PropertyEditor` must stay, instantiate a fresh one per binder and never share mutable editors as singletons.

## 10. Locale-Aware Formatting and Annotations

### 10.1. A `Converter` Is Not a Formatter

Converters transform one object type to another. Formatters handle input/display strings in the UI with locale awareness.

Example:

```text
String "1.234,50" + locale de-DE → BigDecimal
BigDecimal 1234.50 + locale vi-VN → string formatted per Vietnamese conventions
```

A custom `String → BigDecimal` converter would have to guess decimal and grouping separators. A `Formatter<BigDecimal>` receiving `Locale` expresses the intent clearly.

### 10.2. Formatting Annotations

```java
public class InvoiceForm {

    @NumberFormat(pattern = "#,##0.00")
    private BigDecimal amount;

    @DateTimeFormat(pattern = "dd/MM/uuuu")
    private LocalDate invoiceDate;

    // Getter/setter
}
```

Spring provides `@NumberFormat` and `@DateTimeFormat`. Placing annotations on model properties specifies how to parse and display them. For annotations to work in Web Flow, ensure:

1. The model is declared on the `view-state`.
2. The flow builder uses the right conversion service.
3. Corresponding formatters are registered.
4. The app's expression parser and view binding mechanism support the features used.

### 10.3. Check the Expression Parser When Annotations Do Not Apply

Spring EL integrates with Spring type conversion and supports generic type discovery and formatting annotations better than Unified EL in some scenarios. If a legacy app switched its expression parser from Spring EL to Unified EL, recheck binding and formatting annotations rather than checking EL syntax alone.

Do not swap the system-wide expression parser just to fix a single formatting bug. First isolate whether the issue lies in converter registration, `flow-builder-services`, annotations, or the expression parser.

## 11. Behavioral Changes to Watch When Upgrading

A new converter can compile while subtly altering how inputs are processed. Check these edge cases:

| Case | Questions to Verify |
| --- | --- |
| `null` | Does the converter accept `null`? Does Spring skip it or return `null`? |
| Empty string | Does `""` become `null`, an empty object, or an error? |
| Whitespace | Is input trimmed before parsing? |
| Locale | Does `1,234` mean one thousand two hundred thirty-four or one point two three four? |
| Case sensitivity | Are enums/codes case-sensitive? |
| Invalid value | Which exception is thrown and how is the binding message rendered? |
| Reverse printing | Can the view re-display the bound value in the expected format? |
| Collections | Are elements converted individually and in order? |
| Generic types | Is the collection's element type resolved accurately? |
| Annotations | Are `@DateTimeFormat`/`@NumberFormat` applied? |
| Multiple converters | Do multiple converters for the same source/target create ambiguity? |
| Security | Could clients unexpectedly bind sensitive fields? |

### Required Binding Does Not Replace a Converter

```xml
<binder>
    <binding property="invoiceDate" required="true" />
</binder>
```

`required="true"` checks mandatory presence during binding. It does not dictate date format and does not replace a formatter. If text fails to parse, that is a conversion/binding error; if it parses into a valid type that violates business rules, that is a validation error.

### Do Not Silently Turn Conversion Errors Into Default Values

For instance, a converter returning `BigDecimal.ZERO` on a malformed money string can trick the app into thinking the user entered 0. Return a conversion error so the user can fix it, unless the business contract explicitly mandates a default value.

## 12. Phased Safe Upgrade Roadmap

You do not have to replace every converter in one shot. Split the work by risk and usage.

### Wave 1 — Inventory and Capture Current Behavior

- Locate every converter, named converter, `PropertyEditor`, and `@InitBinder`.
- List which flows and fields use each converter.
- Record input/output formats, locales, empty-value handling, and error messages.
- Write characterization tests for current behavior.

### Wave 2 — Synchronize MVC and Web Flow Services

- Identify MVC's `applicationConversionService`.
- Create a Spring Binding wrapper delegating to that service.
- Configure `flow-builder-services` for the active registry.
- Verify one MVC field and one Web Flow field share the same formatter.

### Wave 3 — Migrate Directly Convertible Unnamed Converters

- Migrate simple converters to Spring Core `Converter`.
- Migrate string parse/print fields to `Formatter`.
- Register them in the shared conversion service.
- Retain unnamed legacy converters where not yet migrated and document why.

### Wave 4 — Remove Named Converters

- Convert each `converter="id"` to a type-based converter/formatter.
- Remove the `converter` attribute from bindings.
- If fields need distinct formats, use annotation/formatter metadata or value objects.
- Delete `addConverter("id", ...)` calls once unreferenced.

### Wave 5 — Migrate PropertyEditors

- Convert web form editors to `Formatter`.
- Convert object-to-object editors to `Converter`.
- Keep editors inside legacy extension points if not yet replaceable and test them separately.
- Never share mutable editors across requests.

### Wave 6 — Regression Testing and Config Cleanup

- Run flow and MVC test suites.
- Check locales, parse/print, empty values, and binding errors.
- Remove legacy adapters/beans once no old converters remain.
- Remove unused imports and dependencies after confirming no consumers remain.
- Update operational docs and conventions for writing new converters.

### Sample Migration Matrix

| Component | Current | Target | Completion Criteria |
| --- | --- | --- | --- |
| `customerCode` named converter | `addConverter("customerCode", ...)` | Spring Core `Converter` | No remaining `converter="customerCode"` |
| `LegacyDateEditor` | `@InitBinder` | `Formatter<LocalDate>` | MVC and flow bind identical format |
| `MoneyConverter` legacy Binding | `addConverter(converter)` | `Formatter<Money>` | Legacy adapter no longer used |
| Enum converter | Custom Binding converter | Spring default or `ConverterFactory` | Case/invalid behavior tested |
| Number formatting | `PropertyEditor` | `@NumberFormat`/Formatter | Consistent locale and parse/print |

## 13. Post-Migration Testing

A migration is complete only when behavior is confirmed where the conversion service is actually used—not just when standalone converter unit tests pass.

### 13.1. Converter Unit Test

```java
class StringToCustomerCodeConverterTest {

    private final StringToCustomerCodeConverter converter =
            new StringToCustomerCodeConverter();

    @Test
    void trimsCode() {
        assertEquals(
                new CustomerCode("AB-123"),
                converter.convert("  AB-123  "));
    }
}
```

Standalone converter tests verify conversion rules and edge cases like `null`, empty strings, whitespace, and malformed inputs.

### 13.2. Bidirectional Formatter Test

```java
class LocalDateDmyFormatterTest {

    private final LocalDateDmyFormatter formatter =
            new LocalDateDmyFormatter();

    @Test
    void parsesAndPrintsDate() throws ParseException {
        Locale locale = Locale.forLanguageTag("vi-VN");
        LocalDate value = formatter.parse("20/05/2026", locale);

        assertEquals(LocalDate.of(2026, 5, 20), value);
        assertEquals("20/05/2026", formatter.print(value, locale));
    }
}
```

Also test invalid dates, different locales, empty strings, and formats with or without leading zeros.

### 13.3. `ConversionService` Test

```java
assertTrue(conversionService.canConvert(
        String.class, CustomerCode.class));

CustomerCode code = conversionService.convert(
        "AB-123", CustomerCode.class);

assertEquals(new CustomerCode("AB-123"), code);
```

For formatters, test both parse and print directions through the conversion service or formatter registry.

### 13.4. Real Spring Web Flow Test

In a flow test:

1. Launch the flow and enter `editCustomer`.
2. Send request parameter `customerCode=AB-123`.
3. Verify the model receives `CustomerCode`, not `String`.
4. Send an invalid value and confirm the flow stays on the view with a binding error.
5. Verify the formatter prints the value back to the view in the expected format.
6. Confirm no dependency on named converters remains in XML.

### 13.5. Spring MVC Test

Test a controller using the same model/field and the same conversion service. If MVC and Web Flow yield different results, inspect the service instances, annotations, binders, and expression parser.

### 13.6. Application-Wide Compatibility Testing

| Category | Cases |
| --- | --- |
| Flow | All flows with `view-state model` and custom bindings |
| MVC | Controllers using `@ModelAttribute`, `@RequestParam`, `@InitBinder` |
| Locale | `vi-VN`, `en-US`, and supported application locales |
| Invalid input | Empty strings, whitespace, bad formats, out-of-range values |
| Collections | Lists, Sets, arrays, and nested properties |
| Date/number | Dates, times, decimals, currencies, and timezones |
| Security | Undeclared sensitive fields cannot be bound |
| Error display | Message codes, field errors, and global errors |
| Runtime | No converter ambiguity or context startup failures |

Do not run only happy-path tests. A replacement converter may parse common inputs correctly while dropping error messages or altering empty-string behavior.

## 14. Common Upgrade Pitfalls

### 14.1. MVC Has the Formatter but Web Flow Still Reports `typeMismatch`

**Cause:** Web Flow's `DefaultConversionService` delegates to a different instance.

**Fix:** Configure `flow-builder-services` so the wrapper delegates to the exact `applicationConversionService` used by MVC.

### 14.2. Named Converter Stops Being Invoked After Switching Services

**Cause:** named converters do not belong to Spring type conversion. They are invoked only through the legacy compatibility path.

**Fix:** migrate the logic to a Spring `Converter`/`Formatter`, register it in the shared service, and remove `converter="..."`.

### 14.3. Legacy Converter Is Registered but Never Runs

**Cause:** called the wrong overload `addConverter(String, Converter)` or registered the bean on a service not used by the flow registry.

**Fix:** check the overload, inspect the bean's actual class, and confirm `flow-builder-services` references the right service.

### 14.4. Importing the Wrong `DefaultConversionService`

**Cause:** used the Spring Core class instead of the Spring Binding wrapper or vice versa.

**Fix:** check the fully qualified class name. Web Flow's wrapper lives in `org.springframework.binding.convert.service`.

### 14.5. Formatter Parses Only and Does Not Print

**Cause:** used a one-way `Converter` for a field that needs to be re-rendered in a form.

**Fix:** implement `Formatter<T>` or register matching bidirectional conversions.

### 14.6. Two Formatters Handle the Same Type

**Cause:** both a global formatter and a custom formatter are registered for the same target type without a clear selection rule.

**Fix:** standardize on one format, use annotation metadata for special fields, or split into distinct value objects.

### 14.7. Singleton PropertyEditor Causes Concurrent Request Bugs

**Cause:** the editor holds internal mutable state and is shared across multiple requests.

**Fix:** use a thread-safe `Formatter`, or create a fresh `PropertyEditor` per binder/request if forced to keep the old API.

### 14.8. Swapping Converters Changes Validation Behavior

**Cause:** empty strings, nulls, or parse errors are handled differently than before.

**Fix:** write characterization tests prior to migration, then test binding errors and validation afterward.

### 14.9. Annotations Do Not Work Under Unified EL

**Cause:** the application uses an expression parser that lacks full formatting-annotation integration compared to Spring EL.

**Fix:** inspect the expression parser, conversion service, and Web Flow configuration before changing parsers.

## 15. Hands-On Exercise

A legacy CRM application has the model:

```java
public class CustomerForm {
    private CustomerCode code;
    private LocalDate birthDate;
    private BigDecimal creditLimit;
}
```

Flow XML:

```xml
<view-state id="editCustomer" model="customer">
    <binder>
        <binding property="code"
                 required="true"
                 converter="customerCode" />
        <binding property="birthDate"
                 required="true"
                 converter="legacyDate" />
        <binding property="creditLimit"
                 converter="money" />
    </binder>
</view-state>
```

Legacy Spring configuration:

```java
public class CustomerConversionService
        extends DefaultConversionService {

    public CustomerConversionService() {
        addDefaultConverters();
        addDefaultAliases();
        addConverter("customerCode", new CustomerCodeConverter());
        addConverter("legacyDate", new LegacyDateConverter());
        addConverter("money", new MoneyConverter());
    }
}
```

**Tasks:**

1. Identify that all three converters use the named converter overload.
2. Choose `Converter<String, CustomerCode>` for the customer code.
3. Choose `Formatter<LocalDate>` or `@DateTimeFormat` for the birth date.
4. Choose `Formatter<BigDecimal>` if money formatting is locale-dependent.
5. Configure a single shared `FormattingConversionService` for MVC and Web Flow.
6. Remove `converter="..."` after registering the new converters/formatters.
7. Write tests for `vi-VN`, `en-US`, empty strings, invalid inputs, and reverse printing.
8. Verify that the binder permits only the three required fields.

**Self-Check Questions:**

- Why can unnamed legacy converters keep working while named converters are deprecated?
- How does `DefaultConversionService` in `org.springframework.binding.convert.service` differ from the class of the same name in Spring Core?
- Why is `Formatter` better suited than `Converter` for dates and monetary amounts entered in forms?
- Why does configuring `<mvc:annotation-driven>` alone not guarantee Web Flow uses the same formatters?
- When should you temporarily keep a Spring Binding converter via the adapter?

## 16. Key Takeaways

- Spring Web Flow has used Spring type conversion/formatting for nearly all conversion needs since version 2.1.
- `org.springframework.binding.convert.converters.Converter` and `org.springframework.core.convert.converter.Converter` are two different interfaces.
- Spring Binding converters registered via `addConverter(converter)` can be adapted into Spring `GenericConverter`.
- Named converters registered via `addConverter("id", converter)` and referenced with `<binding converter="id"/>` are legacy, deprecated, and excluded from Spring type conversion.
- Spring Binding's `DefaultConversionService` is a wrapper for Web Flow; it can delegate to Spring's `FormattingConversionService`.
- Share a single `applicationConversionService` between Spring MVC and Web Flow via `flow-builder-services`.
- Use Spring Core `Converter` for object-to-object conversion; use `Formatter` for locale-aware string parsing/printing.
- `PropertyEditor` is a mutable legacy API; if it must remain, scope its lifecycle to each binder/request.
- Migrate incrementally: inventory → share conversion service → migrate converters → drop named bindings → migrate editors → regression tests.
- Test both MVC and flows, parse/print, locales, empty input, binding errors, and security allowlists.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Upgrading to Spring 3 Type Conversion and Formatting](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#upgrading-to-spring-3-type-conversion-and-formatting): legacy converters, named converters, and migration recommendations.
- [Spring Web Flow 3.0.2 Reference Guide — Configuring Type Conversion and Formatting](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#configuring-type-conversion-and-formatting): sharing `FormattingConversionService` between MVC and Web Flow.
- [Spring Web Flow 3.0.1 API — `GenericConversionService`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/convert/service/GenericConversionService.html): adapter for Spring Binding converters and difference from named converter overloads.
- [Spring Web Flow 3.0.1 API — Spring Binding `Converter`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/convert/converters/Converter.html): legacy converter signature and contract.
- [Spring Framework Reference — Spring Field Formatting](https://docs.spring.io/spring-framework/reference/core/validation/format.html): `Converter`, `Formatter`, `ConversionService`, and locale-based formatting.
- [Spring Framework Reference — Configuring a Global Date and Time Format](https://docs.spring.io/spring-framework/reference/core/validation/format-configuring-formatting-globaldatetimeformat.html): global date/time formatter configuration.
