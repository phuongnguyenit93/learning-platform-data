# Flow-Relative Views, Absolute Views, and Logical View Names in Spring Web Flow

## What Will You Learn?

In **Spring Web Flow**, a multi-step journey is represented by states, events, and transitions. `view-state` is the point where the framework renders a screen, finishes the render request, and waits for the user to emit an event to continue the flow. For that screen to appear properly, the framework must determine **where the view to render lives**.

This lesson focuses on the three ways to specify a view for `view-state`:

1. **Flow-relative view**: a resource path resolved from the location of the flow definition file.
2. **Absolute view**: a resource path resolved from the web application root.
3. **Logical view name**: a location-independent name resolved into an actual view by a matching Spring MVC `ViewResolver`.

After this lesson, you will be able to read a `view` attribute accurately, choose the right declaration for your project structure, configure view resolution when integrating Spring Web Flow with Spring MVC, and diagnose rendering issues in a multi-step journey.

## 1. Which Identifiers Does `view-state` Have?

Consider a simple example:

```xml
<view-state id="enterShippingAddress" view="address-form.xhtml">
    <transition on="next" to="reviewOrder" />
</view-state>
```

A single `<view-state>` line contains two independent pieces of information:

| Attribute | Example value | Meaning |
| --- | --- | --- |
| `id` | `enterShippingAddress` | **State ID**, identifying the step in the flow's state machine. |
| `view` | `address-form.xhtml` | **View ID**, describing the view the framework should render at this step. |

`to="reviewOrder"` is the **target state ID** when receiving the `next` event. It is neither a view file path nor a URL path sent from the browser.

If you **omit the `view` attribute**, Spring Web Flow uses the **view ID convention derived from the state ID**. For example:

```xml
<view-state id="enterShippingAddress">
    <transition on="next" to="reviewOrder" />
</view-state>
```

With this declaration, the name `enterShippingAddress` is used as the basis to look up the view under the active resolution mechanism. The actual resource or template still depends on the UI technology and resolver configuration; do not assume a fixed extension like `.jsp` or `.xhtml` from the state ID alone.

If you want **business-stable state names** while using **different screen names**, declare `view` explicitly. The three view styles below are the ways to set that identifier.

## 2. Flow-Relative Views

### 2.1. Where Is the Path Resolved From?

A flow typically has a definition file, such as `checkout-flow.xml`. If views are placed in the same directory as the flow definition file, you can use a relative path:

```text
src/main/webapp/
└── WEB-INF/
    └── flows/
        └── checkout/
            ├── checkout-flow.xml
            ├── address-form.xhtml
            └── order-review.xhtml
```

In `checkout-flow.xml`:

```xml
<view-state id="enterShippingAddress" view="address-form.xhtml">
    <transition on="next" to="reviewOrder" />
</view-state>

<view-state id="reviewOrder" view="order-review.xhtml">
    <transition on="back" to="enterShippingAddress" />
</view-state>
```

`address-form.xhtml` is interpreted as a resource **next to the flow definition file**, meaning the target path in this example is:

```text
/WEB-INF/flows/checkout/address-form.xhtml
```

Likewise, `order-review.xhtml` points to:

```text
/WEB-INF/flows/checkout/order-review.xhtml
```

Note that **this is an example of resource placement and flow-relative resolution**, not a rule forcing all Spring Web Flow projects to use XHTML. Depending on the rendering platform, a project may use a different view type or resolver.

### 2.2. Organizing Into Subdirectories

Relative paths can include subdirectories:

```text
WEB-INF/flows/checkout/
├── checkout-flow.xml
└── views/
    ├── address-form.xhtml
    └── order-review.xhtml
```

Declaration:

```xml
<view-state id="enterShippingAddress" view="views/address-form.xhtml" />
<view-state id="reviewOrder" view="views/order-review.xhtml" />
```

Here, `views/address-form.xhtml` is resolved relative to the **directory containing `checkout-flow.xml`**, not relative to the current URL in the browser's address bar.

### 2.3. When Is It Suitable?

Flow-relative views are usually helpful when:

- Each flow has its own set of screens, packaged and maintained together in one place.
- You want readers of the flow to locate the corresponding templates immediately without tracing back to an application-wide view folder.
- You need to move the entire flow directory and its templates together in a single refactor.

On the other hand, if multiple flows want to reuse a centralized set of templates, relative paths may increase the need for shared directory conventions or alternative path declarations. In that case, consider absolute views or logical view names.

## 3. Absolute Views from the Web Application Root

### 3.1. A Leading `/` Changes the Meaning

Suppose a template is stored at:

```text
src/main/webapp/WEB-INF/views/shared/address-form.xhtml
```

Even though the flow definition still lives at:

```text
src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml
```

you can point directly to the view with an absolute path:

```xml
<view-state id="enterShippingAddress"
            view="/WEB-INF/views/shared/address-form.xhtml" />
```

The leading `/` indicates an **absolute resource path within the web application**, without prepending the flow directory. In the webapp example above:

```text
view="address-form.xhtml"
  → /WEB-INF/flows/checkout/address-form.xhtml

view="/WEB-INF/views/shared/address-form.xhtml"
  → /WEB-INF/views/shared/address-form.xhtml
```

Two declarations may share the same filename while pointing to **two different locations**.

### 3.2. "Absolute" Does Not Mean an External Internet URL

The path `/WEB-INF/views/shared/address-form.xhtml` here is a **resource path inside the webapp**. It is not `https://...`, not an OS absolute filesystem path like `C:\...`, and not an endpoint that a browser is allowed to request directly.

Normally, resources under `/WEB-INF/` are protected by the web container from direct access; the server-side framework selects and renders them via the appropriate view mechanism.

### 3.3. When Is It Suitable?

Absolute views help when:

- A screen sits outside the flow directory and you want to **state the exact resource location**.
- Multiple flows share a common view file within the webapp.
- A project is gradually migrating from older templates and needs to keep existing resource paths intact.

The drawback is that the flow declaration depends directly on the webapp directory layout. Moving templates out of `/WEB-INF/views/shared/` may require updating multiple flow XML files.

## 4. Logical View Names via Spring MVC

### 4.1. Why Separate View Names from File Paths?

In a Spring MVC application, a controller typically returns a **logical view name**, such as `checkout/address`, and a `ViewResolver` decides which template implements that name.

You can use the same approach in Spring Web Flow:

```xml
<view-state id="enterShippingAddress"
            view="checkout/address" />
```

If Web Flow is properly connected to Spring MVC's view resolution mechanism and has an `InternalResourceViewResolver` with:

```text
prefix = /WEB-INF/views/
suffix = .jsp
```

then this logical name can be resolved to:

```text
checkout/address
      ↓ ViewResolver
/WEB-INF/views/checkout/address.jsp
```

The key difference: `checkout/address` is a **logical name**, so it does not need to expose the template type or full physical folder location. When replacing JSP with another view solution, you can keep the logical name if the new resolver supports the same name.

### 4.2. You Cannot Guess the Type from the `view` String Alone

Compare:

```xml
<view-state id="details" view="details.xhtml" />
<view-state id="details" view="checkout/details" />
```

`details.xhtml` is a typical illustration of a relative resource; `checkout/details` is a typical illustration of a logical view name. However, **a string without a leading `/` does not automatically become a logical name**. The `ViewFactoryCreator` and `ViewResolver` configuration determines how Web Flow interprets and resolves the actual view.

If the application has not configured Web Flow to use the appropriate MVC `ViewResolver` beans, `view="checkout/details"` may be interpreted as a flow-relative path and fail when no resource exists there.

### 4.3. Integration Configuration with Spring MVC

The XML example below illustrates the beans involved in **view resolution**. It assumes the application uses Spring Web Flow integrated with Spring MVC and declares the appropriate `beans` and `webflow` namespaces:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:location
            path="/WEB-INF/flows/checkout/checkout-flow.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services
        id="flowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator" />

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="checkoutViewResolver" />
        </list>
    </property>
</bean>

<bean id="checkoutViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/" />
    <property name="suffix" value=".jsp" />
</bean>
```

When this configuration is applied, the declarations:

```xml
<view-state id="enterShippingAddress"
            view="checkout/address" />

<view-state id="reviewOrder"
            view="checkout/review" />
```

can map to:

```text
/WEB-INF/views/checkout/address.jsp
/WEB-INF/views/checkout/review.jsp
```

**Scope of the example:** this configuration snippet does not include the full HTTP flow-execution wiring such as `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and MVC bean registration. It only illustrates how `MvcViewFactoryCreator` connects to `ViewResolver`. In a Java config or Spring Boot project, bean registration may differ, but the principle remains that a compatible view resolution mechanism must be wired.

### 4.4. Must Logical Names Always Be JSP?

No. `checkout/address` is only a name; the actual template depends on the resolver. Another application can use Thymeleaf or another rendering technology and map that logical name to its corresponding template. What you need to check is that **the appropriate view resolver is configured and attached to Web Flow**, not just configured for regular MVC controllers.

Logical names are especially useful when:

- The project has a centralized view directory shared across controllers and flows.
- You want to avoid hardcoding `.jsp` or `.xhtml` extensions inside every flow.
- Changing rendering technology or moving templates can be handled at the configuration layer without modifying many states.

## 5. Comparison Table of the Three View Types

Suppose the flow is located at `/WEB-INF/flows/checkout/checkout-flow.xml`.

| Specification style | Example `view` | Typical resolution | Strength |
| --- | --- | --- | --- |
| **Flow-relative** | `view="views/address.xhtml"` | `/WEB-INF/flows/checkout/views/address.xhtml` | Packages screens directly inside the flow directory |
| **Absolute** | `view="/WEB-INF/views/shared/address.xhtml"` | `/WEB-INF/views/shared/address.xhtml` | Explicitly identifies a shared resource in the webapp |
| **Logical name** | `view="checkout/address"` | Via Spring MVC `ViewResolver` → e.g. `/WEB-INF/views/checkout/address.jsp` | Decouples file layout from flow XML |

Do not infer from this table that every project can immediately render all three formats out of the box. Each style requires its corresponding resource/view resolution mechanism.

```mermaid
flowchart TD
    S["view-state: enterShippingAddress"] --> C{"How is view declared?"}
    C -->|"Relative"| R["views/address.xhtml"]
    C -->|"Absolute"| A["/WEB-INF/views/shared/address.xhtml"]
    C -->|"Logical name"| L["checkout/address"]
    R --> RR["Resource alongside the flow directory"]
    A --> AA["Resource from the webapp root"]
    L --> V["Spring MVC ViewResolver"]
    V --> T["Actual template, e.g. /WEB-INF/views/checkout/address.jsp"]
    RR --> H["Render HTTP response"]
    AA --> H
    T --> H
```

## 6. Practical Example: A Checkout Flow Using Screens in Different Locations

A system may span multiple UI generations:

- A legacy address form sitting directly inside the flow.
- A terms screen shared across multiple journeys.
- A newer order confirmation screen using the shared Spring MVC layout.

Suppose the directory structure is:

```text
src/main/webapp/
└── WEB-INF/
    ├── flows/
    │   └── checkout/
    │       ├── checkout-flow.xml
    │       └── address-form.xhtml
    └── views/
        ├── shared/
        │   └── terms.xhtml
        └── checkout/
            └── review.jsp
```

In this example, the application has view/resource resolution configured for each path used in the flow. When combining multiple styles in one flow, confirm that `ViewFactoryCreator`/resolvers support all of them as expected.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterAddress" view="address-form.xhtml">
        <transition on="next" to="readTerms" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="readTerms"
                view="/WEB-INF/views/shared/terms.xhtml">
        <transition on="accept" to="reviewOrder" />
        <transition on="back" to="enterAddress" />
    </view-state>

    <view-state id="reviewOrder"
                view="checkout/review">
        <transition on="back" to="enterAddress" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

User flow:

```mermaid
stateDiagram-v2
    [*] --> enterAddress
    enterAddress --> readTerms: next
    readTerms --> reviewOrder: accept
    readTerms --> enterAddress: back
    reviewOrder --> enterAddress: back
    reviewOrder --> completed: confirm
    enterAddress --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

From the XML, we can read:

1. `enterAddress` uses a **relative view**, `address-form.xhtml` in the directory containing `checkout-flow.xml`.
2. `readTerms` uses an **absolute view**, `/WEB-INF/views/shared/terms.xhtml` from the webapp root.
3. `reviewOrder` uses a **logical view**, `checkout/review`; with an MVC resolver configured with `prefix=/WEB-INF/views/`, `suffix=.jsp`, it resolves to `/WEB-INF/views/checkout/review.jsp`.
4. `next`, `accept`, `back`, `confirm`, and `cancel` are **events**; `to="..."` is a target state ID. Events do not change how a state determines its `view`.

**Note on runnability:** This is a model illustrating the three naming styles; an actual application needs renderers and resolvers that support both XHTML and JSP files simultaneously. Do not assume that merely placing these files in a project causes Web Flow to auto-configure every template engine. For a consistent project, choose **one view technology** and adapt all three examples to that technology.

### Does Using `model` Differ Across the Three Styles?

There is no difference in the *meaning of `model`*. The view path only decides where to render; binding, validation, and scopes are still controlled by Spring Web Flow according to the state, model, and transitions.

Example:

```xml
<on-start>
    <evaluate expression="checkoutService.newDraft()"
              result="flowScope.orderDraft" />
</on-start>

<view-state id="enterAddress"
            view="checkout/address"
            model="orderDraft">
    <transition on="next" to="reviewOrder" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

`orderDraft` is placed in `flowScope` to keep the draft across multiple states; `view="checkout/address"` only selects the template. The form can send the `next` event via `_eventId_next`, and the framework runs binding/validation according to the configuration before transitioning. If the data is invalid, re-rendering the view is the result of form processing, not a path error.

## 7. When Should You Choose Which Style?

### Scenario A: An Independent Flow with Three Dedicated Screens

Prefer **flow-relative views** if all three screens always travel with the flow and are rarely reused elsewhere in the system. Opening the flow directory lets you see nearly all related XML and templates at a glance.

### Scenario B: A Shared Terms Screen Across Multiple Flows

An **absolute view** can clearly express a shared resource location inside the webapp. If the directory structure is expected to stay stable, this is easy to read and verify against the physical file.

### Scenario C: A Spring MVC Application with Existing Naming Conventions and `ViewResolver`

Prefer **logical view names** if you want consistency with how regular controllers return view names; file paths can be changed by updating the resolver without largely affecting flow definitions.

There is no need to force one rigid rule across every system. What matters is that **the resolution mechanism is explicitly configured**, view names are predictable, and actual render testing is part of your change workflow.

## 8. Common Misconceptions

### Confusing Resource Paths with Browser URLs

If the user is at `/checkout?execution=e1s2`, the relative path `address-form.xhtml` is **not appended to `/checkout`**. It is resolved based on the flow definition location and the resource/view resolution mechanism. The flow execution URL handles routing and state management, not template directory structure.

### Confusing a Leading `/` with a Logical View Name

```xml
<view-state id="reviewOrder"
            view="/WEB-INF/views/checkout/review.jsp" />
```

This is an absolute resource path declaration. Meanwhile:

```xml
<view-state id="reviewOrder"
            view="checkout/review" />
```

is normally designed as a logical name when an MVC `ViewResolver` is present. Do not manually add `/WEB-INF/views/` prefixes to every view name if the resolver already has a `prefix`, as that can produce duplicated paths or route the view to another resolver.

### Configuring `ViewResolver` for MVC Controllers and Assuming Web Flow Automatically Uses It

Regular controllers may render `checkout/review` successfully while `view-state` still reports a missing view if the Web Flow configuration has not attached `MvcViewFactoryCreator` with the appropriate resolvers. Check both the **MVC configuration** and **flow-builder-services**.

### Omitting the Extension When Using Flow-Relative Resources

```xml
<view-state id="enterAddress" view="address-form" />
```

You cannot assume this automatically becomes `address-form.xhtml`. With a resource-based view configuration that requires filenames, omitting the extension will cause resolution to fail. When using the resource-path approach, write the view ID in the exact resource format expected by your active resolver.

### Confusing `transition.to` with a View Path

```xml
<!-- Wrong if there is no state ID named checkout/review -->
<transition on="next" to="checkout/review" />
```

If the target state is `reviewOrder`, you must use:

```xml
<transition on="next" to="reviewOrder" />
```

Then the `reviewOrder` state can select its view via `view="checkout/review"`.

### The Screen Renders, but Events Do Not Fire

Rendering the right template only confirms **view resolution**. A request that resumes the flow also needs the active execution key and a valid event, such as a button:

```html
<button type="submit" name="_eventId_next">Next</button>
```

If clicking the button leaves you on the current screen, distinguish between **binding/validation** errors and **transition/event** errors instead of blaming everything on the view ID.

## 9. Step-by-Step Debugging Checklist

When the application reports a missing view or renders the wrong page, check in order:

| Checkpoint | Question | Example finding |
| --- | --- | --- |
| **Current state** | Did the flow enter the expected state to render? | `next` should move to `reviewOrder`, but logs show the flow is still in `enterAddress` |
| **View ID** | Is `view` declared, or is the conventional name being used? | Renamed `id` but forgot to map `view` |
| **Identifier type** | Did you intend a relative resource, absolute resource, or logical name? | `checkout/review` is being treated as a relative path |
| **Flow definition location** | Where does the flow XML file reside? | Relative path accidentally resolves against another folder |
| **Webapp root** | Does the absolute resource exist from the webapp root? | Missing `/WEB-INF/` or placed in the wrong folder |
| **View resolver** | Which resolver is Web Flow actually using? | Forgot `MvcViewFactoryCreator` or wired the wrong resolver |
| **Template engine** | Does the resolver support the chosen template type? | JSP resolver configured while the view is XHTML |
| **Packaging** | Is the file included in the runtime artifact? | Exists in the source tree but missing after WAR build |

For logical names, inspect the exact transformation chain:

```text
view="checkout/review"
        |
        v
InternalResourceViewResolver
        |
        +-- prefix: /WEB-INF/views/
        +-- view name: checkout/review
        +-- suffix: .jsp
        |
        v
/WEB-INF/views/checkout/review.jsp
```

For relative views, check:

```text
Flow definition:
  /WEB-INF/flows/checkout/checkout-flow.xml

View ID:
  views/address-form.xhtml

Expected target resource:
  /WEB-INF/flows/checkout/views/address-form.xhtml
```

Checking the expected target resource is the fastest way to catch misplaced files and relative-vs-absolute path mix-ups.

## 10. Testing View Identifiers and Navigation

To confirm the configuration is correct, separate two kinds of tests:

**Flow logic tests**

Start a `FlowExecution`, assert the active state, and fire events to verify transitions. For example, `next` must move from `enterAddress` to `readTerms`, and `accept` to `reviewOrder`. These tests catch mistaken `state ID` and `transition.to` values.

**View integration tests**

Boot the application with the flow registry, view factory, MVC resolvers, and actual resources. Send HTTP requests to render each step and verify the returned template is correct. Tests that only validate XML transitions **cannot confirm** that `/WEB-INF/views/checkout/review.jsp` actually exists and is selected by the resolver.

Expectation table for the example:

| Scenario | Expected state | Expected view |
| --- | --- | --- |
| Start flow | `enterAddress` | `address-form.xhtml` alongside the flow |
| Send `next` | `readTerms` | `/WEB-INF/views/shared/terms.xhtml` |
| Send `accept` | `reviewOrder` | Logical name `checkout/review` → matching resolver |
| Send `back` from `reviewOrder` | `enterAddress` | Re-renders `address-form.xhtml` |
| Send `confirm` | `completed` | Flow ends, no `view-state` waiting |

If the flow uses JSP in real deployment, render tests should run under a servlet container setup that supports JSP; a test using only a mock context might not fully execute template rendering.

## 11. Practice Exercise

Given the directory layout:

```text
src/main/webapp/
└── WEB-INF/
    ├── flows/
    │   └── profile/
    │       ├── profile-flow.xml
    │       └── views/
    │           └── edit.xhtml
    └── views/
        ├── common/
        │   └── terms.xhtml
        └── profile/
            └── summary.jsp
```

The application has `MvcViewFactoryCreator` wired with a JSP-style MVC resolver, `prefix="/WEB-INF/views/"`, `suffix=".jsp"`.

Fill in the three `view` values:

1. State `editProfile` wants to display the XHTML file at `views/edit.xhtml` **relative to the flow**.
2. State `acceptTerms` wants to display `/WEB-INF/views/common/terms.xhtml` using an **absolute path**.
3. State `profileSummary` wants to display the JSP `summary.jsp` via a **logical view name**.

**Reference answers**:

```xml
<!-- 1. Relative path -->
<view-state id="editProfile" view="views/edit.xhtml" />

<!-- 2. Absolute path from the webapp root -->
<view-state id="acceptTerms"
            view="/WEB-INF/views/common/terms.xhtml" />

<!-- 3. Logical name, requires a matching MVC resolver -->
<view-state id="profileSummary" view="profile/summary" />
```

An additional thing to verify in a real application is whether the renderers/resolvers support both XHTML resources and logical JSP views together. If not, switch to one unified view mechanism or add the corresponding resolver in a controlled way.

## 12. Key Takeaways

- `view-state.id` identifies the **state**; `view-state.view` identifies the **view**. The two values may be identical or different.
- **Relative views** are resolved from the flow definition file's location, e.g., `view="views/edit.xhtml"`.
- **Absolute views** start with `/` and specify a resource path from the webapp root, e.g., `view="/WEB-INF/views/common/terms.xhtml"`.
- **Logical view names** require an appropriate resolution mechanism, typically `MvcViewFactoryCreator` using a Spring MVC `ViewResolver`, e.g., `view="profile/summary"`.
- Choosing the right view only solves **rendering**; events, transitions, binding, validation, flow scope, and session handling must still be defined separately for the web journey.

### References

- [Spring Web Flow Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#rendering-views): view lookup conventions and view declaration options.
- [Spring Web Flow Reference Guide — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#spring-mvc-integration): linking Spring MVC view resolution with Spring Web Flow.
