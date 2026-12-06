# Auditing ExpressionParser and Legacy Expressions

## 1. Why Must You Audit ExpressionParser When Upgrading?

In **Spring Web Flow (SWF)**, Expression Language (EL) expressions appear throughout flow definitions: calling services, reading inputs, assigning scoped variables, checking branching conditions, selecting views, mapping data, and handling action results. Even a short expression like `bookingService.createBooking(hotelId)` depends on the **expression language**, the **configured parser**, the **evaluation context**, and the **variables Web Flow exposes**.

Legacy applications may have been written using OGNL or Unified EL. When upgrading from Web Flow 1.x to 2.x, or upgrading a long-lived Web Flow 2.x application, those expressions may keep running thanks to an old parser on the classpath. When swapping dependencies, removing libraries, or changing the default parser, flows can hit syntax errors, property access errors, type conversion failures, or runtime exceptions because expression semantics changed.

This lesson focuses on **identifying which parser is actually running, understanding the history of OGNL/Unified EL/Spring EL changes, migrating legacy syntax cleanly, and retesting flows**. The goal is to ensure states, events, transitions, form binding, and service invocations still yield the same results after upgrading.

## 2. What Is ExpressionParser?

`org.springframework.binding.expression.ExpressionParser` is Spring Binding's abstraction for parsing an expression string into an `Expression` object that can be evaluated in a context. Web Flow uses this abstraction rather than coupling the entire flow engine to one EL syntax.

You can distinguish three layers:

| Layer | Component | Responsibility |
|---|---|---|
| Expression string | e.g., `bookingService.find(hotelId)` | Text declared inside XML |
| Parser | `ExpressionParser` | Parses the string according to the chosen language and syntax |
| Expression + evaluation context | `Expression` and associated `RequestContext` | Evaluates the expression, accesses variables/scopes/beans, and returns the result |

A parser turns an expression into an evaluable object:

```java
import org.springframework.binding.expression.Expression;
import org.springframework.binding.expression.ExpressionParser;
import org.springframework.binding.expression.ParserContext;

// Illustrative example of Spring Binding's contract.
// The actual parser is configured and managed by Web Flow.
Expression expression =
        expressionParser.parseExpression(
                "bookingService.find(hotelId)",
                parserContext);
```

This illustrates the abstraction, not advice to instantiate parsers inside every action. In an application, Web Flow receives the parser through `FlowBuilderServices` when building flow definitions.

**The parser is not the transition engine.** The parser only interprets expressions. The engine remains responsible for tracking the current state, receiving events, selecting transitions, and invoking expressions at the proper lifecycle hooks such as `on-start`, `on-entry`, `on-render`, or `<evaluate>`.

## 3. History of Expression Languages Across Web Flow Versions

When inspecting a legacy application, you cannot look solely at `#{...}` syntax and be certain which parser is active. Web Flow's core history is as follows:

| Version / Phase | Language and Behavior Documented | Significance When Upgrading |
|---|---|---|
| Web Flow 1.0 | OGNL used exclusively in flow definitions | Legacy expressions may carry OGNL syntax and semantics |
| Web Flow 2.0 | Added Unified EL; Unified EL was the default early on, often using JBoss EL | App may depend on `el-api`/`org.jboss.el` |
| Web Flow 2.1 | Spring EL became the recommended default; Unified EL and OGNL remained pluggable | Can begin migrating expressions to SpEL |
| Web Flow 2.4.8 | OGNL support marked deprecated | Should not build new logic on OGNL |
| Web Flow 2.5.1 | Docs recommend Spring EL; system setup section also notes the default parser selects Unified EL if present on the classpath, otherwise Spring EL | Must verify actual config and classpath rather than relying on implicit selection |

One detail to note in the 2.5.1 documentation: the Expression Language chapter calls Spring EL the recommended default and describes Unified EL as an alternative; the System Setup section states that the default parser chooses Unified EL if an implementation is on the classpath, falling back to Spring EL otherwise. For a legacy app, this means **classpath dependencies can alter which parser gets selected**. The safest approach is configuring the desired parser explicitly instead of relying on accidental classpath contents.

This version history also explains why the same app can behave differently between development and production: one container may supply Unified EL while another does not; an old transitive dependency can change the default parser.

## 4. Distinguishing OGNL, Unified EL, and Spring EL

### 4.1. OGNL

OGNL (Object-Graph Navigation Language) was used by Web Flow 1.0 for expressions in flow definitions. Legacy apps may contain expressions reading properties, invoking methods, accessing collections, and using OGNL operators.

Illustrative examples:

```text
booking.customer.name
booking.guests.size()
```

Do not use a couple of simple expressions like these to conclude all OGNL syntax is SpEL-compatible. Complex expressions, static member access, constructors, collection projection/selection, and type conversion rules require individual review.

OGNL support has been deprecated since Web Flow 2.4.8. If an app still has an OGNL parser or dependency, pinpoint everywhere it is still used before removing it.

### 4.2. Unified EL

Unified EL is widely used in Java web applications, typically paired with `el-api` and an implementation like JBoss EL. Web Flow 2.0 used Unified EL as the initial default; Web Flow 2.x still allows configuring a Unified EL parser.

Example Unified EL parser configuration per Web Flow 2.5.1 docs:

```xml
<webflow:flow-builder-services
        id="flowBuilderServices"
        expression-parser="expressionParser" />

<bean id="expressionParser"
      class="org.springframework.webflow.expression.el.WebFlowELExpressionParser">
    <constructor-arg>
        <bean class="org.jboss.el.ExpressionFactoryImpl" />
    </constructor-arg>
</bean>
```

This configuration is for **identifying or intentionally maintaining** an application using Unified EL, not a recommended default for new projects. If the app uses custom converters, the Unified EL parser must be configured with an appropriate conversion service; otherwise, flow type conversion may differ from Spring MVC behavior.

### 4.3. Spring EL (SpEL)

Spring Expression Language (SpEL) is built into Spring Framework. Web Flow provides `WebFlowSpringELExpressionParser` to bridge SpEL to the `ExpressionParser` abstraction and register Web Flow–specific property accessors.

SpEL is recommended by Web Flow documentation because it integrates well with the Spring ecosystem, including Spring's type conversion and formatting. Apps using SpEL can reference beans, flow variables, invoke methods, and use features such as safe navigation.

Example:

```xml
<on-start>
    <evaluate expression="bookingService.createBooking(hotelId, currentUser?.name)"
              result="flowScope.booking" />
</on-start>
```

Here the expression evaluates in the Web Flow context, so it can access `hotelId`, `currentUser`, and the `bookingService` bean if those objects are properly exposed.

## 5. Standard Expressions vs. Template Expressions

This is the syntax boundary most easily converted incorrectly.

Web Flow distinguishes **standard expressions** from **template expressions**:

- **Standard expression:** an EL expression evaluated directly. Do not wrap it in `#{...}`.
- **Template expression:** a string containing static text and one or more embedded expression segments. Embedded segments must be wrapped in `#{...}`.

### 5.1. Standard Expression

```xml
<evaluate expression="bookingService.findHotels(searchCriteria)"
          result="flowScope.hotels" />

<set name="flowScope.selectedHotelId"
     value="selectedHotel.id" />
```

Do not write:

```xml
<evaluate expression="#{bookingService.findHotels(searchCriteria)}" />
```

Inside `<evaluate>`'s `expression`, the content is a standard expression. Adding delimiters can cause the parser to treat `#{...}` as extraneous characters and fail evaluation.

### 5.2. Template Expression

```xml
<view-state id="error"
            view="error-#{externalContext.locale}.html" />
```

The result is a string concatenated from static text `error-`, the value of `externalContext.locale`, and the `.html` suffix.

### 5.3. Do Not Batch-Replace Delimiters

When upgrading from Unified EL to SpEL, Web Flow docs instruct changing `${...}` to `#{...}` in flow definitions. However, **do not replace every `${...}` string across the entire web application**:

- `${...}` in JSP may be view-layer JSP/Unified EL.
- `#{...}` in Facelets may be a JSF component expression.
- `#{...}` in flow XML may be a Web Flow parser template expression.
- `${property.name}` placeholders in Spring configuration may be property placeholders, not Web Flow expressions.

Only convert expressions belonging to **flow definitions and the actual active parser**, after confirming whether each XML attribute accepts a template expression.

## 6. Common Syntax Changes When Moving From Unified EL to SpEL

Spring EL and Unified EL share much in common, but Web Flow docs highlight specific changes that must be addressed.

| Legacy Expression (Unified EL) | New Expression (Spring EL) | Why Change It |
|---|---|---|
| `${booking.id}` in flow template expressions | `#{booking.id}` | Template delimiter in flow definitions |
| `#{currentEvent == 'submit'}` | `#{currentEvent.id == 'submit'}` | `currentEvent` is an Event object, not an ID string |
| `#{currentUser.name}` | `#{currentUser?.name}` | Safe navigation when `currentUser` may be null |
| `#{currentUser != null ? currentUser.name : null}` | `#{currentUser?.name}` | Concise SpEL null-safe syntax |

### 6.1. Comparing currentEvent by ID

This is an easy conversion bug to miss:

```xml
<!-- Old: assumes currentEvent is a string -->
<decision-state id="routeAfterSubmit">
    <if test="currentEvent == 'submit'"
        then="review"
        else="enterDetails" />
</decision-state>

<!-- New: currentEvent is an Event; compare the id property -->
<decision-state id="routeAfterSubmit">
    <if test="currentEvent.id == 'submit'"
        then="review"
        else="enterDetails" />
</decision-state>
```

Without updating this, the expression may return unexpected results because it compares an `Event` object to a `String`. Safely check variable types before comparing instead of changing syntax by guesswork.

### 6.2. Accessing Potentially Null Properties

This expression:

```xml
<on-start>
    <evaluate expression="auditService.recordUser(currentUser.name)" />
</on-start>
```

can throw an error when `currentUser` is unauthenticated or absent from context. SpEL supports safe navigation:

```xml
<on-start>
    <evaluate expression="auditService.recordUser(currentUser?.name)" />
</on-start>
```

However, safe navigation only avoids property-access errors on a null receiver. It does not replace authorization checks or deciding whether an action may run when no current user exists. If `currentUser` is required to create a booking, deny the action per security/business rules rather than silently passing null.

## 7. Explicitly Configuring ExpressionParser for Flow Definitions

The parser is attached to `FlowBuilderServices`, which the registry uses when building flow definitions.

### 7.1. Explicit SpEL Configuration in XML

Example Spring Web Flow 2.5.x configuration:

```xml
<webflow:flow-builder-services
        id="flowBuilderServices"
        expression-parser="webFlowExpressionParser" />

<bean id="webFlowExpressionParser"
      class="org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser">
    <constructor-arg>
        <bean class="org.springframework.expression.spel.standard.SpelExpressionParser" />
    </constructor-arg>
</bean>

<webflow:flow-registry
        id="flowRegistry"
        flow-builder-services="flowBuilderServices"
        base-path="/WEB-INF/flows">
    <webflow:flow-location path="/WEB-INF/flows/checkout/checkout.xml" />
</webflow:flow-registry>
```

This configuration explicitly instructs flow definitions to use `WebFlowSpringELExpressionParser`. The parser bean must use Web Flow's implementation so it registers flow-context property accessors; do not swap in a plain `SpelExpressionParser` assuming it automatically knows `flowScope`, `currentEvent`, or special Web Flow variables.

If the app has a custom conversion service, wire the matching conversion service into `flow-builder-services` and the parser per your version's API. Do not assume Spring MVC's conversion service and Web Flow's conversion service are always the same instance or abstraction.

### 7.2. Java Configuration

For apps using Java configuration and `AbstractFlowConfiguration`, the equivalent idea is:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.binding.expression.ExpressionParser;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public ExpressionParser webFlowExpressionParser() {
        return new WebFlowSpringELExpressionParser(
                new SpelExpressionParser());
    }

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
                .setExpressionParser(webFlowExpressionParser())
                .build();
    }

    // flowRegistry() must use this flowBuilderServices().
}
```

This illustrates a Web Flow 2.x setup. The rest of the registry must be configured to use `flowBuilderServices()`. If the app uses JSF, check `faces:flow-builder-services` and a parser equipped with JSF property accessors (such as `FacesSpringELExpressionParser`) instead of copying an MVC configuration verbatim.

### 7.3. When Unified EL Must Still Be Maintained

An app may temporarily keep Unified EL if many flows or libraries depend on it. In that case, configure the parser deliberately, preserve a compatible conversion service, and verify `el-api`/implementation dependencies:

```xml
<webflow:flow-builder-services
        id="legacyFlowBuilderServices"
        expression-parser="legacyUnifiedElParser"
        conversion-service="flowConversionService" />

<bean id="legacyUnifiedElParser"
      class="org.springframework.webflow.expression.el.WebFlowELExpressionParser">
    <constructor-arg>
        <bean class="org.jboss.el.ExpressionFactoryImpl" />
    </constructor-arg>
    <property name="conversionService" ref="flowConversionService" />
</bean>
```

This configuration illustrates deliberately opting into Unified EL. When keeping an older parser, check security advisories, dependency versions, and deployment constraints. For long-term upgrades, plan a transition to a supported parser instead of retaining Unified EL solely because legacy flows have not been tested yet.

## 8. Common Places Legacy Expressions Hide

Do not search only for `#{` in XML files. Expressions can appear across many attributes and artifact types:

| Location | Example | What to Audit |
|---|---|---|
| `<evaluate>` | `expression="bookingService.save(booking)"` | Method calls, bean names, arguments, and return types |
| `<set>` | `value="requestParameters.hotelId"` | Source/target, scope, conversion |
| `<if>` | `test="booking != null"` | Boolean expressions and null safety |
| `<decision-state>` | `if test="searchResults.size() > 0"` | Operators, methods, and collection types |
| `<input>`/`<output>` | `value="flowScope.booking.id"` | Input/output mapping and type conversion |
| `<transition>` | Criteria or exception conditions | Events, exceptions, and conditions |
| `view` / `subflow` templates | `view="error-#{externalContext.locale}.jsp"` | Template delimiters and resource resolution |
| Java Actions | APIs creating/evaluating `Expression` | Manually constructed parsers and evaluation contexts |
| Spring XML/Java config | `expressionParser` bean | Which parser is actually registered |
| Dependency tree | `org.ognl`, `org.jboss.el` | Direct/transitive dependencies affecting parser selection |

Search for keywords like `${`, `#{`, `currentEvent`, `currentUser`, `expression-parser`, `WebFlowELExpressionParser`, `Ognl`, and `ExpressionParser`. Then classify each match by context; a `${...}` string in a JSP is not necessarily a flow engine expression.

## 9. Distinguishing Flow Definition EL From View Technology EL

An application may simultaneously use:

- SpEL or Unified EL to evaluate flow definitions.
- JSP EL inside JSP pages.
- Unified EL/Facelets EL inside JSF.
- Another template engine's own expression language.

These languages may share similar delimiters while belonging to different parsers and lifecycles.

Example in JSP:

```jsp
${booking.customerName}
```

Example in flow XML:

```xml
<evaluate expression="bookingService.findBooking(orderId)"
          result="flowScope.booking" />
```

Example in Facelets:

```xhtml
<h:outputText value="#{booking.customerName}" />
```

Do not modify JSP/Facelets delimiters merely because the flow definition parser changed. With JSF, expressions bound to components also follow the JSF lifecycle; Web Flow integrates via `FacesFlowBuilderServices` and a parser with matching property accessors.

Similarly, `MvcViewFactoryCreator` may rely on Spring MVC view resolvers and binding. The parser used for flow definitions and the binding/view rendering mechanisms are related configurations, not identical ones.

## 10. Risks When the Parser Is Implicitly Chosen From the Classpath

A legacy system may omit an explicit `expression-parser` declaration. The default parser is then selected according to the Web Flow version's rules and what sits on the classpath.

In Web Flow 2.5.1, the System Setup documentation explicitly states that the default parser uses Unified EL if an implementation is present on the classpath, and Spring EL otherwise. Consequently, adding a dependency to `pom.xml` or `build.gradle` can change how flows are parsed without touching any XML.

Check the following:

1. Is any `expressionParser` bean declared?
2. Does `flow-builder-services` set the `expression-parser` attribute?
3. Does the flow registry reference that exact builder services bean?
4. Does the classpath contain `org.jboss.el`, `javax.el`, `org.ognl`, or any other EL implementation?
5. Do modules, WARs, or containers provide different implementations across environments?
6. Does Java configuration call `setExpressionParser(...)` elsewhere?
7. Does JSF configuration use a specialized parser?

If dev lacks JBoss EL while production has it, the same flow XML can be handled by two different parsers. This easily causes bugs that surface only after deployment.

**Solution:** configure the parser explicitly, pin dependency versions, inspect the dependency tree, and test flow startup in an environment matching production's classpath.

## 11. Security Considerations When Keeping a Unified EL Parser

When upgrading legacy applications, the parser is not just a syntax concern. Spring published advisory **CVE-2026-40985 — Data Binding Vulnerability in Spring Web Flow with Unified EL Parser** on 2026-06-10.

The advisory states the conditions for an application to be affected:

1. The application explicitly configures `WebFlowELExpressionParser` or its base class `ELExpressionParser`.
2. The `useSpringBinding` configuration property is not set to `true`.
3. `view-state` definitions do not use `<binding>` elements to declare allowed bound properties.

Affected versions listed by the advisory include:

- Spring Web Flow `2.5.1.RELEASE` and earlier.
- Spring Web Flow `3.0.0–3.0.1`.
- Spring Web Flow `4.0.0`.

Published fixed versions:

| Line | Fixed Version | Status Published by Advisory |
|---|---|---|
| 2.5.x | `2.5.2` | Enterprise Support Only |
| 3.0.x | `3.0.2` | OSS |
| 4.0.x | `4.0.1` | OSS |

If an application uses the Unified EL parser, verify the exact conditions in the advisory and upgrade to a fixed version suited to the project's support policy. Do not assume every app using Unified EL has identical exposure; the advisory requires the combined conditions above. Nor should simply changing `${...}` to `#{...}` be treated as a security patch.

Read the official advisory before deciding on remediation:

[Spring Security Advisory — CVE-2026-40985](https://spring.io/security/cve-2026-40985/)

## 12. Step-by-Step Process for Migrating a Legacy Application to SpEL

Proceed layer by layer to avoid changing the parser, syntax, and view setup all at once.

### Step 1: Identify Active Versions and Parser

Record:

- Versions of `spring-webflow`, `spring-binding`, Spring Framework, and Java.
- Whether the parser bean is declared explicitly or chosen by default.
- Dependencies on OGNL, Unified EL/JBoss EL, and SpEL.
- Which flow registry uses which `FlowBuilderServices`.
- Whether JSF is integrated or Spring MVC only.

Do not read only `pom.xml`. Transitive dependencies from another library or container can alter the actual classpath.

### Step 2: Build an Expression Inventory

Find all expressions in flow definitions and classify them:

- Standard expression or template expression.
- Which flow XML attribute contains the expression.
- Whether current parser is OGNL, Unified EL, or SpEL.
- Whether it accesses `currentEvent`, `currentUser`, scopes, or beans.
- Whether it invokes methods with side effects or only reads data.
- Whether it depends on custom converters/formatters.

Flag complex expressions, nullable paths, method calls, and type conversions for priority testing.

### Step 3: Configure the Target Parser Explicitly

Select `WebFlowSpringELExpressionParser` for flow definitions using SpEL. Attach the parser to the `flow-builder-services` used by the registry. In multi-registry or multi-module apps, verify each registry; do not assume one builder services bean automatically applies to all of them.

### Step 4: Migrate Expressions by Group

Start with clear, rule-based changes:

- Convert flow template delimiters from `${...}` to `#{...}` where appropriate.
- Update event comparisons to use `currentEvent.id`.
- Add null-safe navigation or explicit checks where objects can be null.
- Audit operators, collection access, overloaded methods, and custom type conversion.
- For complex OGNL expressions, rewrite them in SpEL and test outcomes rather than merely swapping the parser name.

### Step 5: Preserve the Boundary With the View Layer

Do not edit JSP/Facelets simply because the flow definition parser changed. Inspect view expressions separately according to the app's rendering technology.

### Step 6: Run Regression Tests

Exercise all flows whose expressions were migrated. Verify states, outcomes, scope data, binding, validation, subflows, and exception paths. Expressions with side effects must be checked for invocation count and ordering, not just final outputs.

### Step 7: Deploy With Rollback Readiness

Deploy to an environment whose dependencies/classpath mirror production. Watch for parser errors, `EvaluationException`, `PropertyNotFoundException`, `SpelEvaluationException`, binding errors, and conversion errors. If a rollback is needed, ensure XML and parser versions revert together as one compatible unit.

## 13. Post-Upgrade Expression Test Matrix

A solid test suite should cover these categories:

| Category | Test Example | Outcome to Verify |
|---|---|---|
| Bean invocation | `bookingService.find(hotelId)` | Right bean, method, and arguments |
| Scope assignment | `result="flowScope.booking"` | Value stored in the intended scope |
| Input mapping | `requestParameters.hotelId` | Type conversion matches input contract |
| Current event | `currentEvent.id == 'submit'` | Branches on the right event |
| Null safety | `currentUser?.name` | No error when user is null; business rule handled properly |
| Template expression | `error-#{externalContext.locale}.html` | Produces expected view ID |
| Collection | `searchResults.size() > 0` | Correct result for empty and non-empty collections |
| Custom converter | Domain type value in `<input>` | Converter invoked and returns expected type |
| Action side effect | `bookingService.confirm(booking)` | Invoked the exact number of times and at the right step |
| Validation failure | Expression using an invalid model | Displays error without transitioning to wrong state |
| Subflow output | `currentEvent.attributes.booking` | Outcome and output mapping preserve contract |
| Exception path | Bean method throws exception | Error handler/transition still executes properly |
| Cross-environment | Running with production classpath | Active parser matches the chosen configuration |

Do not test expressions solely in a standalone SpEL unit test. Web Flow expressions also rely on property accessors, `RequestContext`, implicit variables, conversion services, and lifecycle hooks. Include runtime flow tests to confirm the real context.

## 14. Before and After Upgrade Example

Suppose an old flow checks an event condition and renders user info:

```xml
<!-- Old: assumes currentEvent is a string -->
<decision-state id="routeAfterSubmit">
    <if test="currentEvent == 'submit'"
        then="review"
        else="enterDetails" />
</decision-state>

<view-state id="review"
            view="review-#{currentUser.name}.jsp" />
```

After migrating to SpEL, rewrite it as:

```xml
<!-- New: currentEvent is an Event; currentUser accessed null-safely -->
<decision-state id="routeAfterSubmit">
    <if test="currentEvent.id == 'submit'"
        then="review"
        else="enterDetails" />
</decision-state>

<view-state id="review"
            view="review-#{currentUser?.name}.jsp" />
```

These two changes resolve two differences:

- `currentEvent` is an `Event` object, so its `id` must be read.
- `currentUser` may be null, so safe navigation avoids a property access error.

However, if a username is used to construct a view path, inspect the view resolver and enforce proper allowlisting/encoding. Safe navigation does not make an arbitrary string a safe resource path. In real applications, prefer a fixed view ID and pass user data through the model rather than embedding free-form user data into view IDs.

## 15. Common Errors After Changing the Parser

**Error 1 — Property or field not found.** May occur because the variable name is absent from context, scoped wrongly, lacks the property, or the parser lacks Web Flow property accessors. Check bean/variable names and use `WebFlowSpringELExpressionParser`.

**Error 2 — `currentEvent == 'submit'` is always false.** `currentEvent` is an Event object. Compare `currentEvent.id` against the event ID string.

**Error 3 — NullPointerException accessing `currentUser.name`.** Check when user is absent from context; use safe navigation where appropriate and define explicit business handling when user is null.

**Error 4 — Template view ID fails to interpolate.** Verify whether the attribute supports template expressions or only standard expressions. Use `#{...}` only where string interpolation is needed.

**Error 5 — Bean call expression cannot find method.** Verify the bean is exposed to the evaluation context, the method is public, argument counts/types match, overloads resolve, and the conversion service is wired.

**Error 6 — Converter works in Spring MVC but fails in Web Flow.** Both systems may use different conversion services. Configure `flow-builder-services` with the matching conversion service.

**Error 7 — Fails only in production.** Compare Unified EL dependencies/classpath, parser beans, classloaders, and Spring versions. Never assume the selected parser matches dev.

**Error 8 — Changing delimiters broke JSP.** View EL or Spring property placeholders may have been edited by mistake. Only edit expressions inside flow definitions where context warrants it.

**Error 9 — Legacy OGNL still runs after upgrade.** The app may still wire an OGNL parser or pull legacy dependencies. Inspect parser beans and the dependency tree; never treat a passing build as proof of SpEL migration.

## 16. Upgrade Completion Checklist

- [ ] Identified exact Web Flow version and active runtime parser.
- [ ] Audited `ExpressionParser` beans, `flow-builder-services`, and every registry referencing them.
- [ ] Checked direct and transitive dependencies for OGNL, Unified EL/JBoss EL, and Spring EL.
- [ ] Classified standard expressions versus template expressions.
- [ ] Updated `currentEvent` comparisons to `currentEvent.id` where appropriate.
- [ ] Verified null safety and behavior when inputs, users, or models are missing.
- [ ] Verified Web Flow custom converters/formatters.
- [ ] Kept flow XML expressions separate from JSP/Facelets/view template expressions.
- [ ] Tested states, transitions, subflows, validation, outputs, and exception paths.
- [ ] Compared classpaths across development, test, and production.
- [ ] Evaluated CVE-2026-40985 if a Unified EL parser is configured.
- [ ] Deployed to staging with a compatible rollback plan.

## 17. Key Takeaways

`ExpressionParser` is the abstraction that parses expression strings into `Expression` objects evaluable within a context. Web Flow 1.0 used OGNL; Web Flow 2 added Unified EL and Spring EL, with SpEL becoming the recommended choice. OGNL support is deprecated, and the default parser in some 2.5.x setups can be influenced by Unified EL sitting on the classpath.

When upgrading, **identify the runtime parser first, configure the target parser explicitly, migrate syntax by expression type, and test inside real flow executions**. Pay close attention to standard versus template expressions, `currentEvent.id`, null navigation, custom conversions, and the boundary between flow XML and view EL.

Never treat a parser swap as simple string substitution: an expression depends on its context, scopes, beans, converters, and evaluation lifecycle. Properly auditing these pieces ensures legacy applications continue driving states, events, and transitions reliably after upgrading.

### References

- [Spring Web Flow 2.5.1 — Expression Language](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/#_expression_language) — standard/template expressions, SpEL, Unified EL, portability, and implicit variables.
- [Spring Web Flow 2.5.1 — System Setup: expression-parser](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html) — parser configuration in `flow-builder-services` and default parser behavior.
- [Spring Web Flow 2.5.1 — WebFlowSpringELExpressionParser API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/expression/spel/WebFlowSpringELExpressionParser.html) — SpEL parser with Web Flow property accessors.
- [Spring Web Flow 2.5.1 — WebFlowELExpressionParser API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/expression/el/WebFlowELExpressionParser.html) — Unified EL parser.
- [Spring Web Flow 2.4.x — Upgrading from 1.0](https://docs.spring.io/spring-webflow/docs/2.4.x/reference/htmlsingle/#_upgrading_from_1_0) — Web Flow 1.x/2.x differences and OGNL/SpEL history.
- [Spring Security Advisory — CVE-2026-40985](https://spring.io/security/cve-2026-40985/) — exposure conditions and fixed versions for the Unified EL parser.
