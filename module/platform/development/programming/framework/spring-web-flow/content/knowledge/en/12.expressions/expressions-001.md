# Standard Expressions and Template Expressions in Spring Web Flow

## 1. Why Does a Web Flow Need Expressions?

In Spring Web Flow, a user journey can pass through multiple states: entering information, validating data, reviewing, confirming, and then moving to a result page. To describe that journey in flow configuration, we need a way to **read data, invoke methods, check conditions, and generate dynamic values** right at state transition points. That is the role of expressions.

Spring Web Flow uses **Spring Expression Language (SpEL)** in modern flow configurations. Two usage styles need to be distinguished:

- **Standard expression:** evaluates the entire string as a single expression and returns its value. Suitable for calling services, reading properties, performing calculations, and deciding transitions.
- **Template expression:** mixes static text with one or more dynamically evaluated parts. Suitable for building display strings, paths, or URLs at configuration locations that support templates.

For example, after the user confirms an order, the flow needs to call `orderService.placeOrder(...)` to save the data and can build the URL `/orders/42` from the returned order ID. The service call is a standard expression; combining the path with the order ID is a typical case of a template expression.

## 2. Quick Identification Rules

| Criterion | Standard Expression | Template Expression |
| --- | --- | --- |
| Meaning | The entire content is a SpEL expression | A text string containing SpEL segments |
| Common form in a flow | `orderService.findById(flowScope.orderId)` | `/orders/#{flowScope.order.id}` |
| Expression delimiters | No `#{...}` needed in a location expecting a standard expression | Dynamic parts enclosed in `#{...}` |
| Result | Can be an object, number, Boolean, list, or string | Usually a string combined from static text and dynamic values |
| Use cases | `<evaluate expression="..."/>`, `<if test="..."/>`, value in `<set>` | String values confirmed by documentation/API to be templates, such as a dynamic redirect target |

**Do not assume that every XML attribute supports both styles.** Spring Web Flow has attributes that accept expressions, attributes that accept plain names or identifiers, and locations that allow templates. The `#{...}` syntax is only interpolated when the component reading that attribute actually processes it as a template.

### 2.1. Standard Expressions

A standard expression can simply be a property path:

```text
flowScope.orderId
```

Or a method call and comparison:

```text
orderService.findById(flowScope.orderId)
flowScope.cart.total > 0
flowScope.customer != null and flowScope.customer.email != null
```

For example, the `<evaluate>` element can invoke a Spring bean and store the result in flow scope:

```xml
<evaluate
    expression="orderService.findById(flowScope.orderId)"
    result="flowScope.order" />
```

Here, `expression` is the expression **to execute**; `result` specifies where to store the result. The result can be an `Order` object to be used in later states, not necessarily a string.

Standard expressions are also used for branching:

```xml
<decision-state id="checkCart">
    <if test="cartService.canCheckout(flowScope.cart)"
        then="enterDetails"
        else="cartUnavailable" />
</decision-state>
```

The value of `test` must evaluate to a Boolean. When `true`, Web Flow transitions to `enterDetails`; when `false`, it transitions to `cartUnavailable`.

### 2.2. Template Expressions

In a SpEL template context, text outside `#{...}` is preserved verbatim; the part inside the delimiters is evaluated and inserted into the resulting string:

```text
Order #{flowScope.order.id} has been created
```

Assuming `flowScope.order.id = 42`, the result is:

```text
Order 42 has been created
```

A template can also contain multiple dynamic segments:

```text
Order #{flowScope.order.id} - status #{flowScope.order.status}
```

When a dynamic URL is needed for the flow end result, a common example is:

```xml
<end-state
    id="completed"
    view="externalRedirect:contextRelative:/orders/#{flowScope.savedOrder.id}" />
```

With order ID `42`, the generated redirect target is `/orders/42` **relative to the application's context path**. The `externalRedirect:contextRelative:` prefix is Web Flow's redirect convention; `#{flowScope.savedOrder.id}` is the template part. The defining characteristic of a template lies in producing *a single string* from dynamic values.

In Java code using SpEL directly, templates require a `TemplateParserContext`; merely calling `SpelExpressionParser.parseExpression(text)` in standard mode will not automatically treat the entire mixed string as a template. Spring Web Flow handles the parser context at the corresponding configuration locations.

## 3. Evaluation Context: Where Does Data Come From?

SpEL does not create data on its own. Expressions operate on the **expression context** provided by Spring Web Flow: callable beans, flow objects, and scopes with different lifecycles.

| Common Name | Scope and Usage |
| --- | --- |
| `flowScope` | Data to retain across an entire flow execution, such as `flowScope.orderId`, `flowScope.savedOrder`. |
| `viewScope` | Data for the current view-state; suitable for temporary information serving the view. Once leaving the view-state, this data is not guaranteed to remain. |
| `requestScope` | Temporary data for a single request/event processing cycle in Web Flow. |
| `flashScope` | Data to pass across one immediate next step; not suitable for long-term business storage. |
| `conversationScope` | Conversation-level data, which can span broader than a single flow/subflow; use carefully due to lifecycle and memory considerations. |
| `requestParameters` | Incoming external request parameters; must be validated and type-converted before using in business logic. |

Example of reading a value from the request and using it in the flow:

```xml
<on-start>
    <set name="flowScope.query" value="requestParameters.q" />
</on-start>
```

Here `requestParameters.q` is evaluated as a standard expression. The `q` parameter may be absent or contain unexpected content; real-world flows need to handle this situation. In particular, HTTP parameters usually start out as strings; use binding, converters, or type-checking services if business logic requires numbers, dates, or enums.

Some names in a flow can be accessed directly thanks to the variable resolution context, but when an article or flow needs to make **how long data lives** explicit, write `flowScope.foo` or `viewScope.foo` explicitly. Do not assume that a value in `requestScope` will still be present after multiple Back/Next button clicks.

## 4. End-to-End Example: Multi-Step Order Checkout

Suppose the application has `CheckoutForm` (user-entered data), `CheckoutService` (handles saving the order), and the returned `Order` object has an `id` property. The flow has three stages:

```mermaid
flowchart LR
    A["enterDetails<br/>Enter Details"] -->|next| B["review<br/>Review"]
    B -->|back| A
    B -->|"confirm: call service"| C["completed<br/>Redirect to Order"]
```

Illustrative XML flow example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- A form object that lives throughout the flow execution. -->
    <var name="checkoutForm"
         class="com.example.checkout.CheckoutForm" />

    <view-state id="enterDetails"
                view="checkout/details"
                model="checkoutForm">
        <binder>
            <binding property="customerName" required="true" />
            <binding property="email" required="true" />
        </binder>
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review"
                view="checkout/review"
                model="checkoutForm">
        <transition on="back" to="enterDetails" />

        <transition on="confirm" to="completed">
            <!-- Standard expression: returns an Order. -->
            <evaluate
                expression="checkoutService.placeOrder(checkoutForm)"
                result="flowScope.savedOrder" />
        </transition>
    </view-state>

    <!-- Template: uses the Order id to construct the URL. -->
    <end-state id="completed"
        view="externalRedirect:contextRelative:/orders/#{flowScope.savedOrder.id}" />

</flow>
```

This flow snippet focuses on **how expressions are used**, assuming `checkoutService` is a registered Spring bean and `CheckoutForm` has the appropriate properties. A real application must also configure the flow registry, flow executor, Spring MVC handler adapter, views, and the `/orders/{id}` endpoint.

When the user triggers the `confirm` event, Web Flow runs the transition's action. The standard expression `checkoutService.placeOrder(checkoutForm)` returns an `Order`, and `result="flowScope.savedOrder"` saves that object. Upon reaching the end-state, the template reads `flowScope.savedOrder.id` to build the redirect URL. If `savedOrder` has not been set, the expression accessing `.id` may fail; the flow must ensure saving succeeds before completing.

**Key takeaway:** the business logic part is the method invocation, whereas the template part is how existing data is formatted for display or navigation. Expressions do not replace transaction management, validation, or access control in the service layer.

## 5. Distinguishing Evaluation Results from Display Formatting

A common mistake is using `#{...}` delimiters where a standard expression is expected:

```xml
<!-- Error-prone: expression is already a standard expression location. -->
<evaluate expression="#{checkoutService.placeOrder(checkoutForm)}"
          result="flowScope.savedOrder" />
```

In `<evaluate expression="...">`, write it directly:

```xml
<evaluate expression="checkoutService.placeOrder(checkoutForm)"
          result="flowScope.savedOrder" />
```

Conversely, for an attribute that accepts a template, writing only:

```text
/orders/flowScope.savedOrder.id
```

causes `flowScope.savedOrder.id` to be treated as literal characters. You need to wrap the dynamic segment in interpolation delimiters:

```text
/orders/#{flowScope.savedOrder.id}
```

Do not use `#{...}` arbitrarily as a wrapper for every expression appearing in a Spring application. For instance, Spring Framework's `@Value("#{...}")` annotation syntax belongs to a different configuration mechanism than the `expression` attribute in a flow XML document.

### 5.1. Static Strings in Standard Expressions

Because a standard expression is parsed as expression code, a **string literal** in SpEL must be enclosed in single quotes:

```xml
<set name="flowScope.channel" value="'website'" />
```

You can concatenate strings directly inside a standard expression:

```xml
<set name="flowScope.summary"
     value="'Order ID: ' + flowScope.savedOrder.id" />
```

The snippet above is still a **standard expression** even though the final result is a string. Returning a `String` type does not automatically turn an expression into a template: the difference lies in whether the parser treats *the entire content* as code or *embedded segments inside plain text*.

### 5.2. Special Characters in XML

Characters with special meaning in XML must be properly escaped, regardless of whether the expression is standard or template:

```xml
<!-- < is written as &lt; in XML. -->
<if test="flowScope.amount > 0 and flowScope.amount &lt; 100000"
    then="regularPayment"
    else="manualReview" />
```

In this example, `&lt;` is decoded by the XML parser into `<` before the expression is evaluated. If you need an `&` character in a URL placed directly inside an XML attribute, write `&amp;`.

## 6. Binding, Validation, and Flow Lifecycle

Expressions are only one part of the Spring Web Flow mechanism. In a multi-step flow, form data and events have distinct responsibilities:

1. **Form binding:** extracts request data and assigns it to the view-state's `model` object, such as `checkoutForm.email`. `<binder>` can restrict which properties are allowed to bind.
2. **Validation:** verifies the bound data using an appropriate validator mechanism and displays errors to the user when needed. A simple Boolean expression cannot replace full-form validation.
3. **Transition/action:** once the event is valid, actions on the transition can use standard expressions to call services.
4. **Storage scope:** results needed in other states must reside in an appropriate scope; `flowScope` is suited for data spanning the entire journey.
5. **Completion/navigation:** a template can construct a redirect target from the outcome of a business step, provided the redirect declaration point supports templates.

In the checkout example, data should be validated before `confirm`, service errors should be handled, and the save operation should be designed to avoid duplicate orders if the user resubmits the request. A URL template does **not** solve transaction handling or duplicate event submissions.

If subflows are involved, do not assume that every value in the parent flow's flow scope automatically becomes a local variable in the subflow. Declare and pass subflow input/output explicitly. This is especially important when a subflow expression references a name like `orderId`.

## 7. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Expression parsing error in `<evaluate>` | Adding `#{...}` where only a standard expression is accepted; invalid SpEL syntax | Remove template delimiters and verify each property/method path |
| `#{flowScope.order.id}` appears literally | The attribute being used is a string literal or that location does not support templates | Check the attribute contract; build the string upfront using a standard expression or service if needed |
| Property access error on `null` | Object not yet created, service call failed, or value already out of scope | Ensure action ordering, check for `null`, and choose the right scope |
| Value entered from URL has wrong type | `requestParameters` used directly as `Long`/date/enum | Use binding, converters, and validation; handle invalid input |
| Redirect goes to wrong path | Confusing absolute URLs and context-relative paths; dynamic characters not encoded | Check redirect rules, encode URL components, test with a non-`/` context path |
| Data leak or open redirect vulnerability | Concatenating user parameters directly into redirect URL | Only allow controlled destinations; never take an arbitrary URL from the request and redirect to it |
| Flow works on first step but fails when going back | Multi-step data placed in `requestScope` or `viewScope` | Determine the required lifecycle; use `flowScope` or subflow input/output |

Security note: configured expressions are written by application developers, not supplied arbitrarily by users. **Never take a SpEL string from a request and pass it into a parser for execution.** For dynamic data in URLs, prefer strongly typed identifiers and properly encode path/query segments.

## 8. Targeted Testing Approaches

For an order flow with a template redirect, at least four scenarios should be tested:

1. Start the flow, enter valid data, and send `next`: the next state is `review`; the form retains its data.
2. From `review`, send `back`: returns to `enterDetails` without losing data that needs to persist in the flow.
3. Send `confirm` when the service returns an order with `id = 42`: the service is invoked exactly once, `savedOrder` is stored, and the redirect points to `/orders/42` relative to the context path.
4. Have the service return an error or omit the order ID: the flow must have an error-handling strategy rather than producing a broken redirect or exposing a stack trace to the user.

When writing flow tests, business beans can be replaced with mocks/stubs to observe invocation counts and arguments. If it is unclear whether a given attribute processes templates, test that exact configuration against your project's Spring Web Flow version, because expression parsing behavior depends on the **point of use** and application configuration.

## 9. Practice Exercises

**Exercise 1 — Standard expression.** Given `flowScope.cart.total = 250000`. Write a `<decision-state>` that chooses `needsApproval` if the total exceeds `200000`, otherwise chooses `checkout`.

<details>
<summary>Suggested solution</summary>

```xml
<decision-state id="checkTotal">
    <if test="flowScope.cart.total > 200000"
        then="needsApproval"
        else="checkout" />
</decision-state>
```

</details>

**Exercise 2 — Template expression.** After `invoiceService.issue(checkoutForm)` returns an `invoice` with `code = INV-2026-007`, construct a URL to `/invoices/INV-2026-007`.

<details>
<summary>Suggested solution</summary>

```xml
<evaluate expression="invoiceService.issue(checkoutForm)"
          result="flowScope.invoice" />

<end-state id="issued"
    view="externalRedirect:contextRelative:/invoices/#{flowScope.invoice.code}" />
```

</details>

For a business-generated `code`, verify that the code format is path-safe (or URL-encode it if the format allows special characters). Also ensure the invoice creation action succeeds before transitioning to `issued`.

**Exercise 3 — Classification.** Identify the type of these three expressions: `flowScope.user.email`, `'Hello ' + flowScope.user.name`, `Hello #{flowScope.user.name}`.

Answers in order: **standard expression**; **standard expression returning a string**; **template expression** (when placed in a template-supported location).

## 10. Key Takeaways

- **Standard expressions** evaluate the entire expression to retrieve a value or execute logic, typically written directly in `expression`, `test`, and `value`.
- **Template expressions** use `#{...}` to embed dynamic values into static text, such as a redirect target where Web Flow supports interpolation.
- `flowScope`, `viewScope`, and other scopes determine how long a value lives; they are not template syntax.
- When troubleshooting errors, check in order: **parser context → data/scope → data type → state/transition lifecycle**.
- Expressions make multi-step journey configuration clearer; business processing, validation, and security enforcement remain the responsibility of the corresponding Spring application components.
