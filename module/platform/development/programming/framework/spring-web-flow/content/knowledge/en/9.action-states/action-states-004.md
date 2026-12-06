# Converting Results with result-type in Action-state

In **Spring Web Flow** (`SPRING_WEB_FLOW`), an `action-state` is used to run logic, evaluate a result, and transition to the next state. A service's return value may have a different type from what later steps expect to use. For example, a legacy shipping fee service returns amounts in cents as an `Integer`, whereas the flow wants to store it as a `Long` for consistency with downstream services.

The **`result-type`** attribute on the **`<evaluate>`** element lets you declare **the expected type of the expression result when assigning it to a target**. This feature is especially useful when combining action-states, variables in `flowScope` or `viewScope`, a conversion service, and multi-step validation flows.

This lesson in the **Action-state** chapter covers the syntax, execution sequence, XML/Java examples, the distinction between assigned results and navigation events, and how to diagnose type conversion errors. The examples follow Spring Web Flow 2.x configuration style; real applications should verify the exact syntax and converters of the library version in use.

## 1. The problem: service return type and stored data type may differ

Suppose the user has entered a shipping address, and Web Flow transitions to the `calculateShipping` state. That state invokes a fee calculation service:

```java
public Integer estimateFeeCents(CheckoutDraft draft) {
    // Simplified example; in production calculate the fee from validated data.
    return 12500;
}
```

The service returns an `Integer` object with value `12500`. Meanwhile, the confirmation screen or a downstream service expects a `Long`.

If you only assign:

```xml
<evaluate expression="shippingPricingService.estimateFeeCents(flowScope.draft)"
          result="flowScope.feeInCents" />
```

then the stored value's type may remain the returned type (`Integer`), depending on the target expression and assignment mechanism. When another action reads the variable expecting a `Long` without type checking, an error can occur.

To instruct Web Flow to convert the result to `Long` before assigning it, declare:

```xml
<evaluate expression="shippingPricingService.estimateFeeCents(flowScope.draft)"
          result="flowScope.feeInCents"
          result-type="java.lang.Long" />
```

Meaning of the three attributes:

| Attribute | Question answered | In this example |
| --- | --- | --- |
| `expression` | **Where** is the value computed or obtained from? | Calling `shippingPricingService.estimateFeeCents(...)` |
| `result` | **Where** is the result assigned? | Variable `flowScope.feeInCents` |
| `result-type` | **What type** should the result be treated as/converted to on assignment? | `java.lang.Long` |

**`result-type` specifies a Java type, not a target state name or event.** The value `java.lang.Long` is a fully qualified class name, not the string `"12500"` and not the navigation value `"success"`.

## 2. Where result-type is placed in flow XML

`result-type` is an attribute **of `<evaluate>`**, used alongside `result` when storing a return value. It is not an attribute on `<action-state>` or `<transition>`.

```xml
<action-state id="calculateShipping">
    <evaluate
        expression="shippingPricingService.estimateFeeCents(flowScope.draft)"
        result="flowScope.feeInCents"
        result-type="java.lang.Long" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

You can read it top to bottom:

1. Upon entering `calculateShipping`, Web Flow executes the `<evaluate>` action.
2. The expression calls the service registered in the Spring context and obtains the result.
3. With `result-type="java.lang.Long"`, the engine attempts to convert the result to the expected type via the configured conversion mechanism.
4. The converted value is assigned to `flowScope.feeInCents`.
5. `action-state` receives the **outcome event** emitted by the action and selects the matching `transition`.

Step 5 must be clearly distinguished from step 3. **The type of the value saved to scope** and **the event used to select a transition** are two separate concepts. `result-type` neither creates a `success` event on its own nor automatically triggers an `error` branch if conversion fails.

In common usage, an evaluate action returning a numeric value and completing normally can produce a `success` outcome; how outcomes are mapped depends on the result type and the result-event factory used by Web Flow. When a service returns `boolean`, `String`, or `Event`, check the action's event-creation rules to determine the exact transition ID. Never assume every return value produces `success`.

## 3. Complete example: calculating shipping fees and converting Integer to Long

Suppose a checkout flow has three steps: enter address → calculate shipping → review order.

### 3.1. JavaBean receiving form data

```java
package com.example.checkout;

public class CheckoutDraft {
    private String destination;

    public CheckoutDraft() {
    }

    public String getDestination() {
        return destination;
    }

    public void setDestination(String destination) {
        this.destination = destination;
    }
}
```

### 3.2. Fee calculation service

```java
package com.example.checkout;

import org.springframework.stereotype.Service;

@Service("shippingPricingService")
public class ShippingPricingService {

    public Integer estimateFeeCents(CheckoutDraft draft) {
        if (draft == null || draft.getDestination() == null
                || draft.getDestination().isBlank()) {
            throw new IllegalArgumentException(
                    "Destination address is required to calculate shipping");
        }

        // Illustrative value; a real system calculates this on the backend.
        return 12500;
    }
}
```

`@Service("shippingPricingService")` registers the bean name matching the name in the expression. The application must have Spring component scanning enabled or declare the bean equivalently. This example uses `String.isBlank()`, which requires a JDK supporting that API; older Java projects can use an appropriate `trim().isEmpty()` check.

### 3.3. Flow XML definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd"
      start-state="enterAddress">

    <var name="draft" class="com.example.checkout.CheckoutDraft" />

    <view-state id="enterAddress"
                view="checkout/address"
                model="draft">
        <binder>
            <binding property="destination" required="true" />
        </binder>
        <transition on="continue" to="calculateShipping" />
    </view-state>

    <action-state id="calculateShipping">
        <evaluate
            expression="shippingPricingService.estimateFeeCents(flowScope.draft)"
            result="flowScope.feeInCents"
            result-type="java.lang.Long" />

        <transition on="success" to="reviewOrder" />
    </action-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="back" to="enterAddress" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

This is a structural example to illustrate binding and type conversion. To run end-to-end, an application also needs `FlowDefinitionRegistry`, `FlowExecutor`, Spring MVC integration, and the corresponding views configured.

### 3.4. Data flow across states

```mermaid
flowchart LR
    A["enterAddress: enter destination"] -->|continue| B["calculateShipping"]
    B --> C["Service returns Integer: 12500"]
    C --> D["result-type: java.lang.Long"]
    D --> E["flowScope.feeInCents = Long(12500)"]
    E -->|outcome success| F["reviewOrder"]
    F -->|confirm| G["completed"]
```

An important check: after transitioning to `reviewOrder`, server-side code should read `flowScope.feeInCents` with type `Long` and value `12500L`. The review screen only displays the server-computed value; never let the client submit a new fee amount to overwrite this variable.

**Note on conversion:** Converting `Integer → Long` is an example with two common numeric types. Your project must still verify the conversion service actually configured for Web Flow. If the conversion is unsupported or overridden by a custom configuration, the action may fail instead of automatically storing a `Long`.

## 4. Distinguishing action-state outputs

Inside an action-state, the word "result" can refer to several things. Name them accurately to avoid design mistakes.

| Kind | Example | Purpose |
| --- | --- | --- |
| **Expression value** | `Integer(12500)` returned by the service | Data to compute with, assign to scope, or evaluate |
| **Expected result type** | `java.lang.Long` | `result-type` used to convert/type-check on assignment |
| **Storage target** | `flowScope.feeInCents` | Where subsequent states read the data |
| **Outcome event** | `success`, `yes`, `no`, or an action-produced ID | Selects `<transition on="...">` |
| **Target state** | `reviewOrder` | Where the flow navigates if the matching transition fires |

Having a Java result of `Long` does not mean the transition must say `on="Long"`; nor does it mean the event is `12500`. `<transition>` reacts to an **event ID**, while `result-type` specifies **the stored value's type**.

For example, an expression returning `boolean` can be interpreted as a `yes` or `no` outcome in standard Web Flow configurations:

```xml
<action-state id="checkAvailability">
    <evaluate expression="bookingService.hasCapacity(flowScope.request)" />
    <transition on="yes" to="continueBooking" />
    <transition on="no" to="chooseAnotherDate" />
</action-state>
```

Here there is no `result` because the action only checks a condition for routing. Adding `result-type="java.lang.Boolean"` does not replace the `yes/no` transitions or the responsibility of ensuring the service returns a valid outcome.

If the business logic needs both saving a value and complex routing, split the calculation into one action and transition to a `decision-state` or another action to pick the branch. Keeping one purpose per step makes logs and tests clearer.

## 5. When is result-type needed, and when is it not?

`result-type` is particularly helpful in these situations:

- A service or adapter returns a numeric type different from the variable or downstream service contract—for instance `Integer` when `Long` is expected.
- An external integration returns a string or generic type, whereas the flow requires a strongly typed target.
- The target expression has no strongly typed property from which to infer the type, such as assigning into a `flowScope` entry that could hold multiple object kinds.
- Subsequent steps require a specific type and you want the conversion rule visible directly in the flow XML.

Conversely, if the service already returns `Long` and the target contract is also `Long`, `result-type="java.lang.Long"` may be unnecessary. Prefer **designing service APIs with the right return types upfront**; use `result-type` when it represents an intentional type conversion rule at the flow boundary.

Example **without conversion needed**:

```xml
<evaluate expression="orderService.loadOrder(flowScope.orderId)"
          result="flowScope.order" />
```

If `loadOrder` returns an `OrderSummary` that already has the right type, you usually just store the result. Do not use `result-type` to paper over ambiguous service APIs or force conversion of completely incompatible objects.

## 6. The conversion service performs the conversion

`result-type` is a **type requirement**, not conversion code itself. Web Flow needs a conversion mechanism that knows how to turn the returned value into the target type.

Typical cases:

| Return value | Target type | Watch out for |
| --- | --- | --- |
| `Integer(12500)` | `java.lang.Long` | Numeric conversion, preserving exact value if supported |
| `"42"` | `java.lang.Integer` | String must be valid numeric format; converter must be configured |
| `"2026-12-01"` | `java.time.LocalDate` | Needs a compatible date converter/formatter and matching format |
| `"EXPRESS"` | `com.example.ShippingMethod` | Enum/converter must recognize the matching constant |
| `Map` or JSON string | `com.example.OrderSummary` | Cannot implicitly turn Map/JSON into a DTO without a mapper/converter |
| `null` | `java.lang.Long` | Target type does not auto-create a default value or replace validation |

In Spring Web Flow, the binding/conversion system can be customized through **flow builder services** and the conversion service provided by your Web Flow version. A converter registered in Spring MVC does not necessarily become active for every Web Flow expression automatically; verify how the two layers are wired together.

When introducing custom types, proceed step by step:

1. Identify the actual runtime Java type of the returned object.
2. Choose the target type expected by the states and services that will consume it.
3. Verify that an appropriate converter is registered in the flow's conversion service.
4. If a custom converter is needed, register it using the API/configuration style supported by your Web Flow version.
5. Test both valid and invalid values, especially when converting strings, enums, dates, numbers, or identifiers.

Do not assume `result-type` automatically supports arbitrary transformations. It is not a general-purpose JSON deserializer, does not resolve database entities on its own, and does not replace authorization rules.

## 7. Example: converting String to a numeric type

A legacy API might return a processing fee as a `String`:

```java
public String feeInCentsText() {
    return "12500";
}
```

If you want to store the value as a number, you can use `result-type` at evaluation time:

```xml
<on-entry>
    <evaluate expression="legacyFeeService.feeInCentsText()"
              result="flowScope.feeInCents"
              result-type="java.lang.Long" />
</on-entry>
```

`<on-entry>` must be placed inside a valid state that supports entry actions. This example only illustrates conversion and value storage; it does not define a complete flow.

Things to check:

- Is `"12500"` a valid numeric string for the active converter?
- If the service returns `"12,500"` or `"12.500"`, does the parser respect locale-specific separators?
- If the service returns `null` or a blank string, how should business rules handle it?
- If the service returns a number outside `Long` range, where is the error reported and is it hidden?
- If using `<evaluate>` inside an `action-state`, is the outcome event chosen properly for the **original return type**?

That last question is especially critical when a service returns `String`: under certain outcome factories, a string return value can also serve as an **event ID**. Converting the stored data to `Long` must not be assumed to turn the outcome into `success`. Check the actual emitted event or separate type conversion from routing actions.

## 8. Storing results in flowScope, viewScope, and object properties

`result` is an expression indicating where to assign the value. Choosing the scope depends on the value's lifespan:

| Target | Example | Suitable for |
| --- | --- | --- |
| `flowScope` | `result="flowScope.feeInCents"` | Data needed across multiple states in the same execution |
| `viewScope` | `result="viewScope.previewTotal"` | Data scoped to the current view-state |
| Object property | `result="flowScope.draft.estimatedFee"` | Updating a property when the object exists and has a matching setter |
| `requestScope` | `result="requestScope.traceValue"` | Values needed only within the current request |

When running inside an **`action-state`**, `flowScope` is usually appropriate if the next `view-state` needs the result. `viewScope` belongs to a view-state's lifecycle; storing data into `viewScope` inside an `action-state` and transitioning elsewhere is not a reliable way to keep data across steps.

With a JavaBean property target:

```java
package com.example.checkout;

public class CheckoutDraft {
    private Long estimatedFee;

    public Long getEstimatedFee() {
        return estimatedFee;
    }

    public void setEstimatedFee(Long estimatedFee) {
        this.estimatedFee = estimatedFee;
    }
}
```

```xml
<evaluate
    expression="shippingPricingService.estimateFeeCents(flowScope.draft)"
    result="flowScope.draft.estimatedFee"
    result-type="java.lang.Long" />
```

In this case, the `Long` type is already determined by the property and setter, so `result-type` may simply document intent or assist expression conversion. If `draft` is `null`, the property is not writable, or the setter is missing, assignment can fail even when `result-type` is right.

**Do not use result-type to change scope.** It controls the type of the result; lifecycle is still governed by `flowScope`, `viewScope`, `requestScope`, or another scope.

## 9. Common errors and reading logs

| Symptom | Likely cause to check | How to verify |
| --- | --- | --- |
| Result saved as `Integer` instead of `Long` | Missing `result-type` or expected converter not invoked | Check return type, expression, conversion service, and runtime variable type |
| Unable to convert `String` to number | Malformed string or unsupported converter | Capture non-sensitive test input, source/target types, and root cause |
| `ClassNotFoundException` on `result-type` | Wrong class name or missing dependency/classloader | Verify fully qualified class name and runtime classpath |
| Unable to assign `result` | Target scope/model/property missing or not writable | Check scope name, bean/getter/setter, and when the action executes |
| No matching transition | Outcome event differs from expected `on` | Log actual event ID, check returned object type and result-event factory |
| Action-state does not go to `error` branch | Conversion throws exception without producing an `error` event | Read `Caused by` chain and exception handling config |
| Fee in `flowScope` changes on form submit | Form/model permits binding business properties from client | Separate input DTO, restrict binder, recalculate on server |

A stack trace may start with an expression evaluation error or action execution error before revealing the underlying conversion cause. Follow the deepest `Caused by` chain, noting the flow ID, state ID, expression name, and source/target type pair.

You can enable appropriate diagnostic logging in a Spring Boot application:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

Verbosity depends on the library version and logging configuration. Do not log personal data or sensitive forms/URLs solely to debug conversion.

### Exceptions do not automatically become an error event

If a converter throws an exception before assigning `result`, there is no guarantee Web Flow will automatically follow `<transition on="error">`. A standard `error` branch is only selected when **the action emits an event with that ID**; exceptions must be handled via a dedicated mechanism or caught by the service/action to return a suitable business outcome.

For failures connecting to a fee-calculation system, distinguish:

- **Cannot calculate fee due to infrastructure failure:** log safely, handle/retry per policy, and display a notification.
- **No valid shipping option available:** may be a normal business outcome leading to choosing another address.
- **Cannot convert data type:** fix the converter or API contract; never silently treat an invalid string as a `0` fee.

## 10. Avoid confusing result-type with data binding and validation

Although all involve **type conversion**, they happen in different contexts:

| Mechanism | Source and timing | Target | Example |
| --- | --- | --- | --- |
| **Form binding** | HTTP parameters when user submits a view-state | Form model property | `packageCount=2` → `Integer packageCount` |
| **Flow input** | Input map when launching a flow | Variable declared via `<input>` | `orderId` → `Long` |
| **`<evaluate result-type>`** | Java value returned by expression/service | Variable/property named by `result` | `Integer(12500)` → `Long` in `flowScope` |
| **Validation** | Inspecting bound/converted data | Validation results and error messages | `packageCount > 0`, `fee >= 0` |

`result-type` does not rename input fields, allow extra properties to be bound, or automatically trigger Bean Validation. Its purpose is **the data type of the assigned expression result**.

For example, if the service returns `-100` and `result-type="java.lang.Long"` converts it to `-100L`, conversion will still succeed. A "fee cannot be negative" rule must be enforced via separate validation or business policy.

For monetary amounts, standardize on a single representation such as **smallest currency unit as `Long`** or **`BigDecimal` with explicit scale/rounding rules**. Avoid converting through `Double` and using that result directly for payments, as floating-point representation errors can occur.

## 11. Testing conversion and navigation layer by layer

A thorough test checks both **the assigned data** and **the state after the action-state**, because a successful transition alone does not prove the stored type is right.

| Scenario | Service return | Required target type | What to verify |
| --- | --- | --- | --- |
| Valid data | `Integer(12500)` | `Long` | `flowScope.feeInCents` has type `Long`, value `12500L` |
| Zero | `Integer(0)` | `Long` | Conversion succeeds; business policy decides acceptance |
| Negative number | `Integer(-1)` | `Long` | Conversion may succeed; validation/policy flags invalid data |
| Valid string | `"12500"` | `Long` | Converter is configured and value is correct |
| Invalid string | `"unknown"` | `Long` | Conversion error is handled; does not advance to order confirmation |
| Null result | `null` | `Long` | Application applies explicit null-handling rules |
| Invalid target | `Integer(12500)` | `flowScope.missingBean.amount` | Target assignment error occurs; not confused with conversion error |
| Special outcome value | Boolean/String/Event | Per configuration | Transition takes the right branch for the actual event |

With Web Flow, you can use version-appropriate flow execution test base classes (`AbstractXmlFlowExecutionTests` is an example in Spring Web Flow 2.x), stub/mock the needed services, and fire events to verify states. For scoped data, assert the **object type**, not only its `toString()` output.

Pseudocode illustrating the assertions required:

```java
// Pseudocode: accessing flowScope depends on your framework version's test API.
Object fee = flowScope.get("feeInCents");

assert fee instanceof Long;
assert fee.equals(12500L);
assert currentStateId.equals("reviewOrder");
```

The pseudocode above states the conditions to verify, not a standalone runnable test. Real tests require a flow definition, service stubs, events, and scope access using your test API.

### Multi-step journey testing

After the user submits the address form:

1. Verify the binder places valid data into `flowScope.draft`.
2. Verify the flow enters `calculateShipping` exactly once as designed.
3. Verify the service is called with the populated object.
4. Verify `result-type` converts the value to the target type and assigns `flowScope.feeInCents`.
5. Verify the transition to `reviewOrder` and that the view displays the expected fee.
6. Test resubmitting events, pressing Back, and opening multiple tabs to confirm fee logic and data are never mixed across executions.
7. For order creation/payment operations, enforce backend idempotency policies; Web Flow and `result-type` do not prevent duplicate processing on their own.

## 12. Checklist before using result-type in production

- [ ] Identified the **actual** Java type returned by the expression.
- [ ] Chosen a target Java type that makes business sense and matches downstream APIs.
- [ ] `result` points to an existing, writable scope/property.
- [ ] `result-type` uses the exact class name loadable at runtime.
- [ ] Spring Web Flow's conversion service supports source → target conversion.
- [ ] Tested valid inputs, invalid inputs, `null`, and boundary values.
- [ ] Verified the actual event ID produced by the evaluate action and the matching `transition`s.
- [ ] Configured dedicated exception handling for converter/infrastructure errors without relying on an auto-generated `error` event.
- [ ] Avoided treating conversion as business validation or authorization.
- [ ] Data needed across multiple states is placed in a scope with an appropriate lifecycle.

## 13. Practice exercise: why isn't the result the expected type?

Suppose a Web Flow calls a legacy API to retrieve the allowed number of confirmation attempts:

```java
public Integer allowedAttempts() {
    return 3;
}
```

Current flow:

```xml
<action-state id="loadAttempts">
    <evaluate expression="attemptService.allowedAttempts()"
              result="flowScope.allowedAttempts" />
    <transition on="success" to="confirm" />
</action-state>
```

A new downstream service expects a `Long`. When retrieving the value from scope and casting it to `Long`, the application throws a `ClassCastException`.

**Questions:**

1. Why is the result an `Integer` even though the numeric value `3` is valid?
2. Which attribute should be added to `<evaluate>`, and what target type is appropriate?
3. What should you check in the conversion service before trusting that the value gets converted?
4. If the action returns a string instead of a number, can you assume the `success` transition will always run?
5. After fixing it, what should the flow test assert?

**Suggested solution:**

Add an explicit target type:

```xml
<action-state id="loadAttempts">
    <evaluate expression="attemptService.allowedAttempts()"
              result="flowScope.allowedAttempts"
              result-type="java.lang.Long" />
    <transition on="success" to="confirm" />
</action-state>
```

Reason: without `result-type`, the assigned value can retain the type returned by the service (`Integer`). Verify that Web Flow's converter supports `Integer → Long` and check how the evaluate action produces an outcome for that return value. With String/Boolean/Event returns, never assume the event is always `success`. Tests must assert **both the `Long` type, value `3L`, and state `confirm`**, as well as a converter error case to ensure no false confirmation step occurs.

**Key takeaway:** In an `action-state`, `<evaluate result-type="...">` defines **the type of the result assigned** to a variable or property, while `transition` reacts to the action's **outcome event**. Keeping these two mechanisms distinct preserves data accuracy as a multi-step flow executes services/actions, transitions states, binds forms, and continues across HTTP requests.
