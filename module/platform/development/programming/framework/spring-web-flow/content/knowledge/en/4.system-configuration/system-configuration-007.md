# Configuring ViewFactoryCreator, ExpressionParser, and ConversionService

## 1. Three Services That Shape How Web Flow Is Built and Run

Spring Web Flow (SWF) models multi-step web journeys using states, events, transitions, and subflows. For a flow to run in a real application, the engine needs to know how to interpret expressions, convert data, and create views matching your UI technology.

In the System Configuration chapter of the SPRING_WEB_FLOW module, these three services connect the state/event/transition/subflow model with form binding, validation, Spring MVC integration, testing, and flow recovery.

The three key configuration components are:

- **`ViewFactoryCreator`:** creates the appropriate `ViewFactory` to render view-states using Spring MVC or JSF.
- **`ExpressionParser`:** parses expression strings inside flow definitions into evaluable objects.
- **`ConversionService`:** converts values from one type to another, especially when binding request parameters to models, calling actions, and formatting data in views.

These services are grouped into **`FlowBuilderServices`**. The flow registry uses that builder services bundle when constructing flow definitions. When configuring them, make sure the right services bundle is attached to the right registry used by your application.

A flow might include an expression calling a service, a view-state binding a date from a form, and a JSP view. The three components collaborate as follows:

```mermaid
flowchart TD
    A["FlowRegistry"] --> B["FlowBuilderServices"]
    B --> C["ExpressionParser"]
    B --> D["ConversionService"]
    B --> E["ViewFactoryCreator"]
    C --> F["Parse expressions in flow"]
    D --> G["Binding and type conversion"]
    E --> H["Create ViewFactory for view-state"]
    F --> I["Flow definition/runtime"]
    G --> I
    H --> I
```

If you only need to replace one service, you do not have to rebuild all of Web Flow. Customize only the service with special requirements and keep appropriate environment defaults.

## 2. FlowBuilderServices and Configuration Placement

`FlowBuilderServices` is the holder object containing the services that the flow builder requires when building flows. According to the Web Flow 2.5.1 API, it provides getters for `ConversionService`, `ExpressionParser`, `ViewFactoryCreator`, `Validator`, and `ValidationHintResolver`.

The flow registry receives this service bundle via the `flow-builder-services` attribute in XML or via the builder in Java configuration.

```text
ApplicationContext
  ├─ ConversionService
  ├─ ExpressionParser
  ├─ ViewFactoryCreator
  ├─ FlowBuilderServices
  │    ├─ FlowRegistry
  │    └─ Flow definitions
  └─ FlowExecutor
```

When `flow-builder-services` is omitted, Web Flow uses environment defaults. When you declare this element, you only need to reference the services you want to customize; any unspecified attributes continue using default implementations.

This enables incremental configuration. For example, an application that only needs a custom currency converter can swap out `ConversionService` without writing a custom `ExpressionParser` or `ViewFactoryCreator`.

## 3. What Is ViewFactoryCreator Responsible For?

`ViewFactoryCreator` is the SPI (Service Provider Interface) that creates `ViewFactory` instances. The flow builder does not need to know the details of how a specific UI technology renders views; it asks the creator to build a factory from a view ID, expression parser, conversion service, binder configuration, validator, and validation hint resolver.

Common implementations:

| Implementation | Environment | Role |
|---|---|---|
| `MvcViewFactoryCreator` | Spring MVC | Creates view factories for JSP, Velocity, FreeMarker, and Spring MVC `ViewResolver`s |
| `JsfViewFactoryCreator` | Spring Faces / JSF | Creates view factories for JSF |

`ViewFactoryCreator` is not a `ViewResolver`. The creator builds a factory for a view-state; `ViewResolver` is the Spring MVC component that resolves a `View` object from a view name. `MvcViewFactoryCreator` can use an existing chain of MVC view resolvers or convention-based resolution relative to the flow directory.

### 3.1. Convention-Based View Resolution

With the MVC creator, if a view-state omits the `view` attribute, Web Flow can derive the view ID by convention from the state ID. The default suffix is `.jsp`.

Example flow:

```xml
<view-state id="enterDetails" />
<view-state id="review" />
```

When using flow-relative resource resolution, views can be placed right alongside the flow definition:

```text
/WEB-INF/flows/booking/
  booking.xml
  enterDetails.jsp
  review.jsp
```

You can specify the view ID explicitly if your filenames or view resolver require it:

```xml
<view-state id="review"
            view="booking/review" />
```

The view ID is the input passed to the creator to build the factory; finding the actual template file also depends on the resolver and MVC configuration.

### 3.2. Commonly Used MvcViewFactoryCreator Properties

`MvcViewFactoryCreator` exposes several notable configuration properties:

| Property | Default / Meaning |
|---|---|
| `defaultViewSuffix` | `.jsp`; suffix applied to convention-based view resources |
| `viewResolvers` | Ordered list of Spring MVC `ViewResolver`s to consult |
| `eventIdParameterName` | `_eventId`; request parameter name used to detect events from a view |
| `fieldMarkerPrefix` | `_`; prefix marking potentially empty fields, useful for checkboxes |
| `messageCodesResolver` | Defaults to `WebFlowMessageCodesResolver`; can be swapped to align error codes |
| `useSpringBeanBinding` | `false`; enables Spring `BeanWrapper` binding when compatibility with Spring MVC 2.x binding is needed |

There is no need to alter defaults if they already fit your forms and view resolvers. For instance, only change `eventIdParameterName` if your views or integration layer use a parameter name other than `_eventId`.

### 3.3. Configuring the MVC Creator in XML

Example using JSP and an `InternalResourceViewResolver`:

```xml
<bean id="viewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/" />
    <property name="suffix" value=".jsp" />
</bean>

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="viewResolver" />
        </list>
    </property>
    <property name="defaultViewSuffix" value=".jsp" />
    <property name="eventIdParameterName" value="_eventId" />
</bean>
```

`viewResolvers` are consulted in list order. If your application has multiple resolvers, put specific ones before catch-all resolvers and verify that view IDs are not intercepted by the wrong resolver.

### 3.4. When the Application Uses JSF

For JSF, use the Spring Faces creator rather than the MVC creator—for example `org.springframework.faces.webflow.JsfViewFactoryCreator`. In a JSF environment, SpEL parsing can use `FacesSpringELExpressionParser` to add JSF-specific property accessors.

Do not wire `JsfViewFactoryCreator` into a plain JSP app, nor `MvcViewFactoryCreator` into a flow designed for JSF rendering. Keep the view factory, expression parser, and view lifecycle aligned with the same integration stack.

## 4. What Does ExpressionParser Do in Flow Definitions?

`ExpressionParser` comes from the Spring Binding abstraction. It accepts an expression string and a `ParserContext`, returning an `Expression` that can be evaluated against the runtime context.

Example in a flow definition:

```xml
<action-state id="loadBooking">
    <evaluate expression="bookingService.find(orderId)"
              result="flowScope.booking" />
    <transition on="success" to="review" />
</action-state>
```

Here the parser parses `bookingService.find(orderId)`. When the flow runs, the expression is evaluated within the Web Flow context, where variables such as `orderId`, `flowScope`, and the `bookingService` bean are accessible as configured.

The parser **does not decide which transition is chosen**. It only parses and evaluates expressions where the flow engine requests them. Receiving events, matching transitions, entering states, and invoking actions remain orchestrated by the engine.

### 4.1. Default Parser and Cross-Environment Consistency

The Web Flow 2.5.1 documentation notes that the default parser uses Unified EL if an implementation is present on the classpath; otherwise it falls back to Spring EL (SpEL). Consequently, container libraries or transitive dependencies can cause two environments to select different parsers.

For example:

- A developer workstation lacks a Unified EL implementation, so it uses SpEL.
- A production server includes JBoss EL or another Unified EL implementation, so the default parser changes.
- The exact same flow XML may be interpreted differently even though the file has not changed.

When consistent behavior is required, declare `ExpressionParser` explicitly.

### 4.2. Configuring SpEL for Web Flow

Use `WebFlowSpringELExpressionParser` rather than a bare `SpelExpressionParser`. The Web Flow parser extends the SpEL adapter and registers property accessors tailored to Web Flow.

```java
import org.springframework.binding.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser;

@Bean
public ExpressionParser expressionParser() {
    return new WebFlowSpringELExpressionParser(
            new SpelExpressionParser()
    );
}
```

This parser allows expressions to access Web Flow variables and properties via the framework's accessors. A plain SpEL parser does not automatically know how to resolve `flowScope`, `currentEvent`, or other Web Flow-specific variables.

If your application still requires Unified EL for compatibility, you can configure `WebFlowELExpressionParser` with an appropriate Unified EL `ExpressionFactory`. Pin the implementation and version explicitly rather than relying on whatever library happens to appear on the classpath.

## 5. Where Is ConversionService Used?

`ConversionService` converts data from a source type to a target type. In Web Flow, conversion occurs at several points:

1. **Request parameter → model property:** a form submits `"2026-12-01"`, while the model expects `LocalDate` or a corresponding date type.
2. **Action argument:** flow or request values are converted to the parameter types expected by an action or service method.
3. **Flow input/output mapping:** values passed into a flow or returned from a subflow may require type conversion.
4. **Binding and display:** model values are formatted for display in views, and user-entered strings are parsed back into domain types.
5. **Type aliases:** Web Flow can accept aliases such as `long` in input declarations.

Common types such as numbers, primitives, enums, and dates have default support appropriate to the version and configuration. Custom domain types like `Money`, `OrderNumber`, region codes, or date ranges generally require application-registered converters or formatters.

### 5.1. Difference Between Converter and Formatter

| Component | Purpose | Example |
|---|---|---|
| `Converter<S,T>` | Converts a source object to a target object | `String → OrderNumber` |
| `Formatter<T>` | Parses strings into objects and prints objects as locale-aware strings | `Money ↔ "1.250.000 ₫"` |

In web applications, `Formatter` is usually well suited for fields that need locale-sensitive presentation. A `Converter` can handle general object-to-object conversions unrelated to UI formatting; a `Formatter` focuses on bidirectional String/object conversion.

### 5.2. Money Formatter Example

Minimal domain class:

```java
import java.math.BigDecimal;

public final class Money {
    private final BigDecimal amount;

    public Money(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
```

Locale-aware formatter for parsing and printing monetary amounts:

```java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.NumberFormat;
import java.text.ParseException;
import java.util.Locale;
import org.springframework.format.Formatter;

public final class MoneyFormatter implements Formatter<Money> {

    @Override
    public Money parse(String text, Locale locale) throws ParseException {
        NumberFormat format = NumberFormat.getNumberInstance(locale);
        if (format instanceof DecimalFormat) {
            ((DecimalFormat) format).setParseBigDecimal(true);
        }
        Number parsed = format.parse(text.trim());
        BigDecimal amount = parsed instanceof BigDecimal
                ? (BigDecimal) parsed
                : new BigDecimal(parsed.toString());
        return new Money(amount);
    }

    @Override
    public String print(Money money, Locale locale) {
        NumberFormat format = NumberFormat.getNumberInstance(locale);
        return format.format(money.getAmount());
    }
}
```

This minimal example illustrates locale-aware formatting. Production financial applications must specify currency, scale, rounding mode, currency symbols, and how inputs with differing currencies are handled; never rely on a generic number formatter to enforce accounting rules.

## 6. Sharing ConversionService Between Spring MVC and Web Flow

Since Web Flow 2.1, most conversion needs leverage Spring's type conversion and formatting system. The benefit is that an application can share the same formatters across Spring MVC and Web Flow instead of maintaining two separate rule sets.

However, **the default ConversionServices of Spring MVC and Web Flow are not automatically the same instance**. If your application registers custom formatters, wire them explicitly so both environments share the same logic.

Architecture:

```mermaid
flowchart TD
    A["Application FormattingConversionService"] --> B["Spring MVC"]
    A --> C["Spring Binding DefaultConversionService"]
    B --> D["MVC controllers and form binding"]
    C --> E["Web Flow FlowBuilderServices"]
    E --> F["Flow view binding / action conversion"]
```

### 6.1. Creating a Shared FormattingConversionService

You can create a `DefaultFormattingConversionService`, register your application's formatters, and supply it to MVC:

```java
import org.springframework.format.support.DefaultFormattingConversionService;
import org.springframework.format.support.FormattingConversionService;
import org.springframework.format.datetime.standard.DateTimeFormatterRegistrar;
import java.time.format.DateTimeFormatter;

@Bean
public FormattingConversionService applicationConversionService() {
    DefaultFormattingConversionService service =
            new DefaultFormattingConversionService();

    service.addFormatter(new MoneyFormatter());
    DateTimeFormatterRegistrar dates = new DateTimeFormatterRegistrar();
    dates.setDateFormatter(DateTimeFormatter.ofPattern("dd/MM/yyyy"));
    dates.registerFormatters(service);
    return service;
}
```

In XML, `<mvc:annotation-driven>` can reference this service via the `conversion-service` attribute:

```xml
<mvc:annotation-driven
        conversion-service="applicationConversionService" />
```

### 6.2. Wrapping the Shared Service for Web Flow

`FlowBuilderServices` expects the `org.springframework.binding.convert.ConversionService` abstraction. To delegate to Spring's shared `ConversionService`, Web Flow provides `org.springframework.binding.convert.service.DefaultConversionService` as an adapter:

```java
import org.springframework.binding.convert.ConversionService;
import org.springframework.binding.convert.service.DefaultConversionService;

@Bean
public ConversionService flowConversionService() {
    return new DefaultConversionService(
            applicationConversionService()
    );
}
```

This wrapper delegates Web Flow conversions to Spring's conversion service. Equivalent XML configuration:

```xml
<bean id="applicationConversionService"
      class="org.springframework.format.support.DefaultFormattingConversionService" />

<bean id="flowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<mvc:annotation-driven
        conversion-service="applicationConversionService" />
```

The XML snippet above shows the default service. If you need custom formatters in XML, register them with `FormattingConversionServiceFactoryBean` or an equivalent factory bean; do not assume merely declaring a formatter bean automatically registers it into the conversion service.

### 6.3. Notes When Upgrading Legacy Converters

Older applications may use Spring Binding's `org.springframework.binding.convert.converters.Converter` and `DefaultConversionService`. Since Web Flow 2.1, those converters can be adapted into Spring's type conversion system in compatible scenarios.

One exception is **named converters** declared directly via `<binding converter="...">`. That legacy named-converter mechanism does not participate in Spring 3 type conversion like regular converters/formatters and has been deprecated. For new code, prefer Spring's `Converter`, `GenericConverter`, or `Formatter`.

## 7. Configuring All Three Services in XML

The example below combines:

- `MvcViewFactoryCreator` to render JSPs and use Spring MVC's view resolver.
- `WebFlowSpringELExpressionParser` to use SpEL with Web Flow property accessors.
- `DefaultConversionService` adapting the application's shared formatters and converters.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:mvc="http://www.springframework.org/schema/mvc"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           http://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/mvc
           http://www.springframework.org/schema/mvc/spring-mvc.xsd
           http://www.springframework.org/schema/webflow-config
           http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <mvc:annotation-driven
            conversion-service="applicationConversionService" />

    <bean id="applicationConversionService"
          class="org.springframework.format.support.DefaultFormattingConversionService" />

    <bean id="flowConversionService"
          class="org.springframework.binding.convert.service.DefaultConversionService">
        <constructor-arg ref="applicationConversionService" />
    </bean>

    <bean id="expressionParser"
          class="org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser">
        <constructor-arg>
            <bean class="org.springframework.expression.spel.standard.SpelExpressionParser" />
        </constructor-arg>
    </bean>

    <bean id="viewResolver"
          class="org.springframework.web.servlet.view.InternalResourceViewResolver">
        <property name="prefix" value="/WEB-INF/views/" />
        <property name="suffix" value=".jsp" />
    </bean>

    <bean id="viewFactoryCreator"
          class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
        <property name="viewResolvers">
            <list>
                <ref bean="viewResolver" />
            </list>
        </property>
        <property name="defaultViewSuffix" value=".jsp" />
    </bean>

    <webflow:flow-builder-services
            id="flowBuilderServices"
            conversion-service="flowConversionService"
            expression-parser="expressionParser"
            view-factory-creator="viewFactoryCreator" />

    <webflow:flow-registry
            id="flowRegistry"
            flow-builder-services="flowBuilderServices">
        <webflow:flow-location
                path="/WEB-INF/flows/booking/booking.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor
            id="flowExecutor"
            flow-registry="flowRegistry" />
</beans>
```

This is an illustrative configuration for a JSP-based MVC application. In a real project, namespace/schema URLs, view resolvers, component scanning, controllers, and handler mappings must match your Spring version. If you do not need to customize all three services, omit the corresponding attributes and keep Web Flow's defaults.

## 8. Configuring All Three Services in Java

With Java configuration, extend `AbstractFlowConfiguration` to use Web Flow's builders:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.binding.convert.ConversionService;
import org.springframework.binding.convert.service.DefaultConversionService;
import org.springframework.binding.expression.ExpressionParser;
import org.springframework.format.support.DefaultFormattingConversionService;
import org.springframework.format.support.FormattingConversionService;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.format.datetime.standard.DateTimeFormatterRegistrar;
import java.time.format.DateTimeFormatter;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.engine.builder.ViewFactoryCreator;
import org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FormattingConversionService applicationConversionService() {
        DefaultFormattingConversionService service =
                new DefaultFormattingConversionService();
        service.addFormatter(new MoneyFormatter());
        DateTimeFormatterRegistrar dates = new DateTimeFormatterRegistrar();
        dates.setDateFormatter(DateTimeFormatter.ofPattern("dd/MM/yyyy"));
        dates.registerFormatters(service);
        return service;
    }

    @Bean
    public ConversionService flowConversionService() {
        return new DefaultConversionService(
                applicationConversionService()
        );
    }

    @Bean
    public ExpressionParser expressionParser() {
        return new WebFlowSpringELExpressionParser(
                new SpelExpressionParser()
        );
    }

    @Bean
    public ViewFactoryCreator viewFactoryCreator() {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setDefaultViewSuffix(".jsp");
        return creator;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
                .setConversionService(flowConversionService())
                .setExpressionParser(expressionParser())
                .setViewFactoryCreator(viewFactoryCreator())
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices())
                .addFlowLocation("/WEB-INF/flows/booking/booking.xml")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }
}
```

The code above shows how the three services connect to a registry. In Java configuration, `WebMvcConfigurer#addFormatters` can register the same formatters into MVC's conversion registry. If you want MVC to use the exact `applicationConversionService` bean created above, configure MVC to reference that bean (equivalent to the `conversion-service` attribute in XML). Simply implementing `addFormatters` does not automatically cause MVC to share this exact bean instance.

Import notes for Web Flow 2.5.x: `FlowBuilderServices` resides in `org.springframework.webflow.engine.builder.support`; `FlowDefinitionRegistry` resides in `org.springframework.webflow.definition.registry`; `FlowExecutor` resides in `org.springframework.webflow.executor`. When adapting this example to your project, use the exact package names of your declared version.

## 9. When Should You Swap Each Service?

| Symptom / Requirement | Service to Inspect | Resolution |
|---|---|---|
| Flow uses JSP but needs JSF | `ViewFactoryCreator` | Switch to the JSF creator and configure Spring Faces |
| View ID cannot be resolved | `ViewFactoryCreator` | Check convention, suffix, view resolver, and view path |
| Form submits a date and parsing fails | `ConversionService` | Register a locale-aware date formatter and share it between MVC and Web Flow |
| Action receives wrong argument type | `ConversionService` | Check source/target types, converters, and method overloads |
| Expressions behave differently between dev and production | `ExpressionParser` | Configure the parser explicitly and lock dependencies |
| Cannot access `flowScope` in SpEL | `ExpressionParser` | Use `WebFlowSpringELExpressionParser`, not a plain SpEL parser |
| Binding error codes differ from Spring MVC | `ViewFactoryCreator` | Check the `MessageCodesResolver` on the MVC creator |
| Unchecked checkbox leaves model value `true` | `ViewFactoryCreator` | Check `fieldMarkerPrefix` and whether the markup submits the marker |

Do not replace all three services just to fix a converter bug. Pinpoint which stage fails: view lookup, expression parsing, or value conversion.

## 10. End-to-End Example: Entering a Date and Amount in a Booking Flow

Suppose the booking flow uses this model:

```java
public class BookingForm {
    private LocalDate checkinDate;
    private Money deposit;

    public LocalDate getCheckinDate() {
        return checkinDate;
    }

    public void setCheckinDate(LocalDate checkinDate) {
        this.checkinDate = checkinDate;
    }

    public Money getDeposit() {
        return deposit;
    }

    public void setDeposit(Money deposit) {
        this.deposit = deposit;
    }
}
```

Flow XML:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <var name="booking" class="com.example.booking.BookingForm" />

    <view-state id="enterDetails" model="booking">
        <binder>
            <binding property="checkinDate" required="true" />
            <binding property="deposit" required="true" />
        </binder>
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

When the view submits string values:

```text
checkinDate = "01/12/2026"
deposit = "1.250.000"
_eventId = "next"
```

- `MvcViewFactoryCreator` creates the MVC view factory to render the form and read the event parameter.
- `ExpressionParser` evaluates expressions in the flow, such as action expressions or dynamic view IDs if present.
- `ConversionService` parses the date and amount strings into `LocalDate` and `Money` using the registered formatters.
- The binder only binds properties explicitly allowed in `<binder>` when the view-state restricts fields as shown.

The flow transitions to `review` once binding succeeds. If parsing fails, Web Flow retains the binding errors and re-renders the view so the user can correct them. A successful state transition does not replace business validation; before confirming the booking, services must still validate valid dates, monetary amounts, and user authorization.

Note that `"01/12/2026"` depends on locale and formatter patterns. If a user is in another locale, the same string could be interpreted differently. Choose an unambiguous UI format—such as `dd/MM/yyyy` or ISO `yyyy-MM-dd`—and test across all supported locales.

## 11. Common Configuration Errors

**Error 1 — Flow registry does not use the declared builder services.** The `flowBuilderServices` bean exists, yet `flow-registry` does not reference it. Check the `flow-builder-services` attribute or verify the Java builder receives that object.

**Error 2 — SpEL cannot access Web Flow variables.** The application configured a plain `SpelExpressionParser`. Use `WebFlowSpringELExpressionParser` to obtain the Web Flow property accessors.

**Error 3 — Parser varies across environments.** A Unified EL implementation is present in only one environment. Declare the parser explicitly and pin dependencies.

**Error 4 — View-state reports view not found.** Check `defaultViewSuffix`, view ID, `viewResolvers`, prefix/suffix, and flow-relative resource paths.

**Error 5 — Form binding type conversion fails.** Verify the converter/formatter is registered in the exact `ConversionService` used by the flow registry; registering it on MVC alone does not automatically guarantee Web Flow uses the same instance.

**Error 6 — Date displays properly, yet submission fails.** `Printer` and `Parser` in a `Formatter` must agree; test both object-to-string and string-to-object directions.

**Error 7 — Legacy named converter does not work as expected.** `converter="customConverter"` in `<binder>` is a legacy compatibility mechanism and is deprecated; prefer Spring `Formatter`/`Converter`.

**Error 8 — Checkbox is not reset when unchecked.** Inspect field-marker parameters and the default `fieldMarkerPrefix` (`_`); if customized, the view must emit the matching marker.

**Error 9 — Binding error codes differ from MVC.** `MvcViewFactoryCreator` defaults to `WebFlowMessageCodesResolver`. If consistency with controllers is needed, configure `DefaultMessageCodesResolver` or an appropriate resolver.

**Error 10 — Using the JSF creator in an MVC app.** Match `ViewFactoryCreator` to the actual rendering technology along with its companion parser and context setup.

## 12. Testing the Three Services

Tests should cover both flow-building time and runtime execution.

| Group | Test Case | Expected Result |
|---|---|---|
| Registry | Start context and load flow | Flow definition is built with the right builder services |
| ViewFactoryCreator | Render view-state | View resolver returns the expected view/template |
| View convention | Omit `view` attribute | View ID is inferred from state ID and suffix |
| Event parameter | Submit form with `_eventId=next` | Flow receives the matching event ID |
| ExpressionParser | Evaluate expression referencing `flowScope` | Web Flow variables resolve properly |
| ExpressionParser | Bean method in `<evaluate>` | Right bean and return value |
| ConversionService | Parse numbers, enums, and dates | Accurate target types |
| Custom Formatter | Parse and print `Money` | Both directions accurate per locale |
| Shared conversion | Submit same field through MVC and Web Flow | Identical format/parse rules |
| Binding allowlist | View-state declares `<binder>` | Only intended properties are bound |
| Validation | Submit malformed input | Binding error is displayed and state does not advance |
| Legacy converter | Binder still uses named converter | Compatibility verified or migrated to formatter |

An integration test should launch `FlowExecutor`, submit events using `MockExternalContext` or Web Flow test support, and inspect both state and model after binding. Unit-testing `MoneyFormatter` alone does not prove the registry is wired to that conversion service.

## 13. Safe Configuration Roadmap

When adding or changing these services, proceed in order:

1. **Identify the view technology:** Spring MVC/JSP, MVC with a template engine, or JSF.
2. **Inspect FlowRegistry:** check which registry loads your flows and which `FlowBuilderServices` it uses.
3. **Choose ViewFactoryCreator:** replace only when a different resolver or view integration is needed.
4. **Choose ExpressionParser:** configure explicitly if cross-environment consistency or special syntax is required.
5. **Choose ConversionService:** register converters/formatters and decide whether to share them with MVC.
6. **Wire into builder services:** ensure the registry actually uses the configured beans.
7. **Test flow runtime:** render views, fire events, bind data, verify errors, and assert the next state.
8. **Monitor post-deployment:** log view resolution, expression evaluation, and type conversion failures separately to diagnose at the right layer.

Do not swap the parser, view resolver, and formatter all at once unless necessary. Changing one service at a time makes it clear which adjustment caused a behavioral change.

## 14. Key Takeaways

`FlowBuilderServices` centralizes three services used when building flow definitions. `ViewFactoryCreator` creates view factories compatible with Spring MVC or JSF; `ExpressionParser` parses and evaluates expressions; `ConversionService` handles type conversion and formatting during binding, actions, and flow mapping.

Proper configuration ensures `FlowRegistry` references the right builder services, the parser includes Web Flow property accessors, the creator matches your view technology, and the conversion service contains the formatters/converters your models require. When an application combines Spring MVC and Web Flow, explicitly connect a shared conversion service if you want identical parsing and formatting rules.

### References

- [Spring Web Flow 2.5.1 — System Setup, Custom FlowBuilder Services](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html) — configuring `FlowBuilderServices`, registry, and the three services.
- [Spring Web Flow 2.5.1 — ViewFactoryCreator API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/builder/ViewFactoryCreator.html) — SPI for creating `ViewFactory`.
- [Spring Web Flow 2.5.1 — MvcViewFactoryCreator API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html) — view resolvers, suffix, event parameter, field marker, and binding.
- [Spring Web Flow 2.5.1 — WebFlowSpringELExpressionParser API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/expression/spel/WebFlowSpringELExpressionParser.html) — SpEL parser with Web Flow property accessors.
- [Spring Web Flow 2.5.1 — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/#_performing_type_conversion) — converters, formatters, and conversion service integration with Spring MVC.
- [Spring Web Flow 2.5.1 — ConversionService API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/binding/convert/ConversionService.html) — Spring Binding conversion contract.
