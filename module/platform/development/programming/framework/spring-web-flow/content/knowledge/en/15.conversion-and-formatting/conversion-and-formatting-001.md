# Role of ConversionService in Input, Binding, and Expressions

In **Spring Web Flow**, a web journey can span multiple requests: opening a flow with a product code in the URL, filling out a form, confirming, invoking a business service, and going back to edit if there are errors. Data in HTTP typically arrives as **strings**, whereas the Java model requires types such as `Long`, `Integer`, `BigDecimal`, `Date`, `Enum`, or a custom business type. **ConversionService** provides the mechanism to convert values to target types so data flows consistently across those steps.

In the **Conversion and Formatting** chapter, it is important to understand that ConversionService participates in three related yet distinct contexts: **flow input** (input when opening a flow), **form binding** (mapping request data onto a `view-state` model), and **expression evaluation** (using typed data in `evaluate`, `set`, conditions, and service calls). Separating these helps build Spring Web Flow around **states, events, transitions, and subflows** instead of scattering type conversion and navigation across controllers.

## 1. Why Does Type Conversion Matter in a Multi-Step Flow?

Consider an ordering workflow:

1. The flow launch URL contains `productId=42`.
2. The order entry page submits `quantity=3` and `requestedDate=25/12/2026`.
3. The confirmation page displays the quantity, delivery date, and total amount formatted appropriately for the user.
4. An `action-state` invokes the service with `Long`, `Integer`, `Date`, and `BigDecimal` instead of raw strings.

In the first step, the value `"42"` needs to become a `Long`. During binding, `"3"` must become an `Integer` and the date string must become a `Date` according to formatting conventions. If the date is entered incorrectly, the flow needs to report the error right on the entry screen. In the final step, the converted values are ready for business rules to be applied.

```mermaid
flowchart TD
    A["HTTP / flow input<br/>productId = '42'"] --> B["Conversion<br/>String → Long"]
    B --> C["flowScope.productId<br/>Long(42)"]
    C --> D["view-state: enterOrder"]
    D --> E["Form fields<br/>quantity='3'; requestedDate='25/12/2026'"]
    E --> F["Binding + Conversion + Validation"]
    F -->|Valid| G["Typed Java model<br/>Integer + Date"]
    F -->|Invalid format| D
    G --> H["reviewOrder → submitOrder"]
    H --> I["Service receives typed data"]
```

**Conversion is not the same as validation.** Conversion answers the question “can this string represent a value of the target type?”; validation answers “is the converted value valid according to form/business rules?”. For example, `"-3"` can be converted to an integer but is invalid for an order quantity. Conversely, `"abc"` cannot be converted to an integer, so the error occurs before even checking `quantity > 0`.

## 2. Distinguishing Two Easily Confused ConversionServices

The Spring ecosystem has multiple APIs sharing the name **ConversionService**. When integrating Web Flow with Spring MVC, you need to understand which API each component expects:

| Context | Related API | Purpose |
| --- | --- | --- |
| Spring Framework and Spring MVC | `org.springframework.core.convert.ConversionService` | General-purpose type conversion in the Spring Core/MVC ecosystem; typically paired with `Converter`, `ConverterFactory`, `GenericConverter`, and `Formatter` |
| Spring Web Flow / Spring Binding in 2.x versions | `org.springframework.binding.convert.service.ConversionService` | Spring Binding's conversion infrastructure, used by Web Flow at flow binding and input integration points |
| Spring Web Flow expressions | Configured expression evaluator (commonly SpEL) | Accessing variables, invoking methods, evaluating conditions; argument and result coercion depends on the expression evaluation mechanism |

**Two interfaces with the same name are not interchangeable by default.** Having an application configured with a `FormattingConversionService` for Spring MVC does not guarantee that the flow uses that exact configuration. Check your Spring Web Flow version, the type of the `conversion-service` attribute on `flow-builder-services`, and the adapter/integration approach used by the project. Avoid directly assigning a Spring Core-typed bean to a property expecting Spring Binding without a compatibility mechanism.

Similarly, do not assume a single ConversionService will automatically convert every argument and result of every SpEL expression. **Flow data binding** and **expression evaluation** intersect, but they are two technical mechanisms that must be configured and tested according to the exact library version.

## 3. ConversionService and Flow Input

**Flow input** is data supplied when a flow starts, such as request parameters or an input map when a flow is invoked from application code or another flow. Spring Web Flow allows declaring the expected name, type, and requirement status of an input:

```xml
<input name="productId"
       type="java.lang.Long"
       required="true" />
```

When the flow is initialized with a string value such as `"42"`, the input mapping infrastructure uses conversion capabilities to coerce the value to the declared type. The valid input value can then be accessed via `flowScope.productId`, for example:

```xml
<on-start>
    <evaluate expression="catalogService.findById(flowScope.productId)"
              result="flowScope.product" />
</on-start>
```

In this scenario, `catalogService.findById(...)` should accept a `Long`, matching the input contract, rather than writing `Long.parseLong(...)` in multiple places. `required="true"` expresses that the input must be provided; it does **not** prove that the product exists or that the user has permission to access that product. Those rules are still enforced by the service.

Cases requiring special consideration:

| Received input | Required type | Expected outcome |
| --- | --- | --- |
| `"42"` | `Long` | Converted to `42L` |
| `"abc"` | `Long` | Reports an input conversion error; does not proceed with a dummy `Long` value |
| Missing `productId` | `Long` and `required=true` | Reports missing input on flow startup |
| `"-1"` | `Long` | Type conversion may succeed; the service must validate business validity |
| Existing `Long` object in input map | `Long` | Can be used directly without string parsing |

**Flow startup errors** differ from form input errors: before a screen is waiting for user input, the system may not yet have an appropriate `view-state` to display field-level errors. The design must define how missing/invalid inputs are handled (such as redirecting to a valid start page or reporting an invalid request) at the appropriate integration layer.

## 4. ConversionService and Form Data Binding

When a request submits data from a `view-state` with a model, Spring Web Flow performs **data binding**: identifying allowed bindable properties, converting submitted values to the Java property types, assigning values to the model, and running configured validation.

Example model class:

```java
package com.example.checkout;

import java.io.Serializable;
import java.util.Date;

public class OrderForm implements Serializable {
    private Integer quantity;
    private Date requestedDate;

    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }

    public Date getRequestedDate() { return requestedDate; }
    public void setRequestedDate(Date requestedDate) {
        this.requestedDate = requestedDate;
    }
}
```

Order entry state definition:

```xml
<var name="orderForm" class="com.example.checkout.OrderForm" />

<view-state id="enterOrder" view="checkout/enter"
            model="orderForm">
    <binder>
        <binding property="quantity" required="true" />
        <binding property="requestedDate"
                 converter="shortDate"
                 required="true" />
    </binder>

    <transition on="next" to="reviewOrder" />
</view-state>
```

The values `quantity` and `requestedDate` are submitted from the form as strings. The binder relies on the target types in `OrderForm` and configured converters to turn them into `Integer` and `Date`. The `converter="shortDate"` attribute illustrates selecting a named converter from Spring Web Flow's binding configuration; actual converter names and types must be verified against the active ConversionService and version. **The input date string format must match the converter configuration and locale**; never assume every system interprets `dd/MM/yyyy` by default.

The `<binder>` block also establishes an **allowlist of bindable properties** for this state. This is an important security benefit: clients cannot arbitrarily modify internal fields such as `approved`, `price`, `role`, or `paid` simply by adding request parameters if those fields are not allowed to bind.

### Processing Path of a Submission

```text
Request from form: quantity="3", requestedDate="25/12/2026"
         │
         ├─ Determine bindable fields on the view-state
         ├─ Convert strings to Java property types
         ├─ Assign valid values to the model
         ├─ Check required constraints, validation, and record error messages
         └─ Errors present? → remain on current view-state
                            → if valid, process transition "next"
```

The exact order of steps and error-recording mechanics depend on the Web Flow version's binding/validation configuration, but the practical principle is **only allow transitions to proceed once the form has been validated**. If `"abc"` fails to convert to `Integer`, the flow must not advance to `reviewOrder` as if it were a valid quantity.

## 5. Data Conversion and Formatting for Display

**Conversion** and **formatting** relate to two directions of data handling:

- **Parse:** converting a textual representation into a typed object, such as `"1.250,50"` into a `BigDecimal` under a locale using comma as the decimal separator.
- **Print/format:** converting a typed object into a display string matching the locale and UI conventions, such as `BigDecimal(1250.50)` into a currency string or a number with thousand separators.

A formatter can provide both parse and print directions in Spring Formatting, but **do not assume every Spring Binding converter is a bidirectional formatter**. Additionally, the view layer may format data via MVC tags, a template engine, or separate formatters; display formatting does not necessarily go through the exact same converter used in input mapping.

| Data | Sample input string | Recommended Java type | Notes |
| --- | --- | --- | --- |
| Identifier | `"42"` | `Long` | Verify existence and access permissions separately |
| Quantity | `"3"` | `Integer` | Still requires `> 0` check after parsing |
| Monetary amount | `"1.250,50"` | `BigDecimal` | Locale and separators can alter meaning |
| Delivery date | `"25/12/2026"` | `Date` or appropriate time type | Day/month convention and timezone must be aligned |
| Status | `"EXPRESS"` | `Enum` | Only allow valid values defined by the domain |
| Business code | `"CUS-009"` | `CustomerId` (custom) | Requires a dedicated converter to bind directly into a value object |

For example, `01/02/2026` can be interpreted as **February 1** or **January 2**; if the form and converter do not agree on locale/pattern, a successful parse can still yield wrong data. For currency, keep `BigDecimal` in the model and format only at the display boundary, avoiding storing money as strings with grouping separators.

For Java Time (`LocalDate`, `LocalDateTime`, `ZonedDateTime`), default support depends on the version and configuration. Do not assume converters handling `java.util.Date` apply directly to all `java.time` types.

## 6. Role in Web Flow Expressions

Web Flow uses expressions to **read data, invoke beans, evaluate conditions, and assign results**. Once data has been converted at input and binding boundaries, expressions operate on typed Java objects:

```xml
<evaluate expression="pricingService.calculateTotal(flowScope.orderForm)"
          result="flowScope.total" />

<decision-state id="checkQuantity">
    <if test="flowScope.orderForm.quantity > 0"
        then="reviewOrder" else="enterOrder" />
</decision-state>

<set name="flowScope.displayStage" value="'REVIEW'" />
```

Here:

1. `flowScope.orderForm.quantity` already has type `Integer` after binding; the `> 0` condition needs no manual `parseInt`.
2. `pricingService.calculateTotal(...)` returns a business value (for example `BigDecimal`), stored in `flowScope.total` via the `result` attribute.
3. The expression `value="'REVIEW'"` creates a string literal to store in scope.

**Key distinction:** Web Flow's ConversionService serves places where the framework needs to coerce a value to a target type (such as input and binding), whereas **SpEL** has its own expression evaluation system, method overload resolution, and type coercion mechanism. Therefore, registering a custom converter for forms **does not guarantee** that SpEL expressions can invoke every method accepting that business type. When passing a specific type to a service call, it is best to have the model already hold the proper type or convert explicitly at a clear boundary, and test both paths.

A common mistake is comparing a string to a number directly inside an expression, such as `quantityText > 10`. Do not rely on implicit coercion; bind to a numeric property first, validate the value, and then evaluate conditions against the typed object.

## 7. Combined Example of Input, Binding, and Cross-State Processing

The example below demonstrates how converted data moves across multiple states. The beans `catalogService`, `pricingService`, `orderAction`, the `OrderForm` class, and the views are components of the illustrative application:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="productId" type="java.lang.Long" required="true" />
    <var name="orderForm" class="com.example.checkout.OrderForm" />

    <on-start>
        <evaluate expression="catalogService.findById(flowScope.productId)"
                  result="flowScope.product" />
    </on-start>

    <view-state id="enterOrder" view="checkout/enter" model="orderForm">
        <binder>
            <binding property="quantity" required="true" />
            <binding property="requestedDate"
                     converter="shortDate" required="true" />
        </binder>
        <transition on="next" to="calculateTotal" />
    </view-state>

    <action-state id="calculateTotal">
        <evaluate expression="pricingService.calculateTotal(flowScope.orderForm)"
                  result="flowScope.total" />
        <transition on="success" to="reviewOrder" />
    </action-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="back" to="enterOrder" />
        <transition on="confirm" to="submitOrder" />
    </view-state>

    <action-state id="submitOrder">
        <evaluate expression="orderAction.submit(flowScope.productId,
                                                    flowScope.orderForm)" />
        <transition on="success" to="completed" />
        <transition on="invalid" to="enterOrder" />
        <transition on="failed" to="submitError" />
    </action-state>

    <view-state id="submitError" view="checkout/error">
        <transition on="retry" to="submitOrder" />
        <transition on="back" to="reviewOrder" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
</flow>
```

Reading the journey chronologically:

| Step | Role of conversion | Role of state/event/transition |
| --- | --- | --- |
| Open flow with `productId` | Converts ID string to `Long` | Input mapping supplies initial data to the flow |
| `enterOrder` | Binds `quantity` and `requestedDate` into `OrderForm` | User enters data, submits event `next` |
| `calculateTotal` | Service receives typed object; typed result is saved to scope | `action-state` runs automatically, follows `success` to next view |
| `reviewOrder` | View formats values for display | User chooses `back` or `confirm` |
| `submitOrder` | Calls service with `Long` and `OrderForm` | Business event decides whether to complete or return for edits |

**Illustrative contract:** `orderAction.submit(...)` is assumed to return events such as `success`, `invalid`, or `failed`; event names must match transitions. If an action throws an unhandled exception, Web Flow does not automatically convert it into a `failed` event. Also, order submission must enforce duplicate-submission protection on retries, such as an idempotency key in the service layer.

This example focuses on the data path; a production application still needs model validation configuration, product authorization checks, view templates, and appropriate system error handling.

## 8. Configuring a Dedicated ConversionService for Spring Web Flow

In XML configuration for Spring Web Flow 2.x projects, the integration point is typically `flow-builder-services`. For example:

```xml
<webflow:flow-builder-services id="flowBuilderServices"
    conversion-service="flowConversionService" />

<bean id="flowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService" />
```

This assumes the `webflow` namespace is declared and `flowBuilderServices` is referenced by the flow registry. This configuration illustrates connecting a **Spring Binding ConversionService** with the flow builder infrastructure; actual libraries and XML namespaces must match the running version. A Spring MVC conversion bean may coexist and must be configured separately.

To support a domain type like `CustomerId`, one approach is extending Spring Binding's ConversionService and registering a converter according to the project version's API:

```text
HTTP: customerId = "CUS-009"
          ↓
Custom converter String -> CustomerId
          ↓
CustomerId("CUS-009") in the flow model
          ↓
Service receives CustomerId, not a string to parse manually
```

A proper custom converter should have the following traits:

- **Clear source and target types:** e.g., `String → CustomerId`, accepting only supported ID formats.
- **Deterministic error rules:** empty strings, wrong prefixes, or invalid characters produce clear conversion errors; never silently manufacture a default ID.
- **No heavy business logic:** converters only construct value objects; customer lookups and authorization belong in services.
- **Reverse direction when display is needed:** if a view must render `CustomerId` back into a form, design the symmetric conversion direction or a corresponding formatter.
- **No arbitrary request dependency:** converters process identical input consistently, with locale/timezone explicitly defined whenever they affect conversion.

Because registration APIs and supported converters/formatters can vary across Web Flow versions, inspect the actual `DefaultConversionService` and converter interface signatures before writing an implementation class. **Do not copy a Spring Core `Converter<S,T>` example directly** into Spring Binding if the two APIs differ in your project.

## 9. Binding, Validation, and Error Messages

A well-structured flow distinguishes at least three error categories:

| Error type | Example | Where detected | Expected behavior |
| --- | --- | --- | --- |
| Missing input | Flow starts without required `productId` | Input mapping | Handle flow startup failure cleanly |
| Type conversion error | `quantity="three"` or wrong date pattern | Input mapping / binder | Do not assign ill-typed values; display message on form or appropriate error page |
| Validation error | `quantity=-3`, date in the past | View/model validator or service | Preserve entered data, prompt user to correct the value |
| Business error | Out of stock despite valid quantity | Service / `action-state` | Transition via business event, e.g., back to item selection screen |

When a field fails type conversion, the binding framework normally provides error details to the view's messaging mechanism. The view should display the field name, entered value, and a friendly message (e.g., “Quantity must be an integer”) instead of exposing Java class names or stack traces. Messages should also match the user's language and remain consistent across re-renders.

Do not “fix” conversion errors by silently defaulting `"abc"` to `0`: a substituted value can slip past several steps and cause unintended consequences in an `action-state`. If defaults are needed, define transparent business rules and clearly distinguish **not provided** from **invalid input**.

## 10. Scope, Flow Lifecycle, and Preserving Data Types

Web Flow states share data across lifecycle-bound scopes:

| Scope | Conversion-related usage | Caveat |
| --- | --- | --- |
| `requestScope` | Temporary values within a single request processing cycle | Do not rely on it to store results across requests |
| `viewScope` | Data specific to an active `view-state` | May no longer exist after leaving and returning to the view |
| `flowScope` | Bound models, converted IDs, totals, cross-step data | Consider size and flow serialization/restoration |
| `flashScope` | Short-lived messages or data for the next display step | Not a long-term business data store |
| `conversationScope` | Shared information across a conversation and related subflows | Avoid storing sensitive or unnecessarily large data |

In the example, `flowScope.productId` has type `Long` and `flowScope.orderForm.quantity` has type `Integer`; there is no need to cast them back to strings when transitioning between states. Each time a form renders, data is **formatted for display**; upon submission, data is **parsed/re-bound** as configured. These are two directions of UI communication, not a reason for the model to store strings.

Whether a flow can be restored between requests depends on how `FlowExecutionRepository` stores executions; data placed in the flow must conform to the configured persistence/restoration mechanism. If using custom types, also verify serialization or state-storage requirements of the repository.

## 11. Testing Conversion and Formatting in Flows

You should test **individual converters** and **flow integration**. Unit-testing `Long.parseLong("42")` alone is not enough to prove Web Flow is using the configured service.

### Minimum Cases to Cover

| Test case | Expectation |
| --- | --- |
| Input `productId="42"` | Flow starts, ID is converted to `Long` |
| Input `productId="xyz"` | Clear input error, service is not called with an arbitrary ID |
| Missing required `productId` | System reports a valid error along the startup path |
| Form `quantity="3"` | `Integer` property receives value 3 |
| Form `quantity="abc"` | Binding error, entry state remains active so user can edit |
| Form `quantity="-3"` | Type conversion may succeed, but validation rejects it |
| Date matching locale/pattern | Parses to expected date value; reverse formatting yields matching string |
| Invalid date such as `31/02/2026` | Reports error, does not roll over into another unexpected date |
| Different locale or decimal separator | Result matches conventions; ambiguous input is handled explicitly |
| Valid/invalid custom `CustomerId` | Converts properly or reports error; flow does not rely on manual parsing |
| Back button from `reviewOrder` | Typed model data remains intact in scope |
| Re-submitting request or retry | Does not lose data; order submission business action is not executed twice |

When using Spring Web Flow Test support, you can mock the external context, pass an input map on flow startup, submit request parameters at a `view-state`, and assert both the active state and binding messages. Tests should also run against the **actual ConversionService bean used by the application**. For locales, set an explicit locale per test case so developer machines and CI do not interpret dates or numbers differently.

### Common Design Pitfalls

1. **Manual parsing in controllers or actions:** calling `Integer.parseInt` in many places with inconsistent error handling. Let input mapping and the binder handle type conversion at the data boundary.
2. **Confusing Spring Core with Spring Binding ConversionService:** beans registered for MVC do not automatically apply to Web Flow. Verify the exact interface and integration point.
3. **Putting database queries inside converters:** causes performance issues and mixes formatting conversion with business logic. Keep converters lightweight and keep query logic in services.
4. **Treating successful parsing as validity:** negative quantities, expired dates, or unauthorized IDs must still go through validation and business checks.
5. **Inconsistent locale/timezone:** dates and monetary values can be interpreted differently across machines and browsers. Configure input and display conventions explicitly.
6. **Binding all properties of a domain entity:** can let clients alter disallowed fields. Declare a bindable field allowlist or use a dedicated form model.
7. **Assuming all expressions automatically use registered converters:** SpEL and Web Flow binding have different type conversion mechanisms. Test expression segments requiring coercion separately.
8. **Storing formatted values in flowScope as business data:** easily loses precision or causes errors when parsing back. Store typed objects and format only on display.

## 12. Guidelines for Practice

When designing conversion for Spring Web Flow, start from the **data type contract** of each input (`<input>`), each property in the form model (`<binder>`), and each service call (`<evaluate>`). Configure converters at the exact boundaries where conversion is needed, clearly specify locale/pattern for formatting, run validation after conversion, and handle errors before transitioning to the next step.

This allows Web Flow to store and pass **properly typed data across multiple states**, while the flow XML clearly expresses events, transitions, and recovery paths when users enter invalid data or the system encounters errors. Spring MVC handles HTTP intake and rendering, services handle business logic, and ConversionService bridges external data representations and the Java models used by the flow.
