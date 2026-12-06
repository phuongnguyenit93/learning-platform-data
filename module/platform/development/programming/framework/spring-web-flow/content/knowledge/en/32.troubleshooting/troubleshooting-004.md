# Expression Errors, Wrong Bean Names, and Mismatched Methods in Spring Web Flow

## 1. Context and Objectives

In **Spring Web Flow (SWF)**, multi-step web journeys are structured around `state`, `event`, `transition`, and `subflow`. A flow can use expressions to read data from `flowScope`, invoke Spring beans, evaluate transition guards, or determine which view to render. Expressions keep flow XML concise, but they also introduce a subtle class of runtime failures: wrong bean names, variables missing from scope, calling the wrong method, or passing arguments of the wrong type.

Consider an action in a booking flow:

```xml
<on-start>
    <evaluate expression="bookingService.loadBooking(bookingId)"
              result="flowScope.booking" />
</on-start>
```

This single line carries multiple requirements that must all hold: the parser understands the syntax; Spring Web Flow sees the `bookingService` bean; the bean exposes a method compatible with `bookingId`; the input converts to the target type; and the method executes successfully. Users may only see an error page while the server logs an `ActionExecutionException` wrapping a deeper cause.

Belonging to the **Troubleshooting** chapter, this lesson directly answers: **when a Web Flow expression fails, how do you identify the exact failing layer and fix the root cause?** The content applies to Spring Web Flow integrated with Spring MVC, with specific notes for JSF/Facelets, focusing on investigating the *exact version and configuration* of your application.

After this lesson, you will be able to:

1. Distinguish **parse errors**, **bean/variable/property resolution errors**, **method signature/conversion errors**, **business exceptions**, and **event/transition errors**.
2. Inspect the active parser, *standard expression* vs. *template expression* syntax, evaluation context, and scope lookup order.
3. Verify the exact bean name inside the Spring `ApplicationContext` used by `FlowBuilderServices`.
4. Check method visibility, name, parameter count, and parameter types; understand proxies/overloads and action outcomes.
5. Build minimal reproductions, test flow execution paths, and collect sufficient evidence to fix bugs without unintended business changes.

## 2. Which Layers Does One Expression Line Pass Through?

```mermaid
flowchart TD
    A["Flow XML / Java configuration"] --> B{"Valid syntax for parser?"}
    B -->|No| P["Parse / build error"]
    B -->|Yes| C["Create Web Flow EvaluationContext"]
    C --> D{"Variable or Spring bean found?"}
    D -->|No| R["Resolution error"]
    D -->|Yes| E{"Property and method accessible?"}
    E -->|No| M["Property / method error"]
    E -->|Yes| F{"Arguments convert and match signature?"}
    F -->|No| T["Argument / type conversion error"]
    F -->|Yes| G{"Method runs successfully?"}
    G -->|No| X["Business exception (possibly wrapped)"]
    G -->|Yes| H{"Outcome / condition / transition valid?"}
    H -->|No| Y["Flow navigation or action-result mismatch"]
    H -->|Yes| Z["Flow continues"]
```

To diagnose effectively, pinpoint **where the error originates**, instead of randomly editing XML, controllers, and services at the same time.

| Category | Common Symptoms | First Question |
|---|---|---|
| **Syntax/parser** | Flow fails to build, or `ParseException`/`SpelParseException` | Which expression type applies, and which parser is active? |
| **Bean name** | Cannot resolve `bookingService` or root object | Does the bean have the exact ID and live in a context visible to the flow? |
| **Variable/scope** | `bookingId` does not exist, reading `viewScope.booking` outside its state | At which step is the variable created, and does it exist at evaluation time? |
| **Property** | `PROPERTY_OR_FIELD_NOT_READABLE` or getter not found | Is the JavaBean property name right, and is the receiver non-null? |
| **Method** | `METHOD_NOT_FOUND`, invocation error, wrong argument count | Is the method public with matching name, types, and arity? |
| **Conversion** | Cannot convert `"abc"` to `Long` or enum | What is the actual runtime type, and which converter/formatter is used? |
| **Business logic** | `IllegalStateException`, database error, access denied | The method already ran—at which line did it throw? |
| **Outcome/event** | Action runs, yet flow stalls or takes an unexpected branch | What event does the return value map to, and what is the transition expecting? |

Exception names and messages can vary across **Spring Framework/SWF versions**, parsers (SpEL/Unified EL), and wrapper layers. Do not treat a specific log string as a stable framework contract.

### 2.1. Reading Exceptions from Outside In

Illustrative *sample log* (not guaranteed verbatim across every SWF version):

```text
org.springframework.webflow.execution.ActionExecutionException:
  Exception thrown executing action in state 'loadBooking'
Caused by: org.springframework.expression.spel.SpelEvaluationException:
  Method loadBooking(java.lang.String) cannot be found on BookingService
```

Here, `ActionExecutionException` only tells you **the action did not succeed**. The cause to address is method/argument resolution in `Caused by`. Conversely, if the deepest cause is `IllegalStateException: booking already confirmed`, tweaking expression syntax may be completely irrelevant.

Practical reading steps:

1. Record the flow ID, state ID, event, and failing action XML (redacting sensitive details).
2. Read the entire `Caused by` chain down to the root error; if multiple causes exist, locate the first one tied to application logic.
3. Confirm the flow actually reached that action.
4. Separate **parse-time** (usually while building the definition) from **evaluation-time** (while a state/event runs).
5. Use the **receiver + method signature + runtime types** in the error to design one small verification test.

## 3. Expression Errors: Standard vs. Template, SpEL vs. Unified EL?

### 3.1. Standard Expressions Do Not Wrap in `#{...}`

Spring Web Flow expects a *standard expression* in many attributes such as `<evaluate expression="...">`, `<set value="...">`, and `<transition if="...">`. The parser evaluates the string contents directly.

**Correct:**

```xml
<evaluate expression="bookingService.loadBooking(bookingId)"
          result="flowScope.booking" />

<transition on="next" to="review"
            if="bookingService.canReview(booking)" />
```

**Wrong expression type:**

```xml
<evaluate expression="#{bookingService.loadBooking(bookingId)}" />
```

Spring Web Flow documentation notes that wrapping a *standard expression* in `#{...}` is redundant and can throw `IllegalArgumentException`. Do not "fix" errors by trial-and-error adding/removing delimiters everywhere; determine the attribute's expected expression kind via the XML schema/reference.

### 3.2. Template Expressions Mix Static Text and Dynamic Segments

When configuring a view ID combining static text with a dynamic value:

```xml
<view-state id="error"
            view="error-#{externalContext.locale}.xhtml" />
```

This is a *template expression*: `error-` and `.xhtml` are literal text, while `#{externalContext.locale}` is evaluated. Writing `view="error-externalContext.locale.xhtml"` makes the template engine treat the whole string as literal text; writing an expression whose output mismatches the `ViewResolver` produces a valid expression yet **still fails to locate the view**.

Distinguish clearly:

| Location | Common Syntax | Evaluated By? |
|---|---|---|
| `<evaluate expression="...">` | `bookingService.loadBooking(bookingId)` | Web Flow expression parser |
| `<transition if="...">` | `booking != null and booking.ready` | Web Flow expression parser |
| `<set name="..." value="...">` | `requestParameters.bookingId` | Web Flow expression parser + conversion |
| `<view-state view="...">` | `error-#{externalContext.locale}.xhtml` | Flow template expression |
| `<h:inputText value="#{booking.email}">` | `#{booking.email}` | JSF/Facelets EL lifecycle |
| `<span th:text="${booking.email}">` | `${booking.email}` | Thymeleaf, different context from flow XML |

Seeing `#{...}` in both places does not mean the same parser or context applies. In JSF integrations, Facelets expressions are evaluated by JSF, whereas `<evaluate>` in the flow is still handled by the parser configured in `FlowBuilderServices`.

### 3.3. Verifying the Application's Actual Parser

Spring Web Flow defines the interface:

```java
org.springframework.binding.expression.ExpressionParser
```

It is **distinct from**:

```java
org.springframework.expression.ExpressionParser
```

Common SWF adapter classes include:

- `org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser` — uses Spring Expression Language.
- `org.springframework.webflow.expression.el.WebFlowELExpressionParser` — uses Unified EL with a suitable `ExpressionFactory`.

Parser selection typically happens where `flow-builder-services` is configured:

```xml
<!-- Spring configuration snippet, not inside a flow XML definition -->
<webflow:flow-builder-services id="flowBuilderServices"
                               expression-parser="webFlowExpressionParser" />
```

When syntax differences appear after an upgrade, inventory the **declared** parser, the parser **actually used by the builder/registry**, the SWF/Spring versions, and the EL provider. Builder wiring and classpath entries can alter defaults; never claim which parser is active merely by spotting `spring-expression` or Jakarta EL jars in the dependency tree.

**Proper test:** load the `ApplicationContext` holding the real registry/flow builder, inspect `FlowBuilderServices.getExpressionParser()`, and run a flow test hitting the failing expression. Instantiating `new SpelExpressionParser()` standalone to test syntax does not prove the flow runtime shares the same property accessors, bean resolver, and scopes.

## 4. Wrong Bean Name: Having a Bean in the Project Does Not Guarantee the Flow Sees It

### 4.1. Bean ID Must Match the Expression

Example Java service:

```java
package com.example.booking;

import org.springframework.stereotype.Service;

@Service("bookingService")
public class BookingService {
    public BookingDraft loadBooking(Long bookingId) {
        // Real service reads data with authorization checks.
        return new BookingDraft(bookingId);
    }
}
```

Matching expression:

```xml
<evaluate expression="bookingService.loadBooking(bookingId)"
          result="flowScope.booking" />
```

If the annotation changes to `@Service("reservationService")` while XML still uses `bookingService`, the flow fails to resolve the bean. If using `@Service` **without an explicit name**, default naming usually uncapitalizes the class name, though a custom bean name generator can alter it. In production systems, verify the **actual ID in the context** rather than guessing from filenames.

Easily confused cases:

| Configuration | Expression | Likely Problem |
|---|---|---|
| `@Service("bookingService")` | `bookingService.loadBooking(...)` | Name matches; check method and arguments next. |
| `@Service("reservationService")` | `bookingService.loadBooking(...)` | Bean is no longer named `bookingService`. |
| `@Bean(name="bookingLookup")` | `bookingService.loadBooking(...)` | Bean exists, but under another ID. |
| Bean lives only in another servlet's context | `bookingService.loadBooking(...)` | Registry uses a context that cannot see that bean. |
| `@Qualifier("special")` on bean | `special.loadBooking(...)` | A qualifier is not automatically a bean name for expression resolution. |

`@Primary` resolves conflicts when **autowiring by type**; it does not change the bean ID. `@Qualifier` selects matching dependencies, nor does it guarantee the qualifier string is a bean name usable in EL.

### 4.2. Check the Right ApplicationContext, Not the Wrong One

A Spring MVC application can have a **root `WebApplicationContext`** and a **`DispatcherServlet` child `WebApplicationContext`**. Which context initializes the flow registry determines which beans it can see. Under normal hierarchy rules, a child context sees parent beans, whereas a parent cannot automatically see beans declared only in a child.

Warning signs:

- A Spring MVC controller can inject `bookingService`, yet Web Flow reports it cannot resolve it.
- Unit tests constructing `BookingService` directly pass, while flow tests loading the real context fail.
- Spring profile `dev` creates the bean, while profile `prod` omits it.
- Component scanning covers `com.example.web` and misses `com.example.booking`.
- The bean is gated behind `@Conditional...` whose condition is unmet in that environment.

Verification procedure:

1. Check the bean name inside the context **hosting `FlowDefinitionRegistry`/`FlowBuilderServices`**.
2. Verify whether the bean is created via component scan, XML `<bean>`, `@Bean`, factory method, or conditional configuration.
3. Inspect startup logs for `BeanCreationException` if the service itself failed to instantiate before the flow ran.
4. Confirm the bean belongs to the active profile in the failing environment.
5. If multiple registries/builders exist, inspect the specific registry serving the failing flow.

Small smoke test (assuming Spring Test/JUnit 5 loading the real context):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;

// Placed in a test class initialized via @SpringJUnitConfig(...)
class BookingBeanSmokeTest {
    @Autowired
    ApplicationContext context;

    @Test
    void expectedBeanNameExists() {
        assertTrue(context.containsBean("bookingService"));
        assertNotNull(context.getBean("bookingService"));
    }
}
```

This test is only meaningful if the loaded context is **the real context seen by the flow**. Adding a `@TestConfiguration` that registers `bookingService` and then asserting success can mask a production wiring bug.

### 4.3. Do Not Blindly Add `@` and Call It Fixed

In general SpEL, `@beanName` references a bean when the `EvaluationContext` has a `BeanResolver`. However, Spring Web Flow reference expressions normally call Spring beans as `bookingService.method(...)` because SWF integrates its own resolver into the context.

Therefore, if `bookingService.loadBooking(...)` fails, **do not blindly rewrite it to `@bookingService.loadBooking(...)` or vice versa**. Verify the actual parser and bean resolver, then check the bean name in the right `ApplicationContext`.

## 5. Wrong Variable or Scope: Errors Can Occur Before Touching the Bean

Even a properly named service with the right method can fail to be invoked if an argument does not exist.

### 5.1. Variable Lookup Order When Scope Is Omitted

The SWF 3.0 Reference explains that when reading an unscoped variable, the engine searches in order:

1. `requestScope`.
2. `flashScope`.
3. `viewScope`.
4. `flowScope`.
5. `conversationScope`.

If the variable is absent, an `EvaluationException` can occur. When **assigning a variable to a scope**, specify the scope explicitly; for example:

```xml
<set name="flowScope.bookingId"
     value="requestParameters.id"
     type="long" />
```

Another example for reading a variable:

```xml
<evaluate expression="bookingService.loadBooking(bookingId)"
          result="flowScope.booking" />
```

If `bookingId` does not exist in active scopes, the failure is not a missing `loadBooking` method. You can fix it by declaring a flow input:

```xml
<input name="bookingId" type="long" required="true" />
```

For URL-launched flows, verify that input mapping actually supplies `bookingId` (or converts it from a validated request parameter in an action) before use; declaring `<input>` does not invent data for a request that omitted the parameter.

### 5.2. Do Not Confuse One Scope with Another

| Scope | Lifetime | Common Mistake |
|---|---|---|
| `requestScope` | Single flow request | Setting it on one request and expecting it on the next. |
| `flashScope` | Typically cleared after view rendering | Using it as storage for multi-step form data. |
| `viewScope` | While inside a `view-state` | Leaving the state and still reading a property from the old viewScope. |
| `flowScope` | Within a flow execution | Leaving it uninitialized or accidentally overwriting it with another type. |
| `conversationScope` | Conversation spanning top-level flow and related subflows | Treating it as a global cache across users or sessions. |

For instance, if `booking` is created only in `on-render` of `review`, yet an `on-entry` action calls `bookingService.verify(booking)` **before rendering**, the receiver or argument may still be null. Check **when** the action runs: `on-start`, `on-entry`, `on-render`, `action-state`, or transition action.

Do not "fix" scope bugs by moving everything into `conversationScope`; a broader scope will not solve wrong names, wrong timing, or missing dependencies, and it keeps objects in session longer than needed.

### 5.3. Null Objects and Safe Navigation

```xml
<transition on="next"
            to="review"
            if="booking != null and booking.ready" />
```

With Spring EL, you can use safe navigation when reading optional properties:

```xml
<set name="flashScope.customerName"
     value="currentUser?.name" />
```

However, if business logic requires an authenticated user or an existing booking, `?.` only **avoids a null read error**; it does not replace authorization checks, business constraints, or missing-input handling. For example, `bookingService.confirm(booking?.id)` can still pass `null` into the service and fail inside.

## 6. Wrong Property Names and JavaBean Access Rules

An expression such as:

```xml
<evaluate expression="bookingService.verify(booking.customerEmail)" />
```

requires the `booking` object to expose a readable `customerEmail` property. By JavaBean conventions, that property is typically provided by:

```java
public String getCustomerEmail() {
    return customerEmail;
}
```

Common pitfalls:

- The class only defines `getEmail()`, so the actual property is `email`.
- Case typo: `booking.customeremail` instead of `booking.customerEmail`.
- `booking` itself is null; the fault is the null receiver, not a missing getter.
- Nested path, e.g. `booking.customer.email`, where `booking.customer` is uninitialized.
- The getter throws `IllegalStateException`; an error **inside the getter** is different from a missing getter.
- The expression runs against an object of an unexpected type because the variable name was shadowed in `requestScope` or a closer scope.

In SpEL, messages may mention `PROPERTY_OR_FIELD_NOT_READABLE`, `PROPERTY_OR_FIELD_NOT_READABLE_ON_NULL`, or a property accessor invocation failure. Those labels help categorize the issue, while the exact cause must be confirmed via the **runtime type of the receiver** and **which getter actually exists/was invoked**.

A minimal fix targeting the real cause:

```xml
<!-- Model has getEmail(), not getCustomerEmail() -->
<evaluate expression="bookingService.verify(booking.email)" />
```

Do not add a dummy `getCustomerEmail()` getter just to silence logs if the domain model truly uses a different property name. Standardize one name across DTO, service contract, and flow.

## 7. Mismatched Methods: Name, Overloads, Parameters, and Visibility

This group often consumes the most debugging time because **the bean exists** and the class even has a similarly named method.

### 7.1. Treat the Signature as a Contract

Java service:

```java
package com.example.booking;

public interface BookingLookup {
    BookingDraft loadBooking(Long bookingId);
    boolean canConfirm(BookingDraft draft);
}

public class BookingService implements BookingLookup {
    @Override
    public BookingDraft loadBooking(Long bookingId) {
        // Example: look up draft and verify permissions in the real service.
        return new BookingDraft(bookingId);
    }

    @Override
    public boolean canConfirm(BookingDraft draft) {
        return draft != null && draft.isReady();
    }
}
```

Consistent flow:

```xml
<evaluate expression="bookingService.loadBooking(bookingId)"
          result="flowScope.booking" />

<transition on="confirm"
            to="completed"
            if="bookingService.canConfirm(booking)" />
```

If Java changes to `loadBooking(Long id, String tenantId)` while the flow still passes one argument, the expression no longer matches the signature. If the flow passes `currentUser` (a `Principal`) while the method expects `String username`, decide whether to pass `currentUser.name` or update the signature based on your business contract. Just because a parser can convert certain types does not mean it automatically transforms arbitrary objects into whatever the service expects.

### 7.2. Common Signature Mismatch Matrix

| Expression | Actual Method | Problem |
|---|---|---|
| `bookingService.loadBooking(id)` | `loadBooking(Long)` | Valid if `id` resolves and converts cleanly. |
| `bookingService.loadBooking(id)` | `loadBooking(Long, String)` | Missing one argument. |
| `bookingService.loadBooking(id, tenant)` | `loadBooking(Long)` | Too many arguments. |
| `bookingService.loadbooking(id)` | `loadBooking(Long)` | Wrong method casing. |
| `bookingService.canConfirm(bookingId)` | `canConfirm(BookingDraft)` | Passing ID instead of DTO; unlikely to have a converter. |
| `bookingService.process("12")` | `process(Long)` and `process(String)` | Overload resolution may pick a different branch than intended. |
| `bookingService.hiddenMethod()` | `private hiddenMethod()` | No matching public method callable via normal reflection/proxy rules. |
| `bookingService.loadBooking(id)` | Method is on implementation, but bean is a JDK dynamic proxy for another interface | Method may not be exposed on the proxy's interface. |

**Verification steps:**

1. Confirm the **name and runtime class/interface of the bean** being invoked.
2. Check **public** overloads and parameter counts; pay attention to interface methods when JDK proxies are used.
3. Inspect the runtime type of each argument **before the call**: `Long`, `String`, `Principal`, enum, or another object.
4. Check the conversion service used by the Web Flow expression parser, not only MVC form-binding converters.
5. Run integration tests with the application's actual proxy/AOP configuration.
6. When overloads are ambiguous, prefer **renaming methods clearly** or converting types before the action rather than relying on implicit coercion.

Do not rely on implicit string-to-`Long` coercion of `"42"` to mask missing input mapping. For URL parameters, declare `<input name="bookingId" type="long" />` or convert explicitly in an action before calling the service.

### 7.3. Did the Service Method Actually Run Before Failing?

Compare two cases:

**A. Method resolution fails before invocation:**

```text
Expression: bookingService.confirm(bookingId)
Actual method: confirm(BookingDraft draft)
Symptom: method not found or argument cannot be converted
```

**B. Method ran and threw an exception itself:**

```java
public void confirm(BookingDraft draft) {
    if (draft.isAlreadyConfirmed()) {
        throw new IllegalStateException("Booking already confirmed");
    }
    // Business transaction ...
}
```

Case B is a business error; the expression itself may be **completely valid**. Do not "fix" it by calling another method without inspecting the cause, trace, and idempotency rules. If a write action can be resubmitted, handle duplicates in the service/database.

### 7.4. Conditions Must Return a Suitable Value

Example:

```xml
<transition on="confirm"
            to="completed"
            if="bookingService.canConfirm(booking)" />
```

Here `canConfirm` should carry **boolean** semantics; avoid returning a DTO or status string and expecting the parser to guess true/false. If the method returns `Boolean` and may return null, design explicit null handling in the service or expression.

A `decision-state` also needs an appropriately typed condition:

```xml
<decision-state id="checkBooking">
    <if test="bookingService.canConfirm(booking)"
        then="completed"
        else="review" />
</decision-state>
```

Boolean-returning methods must be tested for both true and false, as well as missing data or service errors.

## 8. Action Outcomes and Transitions: Often Mistaken for Method Errors

An `action-state` can invoke a method and emit an outcome so Web Flow picks a transition. The SWF Reference documents common mappings for POJO action results:

| Return Value from POJO Action | Resulting Event ID in `action-state` |
|---|---|
| `String` | The String's content |
| `Boolean true` | `yes` |
| `Boolean false` | `no` |
| `Enum` | The enum's name |
| Other types / normal completion | `success` per action mapping rules |

Example:

```xml
<action-state id="checkAvailability">
    <evaluate expression="bookingService.hasCapacity(booking)" />
    <transition on="yes" to="review" />
    <transition on="no" to="soldOut" />
</action-state>
```

If `hasCapacity` returns `boolean`, transitions must expect `yes`/`no`. Configuring:

```xml
<action-state id="checkAvailability">
    <evaluate expression="bookingService.hasCapacity(booking)" />
    <transition on="true" to="review" />
    <transition on="false" to="soldOut" />
</action-state>
```

can fail to select the intended branch even though the method ran cleanly with zero EL errors. Do not conclude `hasCapacity` was "never called" just because the state did not advance as expected.

**Further distinction:** `<transition on="confirm">` inside a `view-state` matches user-triggered events (like `_eventId_confirm`), whereas `action-state` outcomes come from mapped action results. Because the event sources differ, troubleshooting differs too.

### 8.1. Exceptions Do Not Automatically Become an `error` Outcome

If a service throws an unhandled exception, do not assume that:

```xml
<transition on="error" to="errorView" />
```

will catch arbitrary Java exceptions. That transition matches **event ID** `error`. Exceptions may be wrapped in `ActionExecutionException` and must be handled via Web Flow's exception-handling mechanism or deliberately converted into an `error` outcome in the action layer.

When handling failures, consider whether retrying is safe. If the method already charged a payment or sent an email before throwing, re-evaluating the expression can duplicate side effects.

## 9. End-to-End Example: From Broken Configuration to Fixed Configuration

### 9.1. Service and Model Code

The application defines a Spring bean:

```java
package com.example.booking;

import org.springframework.stereotype.Service;

@Service("bookingService")
public class BookingService {

    public BookingDraft loadBooking(Long bookingId) {
        if (bookingId == null) {
            throw new IllegalArgumentException("bookingId is required");
        }
        // In a real app: query DB + check authorization.
        return new BookingDraft(bookingId);
    }

    public boolean canConfirm(BookingDraft draft) {
        return draft != null && draft.isReady();
    }

    public String submit(BookingDraft draft) {
        if (draft == null || !draft.isReady()) {
            return "invalid";
        }
        // In production: transaction and idempotency checks.
        return "submitted";
    }
}
```

Assume `BookingDraft` is a JavaBean with a `Long` constructor, `getBookingId()`, boolean getter `isReady()`, and required form properties. The flow stores this DTO in `flowScope` across steps.

### 9.2. A Configuration Intentionally Containing Three Bugs

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <input name="bookingId" type="long" required="true" />

    <on-start>
        <!-- Wrong bean name + standard expression wrapped in delimiters -->
        <evaluate expression="#{reservationService.loadBooking(bookingId)}"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="review" view="booking/review">
        <!-- Wrong argument: service expects canConfirm(BookingDraft) -->
        <transition on="confirm"
                    to="submit"
                    if="bookingService.canConfirm(bookingId)" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="bookingService.submit(booking)" />
        <transition on="submitted" to="completed" />
        <transition on="invalid" to="review" />
    </action-state>

    <end-state id="completed" />
</flow>
```

**Analysis:** the first error can fail parsing/building or fail evaluation before reaching later transitions. Always **fix one layer at a time** and retest; all three bugs will not necessarily surface in a single run.

1. `#{...}` is invalid in a standard expression.
2. `reservationService` does not match `@Service("bookingService")`.
3. `canConfirm(bookingId)` passes `Long` where the method expects `BookingDraft`.

### 9.3. Fixed Configuration

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="review">

    <input name="bookingId" type="long" required="true" />

    <on-start>
        <evaluate expression="bookingService.loadBooking(bookingId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="review" view="booking/review">
        <transition on="confirm"
                    to="submit"
                    if="bookingService.canConfirm(booking)" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="bookingService.submit(booking)" />
        <transition on="submitted" to="completed" />
        <transition on="invalid" to="review" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

In this example:

- `bookingId` is a `long` input supplied cleanly to the flow.
- The Spring bean has ID `bookingService` and method `loadBooking(Long)`.
- `result="flowScope.booking"` stores the DTO in flow scope.
- `canConfirm(booking)` passes the proper `BookingDraft` type.
- `submit(booking)` returns `"submitted"` or `"invalid"`, matching the action-state transitions.
- The `review` screen only reads the model from flow scope, so form binding is not needed on this `view-state`; `cancel` navigates directly to an end-state without submitting form data.

This example is an **illustrative skeleton for expressions and transitions**: the `review` template, full `BookingDraft` class, Spring MVC integration, Spring Security, and persistence logic must be completed for a real application. Do not deploy this flow directly as production booking functionality.

### 9.4. What Can Still Fail After Fixing the Expressions?

If after fixing these three bugs the logs report `Booking not found` from the service, the request may carry a nonexistent ID. If `currentUser` is unauthenticated, the service may deny access. If the HTTP session expired, the flow execution is gone before any expression runs. Those are **input, business, or execution lifecycle** failures that must be handled at the right layer.

## 10. Log-Based Diagnosis and an Ordered Workflow

### 10.1. Information to Gather First

For a reproducible failure, record:

- **Environment, versions:** Java, Spring Framework, Spring Web Flow, Spring MVC/JSF, configured parser.
- **Location:** flow ID, state ID, action hook (`on-start`, `on-entry`, `on-render`, `action-state`, `transition`).
- **Failing expression:** exact XML from the deployed build; do not read from a different branch.
- **Bean name:** actual ID, class/interface, and Spring context serving the flow.
- **Argument types:** relevant runtime types without printing personal/sensitive values.
- **Exception chain:** exception class, root cause, and server-side stack trace.
- **Outcome:** failed during flow build, failed during action, or action finished without a matching transition.

Illustrative structured log (example only, not a default SWF format):

```text
flowId=booking
stateId=review
eventId=confirm
action=bookingService.canConfirm(booking)
beanName=bookingService
argumentType=com.example.booking.BookingDraft
exceptionType=SpelEvaluationException
causeCategory=METHOD_NOT_FOUND
```

**Never log** raw cookies/session IDs, full flow execution keys, passwords, tokens, emails, or entire DTOs. Tracking an event across requests should use a properly designed trace/correlation ID with bounded metric cardinality and defined retention.

### 10.2. Selective Log Elevation

In test environments, temporarily increase log levels for packages matching your library stack, for example:

```properties
# Spring Boot logging example; enable only while diagnosing
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
logging.level.org.springframework.expression=DEBUG
```

Actual logger scopes can vary by version; verify which logger class emits the messages. In production, avoid prolonged broad `DEBUG` logging since it increases load and risks leaking user input. Capture one minimal reproduction, revert elevated logging, and retain only necessary evidence.

### 10.3. Ordered Diagnostic Checklist

```mermaid
flowchart TD
    Q["Error in flow"] --> S{"Flow definition loads?"}
    S -->|No| X["Check XML schema + expression parsing"]
    S -->|Yes| A{"Reached evaluate/transition?"}
    A -->|No| B["Check state/event and navigation conditions"]
    A -->|Yes| C{"Bean/variable resolved?"}
    C -->|No| D["Check bean ID, context, scope, initialization timing"]
    C -->|Yes| E{"Property/method matched?"}
    E -->|No| F["Check getter, public method, proxy, overloads"]
    E -->|Yes| G{"Arguments right type?"}
    G -->|No| H["Input mapping, converter/formatter, null"]
    G -->|Yes| I{"Method threw exception?"}
    I -->|Yes| J["Business logic, DB, security, idempotency"]
    I -->|No| K["Check yes/no/success/string outcome, transition"]
```

Pick **one hypothesis** from the chart, run the smallest test to confirm or refute it, and only then edit code. For example, if the error is method not found, changing the view resolver is not a sensible investigation step.

## 11. Tests More Valuable Than Running a Standalone Parser

### 11.1. Testing Bean Name and Method Contract

Inside a test using the real Spring `ApplicationContext` that the flow registry uses:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;

class BookingExpressionContractTest {

    @Autowired
    ApplicationContext context;

    @Test
    void bookingServiceHasExpectedContract() {
        Object bean = context.getBean("bookingService");
        assertInstanceOf(BookingLookup.class, bean);
        BookingLookup service = (BookingLookup) bean;

        BookingDraft draft = service.loadBooking(7L);
        assertNotNull(draft);
        assertEquals(7L, draft.getBookingId());
    }
}
```

This example assumes initialization via `@SpringJUnitConfig(...)` or an equivalent test context, that the service implements `BookingLookup` as in section 7, and that draft ID 7 exists in the test environment. In real tests, replace production databases with fixtures/test doubles per your project setup; never call production data.

This test verifies the bean ID and basic Java API, yet **does not guarantee** SWF's expression adapter uses the same context and conversion service.

### 11.2. Real Flow Execution Tests

You need integration tests exercising the actual XML flow definition:

1. Start `booking` with valid `bookingId=7`; assert arrival at `review` and that `flowScope.booking` has the expected type.
2. Start without `bookingId`; assert response/exception matches input and flow setup rules.
3. Send `confirm` when `canConfirm=true`; assert `action-state` `submit` runs and finishes at `completed` when the service returns `"submitted"`.
4. Send `confirm` when `canConfirm=false`; assert navigation does not proceed as in the valid case.
5. Separately test the method throwing a business exception; assert the exception handler or recovery policy handles it cleanly without duplicating transactions.
6. Test renaming the service bean without updating XML to ensure regression tests catch refactoring mismatches.

With SWF, use its test support (such as `AbstractXmlFlowExecutionTests` or the test harness for your version). When testing over HTTP, preserve sessions and use the real execution URL/key extracted from responses; never hardcode fixed values like `e1s1`.

### 11.3. Test Case Matrix

| ID | State / Expression | Expectation |
|---|---|---|
| T01 | Valid standard expression `bookingService.loadBooking(id)` | Parses and invokes successfully. |
| T02 | Wrongly wrapping `#{...}` in `evaluate expression` | Expression error detected with clear location. |
| T03 | Changing `bookingService` to a nonexistent name | Resolution fails; test identifies bean name. |
| T04 | Placing bean in a context invisible to the registry | Integration test catches the bug, avoiding false positives from mock test contexts. |
| T05 | Using `booking.email` when DTO only has `getContactEmail()` | Property access fails. |
| T06 | Accessing `booking.customer.email` when customer is null | Null error or designed null-handling triggers. |
| T07 | Passing `Long` to a method expecting `BookingDraft` | Type/signature mismatch caught. |
| T08 | Changing method to a two-argument overload | Test catches arity mismatch. |
| T09 | Returning `boolean true/false` in `action-state` | Outcome maps accurately to `yes/no`. |
| T10 | Returning `String "submitted"` from `action-state` | Follows `submitted` transition. |
| T11 | Method runs and throws business exception | Root cause preserved; recovery is safe. |
| T12 | `currentEvent.id` and `requestParameters.id` | Values match context at action execution time. |
| T13 | Form POST through Spring MVC/JSF | Binding/validation runs and event reaches the right transition. |
| T14 | Stale/expired flow execution key | Resume error distinguished from expression error. |
| T15 | Switching parser or upgrading Spring/SWF version | Same suite highlights behavioral differences between stacks. |

Within STEP 4 of authoring this guide, the cases above represent a **test plan for learners to implement**, not results already executed against a specific application.

## 12. Special Notes for Spring MVC, JSF, and Subflows

### Spring MVC

With Spring MVC, form **binding** errors (such as converting `"abc"` to `Long` on a form field) differ from expression **evaluation** errors (invoking `bookingService.loadBooking(...)`). Check whether the request completed binding/validation and whether form errors blocked the event before investigating why a service method did not execute.

For example, the user clicks `next` with an invalid email. The flow stays in `view-state` to render validation errors; that is expected behavior, **not a bean resolution failure**. Forms with a `cancel` button usually need `bind="false"` so invalid input does not block navigation.

### JSF/Facelets

When using Spring Faces, Facelets expressions like `#{registration.email}` are processed by JSF during the component lifecycle. If logs show `jakarta.el.PropertyNotFoundException` or a JSF `MethodExpression` failure, inspect the **Faces EL resolver, component tree, getters/setters, and backing beans** first. It may be completely separate from the Web Flow parser used by `<evaluate>`.

Conversely, `<evaluate expression="bookingService.loadBooking(id)">` in flow XML still uses SWF's context. Do not edit JSF `faces-config.xml` trying to cure a wrong bean name in Spring flow config if the root error comes from an SWF action.

### Subflows

A subflow has its own input/output mapping. If the parent passes `bookingId` while the subflow declares `reservationId`, expressions inside the subflow will lack the variable even though the parent holds the data.

```xml
<subflow-state id="collectDetails" subflow="editBooking">
    <input name="reservationId" value="bookingId" />
    <transition on="detailsSaved" to="review" />
</subflow-state>
```

The child flow must declare a matching `reservationId` input. During diagnosis, separate **subflow input-passing errors** from **bean/method errors inside the subflow**. Check which execution/conversation owns the scope, when inputs are assigned, and which outcome returns when the subflow ends.

## 13. Common Mistakes When Fixing Bugs

**"The bean exists in source code, so Web Flow can definitely resolve it."** The bean must be instantiated under the exact ID in the context used by the flow. An annotated class excluded from component scanning has no runtime bean.

**"Just adding `@` before the bean name fixes it."** General SpEL syntax and SWF's resolver have contextual differences. Verify the active parser/context and real bean name.

**"If a method with that name exists, the parser picks the right overload."** Overload selection depends on argument count, types, and converters. Unconverted request strings can make invocation ambiguous or hit an unintended overload.

**"Seeing `ActionExecutionException` means the expression syntax is wrong."** This wrapper can hold an exception thrown by the business method itself. Always inspect the deepest cause.

**"If an action returns `true`, transition `on="true"` will run."** POJO boolean outcomes in `action-state` normally map to `yes/no`. Check the mapping rules.

**"A variable in `viewScope` at the previous step is still readable at the next step."** Leaving a `view-state` can discard `viewScope`; multi-step forms typically need `flowScope` or explicit subflow inputs/outputs.

**"Adding `?.` handles missing data completely."** Safe navigation avoids certain dereference errors, but it does not replace validation, authorization, business error handling, or user feedback.

**"When production breaks, enable DEBUG on every package and log full requests."** Doing so risks leaking sensitive data and adding overhead. Log selectively with correlation IDs and minimal type/cause metadata.

**"Testing SpEL with `new SpelExpressionParser()` is enough to verify Web Flow."** A standalone parser lacks Web Flow's request context, scope accessors, bean resolver, and real builder configuration. Use a flow test.

## 14. Practice Exercise: Fix Four Expression Bugs in a Flow

### Prompt

An application submission flow uses this service:

```java
@Service("applicationService")
public class ApplicationService {
    public ApplicationDraft findDraft(Long draftId) { /* ... */ }
    public boolean maySubmit(ApplicationDraft draft) { /* ... */ }
    public String submit(ApplicationDraft draft) { /* ... */ }
}
```

Broken flow snippet (intentionally buggy):

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="draftId" type="long" required="true" />

    <on-start>
        <evaluate expression="#{draftService.findDraft(draftId)}"
                  result="viewScope.draft" />
    </on-start>

    <view-state id="review">
        <transition on="submit"
                    to="send"
                    if="applicationService.maySubmit(draftId)" />
    </view-state>

    <action-state id="send">
        <evaluate expression="applicationService.submit(draft)" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
</flow>
```

### Tasks

1. Find the delimiter error in `<evaluate>` and rewrite it as a standard expression.
2. Fix bean name `draftService` to match the real Spring bean ID.
3. Explain why `result="viewScope.draft"` inside `on-start` is unsuitable: when a flow starts, no `view-state`'s `viewScope` exists yet; choose `flowScope.draft` so it persists across states.
4. Fix the condition `maySubmit(draftId)` to pass the proper `ApplicationDraft` type, ensuring `draft` exists at evaluation time.
5. Determine which String event `submit(draft)` returns; if it returns `"submitted"`, `on="success"` will not match. Design explicit enum/string outcomes and test failure branches as well.
6. Write tests for missing `draftId`, unconvertible `draftId`, draft not found, unauthorized user, and service throwing an exception mid-transaction.
7. Run the form through Web Flow execution and distinguish binding/validation failures from method invocation errors.

**Partial solution hint:**

```xml
<on-start>
    <evaluate expression="applicationService.findDraft(draftId)"
              result="flowScope.draft" />
</on-start>

<view-state id="review">
    <transition on="submit"
                to="send"
                if="applicationService.maySubmit(draft)" />
</view-state>
```

Authorization checks and missing-draft handling should be built into the service/flow design before advancing. If `submit` returns `"submitted"`, the `action-state` transition must match that event, paired with a policy for `invalid/error` or exceptions. Do not change `submit` to `void` solely to get the default `success` event if doing so discards business state information.

### Self-Assessment Questions

- At which stage do `SpelParseException` and `SpelEvaluationException` differ?
- Why might a `@Service` class fail to register a bean inside Web Flow's context?
- Why can `currentEvent == 'submit'` fail even when `currentEvent.id == 'submit'` is appropriate?
- When can a request `String` become a `Long`, and which conversion mechanism handles it?
- Why might a flow remain in the same state even after a method executed cleanly?
- Why can `ActionExecutionException` not be assumed to mean syntax error?
- How do you verify runtime beans, proxy methods, and subflow input mappings?

## 15. Diagnostic Checklist and References

| Check Question | Expected Evidence |
|---|---|
| Know the exact failing flow/state/action? | Flow ID, state ID, and event, without PII |
| Read the exception cause chain? | Root cause, class, and relevant method |
| Distinguished standard vs. template expression? | Cross-checked XML attribute + parser |
| Know the actual parser instance of `FlowBuilderServices`? | Runtime test / bean wiring |
| Bean name matches Spring `ApplicationContext`? | `containsBean/getBean` in the right context |
| Variable has the right scope and lifetime? | Input mapping, scope lookup, state lifecycle |
| Getter/property exists on receiver of the right type? | JavaBean API and runtime object |
| Method matches name, arity, visibility, proxy? | Public contract/interface + argument types |
| Conversion service/formatter works? | Valid/invalid input tests and locale if applicable |
| Action result maps to the right event? | Event IDs and transition tests |
| Tested business exceptions? | Recovery, transactions, idempotency |
| Safe and reproducible logging? | Correlation ID, versions, necessary trace/cause |

When diagnosing expression errors in Spring Web Flow, the most reliable path is **XML expression → parser → context → bean/variable → property/method → argument types → business action → outcome/transition**. Each step takes one reproducible check, ensuring fixes do not accidentally alter navigation, form data, or security across your multi-step journey.

### Official References

1. [Spring Web Flow 3.0.x Reference — Expression Language](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — standard/template expressions, scope searching algorithm, implicit variables, and parser configuration.
2. [Spring Web Flow 4.0.x Reference](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/) — syntax and integration reference for Spring Web Flow 4.
3. [Spring Web Flow 3.0.x Reference — Actions](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — POJO method invocation, action outcome mapping, and transitions.
4. [Spring Web Flow 3.0.1 Javadoc — ActionExecutionException](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/ActionExecutionException.html) — exception wrapping action failures with flow/state/action context.
5. [Spring Framework — SpEL Evaluation](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html) — parsing vs. evaluation, `EvaluationContext`, and security notes.
6. [Spring Framework — SpEL Language Reference](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref.html) — properties, methods, operators, bean references, safe navigation, and method overloading.
7. [Spring Web Flow 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — reference when maintaining legacy flows using Unified EL or older syntax.
