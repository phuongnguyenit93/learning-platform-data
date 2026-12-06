# Declaring inputs by name, type, and requiredness

## 1. Why must a flow declare an input contract?

In **Spring Web Flow**, a multi-step journey can start from an in-app link, a `FlowExecutor` call, or a parent flow's `subflow-state`. Regardless of how it starts, the flow needs to know what data is supplied on launch, the expected data types, and which values cannot be missing.

For example, a `checkout` flow must receive `orderId` to load an order; an `inviteMember` flow needs `teamId` and may also receive `campaign` to track traffic sources. Instead of having each state read HTTP parameters directly, the flow declares its contract right in the XML definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="orderId" type="long" required="true" />
    <input name="campaign" type="java.lang.String" required="false" />

    <on-start>
        <evaluate expression="orderService.loadForCheckout(orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="reviewOrder" model="order">
        <transition on="confirm" to="confirmed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="confirmed" />
    <end-state id="cancelled" />
</flow>
```

Here:

- `orderId` is a **required** input, converted to `long` before being used in `on-start`.
- `campaign` is an **optional** input; the flow can still launch when this value is absent.
- `orderService.loadForCheckout(orderId)` is a business operation using the mapped input. The service must still verify that the order exists and that the user has permission to access it.
- `reviewOrder` and its transitions handle subsequent navigation; they are not responsible for re-declaring `orderId`.

This is **input mapping when the flow starts**, which differs from binding form fields to a model when the user clicks Submit on a `view-state`. Both mechanisms can appear in the same flow, but they operate at different times and for different purposes.

## 2. Syntax and meaning of each attribute

In a flow definition, place `<input />` elements directly under `<flow>`, at the same level as `<on-start>` and the states. A full example with all four attributes (attributes other than `name` can be omitted when not needed):

```xml
<input name="orderId"
       type="long"
       required="true"
       value="flowScope.orderId" />
```

| Attribute | Function | Example | When omitted |
|---|---|---|---|
| `name` | Input name read from the flow's input attribute map | `name="orderId"` | Input name must be specified |
| `type` | Expected Java type; the engine attempts conversion if the source has a different type | `type="long"`, `type="java.lang.String"` | Uses type information inferred from the target, if available |
| `required` | Requires the source value not to be `null` or empty | `required="true"` | Defaults to `false` |
| `value` | **Target** expression where the mapped value is written | `value="flowScope.checkoutId"` | Defaults to writing into `flowScope` under `name` |

**Specifying `name` does not mean the value is guaranteed to be present.** Declaring `<input name="orderId" />` describes an input named `orderId`, but does not require the caller to send it. To fail when missing, explicitly write `required="true"`.

Similarly, `type="long"` only controls typing and conversion; it does not guarantee that the value is a valid order ID, belongs to the current user, or lies within an allowed range. Business checks must be performed separately.

### 2.1. Minimal declaration with `name` only

```xml
<input name="hotelId" />
```

Suppose the engine receives the input map `{"hotelId": "42"}`. The value will be placed in `flowScope.hotelId` and can be referenced by the expression `hotelId` inside the flow. Because there is no `type`, do not assume the value is an integer: if the source supplies a string, the flow may keep it as a string.

### 2.2. Including `type` to declare the expected type

```xml
<input name="hotelId" type="long" required="true" />
```

If the caller passes the string `"42"`, Web Flow attempts to convert it to `long` using the active type conversion configuration. The valid result can be passed into an action:

```xml
<on-start>
    <evaluate expression="hotelService.loadHotel(hotelId)"
              result="flowScope.hotel" />
</on-start>
```

Common types include `long`, `int`, `boolean`, or fully qualified class names like `java.lang.Long` and `java.lang.String`. For enums or custom domain types, make sure a matching converter is registered; do not assume any HTTP string can automatically be mapped to an arbitrary object.

### 2.3. Including `required` to enforce presence

```xml
<input name="accountId" type="long" required="true" />
<input name="returnTo" type="java.lang.String" required="false" />
```

When `accountId` is not supplied or has an empty value, **input mapping fails**, typically reported via `FlowInputMappingException`. Flow startup stops before any state logic runs. When `returnTo` is absent, the requiredness check does not block the flow; however, code using `returnTo` must still handle the case where no value is present.

`required` checks the source during mapping, not as a general validation suite. Rules such as `accountId > 0`, a valid email domain, or membership in an allowed set are not solved solely by `required="true"`.

### 2.4. Including `value` to change the storage target

```xml
<input name="orderId"
       type="long"
       value="flowScope.checkoutOrderId"
       required="true" />
```

The caller still sends the input under **key `orderId`**, but after mapping the value is written to **`flowScope.checkoutOrderId`**. The flow can reference it as `checkoutOrderId` or `flowScope.checkoutOrderId`.

`value` is a **target expression receiving the value**, not a default value and not a source expression for reading an HTTP parameter. When you just want to store it under the same name, `<input name="orderId" />` is shorter and easier to read.

If `value` writes to an object property, such as `flowScope.criteria.hotelId`, the `criteria` object must already exist and expose the matching property at mapping time. When the target has a known type, Web Flow can use that type for conversion even if `type` is not specified explicitly.

## 3. What steps does an input go through before a flow starts?

```mermaid
flowchart TD
    A["Caller: HTTP request / FlowExecutor / parent flow"] --> B["Input map: name → value pairs"]
    B --> C["Read the flow's input declarations"]
    C --> D{"Any required input missing/empty?"}
    D -- "Yes" --> E["Input mapping error"]
    D -- "No" --> F["Map and convert type if needed"]
    F --> G{"Type conversion / target write succeeded?"}
    G -- "No" --> E
    G -- "Yes" --> H["flowScope / value target"]
    H --> I["on-start and start state"]
```

Core steps:

1. **The caller builds the input map.** With `FlowExecutor.launchExecution`, the map is a Java argument passed in; with MVC, `FlowHandlerAdapter` can build the map from request parameters; with a subflow, the parent flow uses `<input>` inside `<subflow-state>` to pass data.
2. **Web Flow reads the target flow's contract.** Keys in the input map must match a declared `name` in order to be mapped into the corresponding variable.
3. **Web Flow checks requiredness and converts types.** Wrong-type inputs or `required` violations can trigger a mapping error.
4. **Values are stored at the target.** By default this is `flowScope.<name>`, while `value` lets you specify another target expression.
5. **The flow runs `on-start` and enters the start state.** Actions can use the mapped inputs for business logic.

Concrete example:

```text
Input map arriving at checkout:
    orderId = "42"
    campaign = "spring-sale"

Flow declarations:
    <input name="orderId" type="long" required="true" />
    <input name="campaign" type="java.lang.String" />

After mapping:
    flowScope.orderId  → 42 (numeric type)
    flowScope.campaign → "spring-sale" (string)

on-start:
    orderService.loadForCheckout(orderId)
```

Do not re-read `requestParameters.orderId` on subsequent requests and treat it as the startup input. A flow execution can live across many form submissions, and subsequent request URLs do not need to repeat startup parameters. `flowScope` is the right place to retain data across the flow session lifecycle.

## 4. Input sources when launching from Spring MVC

### 4.1. URL parameters at flow entry

A link can lead into a flow:

```text
GET /checkout?orderId=42&campaign=spring-sale
```

In a typical Spring MVC Servlet integration of Web Flow 2.5, `FlowHandlerAdapter` supplies request parameters as execution input by default when `FlowHandler` does not provide a custom map. Thus `orderId=42` can be fed into `<input name="orderId" type="long" required="true" />` and converted. The `/checkout` path is only illustrative; the actual flow ID is determined by `FlowHandlerMapping`, the registry, and the application's URL mappings.

**Do not equate HTTP parameter names with controller Java variables.** What matters is the **key in the input map** that the adapter passes to the flow. In an application with a custom `FlowHandler`, the map can be filtered, renamed, or populated from server-side data; you cannot infer the input map from the URL alone.

### 4.2. Restricting and normalizing inputs with `FlowHandler`

When you want to pass only an allowed subset of data, you can override `createExecutionInputMap` in `AbstractFlowHandler`. Example for the 2.5.x branch (Servlet `javax.servlet`):

```java
package com.example.checkout.web;

import javax.servlet.http.HttpServletRequest;

import org.springframework.binding.collection.LocalAttributeMap;
import org.springframework.binding.collection.MutableAttributeMap;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public final class CheckoutFlowHandler extends AbstractFlowHandler {

    @Override
    public MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request) {

        MutableAttributeMap<Object> input = new LocalAttributeMap<>();

        String orderId = request.getParameter("orderId");
        if (orderId != null) {
            input.put("orderId", orderId); // Web Flow converts to long
        }

        String campaign = request.getParameter("campaign");
        if (campaign != null) {
            input.put("campaign", campaign);
        }
        return input;
    }
}
```

The snippet above is an example of building an input map and must be registered as the `FlowHandler` for the `checkout` flow according to the application's MVC configuration. It does not by itself replace all `FlowHandlerMapping`/`FlowHandlerAdapter` setup. If `orderId` is absent, the handler omits the key; `required="true"` in XML takes care of detecting the missing input. When `"abc"` is passed, the handler still places the string into the map, and conversion to `long` fails during input mapping.

In systems using a different Servlet/Jakarta version, replace the `javax.servlet` package to match your actual dependency; XML syntax examples must likewise match the Spring Web Flow version used by your project.

### 4.3. Launching directly via `FlowExecutor`

The `FlowExecutor` API provides the operation:

```java
FlowExecutionResult launchExecution(
        String flowId,
        MutableAttributeMap<?> input,
        ExternalContext context);
```

Code example from a caller that already has a `flowExecutor` and an appropriate `externalContext`:

```java
MutableAttributeMap<Object> input = new LocalAttributeMap<>();
input.put("orderId", 42L);
input.put("campaign", "partner");

FlowExecutionResult result =
        flowExecutor.launchExecution("checkout", input, externalContext);
```

Unlike an HTTP query string, the input can already be properly typed Java objects from the start, avoiding unnecessary parsing. Even so, having the right type does not replace authentication and order ownership checks.

## 5. Passing inputs between parent flow and subflow

**Declaring the target flow's inputs** and **passing inputs from the parent flow** are two separate places. Suppose a parent flow `checkout` calls a subflow `payment`.

### 5.1. Parent flow supplies the input

In the parent flow:

```xml
<subflow-state id="takePayment" subflow="payment">
    <input name="orderId" value="flowScope.order.id" />
    <input name="currency" value="'VND'" />

    <transition on="paid" to="complete" />
    <transition on="declined" to="reviewOrder" />
</subflow-state>
```

Inside **`<subflow-state>`**, `value` is a **source** expression evaluated in the parent flow's context to build the subflow's input map. `name="orderId"` and `name="currency"` are the key names sent to the subflow. You can write `<input name="orderId" />` if you want to pull a variable of the same name visible in the parent flow.

### 5.2. Subflow declares its input contract

At the top of the `payment` flow definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="orderId" type="long" required="true" />
    <input name="currency" type="java.lang.String" required="true" />

    <on-start>
        <evaluate expression="paymentService.prepare(orderId, currency)"
                  result="flowScope.paymentForm" />
    </on-start>

    <view-state id="enterPayment" model="paymentForm">
        <transition on="submit" to="paid" />
        <transition on="cancel" to="declined" />
    </view-state>

    <end-state id="paid" />
    <end-state id="declined" />
</flow>
```

This is a skeleton illustrating input passing; in a real application, the `submit` event should process payment and verify the outcome via an action/service before transitioning to `paid`.

The subflow only needs to know the `orderId` and `currency` contract. It does not need to read the parent's `flowScope.order` or depend directly on `checkout`'s internal state.

```text
checkout.flowScope.order.id = 42
      │
      ▼
subflow-state(payment)
  <input name="orderId" value="flowScope.order.id" />
      │ input map: {"orderId": 42, "currency": "VND"}
      ▼
payment <input name="orderId" type="long" required="true" />
      │
      ▼
payment.flowScope.orderId = 42
      │
      ▼
payment on-start → enterPayment
```

This comparison table distinguishes the two contexts to prevent a common mistake:

| Where is `<input>` placed? | What is `name`? | What does `value` mean? |
|---|---|---|
| Directly under `<flow>` | Key to read from the **started flow's** input map | Target to write to after mapping inside that flow |
| Inside `<subflow-state>` | Key to send into the **subflow's** input map | Data source/expression evaluated from the parent flow |

Do not expect the subflow's `flowScope` to automatically contain all of the parent flow's data. Pass only the values required by the subflow contract. If the subflow must return a result, declare `<output>` in its `<end-state>` and handle the outcome/output in the parent flow; that is the reverse direction of input.

## 6. When do `required` and `type` raise errors?

Consider:

```xml
<input name="orderId" type="long" required="true" />
<input name="campaign" type="java.lang.String" required="false" />
```

| Value of `orderId` in input map | Expected result | Reason |
|---|---|---|
| No `orderId` key | Fails required check | Missing required value |
| `orderId = null` | Fails required check | Required value is null |
| `orderId = ""` | Fails required check | Empty string |
| `orderId = "42"` | Succeeds if converter works normally | String converts to number |
| `orderId = 42L` | Succeeds with compatible type | Value is already numeric |
| `orderId = "abc"` | Type conversion error | Cannot parse as `long` |
| `orderId = "0"` | May pass required and type conversion | No business rule requiring positive ID yet |

For the optional input `campaign`, omitting the value **does not cause a required error**. If the caller supplies a value that cannot be converted to the declared `type`, mapping can still fail even though the input is optional.

In Web Flow 2.5.x, a failure during input mapping can raise `org.springframework.webflow.engine.FlowInputMappingException`. This API can provide `MappingResults` to distinguish required errors, expression read/write errors, and type conversion errors. The application must define how to display or handle the error appropriately for the entry path; do not assume the framework always returns HTTP 400 or adds this error to the open view's validation messages.

Another important case: whitespace-only strings, tricky Unicode characters, or locale-specific number formats may need separate normalization and testing. `required` should not be treated as a comprehensive input sanitizer.

## 7. Input mapping vs. form binding and validation in view-state

The term "data binding" is often used for both data directions, but you should distinguish them clearly:

| Criterion | Flow input mapping | View-state form binding |
|---|---|---|
| Timing | When a flow or subflow **launches** | When a user **submits** a view-state |
| Source | Execution input map from caller | Request parameters from form postback |
| Primary declaration | `<input name="..." type="..." required="..." />` | `<view-state model="...">`, form binding and validation |
| Target | `flowScope` or `value` expression | Properties of the model in the view-state |
| Common errors | Missing input, wrong type, invalid target expression | Field format errors, validator errors, binding failures |
| Handling behavior | Flow may fail to launch | Usually re-renders the view so the user can fix the form |

For example, `orderId` in `/checkout?orderId=42` is declared with `<input>`. Meanwhile, `shippingAddress.street` entered by the user on the `reviewOrder` screen is a field on the form model. Declaring `required="true"` on `orderId` **does not enforce** that `shippingAddress.street` has a value. For forms, use dedicated validation such as Bean Validation, Spring Validator, or `validate<stateId>` methods as configured in Web Flow.

A testable design pattern is to declare minimal inputs at the flow boundary, then resolve them into a clear domain model or command object. Do not mix reading startup inputs with handling form `submit` event logic.

## 8. Designing safe and maintainable input contracts

### 8.1. Choose clear names and keep them stable

Input names are part of the contract between caller and flow. `orderId` is clearer than `id` when a system has many types of IDs. Renaming `orderId` to `checkoutId` requires updating every source that builds the map, including URLs, `FlowHandler`, launcher API calls, and calling `subflow-state` definitions.

Do not silently accept the same data under multiple uncontrolled aliases. If backward compatibility is needed, perform an intentional normalization step at the boundary with tests.

### 8.2. Choose a representation type that fits the contract

Use `long` or `java.lang.Long` for numeric IDs when appropriate; `java.lang.String` for string identifiers that must preserve leading zeros; enums or domain types when a reliable converter exists. Do not force `orderCode="000123"` into a number if leading zeros are meaningful.

`type` does not turn an arbitrary string into a verified business object. For complex inputs from a browser, it is usually safer to pass an ID or a small command object and load the entity through a service that performs authorization checks.

### 8.3. Require only what the flow truly needs

Use `required="true"` for data without which the flow cannot perform its core function, such as `orderId` in checkout. Use `required="false"` for optional supporting data like `campaign`. When optional data is absent, handle `null` explicitly in the called service or action.

In particular, never use the input map to pass secrets, payment tokens, or privilege-bearing objects without verifying their origin. URLs and HTTP logs can retain query parameters.

### 8.4. Enforce security in the business layer

Declaring:

```xml
<input name="orderId" type="long" required="true" />
```

**does not prove** the caller is allowed to view or pay for the order. Let the service or security policy check the current user's identity against permissions on the order, even after `orderId` has been converted to a number. Likewise, `required="true"` cannot stop a user from changing `orderId=42` to `orderId=43` in the URL.

## 9. Practical checklist and test scenarios

For a `checkout` flow that takes a required `orderId` and an optional `campaign`, test the following scenarios:

1. **Valid input:** Launch with `orderId="42"`, verify `on-start` receives the converted value and the flow reaches `reviewOrder`.
2. **Missing required input:** Launch with only `campaign="mail"`, verify an input mapping error occurs before creating an order or running business logic.
3. **Wrong type:** Send `orderId="XYZ"`, verify the order service is not called with an invalid ID.
4. **Absent optional input:** Send only `orderId="42"`, verify the flow still runs and `campaign` handling does not assume the value must exist.
5. **Valid type, invalid business value:** Send `orderId="-1"` or an ID belonging to another user, verify the service rejects it via the appropriate business or security rule.
6. **Subflow:** Call `payment` from `checkout`, verify both `orderId` and `currency` arrive at the subflow with the right types and names.
7. **Input rename:** Intentionally change the caller's key to `purchaseId` while keeping the `orderId` contract, verify a test catches the mismatch.
8. **Flow continues after submit:** Verify there is no need to resend `orderId` as a **new startup input** on each state transition; the data remains usable through the appropriate scope.

A short test matrix for review:

| Test case | Input `orderId` | Input `campaign` | Primary expectation |
|---|---|---|---|
| A | `"42"` | `"email"` | Mapping succeeds |
| B | `"42"` | Absent | No required error |
| C | Absent | `"email"` | Required error |
| D | `""` | Absent | Required error |
| E | `"abc"` | Absent | Type conversion error |
| F | `"99999"` | Absent | Mapping may succeed; service must check permission/existence |

When an error occurs, inspect the **actual map** passed to `FlowExecutor`, the `name` attribute in the flow XML, the Java types, converters, and `value` (if any). If the input comes from a subflow, check both `<input>` in the parent flow and the matching declaration in the subflow.

## 10. Core summary

A flow should declare its inputs with `<input>` so the caller knows exactly **what it is passing** and the flow knows **what it expects to receive**. Remember the four attributes:

- **`name`:** specifies the input key to read from the caller.
- **`type`:** specifies the target Java type and how the engine attempts conversion.
- **`required`:** controls whether the data may be missing/empty when the flow launches.
- **`value`:** at the top of a flow, where to write the value; inside `subflow-state`, the source expression passed by the parent flow.

Well-designed input declarations decouple a flow from how it is launched, reduce repetitive controller logic, and make the state/event/transition/subflow journey easier to understand. However, **type conversion, required checking, form validation, and authorization are four distinct concerns**: coordinating them in the right layers is what produces a reliable multi-step flow.

### References

- [Spring Web Flow Reference – Defining Flows, Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html) – `name`, `type`, `value`, `required`, subflow input.
- [Spring Web Flow Reference – Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/spring-mvc.html) – `FlowHandler` and providing execution input.
- [FlowExecutor API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/executor/FlowExecutor.html) – `launchExecution` signature.
- [FlowInputMappingException API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/FlowInputMappingException.html) – exception thrown when input mapping fails.
