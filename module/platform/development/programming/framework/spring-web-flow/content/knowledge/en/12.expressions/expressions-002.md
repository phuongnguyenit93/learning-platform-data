# Spring EL, Unified EL, and Configuration-Based Differences in Spring Web Flow

## 1. Why Can the Same Flow Interpret Expressions Differently?

Spring Web Flow (SWF) describes multi-step web journeys using **states**, **events**, **transitions**, **actions**, and **subflows**. In flow XML, expressions help read data from scopes, call business beans, branch conditionally, and pass data across steps. However, a string that looks like an expression syntax is not necessarily processed identically in every application.

The reason is that two layers must be distinguished:

1. **The flow expression parser:** used by Spring Web Flow when reading configuration attributes that require expression evaluation, such as `expression` in `<evaluate>` and `test` in `<if>`.
2. **The view expression engine:** determined by the UI technology. JSF pages typically use Unified EL; Thymeleaf pages use Thymeleaf expressions; JSP has JSP EL. The view parser does not automatically become the flow parser.

Spring Web Flow has supported different expression mechanisms across its version lines and configurations, notably **Spring Expression Language (SpEL, Spring EL)** and **Unified Expression Language (Unified EL)**. To determine which syntax works in a specific project, check the SWF version, `flow-builder-services`, and the actual parser wired into the flow registry.

> The focus of this article is **choosing and using the right expression language according to configuration**, thereby avoiding errors when combining Spring MVC, JSF, binding, validation, or upgrading projects. Do not rely solely on `#{...}` delimiters or the view technology name to conclude which parser the flow is using.

## 2. What Is Spring EL?

**Spring Expression Language (SpEL)** is the expression language of the Spring Framework. Beyond property access and method invocation, SpEL supports many syntax features of its own, for example:

- Object access: `flowScope.order.total`.
- Method invocation: `orderService.calculateTotal(flowScope.order)`.
- Conditions: `flowScope.amount > 0 and flowScope.amount <= 1000000`.
- Safe navigation when a value may be `null`: `flowScope.customer?.email`.
- Fallback value with the Elvis operator: `flowScope.customer?.name ?: 'Guest'`.
- Java type reference: `T(java.lang.Math).max(10, 20)`.
- Certain collection operations such as selection/projection, depending on the SpEL version.

Example of an action using a **standard expression** in a flow:

```xml
<evaluate
    expression="orderService.calculateTotal(flowScope.cart)"
    result="flowScope.total" />
```

If the flow parser is SpEL and `orderService` is exposed to the evaluation context per SWF configuration, the `expression` attribute invokes the corresponding method and places the result into `flowScope.total`.

In this snippet, the name `flowScope` is provided by **Spring Web Flow**; the ability to use operators and `T(...)` or `?.` syntax comes from **SpEL**. Those two responsibilities are separate: the parser decides how to interpret the string, while the evaluation context determines which variables and beans are accessible.

## 3. What Is Unified EL?

**Unified Expression Language** is an expression language family tied to Java web platforms, especially JSF/Jakarta Faces, with capabilities to access properties, maps, collections, perform comparisons, and invoke methods according to the capabilities of the EL version in use.

A familiar example in a JSF page:

```xml
<h:outputText value="#{booking.id}" />
<h:commandButton value="Continue" action="next" />
```

When JSF renders the view, `#{booking.id}` is resolved using **JSF's EL context**, usually bound to objects exposed to the view by JSF or the Web Flow integration. This is an example of a **view expression**, not proof that the flow XML uses SpEL or Unified EL.

Common Unified EL expressions look like:

```text
flowScope.booking.id
flowScope.booking.total gt 100000
empty flowScope.booking.items
flowScope.booking != null and flowScope.booking.confirmed
```

Notes:

- `empty`, `eq`, `ne`, `gt`, `lt`, `ge`, and `le` are familiar operators in Unified EL.
- Feature sets such as invoking methods with arguments can vary across EL versions and implementations; do not assume every SpEL expression translates directly into Unified EL.
- SpEL syntax such as `T(java.lang.Math)`, `?.`, and `?:` **cannot** be assumed to work in Unified EL.

An example condition using Unified EL syntax:

```xml
<decision-state id="checkCart">
    <if test="empty flowScope.cart.items"
        then="emptyCart"
        else="reviewOrder" />
</decision-state>
```

The example above **only works if the selected parser supports the `empty` operator in that way**. When switching flow configuration to SpEL, review expressions rather than assuming the new parser understands all legacy syntax.

## 4. Comparing Spring EL and Unified EL

| Topic | Spring EL (SpEL) | Unified EL |
| --- | --- | --- |
| Origin | Spring Framework | Java/Jakarta web ecosystem, especially JSF |
| Role in SWF | Can serve as the flow expression evaluation parser | Can serve as the flow expression evaluation parser in supported configurations/versions |
| Property access | `flowScope.order.id` | `flowScope.order.id` |
| Comparison, logic | `==`, `!=`, `>`, `and`, `or`, etc. | `==`, `!=`, `gt`, `eq`, `and`, `or`, etc. |
| Emptiness check | Typically checks `null`, length, or calls methods; depends on object type | Has the `empty` operator |
| Safe navigation | `customer?.email` | Does not support SpEL's `?.` operator by default |
| Fallback value | `name ?: 'Guest'` | Uses conditional constructs supported by the EL version |
| Java type reference | `T(java.lang.Math)` | Does not use SpEL's `T(...)` syntax |
| Method invocation | Supported via SpEL and the evaluation context | Depends on the EL specification/version and configured resolvers |
| Behavior in a JSF view | Does not automatically replace JSF's parser | JSF still evaluates view expressions using its own EL mechanism |

A helpful commonality is that **simple** expressions like reading properties from `flowScope` or numeric comparisons can often be migrated with minimal changes. Still, even identical names can yield different results if bean resolvers, type conversion, property accessors, or `null` values differ.

### 4.1. Distinguishing Expression Parser and Template Parser

In many flow files, you will encounter:

```xml
<evaluate expression="orderService.findById(flowScope.orderId)"
          result="flowScope.order" />
```

and:

```xml
<end-state id="completed"
    view="externalRedirect:contextRelative:/orders/#{flowScope.order.id}" />
```

The first `expression` attribute takes a **standard expression**; the second `#{...}` segment illustrates **interpolation inside a template string** at a template-supported location. Seeing `#{...}` in a template is not enough to conclude that the entire flow uses Unified EL. Spring Web Flow has configuration layers handling expression types; the selected parser determines how the *content* of an expression is interpreted at each location.

Similarly, in Spring Framework bean configuration, `@Value("#{...}")` is Spring bean expression syntax; do not copy those delimiters into `<evaluate expression="...">` without checking the attribute's contract.

## 5. Which Configuration Determines Spring Web Flow's Parser?

When using XML namespace configuration, the relevant elements are typically **flow registry** and **flow builder services**. The registry holds flow definitions; builder services supply services used when parsing and building flows, including the expression parser.

The following example illustrates the **configuration wiring point**, assuming the `flowExpressionParser` bean has been created with the proper API for your SWF version:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
        path="/WEB-INF/flows/checkout/checkout-flow.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services
    id="flowBuilderServices"
    expression-parser="flowExpressionParser" />
```

In this example, the `expression-parser` attribute is a **reference to a parser bean**, not a place to put an arbitrary string like `SpEL` or `UnifiedEL`. Instantiating the parser bean must use the right class, constructor, and conversion service for the library version in your application; some versions provide a default parser without needing an explicit declaration.

Classes and concepts you may encounter when reading the corresponding configuration or API docs include:

- `SpringELExpressionParser`: parser integrating Spring Expression Language with Web Flow's expression mechanism.
- `WebFlowELExpressionParser`: parser for Unified EL in SWF versions that support it.
- `ConversionService`: handles type conversion during binding and value evaluation according to the configured mechanism.
- `flow-builder-services`: where the parser for flow definitions is chosen; `flow-registry` must reference the appropriate services if the application declares multiple sets.

Class names, constructors, bean registration, and parser availability **must be verified against the exact SWF version**. In particular, do not assume an older version's default parser matches another version completely.

### 5.1. Typical Configuration Scenarios

| Scenario | Where to Check | Implication |
| --- | --- | --- |
| Application uses default parser | Actual SWF version and builder services | Syntax must match the parser selected by default in that version |
| Application specifies Spring EL | SpEL parser bean, `expression-parser`, link to registry | Can use SpEL features supported by the parser and evaluation context |
| Application specifies Unified EL | Unified EL parser bean, resolver/context setup, compatible version | Write using supported Unified EL syntax/features |
| Multiple `flow-registry` instances exist | Which registry the flow executor uses, and which builder services it points to | Two groups of flows in the same application can be compiled with different configurations |
| Spring MVC renders views, e.g. Thymeleaf | Flow parser **and** template engine | Expressions in views are processed by the view engine using its own syntax |
| Spring Web Flow integrated with JSF | Flow parser, JSF bridge/view factory, JSF/EL version | Expressions in XHTML and expressions in flow XML may go through two different evaluators |

### 5.2. Sequence for Determining the Active Configuration

1. Confirm the running **Spring Web Flow version**, along with related Spring/JSF dependencies.
2. Identify which **flow registry** loads the flow.
3. Check whether that registry uses default `flow-builder-services` or a custom services bean.
4. If `expression-parser` is specified, identify the referenced bean and its actual implementation class.
5. Inspect related bean resolvers, conversion services, and evaluation configuration.
6. Verify in a test environment with a simple expression first, and then with a parser-specific feature.

If configuration is entirely Java-based or programmatic instead of XML namespaces, look for the equivalent objects responsible for building `FlowBuilderServices` and attaching the parser. The principle remains unchanged: **the parser supplied to flow building** is what you need to verify.

## 6. Comparative Examples in a Multi-Step Order Journey

Suppose a flow goes through `enterCart` → `checkCart` → `reviewOrder` → `complete`. The journey needs to ensure the cart exists and the total is valid before moving to the confirmation view.

```mermaid
flowchart LR
  A[enterCart] -->|next| B{checkCart}
  B -->|eligible| C[reviewOrder]
  B -->|invalid| D[cartError]
  C -->|confirm| E[complete]
  C -->|back| A
```

The navigation logic can be declared with `<decision-state>`:

```xml
<decision-state id="checkCart">
    <if test="flowScope.cart != null and flowScope.cart.total > 0"
        then="reviewOrder"
        else="cartError" />
</decision-state>
```

This expression form is readable and fairly portable across EL systems. It returns a Boolean condition so Web Flow can decide the transition. The service layer should still validate prices and product availability server-side; the condition above only routes the flow.

### 6.1. Using Spring EL-Specific Syntax

Suppose `flowScope.customer` may be `null`. With a SpEL parser, you can write:

```xml
<decision-state id="checkCustomer">
    <if test="flowScope.customer?.verified == true"
        then="reviewOrder"
        else="requestVerification" />
</decision-state>
```

The `?.` operator allows reading `verified` to return `null` if `customer` is null; the subsequent comparison with `true` then evaluates to false. With Unified EL, do not copy this syntax verbatim into the flow; instead, write an explicit condition compatible with the parser:

```xml
<decision-state id="checkCustomer">
    <if test="flowScope.customer != null and flowScope.customer.verified == true"
        then="reviewOrder"
        else="requestVerification" />
</decision-state>
```

When `customer` can be null, confirm that the engine short-circuits `and` as expected; this is a good point to cover with an actual test.

### 6.2. Using Unified EL's `empty` Operator

In a project with a Unified EL parser supporting it, you can check the cart with:

```xml
<decision-state id="checkItems">
    <if test="empty flowScope.cart.items"
        then="cartError"
        else="reviewOrder" />
</decision-state>
```

If migrating to SpEL, translate that intent into a Java method call or condition matching the collection type in use. For example, when `cart` and `items` are guaranteed non-null, the SpEL expression:

```xml
<decision-state id="checkItems">
    <if test="flowScope.cart.items.isEmpty()"
        then="cartError"
        else="reviewOrder" />
</decision-state>
```

The two examples are equivalent **only when inputs and preconditions match**. Unified EL's `empty` operator can treat `null`, empty strings, arrays, or empty collections as empty; calling `isEmpty()` on a `null` value will fail. If exact equivalence is the goal, explicitly handle the missing-cart case as well.

### 6.3. Combining Flow Logic and URL Templates

After the `confirm` event, the flow can invoke a bean and store the returned object:

```xml
<view-state id="reviewOrder" view="checkout/review"
            model="checkoutForm">
    <transition on="back" to="enterCart" />
    <transition on="confirm" to="complete">
        <evaluate
            expression="checkoutService.placeOrder(checkoutForm)"
            result="flowScope.savedOrder" />
    </transition>
</view-state>

<end-state id="complete"
    view="externalRedirect:contextRelative:/orders/#{flowScope.savedOrder.id}" />
```

Here `checkoutService.placeOrder(...)` is a standard expression in an action; `#{flowScope.savedOrder.id}` is the dynamic part of the redirect string. Resolving `checkoutService` depends on the flow context and parser; the redirect target also depends on Web Flow's redirect rules. The example assumes the service is registered and returns an `Order` with an `id`; a complete application configuration also requires a flow executor, view resolver, and a route handling `/orders/{id}`.

**Do not infer** that seeing `#{...}` in `end-state` means the entire flow's parser must be Unified EL. In addition, ensure the order-creation action succeeds before evaluating the redirect, and design the service to avoid creating duplicate orders if the user resubmits the request.

## 7. Differences When Integrating Spring MVC and JSF

### 7.1. Spring MVC

When Web Flow is integrated into Spring MVC, Spring MVC can receive requests and dispatch them to the flow executor; Web Flow continues processing states, events, and transitions. Views are rendered by a technology such as JSP or Thymeleaf.

Example in a flow:

```xml
<evaluate expression="productService.findById(flowScope.productId)"
          result="flowScope.product" />
```

This expression is processed by Web Flow using the **flow expression parser**. Meanwhile, in a Thymeleaf page:

```html
<span th:text="${product.name}">Product Name</span>
```

`${product.name}` is Thymeleaf's **view template** syntax, not evidence that Web Flow uses Unified EL. If you switch the flow parser from Unified EL to SpEL, you need to inspect flow XML; that change does not automatically turn view syntax into SpEL syntax.

### 7.2. JSF/Jakarta Faces

With JSF integration, an expression in XHTML such as:

```xml
<h:outputText value="#{flowScope.booking.code}" />
```

is processed by JSF's EL mechanism and the corresponding environment's resolver system. Meanwhile, an `<evaluate expression="...">` in the flow definition is processed by SWF's configured parser. The two layers can access the same object like `booking`, yet do not necessarily support the same syntax or type-conversion rules.

When encountering errors such as `PropertyNotFoundException`, `MethodNotFoundException`, or parse errors, determine **whether the error occurs while building/running the flow or when JSF renders/invokes actions on the page**. Changing the flow expression parser will not fix a resolver misconfiguration in the view.

### 7.3. Scopes and Subflows Remain Web Flow's Responsibility

The names `flowScope`, `viewScope`, `requestScope`, `flashScope`, and `conversationScope` represent data lifecycles managed by Web Flow. Switching parsers **does not automatically extend a scope's lifetime**. Data placed in request scope remains valid only for the current request processing cycle; data needed across multiple states usually belongs in flow scope.

If calling a subflow, declare input/output explicitly. A syntactically valid expression can still fail because a parameter was never passed into the child flow or was stored in the wrong scope. That is a flow modeling issue, not simply a Spring EL or Unified EL error.

## 8. Differences Likely to Cause Errors During Upgrades or Parser Changes

| Symptom | Likely Cause | How to Verify and Fix |
| --- | --- | --- |
| Parse error on `?.`, `?:`, `T(...)` | Flow uses Unified EL or a parser that does not support that SpEL feature | Verify the parser bean; rewrite the expression in the active language |
| Parse error on `empty flowScope.items` | Using SpEL while copying Unified EL syntax | Replace with `null`/collection checks or SpEL method calls |
| `orderService` not found | Bean resolver/evaluation context not configured appropriately | Check Spring bean, registration, and visibility from the flow |
| Expression runs but returns a different type | Different conversion service or coercion rules | Check actual runtime type, converters, `null` handling, numbers, and dates |
| `#{...}` renders literally on the page | Attribute/view does not treat that string as a template | Identify the processor: flow template, JSF EL, or Thymeleaf |
| Flow action succeeds but JSF cannot render the value | JSF EL resolver/view scope cannot see the needed variable | Debug on the view side; do not guess by swapping the flow parser |
| Data disappears after `next` or going `back` | Wrong scope used, not an EL syntax error | Map out state, request, and subflow lifecycles |
| Flow behaves differently in deployed environment | Different JAR version, expression parser, or conversion service | Pin dependency versions and test actual configuration |

Avoid mass-replacing `#{x}` with `x` or vice versa. First determine whether **the current attribute expects a standard expression, a template expression, or literal text**; only then check the parser for the *inner content*.

### 8.1. Compatibility and Security

- Never compile and execute expressions supplied directly by users from `requestParameters` or form fields. SpEL can access objects, invoke methods, and reference Java types; letting untrusted input become an expression source poses severe security risks.
- Validate data before invoking services; a branching expression like `amount > 0` does not replace business validation or authorization.
- When building URLs from templates, do not concatenate arbitrary redirect targets taken from the request. Use controlled routes and properly encode path/query components.
- Carefully verify `null` comparisons, numeric operations, date formatting, and collections when switching EL engines. Outcomes may differ even when an expression parses cleanly.

## 9. Testing Strategy When Changing Configuration

To confirm a flow still works after switching parsers, test **flow behavior** rather than merely checking whether an expression parses:

1. **Initialization:** start the flow and ensure `<on-start>` reads parameters properly and initializes data.
2. **Standard expressions:** invoke a mock service and confirm the returned value is stored in `flowScope`.
3. **Conditions:** provide inputs covering both sides of `<if test="...">` and confirm the right transition is taken.
4. **Empty/null cases:** test `null`, empty collections, missing properties, and conversion errors. These represent key differences across EL engines.
5. **View + binding:** render the view-state, submit events, bind form data, and verify validation messages.
6. **Back navigation and subflows:** execute `back`/retry, call a subflow with input/output, and confirm data remains in the proper scope.
7. **Redirects:** finish the flow with a known identifier; verify the actual URL matches the context path without missing interpolation or improper encoding.

You can use Web Flow's flow execution testing support combined with mock services. Include at least one test case with **SpEL-specific syntax** and one with **Unified EL-specific syntax** in your parser verification suite; this catches configuration mismatches that a simple property-access expression cannot reveal.

Example minimal expression test matrix:

| Input Condition | Expression | Target Parser | Expected Result |
| --- | --- | --- | --- |
| `customer = null` | `flowScope.customer?.email` | SpEL | No error accessing `email`; evaluates to `null` |
| `items = []` | `empty flowScope.items` | Unified EL | `true` |
| `amount = 250000` | `flowScope.amount > 200000` | Both, when configured compatibly | `true` |
| `order.id = 42` | `/orders/#{flowScope.order.id}` in a template-supported location | Corresponding parser | URL string containing `42` |

These are **illustrative test cases**: exact outcomes must be verified against your running implementation/version and evaluation context. In particular, template expressions must be placed in an API/attribute that actually supports templates.

## 10. Practice Exercises

### Exercise 1 — Identifying the Parser

A legacy flow contains:

```xml
<if test="empty flowScope.cart.items"
    then="cartError"
    else="reviewOrder" />
```

After changing the parser configuration, the application reports a parse error at `empty`. Describe the diagnostic steps before editing the XML, and how to rewrite it if the new parser is SpEL.

**Hint:** confirm which builder services the registry uses and which parser bean is active; then write a `null`/collection check in SpEL. If `cart` and `items` are guaranteed non-null, `flowScope.cart.items.isEmpty()` expresses the empty-collection check. Otherwise, add explicit `null` guards.

### Exercise 2 — Distinguishing Flow Layer and View Layer

Flow XML uses:

```xml
<evaluate expression="accountService.load(flowScope.accountId)"
          result="flowScope.account" />
```

The JSF page uses:

```xml
<h:outputText value="#{flowScope.account.name}" />
```

Question: does switching the flow expression parser to SpEL mean the JSF page starts evaluating expressions with SpEL?

**Answer:** no. Flow expressions are evaluated by SWF's parser; expressions in the XHTML page are processed by JSF EL via JSF's view/resolvers. Both layers can access the same data while keeping separate evaluation mechanisms.

### Exercise 3 — Designing Migration Test Cases

Design at least three test cases for the flow `enterDetails` → `review` → `complete` after migrating from Unified EL to SpEL. Each case must state the input, event, expected state, and values to verify.

**One approach:** (1) valid input, `next` event transitions to `review` without losing form data; (2) missing input, `next` event is blocked by validation and displays errors; (3) `confirm` event, mock service creates an order with `id = 42`, flow ends with a redirect to `/orders/42`. Add empty-collection or `null` cases to test expressions prone to differing between the two ELs.

## 11. Key Takeaways

- **Spring EL/SpEL** and **Unified EL** are two distinct expression language systems; features like `?.`, `T(...)`, and `empty` cannot be mixed arbitrarily.
- **The flow parser** is determined by version and flow-building configuration, typically `flow-builder-services` alongside `flow-registry`. To confirm the active parser, inspect the effective configuration chain.
- **The view parser** (JSF, Thymeleaf, JSP) is a separate layer. Seeing `#{...}` does not imply different parts of the application use the same EL.
- **Scopes, binding, validation, transitions, and subflows** are managed by Web Flow's engine; swapping parsers will not fix broken data lifecycles or business logic errors.
- When upgrading, test EL-specific syntax, `null` handling, type conversion, and end-to-end journeys to catch issues before deployment.
