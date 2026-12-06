# Choosing an ExpressionParser and Verifying Behavior on Your Spring Web Flow Version

## 1. The Problem to Solve

**Spring Web Flow (SWF)** models multi-step web journeys using `state`, `event`, `transition`, and `subflow`. In an appointment booking flow, XML needs to read data from `flowScope`, decide whether to proceed to the confirmation step, call a Spring service, set values into scope, and choose a view to render.

Those places use an **expression language (EL)**. For example:

```xml
<evaluate expression="bookingService.findAvailableSlots(booking)" 
          result="viewScope.availableSlots" />

<transition on="next" to="review" 
            if="bookingService.canProceed(booking)" />
```

If the application uses a different `ExpressionParser` than the one a developer assumes, the same expression string can be interpreted differently, fail to parse, or return unexpected values. The risk is especially high when upgrading long-lived projects using **Unified EL**, legacy OGNL, or JSF integration; adding EL libraries to the classpath or changing `flow-builder-services` configuration can also introduce differences.

This article in the **Expressions** chapter focuses on two tasks:

1. **Choosing the exact parser** used to compile expressions in *flow definitions*.
2. **Verifying behavior on the exact version and configuration deployed**: from parsing, variable resolution, type conversion, and condition evaluation, through postback and transitions.

After this article, you will be able to distinguish Spring EL (SpEL) from Unified EL; write standard/template expressions in the right places; declare or verify the parser in `FlowBuilderServices`; explain the impact of converters, scopes, and JSF; and build a test suite to lock in behavior during upgrades.

## 2. Which Layer Does ExpressionParser Belong To?

SWF has the interface:

```java
org.springframework.binding.expression.ExpressionParser
```

This interface is distinct from:

```java
org.springframework.expression.ExpressionParser
```

The second interface is the general **Spring Framework SpEL** API. SWF uses the **Spring Binding** abstraction to parse both *standard expressions* and *template expressions*, and adapters can then delegate to SpEL or Unified EL.

Classes to recognize:

| Class / Interface | Library | Role |
|---|---|---|
| `org.springframework.binding.expression.ExpressionParser` | Spring Web Flow / Spring Binding | Parser contract used by the flow builder. |
| `org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser` | Spring Web Flow | SpEL adapter with property accessors tailored for the Web Flow context. |
| `org.springframework.expression.spel.standard.SpelExpressionParser` | Spring Framework | Core SpEL parser that accepts Spring expression strings. |
| `org.springframework.webflow.expression.el.WebFlowELExpressionParser` | Spring Web Flow | Adapter for Unified EL, requiring an appropriate `ExpressionFactory`. |
| `javax.el.ExpressionFactory` / `jakarta.el.ExpressionFactory` | Java EE / Jakarta EE EL | Factory used by Unified EL; package changes across generations. |
| `org.springframework.webflow.engine.builder.support.FlowBuilderServices` | Spring Web Flow | Holds the parser, conversion service, validator, and view factory creator used when building flows. |

A `SpelExpressionParser` created directly with `new` to test a SpEL string **does not automatically have** Web Flow's property accessors, `flowScope`, `requestParameters`, `currentEvent` variables, or bean resolvers provided by flow execution. Pure SpEL unit tests are useful for syntax, but do not prove the same expression works in the **flow runtime**.

```mermaid
flowchart LR
    X["Flow XML"] --> B["Flow builder / FlowBuilderServices"]
    B --> P{"Configured ExpressionParser"}
    P --> S["WebFlowSpringELExpressionParser"]
    P --> U["WebFlowELExpressionParser"]
    S --> E["SpEL engine"]
    U --> L["Unified EL + ExpressionFactory"]
    E --> C["RequestContext / scope / bean"]
    L --> C
    C --> A["evaluate / set / transition / view"]
```

**Scope of application:** the `expression-parser` configuration lives in the system-level **Spring application context** via `flow-builder-services`. It is not an arbitrary attribute placed inside each `<view-state>`, nor is it the template parser configuration for JSP/Thymeleaf/Facelets.

## 3. Choosing Spring EL, Unified EL, and Legacy Parsers

### 3.1. Spring EL: The Typical Choice

SpEL is supported by the Spring Framework and integrates tightly with Spring's conversion, formatting, and bean resolution mechanisms. In new Web Flow applications, the practical choice is usually to use the **Web Flow SpEL adapter** and write expressions following Spring EL rules. Commonly used capabilities include:

- Property access: `booking.customerEmail`.
- Method invocation on beans/objects: `bookingService.find(bookingId)`.
- Boolean conditions: `booking != null and booking.confirmed`.
- Conditional operator: `booking != null ? booking.customerEmail : null`.
- Safe navigation: `booking?.customerEmail` when data may be `null`.
- Reading context variables: `flowScope`, `viewScope`, `requestParameters`, `currentEvent`.

SpEL does not "automatically know" all of those variables everywhere: Web Flow creates the evaluation context at runtime. Therefore, when writing tests, verify both the **selected parser** and the **provided context objects**.

### 3.2. Unified EL: Use When There Is a Specific Reason

**Unified EL** may be present in systems from the JSF era, or in legacy rule sets built on `WebFlowELExpressionParser`. When choosing Unified EL, inventory the following:

- The parser adapter configured in SWF.
- The actual EL API and implementation (`ExpressionFactory`).
- Whether the `javax.el.*` or `jakarta.el.*` namespace matches the Spring Web Flow version.
- How Spring beans, flow scopes, and methods are resolved.
- Custom converters in use; with Unified EL, `WebFlowELExpressionParser` has its own `conversionService` configuration.
- Expressions that depend on syntax or behavior specific to a Unified EL implementation.

Do not choose Unified EL merely because the application uses JSP or JSF. The EL used by the renderer is **separate** from the decision of which parser builds flow definitions.

### 3.3. OGNL in Very Old Applications

Some SWF 2.0–2.4 documentation mentions `WebFlowOgnlExpressionParser` and OGNL. SWF 2.4 documentation notes that OGNL was deprecated; SWF 2.5/3.x/4.x focus on Spring EL and Unified EL. When encountering an `ognl` configuration in a legacy project, record the **exact running version**, evaluate each expression, and migrate with tests. Do not copy legacy OGNL configurations verbatim into modern SWF.

### 3.4. Decision Table

| Scenario | Option to Consider | Mandatory Verification |
|---|---|---|
| Creating a new flow based on Spring MVC | Use Web Flow SpEL adapter | Properties/methods, `currentEvent.id`, conversion, scopes. |
| Project with explicitly configured Unified EL | Keep temporarily if the stack remains compatible, or migrate to SpEL | Regression tests for syntax, `null`, events, templates, and converters. |
| JSF project using Facelets EL `#{...}` | Still choose SWF's parser via flow builder; JSF has its own EL | Test both the JSF lifecycle **and** Web Flow transitions. |
| Major library/framework upgrade | Review defaults and pin parser explicitly when stability is needed | Inspect actual bean, dependency graph, flow integration tests. |
| Source uses OGNL | Plan migration to a supported parser | Compare results and errors against the legacy input suite. |

## 4. A Very Common Pitfall: Default Parser Differs from Documentation Assumptions

SWF 3.0.x and 4.0.x documentation contains phrasing that must be read in context:

- The **Expression Language / EL Implementations** section describes Spring EL as the recommended choice and allows configuring `WebFlowELExpressionParser` if Unified EL is desired.
- The **System Setup / Using the Expression Parser** section notes that the default may choose **Unified EL when present on the classpath**, otherwise **Spring EL**.
- The Java API of certain builders, such as `org.springframework.faces.config.FlowBuilderServicesBuilder` in SWF 3.0.1, documents the default as **`WebFlowSpringELExpressionParser` using SpEL**, unless overridden by configuration.

These descriptions should not be treated as a guarantee that every XML, Java, or JSF configuration path and every patch version constructs the **exact same instance** in the same way. The chosen class can depend on the builder, classpath, configured beans, and application extensions.

**Operational rule:** when finalizing a parser, verify the **instance actually used by `FlowBuilderServices`** in the application and run a flow test on that exact artifact/version. Do not choose based on "the default is surely SpEL," nor assume that the presence of `jakarta.el` necessarily switched the parser.

### 4.1. Pre-Decision Inventory Checklist

| Item to Check | Source of Verification |
|---|---|
| SWF version | Dependency tree and deployed WAR/JAR: `spring-webflow`, `spring-binding`, `spring-faces`. |
| Spring Framework version | Resolved and running `spring-expression`, `spring-core`, `spring-webmvc`. |
| Configured parser | `<webflow:flow-builder-services expression-parser="...">`; Java config/builders. |
| Actual parser bean | `FlowBuilderServices.getExpressionParser().getClass()` or equivalent runtime inspection in tests. |
| Runtime EL | `javax.el` or `jakarta.el` JARs/container modules and provider. |
| Conversion service | `FlowBuilderServices.getConversionService()` and wired formatters/converters. |
| Evaluation context | Real `RequestContext`, bean names, `flowScope`/`viewScope`, JSF managed beans if any. |
| Flow references | Expressions in actions, transitions, `view`, subflows, and variable mappings. |

Mark each item as `Verified` (via runtime/test), `Resolved` (dependency graph), `Declared` (build file only), or `Unknown`. Avoid collapsing all four into a single "parser version" column.

## 5. Distinguishing Standard Expressions and Template Expressions

An important aspect **independent** of choosing SpEL or Unified EL is the **expression type** required by the flow XML attribute.

### 5.1. Standard Expressions

A standard expression is passed to the parser **as-is**, without outer `#{...}` delimiters:

```xml
<on-entry>
    <evaluate expression="bookingService.load(bookingId)"
              result="flowScope.booking" />
</on-entry>

<transition on="next"
            to="review"
            if="bookingService.canProceed(booking)" />
```

In these locations:

- `expression="bookingService.load(bookingId)"` calls the service.
- `result="flowScope.booking"` is the target path where the result is stored.
- `if="bookingService.canProceed(booking)"` must return a boolean or a value accepted by the framework for conditions.

**Do not write:**

```xml
<evaluate expression="#{bookingService.load(bookingId)}" />
```

In a **standard expression** context, `#{...}` delimiters are superfluous and can cause parser errors such as `IllegalArgumentException`. Read the XML schema and documentation for the **specific attribute** to know which position expects which expression type; do not apply a blanket rule that "every expression has `#{...}`."

### 5.2. Template Expressions

A template expression combines **static text segments** with **one or more expressions** delimited by `#{...}`:

```xml
<view-state id="localizedError"
            view="error-#{externalContext.locale}.xhtml" />
```

Web Flow evaluates `externalContext.locale` and concatenates it with the `error-` prefix and `.xhtml` suffix. The result might be a view name like `error-vi_VN.xhtml` depending on the request's locale type and value.

In this example, `view` is a position accepting a template expression. Not every string attribute is a template; for instance, `id="localizedError"` is a static ID. Also, avoid using template syntax to assemble strings from request input and treat them as valid view paths without validating the input first.

### 5.3. Commonly Confused Cases

| Usage Location | Example | Type / Meaning |
|---|---|---|
| `<evaluate expression="...">` | `bookingService.load(id)` | Standard expression invoking a service. |
| `<set name="..." value="...">` | `requestParameters.id` | Standard expression retrieving data. |
| `<transition if="...">` | `booking != null` | Condition evaluated when the event arrives. |
| `<view-state view="...">` | `error-#{externalContext.locale}.xhtml` | Template expression composing a view ID. |
| EL in Facelets | `value="#{registration.email}"` | **JSF EL** for the UI, not synonymous with the flow parser. |
| Expression in Thymeleaf | `th:text="${...}"` | Syntax of the **template engine**, separate from flow XML. |

When seeing `#{...}` in an XHTML file, do not assume SWF's `expression-parser` configuration matches the JSF renderer. Many frameworks use similar delimiters while constructing different contexts.

## 6. A Sample Flow to Verify Expression Behavior

Consider a booking example where data is passed via request parameters, a service is called to load the booking, the user reviews it, and then confirms.

### 6.1. Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="review">

    <input name="bookingId" type="long" />

    <on-start>
        <evaluate expression="bookingService.load(bookingId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="review" view="booking/review">
        <on-render>
            <evaluate expression="bookingService.availableSlots(booking)"
                      result="viewScope.slots" />
        </on-render>

        <transition on="confirm"
                    to="completed"
                    if="bookingService.canConfirm(booking)" />

        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

**Assumptions to run:** a Spring bean `bookingService` exists with methods `load(long)`, `availableSlots(Booking)`, and `canConfirm(Booking)`; corresponding model classes and `booking/review` template exist; `bookingId` is supplied and converts properly to `long`. In a real application, permissions to view/confirm a booking and transaction state must be enforced inside the service.

The flow creates at least four points to test the parser:

1. `<input type="long">`: converts input and sets a typed variable.
2. `bookingService.load(bookingId)`: resolves the bean, method, and argument.
3. `result="flowScope.booking"`: writes data into scope.
4. `if="bookingService.canConfirm(booking)"`: evaluates the condition before the transition.

`<on-render>` can run multiple times whenever the screen re-renders, so `availableSlots` should be a read operation or have controlled side effects. If `on-render` were used to create an actual transaction, a page refresh or validation error could repeat that behavior.

### 6.2. A Variant Handling Request Input

```xml
<on-start>
    <set name="flowScope.requestedId"
         value="requestParameters.id"
         type="long" />
</on-start>
```

`requestParameters.id` arrives from the HTTP request as a string. `type="long"` requires the value to be convertible to `long`; input like `id=abc` will fail. Distinguish between:

- **Expression parse error**: the `value` syntax is rejected by the parser.
- **Evaluate/resolve error**: missing `id` or missing bean/property at runtime.
- **Conversion error**: string is present but cannot be converted to `long`.
- **Business error**: ID is type-valid, but user lacks permission or booking does not exist.

Each error category needs separate testing so you know whether to fix the parser, conversion service, or business logic.

### 6.3. Current Event and Scopes

In transitions/actions related to postback, the `currentEvent` variable represents a Web Flow event, not a plain string ID. With SpEL, compare:

```xml
<transition on="submit"
            to="review"
            if="currentEvent.id == 'submit'" />
```

This example is slightly redundant because `on="submit"` already filters the event, yet it accurately illustrates how to read the ID. When migrating from an older Unified EL form to SpEL, `currentEvent == 'submit'` may no longer yield the expected result. In real logic, check business-relevant conditions rather than duplicating event matching.

Scope also matters:

- `flowScope` lives for the duration of a flow execution.
- `viewScope` lives within a view-state and is lost upon leaving the view.
- `requestScope` applies only to the current request.
- `conversationScope` spans a conversation comprising a top-level flow and its subflows.
- `flashScope` is cleared after rendering; verify the timing of reads and writes.

These scope variables are Web Flow runtime objects. Testing a parser with standalone SpEL and passing an empty Java `Map` will not represent the full runtime context.

## 7. Explicitly Selecting a Parser via XML

For projects needing deterministic behavior, an easily verifiable approach is to **configure a parser bean** and wire it into `flow-builder-services`. Example pinning the SpEL adapter:

```xml
<!-- Snippet in Spring application context, NOT placed inside booking-flow.xml -->
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="booking"
                           path="/WEB-INF/flows/booking/booking-flow.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices"
                               expression-parser="webFlowSpelParser" />

<bean id="webFlowSpelParser"
      class="org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser">
    <constructor-arg>
        <bean class="org.springframework.expression.spel.standard.SpelExpressionParser" />
    </constructor-arg>
</bean>
```

The snippet shows only the relevant portion; real Spring XML files must declare `beans`, `webflow` namespaces, and version-appropriate `xsi:schemaLocation`. Do not place `<webflow:flow-builder-services>` inside a Flow XML file whose root is `<flow>`.

**Why use `WebFlowSpringELExpressionParser` instead of a plain `SpelExpressionParser` bean?** The `expression-parser` attribute expects the Spring Binding interface; the Web Flow adapter adds resolution for request context properties. A plain SpEL bean implements a different interface and is not a drop-in replacement here.

If the application needs custom converters/formatters, wire `conversion-service` on `flow-builder-services` to the appropriate conversion service. When creating a custom parser with a `ConversionService` constructor argument, verify that the same converters and locale are used by both the parser and flow binding. Do not assume all formatters are automatically shared with Spring MVC just because they are Spring beans.

### 7.1. Unified EL Configuration in Legacy Projects

The sample pattern in older SWF docs looks like:

```xml
<!-- Historical example from a javax.el stack; do not copy to Jakarta -->
<webflow:flow-builder-services id="flowBuilderServices"
                               expression-parser="webFlowUnifiedParser" />

<bean id="webFlowUnifiedParser"
      class="org.springframework.webflow.expression.el.WebFlowELExpressionParser">
    <constructor-arg>
        <bean class="org.jboss.el.ExpressionFactoryImpl" />
    </constructor-arg>
</bean>
```

This configuration was shown in SWF 2.x docs to illustrate the **JBoss EL** provider. It is an example from an earlier software generation. On SWF 3.x/4.x using Jakarta, the factory API is `jakarta.el.ExpressionFactory`; choose a Jakarta-compliant provider and configuration rather than wiring a `javax.el.ExpressionFactory` provider from a historical example into a modern parser.

If a project runs Unified EL and needs custom converters, SWF docs also mention configuring `conversionService` on `WebFlowELExpressionParser` and wiring `conversion-service` on the flow builder. Check that the constructor/property exists in your exact SWF version before migrating configurations.

### 7.2. Using Java Configuration

In Java configuration, choosing a parser depends on the builder type your application uses. Builders for Flow Builder Services expose a method taking an `org.springframework.binding.expression.ExpressionParser` instance; pass the **proper adapter bean** rather than Spring Framework's SpEL interface.

Practical workflow:

1. Locate the configuration building `FlowDefinitionRegistry` and `FlowBuilderServices` currently in use.
2. Create or retrieve the parser adapter from the Spring context.
3. Wire the parser into the builder using the API for the deployed version (e.g., `setExpressionParser(...)` where supported by that builder).
4. Pass that same builder services instance to the registry containing the target flows.
5. Test the parser instance and then test flow behavior.

You do not need two parsers merely because the application uses both Spring MVC and JSF. Only create separate configurations if you genuinely need multiple distinct registries/flow builder services and understand each registry's scoping rules.

## 8. Verify the Actual Parser, Not Just the Classpath

### 8.1. Inspecting the Active Bean

API documentation shows that `FlowBuilderServices` exposes `getExpressionParser()`. In a Spring context test containing the `flowBuilderServices` bean:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser;

import static org.junit.jupiter.api.Assertions.assertInstanceOf;

class FlowParserConfigurationTest {

    @Autowired
    private FlowBuilderServices flowBuilderServices;

    @Test
    void flowBuilderUsesSpelAdapter() {
        assertInstanceOf(
            WebFlowSpringELExpressionParser.class,
            flowBuilderServices.getExpressionParser()
        );
    }
}
```

This is an **illustrative test body**. To run it for real, the class must be initialized by Spring Test via `@SpringJUnitConfig(...)` or an appropriate test configuration, have the `flowBuilderServices` bean in the context, and include the corresponding JUnit dependency. For projects on older JUnit versions, use the equivalent assertion. The test's goal is to verify the **actual parser**, not unrelated implementation details.

If the application does not explicitly declare a `flowBuilderServices` bean or the builder is created internally inside Java config, retrieve the actual bean/builder used by the registry. Simply registering a second bean in a test and asserting on it **does not prove** the production registry uses it.

### 8.2. Checking Dependencies and Actual Versions

The following commands are **suggestions for learners to run in an application project**, not commands already executed against this article module:

```bash
# Compare JDK and build tools
java -version
mvn -version

# Inspect Web Flow, Spring Expression, and EL dependencies
mvn dependency:tree -Dincludes=org.springframework.webflow:*,org.springframework:spring-expression

# Inspect the full graph to avoid missing transitive dependencies pulled in by other libraries
mvn dependency:tree -Dverbose
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-expression --configuration runtimeClasspath
```

On Windows use `.\gradlew.bat`. These commands help identify **resolved** libraries; also cross-check JARs inside the WAR/Boot JAR, server modules, JVM runtime, context configuration, and logs to know which parser is active. Do not deduce the parser from a `spring-expression-*.jar` filename alone, because the SpEL JAR might simply be loaded as a dependency while the flow selects Unified EL.

### 8.3. Four Layers of Evidence

| Layer | Evidence | Permitted Conclusion |
|---|---|---|
| Declared | XML bean/Java config specifying `expression-parser` | Intent exists to use a specific parser. |
| Resolved | Maven/Gradle graph, source JARs, and runtime EL API | Required classes/implementations may be present. |
| Packaged | Actual JARs and Spring config inside the artifact | Artifact packages the corresponding configuration/libraries for deployment. |
| Running | Parser class from registry builder services, flow test results | Parser and behavior are verified in the test environment. |

Each version comparison should record **commit, profile, environment, Java/Spring/SWF versions, and test date**. Differences between staging and production can alter outcomes even from identical source code.

## 9. Behavioral Test Suite to Lock In the Parser Decision

A robust regression suite must verify **outputs and transitions**, not just assert a class name.

### 9.1. Test Case Matrix

| Case | Expression / Scenario | Expected Outcome |
|---|---|---|
| Basic standard expression | `bookingService.load(bookingId)` | Returns `Booking` from bean and properly typed ID. |
| No wrong delimiters | `expression="...method()"` | Parses and evaluates successfully inside the flow. |
| Standard wrapped in `#{...}` | `expression="#{...}"` | Test must catch syntax or context-mismatch errors. |
| Template view ID | `view="error-#{externalContext.locale}.xhtml"` | Renders expected logical view name for the test locale. |
| Scope access | `result="flowScope.booking"` | Model is present in `flowScope` when the next state reads it. |
| Event ID | `currentEvent.id == 'submit'` | Boolean matches actual event. |
| Null property | `booking?.customerEmail` | Does not throw on `null` when SpEL parser supports it. |
| Boolean transition | `bookingService.canConfirm(booking)` | Takes transition only when returning true. |
| Numeric conversion | `requestParameters.id` into `type="long"` | Valid string converts properly; invalid value is rejected. |
| Custom conversion | Locale-specific currency/date types | Uses the application's actual formatter/converter. |
| Missing bean | `missingService.check()` | Clear resolution error, does not silently transition. |
| Postback with stale session | Expired execution | Errors/recovers per policy, not treated as a parser error. |
| Unified EL migration | Legacy expression with `${...}` | Reviewed and updated to `#{...}` template where needed. |
| JSF view | `h:commandButton action="next"` | JSF lifecycle produces outcome; SWF receives event and transitions state. |

For all cases, declare clear **input values** and **expected states/results**. Examples in documentation do not replace your codebase's own regression suite.

### 9.2. Which Tests Actually Need to Run?

**Parser layer:** verify the adapter class and simple expressions. Do not use a standalone `SpelExpressionParser` with a fake `EvaluationContext` and conclude the flow parser is correct.

**Flow execution layer:** launch the flow, supply `bookingId`, verify `bookingService.load` is called; send `confirm` with `canConfirm=true`/`false` and assert states. You can use Spring Web Flow's version-appropriate test support or integration tests executed via `FlowExecutor`.

**Web/view layer:** with Spring MVC/JSF, send real POST requests to the flow execution URL; verify forms/EL, conversion, validation, events, redirects, and re-rendering. This catches issues hidden from parser unit tests.

**Migration layer:** run the same input suite on both the legacy stack and the target stack, saving a comparison table. Only mark `PASS` if behavior is acceptable; intentional changes must be documented with tests adjusted explicitly.

### 9.3. Test Result Log Table

| ID | Stack | Actual Parser | Expression | Input/Context | Output / State | Conclusion |
|---|---|---|---|---|---|---|
| P01 | SWF 3.x + Spring 6.x | WebFlowSpringELExpressionParser | `bookingService.load(7)` | Valid mock bean | Booking ID 7 | PASS once verified |
| P02 | SWF 3.x + Spring 6.x | Actual parser | `currentEvent.id == 'confirm'` | `confirm` event | true | VERIFY before running |
| P03 | SWF 4.x + Spring 7.x | Actual parser | `error-#{externalContext.locale}.xhtml` | Locale vi_VN | Expected View ID | VERIFY before running |

The version numbers and outcomes above **only illustrate the report structure**. In a real project, replace them with exact patch versions and evidence: commit, dependency tree, test cases, and relevant logs. Never mark `PASS` without running the test; `VERIFY` is a valid status while preparing test data.

## 10. Migrating from Unified EL to Spring EL: What to Check?

Web Flow documentation on EL portability lists common differences:

### 10.1. Replacing Template Delimiters

An older expression pattern using `${...}` may need to change to `#{...}` if used in a **flow XML template expression**:

```xml
<!-- Pre-migration illustrative example (do not apply mechanically) -->
<view-state id="localizedError" view="error-${externalContext.locale}.xhtml" />

<!-- Web Flow template expression with SpEL -->
<view-state id="localizedError" view="error-#{externalContext.locale}.xhtml" />
```

Do not blindly replace across all JSP, XHTML, Thymeleaf, or Java strings, because each technology has its own interpolation rules. And for attributes requiring **standard expressions** such as `<evaluate expression="...">`, do not add `#{...}`.

### 10.2. Comparing currentEvent

```text
Legacy assumption: currentEvent == 'confirm'
SpEL-compatible:  currentEvent.id == 'confirm'
```

Compare the ID explicitly; do not rely on the event object implicitly converting to a string under a specific parser/provider.

### 10.3. Null Handling

```text
Assuming data may be null:
booking?.customerEmail
booking != null ? booking.customerEmail : null
```

SpEL supports the safe navigation operator `?.`. Do not assume Unified EL, OGNL, and SpEL share the same syntax or behavior when a property/bean is `null`. Expressions reading nested properties should be tested in at least two cases: present data and missing data.

### 10.4. Conversion/Formatting

SpEL integrates with Spring's conversion and formatter system; Unified EL has its own coercion rules adapted by SWF via the conversion service. An expression that works under normal conditions may behave differently with locales, enums, dates, generic collections, or custom objects. Document **source type, target type, locale, converter/formatter used**, and post-migration expectations.

When an application uses Spring MVC data binding, inspect both Spring MVC and Web Flow configurations simultaneously. Registering a formatter in the MVC context does not guarantee it is used by flow builder services in every setup.

## 11. Distinguishing Flow Expressions from JSF Expressions

This is the easiest thing to conflate in systems integrated with Spring Faces.

Facelets example:

```xhtml
<h:form xmlns:h="jakarta.faces.html">
    <h:inputText value="#{registration.email}" />
    <h:commandButton value="Continue" action="next" />
</h:form>
```

- `#{registration.email}` in `value` is used by **JSF EL/lifecycle** to read/write the model.
- `action="next"` supplies an outcome; Spring Faces/Web Flow integration maps the outcome to a flow event/transition.
- Expressions in `<evaluate>` or `<transition if="...">` inside the flow are still processed by the parser configured in `FlowBuilderServices`.

An application can use **Jakarta EL** for Facelets while flow definitions use **SpEL**. There is no contradiction here. When testing, separate JSF converter/component-tree errors from Web Flow parser errors.

If the configuration enables resolving JSF-managed beans inside flow expressions, inspect the specialized Spring Faces builder services for your **application version**. For example, some builder APIs offer an `enableManagedBeans` option that alters the parser adapter; verify the actual parser instance and bean resolution behavior.

## 12. Common Errors and Diagnostic Approaches

| Symptom | Suspected Cause | Resolution |
|---|---|---|
| `IllegalArgumentException` when calling `<evaluate>` | Standard expression wrapped in `#{...}` | Remove delimiters on that attribute, check schema. |
| `ParserException` when loading flow | Syntax unsupported by current parser | Verify parser bean + offending expression + version. |
| `PropertyOrFieldReference` or `EvaluationException` | Wrong property name, missing object, or wrong context | Check scopes, bean names, and null values. |
| `MethodNotFound`/method call error | Signature mismatch or type conversion issue | Check method signature, argument types, and converters. |
| Flow takes wrong `if` branch | False condition, wrong event, or stale data | Log inputs, `currentEvent.id`, service results, transition matching. |
| Locale changes view name unexpectedly | Wrong template expression or locale context | Check template string and `externalContext.locale`. |
| Adding EL library alters behavior | Classpath affects parser auto-selection | Pin parser explicitly and verify runtime bean. |
| Cannot find parser bean | `expression-parser` points to wrong ID/context | Check Spring `ApplicationContext` and active registry. |
| Date converter does not run in flow | `ConversionService` not wired properly | Verify flow builder services and parser/conversion path. |
| Errors when changing `javax.el` to `jakarta.el` | Provider from wrong generation | Verify compatible API and implementation/classpath. |
| JSF EL works but `<evaluate>` fails | Two separate expression contexts | Check JSF EL and SWF parser independently. |

Categorize errors into **parse-time**, **evaluation-time**, **conversion-time**, and **business-time**. A business error when `bookingService.load(id)` queries nonexistent data cannot be fixed by swapping parsers.

## 13. Security When Evaluating Expressions in Flows

SpEL and Unified EL can access properties and invoke methods. Some SpEL configurations provide powerful capabilities like class references or arbitrary method invocation; therefore, **never accept an expression string entered by a user and pass it directly into a parser/evaluator with application privileges**.

An unsafe design example is storing `requestParameters.expression` and feeding it to a service that compiles/evaluates arbitrary expressions. Users could attempt to access beans or methods beyond business intent if the evaluation context allows it. Instead:

- Keep flow expressions inside developer-managed configuration files.
- User data should only be **input values**, bound/converted/validated before passing to services.
- Use transitions/actions/services to enforce authorization rules rather than letting the client choose bean/method names to call.
- Do not build view paths or class names directly from unvalidated request values.
- Limit error details returned to clients to avoid exposing internal structure, while keeping sufficient logs/test evidence server-side.

If an application needs user-defined expressions, that is a separate feature requiring a restricted evaluation context, an allowlist of permitted operations, and dedicated safeguards. Never use the default flow parser configuration as the basis for a public expression sandbox.

## 14. Workflow for Choosing and Locking the Parser in a Project

A practical workflow when creating a new application or upgrading a legacy one:

1. **Inventory:** record Java, Spring Framework, SWF, Spring Faces (if any), Maven/Gradle graph, EL provider, and parser bean.
2. **Identify ownership:** find where `FlowBuilderServices` is built, where the registry attaches builder services, and which registries serve critical flows.
3. **Select engine:** prefer SpEL if there are no legacy constraints; if Unified EL must be retained, document the reason, version, and conversion/JSF impact.
4. **Pin configuration:** declare the parser explicitly via bean/Java config when cross-environment stability is needed; share the same builder services across desired registries.
5. **Write parser class test:** verify the actual runtime instance in a Spring context test.
6. **Write behavioral tests:** standard/template, scopes, events, nulls, service calls, conversion, transitions, and views.
7. **Test over web:** submit valid/invalid form postbacks, back/cancel, JSF/Ajax (if used), expired sessions, and error recovery.
8. **Compare on upgrade:** rerun the same tests on new dependencies; explain any differences before deploying to production.
9. **Record decisions:** save parser engine, library versions, source evidence, test outputs, migrated expressions, and known limitations.

Note when using flow inheritance or subflows: a definition might be built by another registry/builder services if the system splits into multiple contexts. Do not deduce the parser for the **entire** application from inspecting one bean if other flows use separate builders.

## 15. Practice Exercise

### Context

A ticket booking application has three states: `selectTrip`, `review`, and `completed`. The legacy code contains:

```xml
<evaluate expression="tripService.findTrip(tripId)"
          result="flowScope.trip" />

<view-state id="error" view="error-${externalContext.locale}.xhtml" />

<transition on="confirm"
            to="completed"
            if="currentEvent == 'confirm'" />
```

The development team is migrating from a Unified EL stack to a newer Web Flow/Spring stack and wants to **choose SpEL** for flow definitions.

### Requirements

1. Locate the `flow-builder-services` configuration and wire a `WebFlowSpringELExpressionParser` bean properly to the active registry.
2. Keep the standard expression in `<evaluate>` without delimiters.
3. Convert the view template `${externalContext.locale}` to `#{externalContext.locale}` as required by context.
4. Check the type of `currentEvent` and update the condition to compare `currentEvent.id`.
5. Create two cases for `tripService.findTrip`: found and not found; design corresponding error/`null` handling.
6. Write tests proving `tripId` converts properly, the `tripService` bean resolves, `flowScope.trip` is assigned, and the `confirm` event transitions accurately.
7. Add a negative test with invalid standard expression syntax, a test using a different locale, and a test when the request loses its flow execution.
8. Record Java, Spring, and SWF versions, actual parser class, and test outputs.

*Hint:* two traps that can be isolated independently are **wrong delimiters for the context** and **comparing the event object as a string**. Neither can be fully detected just by inspecting dependencies.

### Self-Evaluation Criteria

A solid solution should explain:

- Why Web Flow uses `org.springframework.binding.expression.ExpressionParser` rather than a plain `SpelExpressionParser` bean.
- Why `#{...}` can be right in a view/template expression yet wrong in a standard expression.
- Why having an EL provider on the classpath is **not enough** to confirm which parser the flow is running.
- How to inspect the actual bean and behavior of a `FlowExecution`.
- How to distinguish parse errors, resolution errors, conversion errors, and business errors.
- Which expressions need changing and which should stay the same when migrating from Unified EL.
- Security risks of letting user input control the expression evaluator.

## 16. Takeaways and References

**Rule for choosing a Spring Web Flow parser:** verify the version and active configuration, choose SpEL or Unified EL based on actual requirements, pin the parser in `FlowBuilderServices` when stability is needed, and **run behavioral tests on the exact artifact**. For typical Spring MVC applications, the SpEL adapter is a sound choice to coordinate with Spring conversion and action beans. For JSF or legacy Unified EL systems, inspect the view EL layer, flow parser, and corresponding provider separately.

Regarding syntax, remember **standard expressions usually have no delimiters**, whereas **template expressions use `#{...}` to interpolate values into strings**. When changing parsers, test early for `currentEvent.id`, safe navigation/nulls, conversion, bean resolution, and view selection. Passing flow tests are the evidence confirming a successful transition.

### References

1. [Spring Web Flow 3.0.x Reference Guide — Expression Language](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_expression_language_el) — standard/template expressions, Spring EL, Unified EL, portability, and special variables.
2. [Spring Web Flow 4.0.x Reference Guide — Expression Language](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/#_expression_language_el) — parser usage, syntax, and newer version guidance.
3. [Spring Web Flow 3.0.x Reference Guide — System Setup](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_system_setup) — configuring `expression-parser` via `flow-builder-services` and registry components.
4. [Spring Web Flow 4.0.x API — ExpressionParser](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/binding/expression/ExpressionParser.html) — Spring Binding's parser interface.
5. [Spring Web Flow 3.0.1 API — FlowBuilderServicesBuilder](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/config/FlowBuilderServicesBuilder.html) — parser configuration point in Spring Faces' builder.
6. [Spring Framework — SpEL Evaluation](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html) — SpEL parser, evaluation context, conversion, and evaluation mechanisms.
7. [Spring Web Flow 2.5.1 Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — cross-referencing syntax, parsers, and legacy migration notes.
