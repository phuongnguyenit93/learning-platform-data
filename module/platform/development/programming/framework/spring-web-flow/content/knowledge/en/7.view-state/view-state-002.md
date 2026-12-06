# Mapping `state ID` to a `view` Identifier in Spring Web Flow

## Lesson Objectives

In Spring Web Flow, a step in a web journey can be declared concisely using `<view-state>`. For the framework to display the right UI, you need to understand how a **state name** (`state ID`) maps to a **view identifier** (`view ID`), and from that identifier to the **actual UI resource**.

After this lesson, you will be able to:

- Explain the default convention when `<view-state>` does not have a `view` attribute.
- Use `view="..."` to select a view whose name differs from the state ID, using a relative path, absolute path, or logical name.
- Distinguish between `flow ID`, `state ID`, `view ID`, template name, the URL used to access the flow, and a transition's target.
- Configure view resolution when integrating Spring Web Flow with Spring MVC.
- Diagnose why a flow has entered the right state yet the application still fails to render the expected screen.

## 1. Three Names with Different Roles

Consider a service registration journey (`registration`) with a contact entry step:

```xml
<view-state id="collectContact" view="registration/contact-form">
    <transition on="next" to="reviewContact" />
</view-state>
```

In this declaration:

| Element | Example value | Purpose |
| --- | --- | --- |
| **Flow ID** | `registration` | Identifies the entire journey registered in `FlowRegistry`. |
| **State ID** | `collectContact` | Identifies the **current step** in the flow, referenced by transitions via `to="collectContact"`. |
| **View ID** | `registration/contact-form` | Tells Web Flow **which view** to render when entering the state. |
| **View resource** | `/WEB-INF/views/registration/contact-form.jsp` | The actual file that a Spring MVC `ViewResolver` may select via prefix/suffix rules. |

These are four separate layers of information. The `state ID` determines **where the flow is currently positioned**; the `view ID` determines **which UI is displayed**. A logical view ID can be turned into a file path by a `ViewResolver`; the exact file name depends on the view configuration.

**Do not confuse `state ID` with an HTTP URL.** The URL to launch or resume a flow is determined by the Web Flow/Spring MVC integration layer and the flow execution. Similarly, `to="reviewContact"` in a transition is a **target state**, not a JSP path or view name.

## 2. Default Convention: Omitting `view` Uses the State ID

Minimal example:

```xml
<view-state id="enterContact">
    <transition on="next" to="reviewContact" />
</view-state>
```

Web Flow uses the convention **`state ID` → corresponding view identifier**. With traditional packaging, Web Flow looks for the view in the flow's working directory—the directory containing the flow definition.

Suppose the webapp structure looks like this:

```text
src/main/webapp/
└── WEB-INF/
    └── flows/
        └── registration/
            ├── registration.xml
            ├── enterContact.xhtml
            └── reviewContact.xhtml
```

If `registration.xml` declares `id="enterContact"` and Web Flow is configured for XHTML resources in that directory, this convention can render `/WEB-INF/flows/registration/enterContact.xhtml`. The `.xhtml` extension comes from the view technology/resource resolution configuration, **not because Spring Web Flow requires XHTML by default**.

This convention keeps the XML concise when each state has a view with the same name. However, changing `id` affects two things: the state name referenced by transitions and the view identifier inferred by default. Therefore, when renaming a state, check both related transitions and the resolved view.

### Illustration of the Resolution Flow

```mermaid
flowchart TD
    A["Flow enters view-state"] --> B{"Has view attribute?"}
    B -- "No" --> C["Derive view ID by convention from state ID"]
    B -- "Yes" --> D["Use declared view ID"]
    C --> E["View resolution mechanism"]
    D --> E
    E --> F["Resource path or Spring MVC View"]
    F --> G["Render HTTP response; flow waits for event"]
```

Importantly, **view mapping happens during state rendering**. It does not emit an event, trigger a transition, or change the active state.

## 3. Explicitly Specifying a View with the `view` Attribute

If a business-oriented state name does not match the file/template name, declare `view`:

```xml
<view-state id="collectContact" view="enterContact.xhtml">
    <transition on="next" to="reviewContact" />
</view-state>
```

Here:

- `collectContact` is still the **state ID**.
- `enterContact.xhtml` is the **view ID** to render.
- The transition `to="reviewContact"` still points to a state; there is no required link between the name `reviewContact` and a file name.

According to the Spring Web Flow documentation, there are three common groups of view IDs.

### 3.1. View ID Relative to the Flow Directory

```xml
<view-state id="collectContact" view="enterContact.xhtml" />
```

If the flow definition resides at `/WEB-INF/flows/registration/registration.xml`, the relative path `enterContact.xhtml` points to the resource alongside the flow:

```text
/WEB-INF/flows/registration/enterContact.xhtml
```

This approach works well when **packaging a flow and its related screens in the same directory**. Using `.xhtml`, `.jsp`, or another resource extension depends on the actual view renderer. In this example, `.xhtml` is only an illustration for a compatible XHTML configuration.

### 3.2. Absolute View ID from the Webapp Root

```xml
<view-state id="collectContact"
            view="/WEB-INF/flows/registration/enterContact.xhtml" />
```

A path starting with `/` is resolved from the **webapp resource root**, rather than being appended to the flow directory. This style is useful when you want to state a resource path explicitly or use a resource outside the flow definition directory.

Do not confuse `/WEB-INF/...` with a URL that a browser can request directly: `WEB-INF` is normally not served directly by the web container. The resource is still rendered through the server-side view mechanism.

### 3.3. Logical View ID Resolved by a Spring MVC `ViewResolver`

```xml
<view-state id="collectContact"
            view="registration/contact-form" />
```

When Web Flow is configured to use Spring MVC `ViewResolver` beans, the string `registration/contact-form` can be a **logical view name** instead of a file name. For example, a resolver with:

```text
prefix = /WEB-INF/views/
suffix = .jsp
```

resolves that logical view to:

```text
/WEB-INF/views/registration/contact-form.jsp
```

Here, there is no need to place the JSP file inside the flow definition directory. The actual mapping depends on the `ViewResolver`, the template engine, and the configured resolver order.

### Comparison Table

| Declaration in `view-state` | Meaning | Primary dependencies |
| --- | --- | --- |
| `id="enterContact"` without `view` | Uses the conventional view ID from the state ID | State name, view resolution rules |
| `view="enterContact.xhtml"` | Resource relative to the flow directory | Flow definition location, resource resolver |
| `view="/WEB-INF/flows/registration/enterContact.xhtml"` | Absolute resource path from the webapp root | Packaged resource path |
| `view="registration/contact-form"` | Logical name, when using a matching Spring MVC `ViewResolver` | `ViewResolver` configuration, prefix/suffix, or template engine |

**Note:** A string like `registration/contact-form` does not automatically guarantee interpretation by an MVC resolver. If the application has not configured Web Flow to use that resolver, the default mechanism may treat the string as a relative path and fail to locate the view.

## 4. End-to-End Example: Business-Named States, UI-Named Views

Consider a two-screen flow for entering and reviewing information. In the example below, one view uses convention and the other is specified explicitly:

```text
WEB-INF/
└── flows/
    └── registration/
        ├── registration.xml
        ├── enterContact.xhtml
        └── contactSummary.xhtml
```

Contents of `registration.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterContact">
        <transition on="next" to="reviewContact" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="reviewContact" view="contactSummary.xhtml">
        <transition on="edit" to="enterContact" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Assuming Web Flow is configured to render the corresponding XHTML resources:

1. The flow starts at `enterContact` (the first state). Without a `view` attribute, Web Flow infers the view from `enterContact` and renders `enterContact.xhtml`.
2. When the form sends the `next` event, the transition moves the flow to `reviewContact`.
3. `reviewContact` has `view="contactSummary.xhtml"`, so the rendered UI is `contactSummary.xhtml`, **not** `reviewContact.xhtml`.
4. The `edit` event from the review screen returns to state `enterContact`; the `confirm` event moves to `completed`.

Diagram showing the two independent relationships:

```mermaid
flowchart LR
    A["State: enterContact"] -- "conventional view ID" --> B["enterContact.xhtml"]
    C["State: reviewContact"] -- "explicit view" --> D["contactSummary.xhtml"]
    A -- "next" --> C
    C -- "edit" --> A
```

**A reminder about form data:** the example above only illustrates view mapping and transitions. If the input screen needs to preserve data for review, you must declare a model and manage scope/binding/validation appropriately. Having valid views for both states **does not automatically ensure form data is preserved across steps**.

## 5. Connecting to a `ViewResolver` in Spring MVC

In an application already using Spring MVC, you often keep templates centrally under `/WEB-INF/views/` and want all views, including Web Flow views, to follow the same convention.

The XML configuration example below belongs **in a Spring bean configuration file that declares the `webflow` and `beans` namespaces**:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:location path="/WEB-INF/flows/registration/registration.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services
        id="flowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator" />

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers" ref="registrationViewResolver" />
</bean>

<bean id="registrationViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/" />
    <property name="suffix" value=".jsp" />
</bean>
```

With this illustrative configuration, the flow can declare:

```xml
<view-state id="enterContact"
            view="registration/contact-form">
    <transition on="next" to="reviewContact" />
</view-state>

<view-state id="reviewContact"
            view="registration/contact-review">
    <transition on="back" to="enterContact" />
</view-state>
```

And the views can be resolved to:

```text
/WEB-INF/views/registration/contact-form.jsp
/WEB-INF/views/registration/contact-review.jsp
```

`MvcViewFactoryCreator` is the component that connects Web Flow to Spring MVC's view system. Full MVC integration also requires components such as `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter` so HTTP requests are handled through flows. The snippet above **focuses only on view resolution**.

If the application uses Thymeleaf or another template engine, use the corresponding resolver. Do not copy a JSP `InternalResourceViewResolver` configuration and expect it to automatically render every template type.

**When to use which approach?** If a flow module packages each screen right beside its XML, flow-relative paths are easy to inspect. If the project already shares a unified `views/...` structure with Spring MVC, using logical view names lets you reuse resolver configuration and reduces coupling to file locations during refactoring.

## 6. One Template Can Be Used by Multiple States

There is no rule requiring "one state per single UI file." Two states can render the same template:

```xml
<view-state id="editShippingAddress"
            view="checkout/address"
            model="shippingAddress">
    <transition on="next" to="editBillingAddress" />
</view-state>

<view-state id="editBillingAddress"
            view="checkout/address"
            model="billingAddress">
    <transition on="next" to="reviewOrder" />
</view-state>
```

Both states use `checkout/address` while having **their own IDs, their own models, and their own transitions**. When sharing a view, the template must be designed to display the right labels and data for each state's context.

Conversely, **two states cannot share the same ID within the same flow**. A `state ID` must be unique so Web Flow can unambiguously determine a transition's target state. Across different flows, the same state ID can have independent meanings.

This rule is helpful when designing multi-step journeys or subflows: reusing a view is a UI decision; reusing state names across flows is an internal identification concern; do not mix those two decisions.

## 7. Common Mapping Mistakes

### Case A: Renaming `state ID`, Forgetting to Update or Declare `view`

Before:

```xml
<view-state id="enterContact" />
```

After editing:

```xml
<view-state id="collectContact" />
```

If the template is still named `enterContact.xhtml` and there is no additional mapping configuration, Web Flow will look for a view named `collectContact`. Specify it explicitly:

```xml
<view-state id="collectContact" view="enterContact.xhtml" />
```

And update any transitions pointing to the old ID if the state was truly renamed.

### Case B: Confusing Relative and Absolute Paths

```xml
<!-- Relative to the flow directory -->
<view-state id="details" view="details.xhtml" />

<!-- Absolute from the webapp root -->
<view-state id="details" view="/WEB-INF/views/details.xhtml" />
```

These two declarations are not equivalent. When encountering a missing-resource error, check the **actual path of the flow definition**, the location of the view, and the active view resolution mode.

### Case C: Assuming MVC's `ViewResolver` Always Applies Automatically

You may have configured `InternalResourceViewResolver` for MVC controllers while the flow uses a different view resolver. In that case, `view="registration/contact-form"` will not necessarily turn into `/WEB-INF/views/registration/contact-form.jsp`.

Check `flow-builder-services`, `MvcViewFactoryCreator`, and the `viewResolvers` list passed into Web Flow.

### Case D: Confusing `transition.to` with `view`

Semantically wrong:

```xml
<view-state id="enterContact" view="registration/contact-form">
    <transition on="next" to="registration/contact-review" />
</view-state>
```

If the flow has no state named `registration/contact-review`, the transition has no valid target state. The right way is to reference a state and let that state select its view:

```xml
<view-state id="enterContact" view="registration/contact-form">
    <transition on="next" to="reviewContact" />
</view-state>

<view-state id="reviewContact" view="registration/contact-review" />
```

### Case E: View Resolves, but Events Are Not Received

Seeing the form appear only proves **view rendering succeeded**. For the flow to continue, the submitted request must belong to the corresponding flow execution and carry an event the state can handle, such as `_eventId_next`.

Example submit button name in HTML:

```html
<button type="submit" name="_eventId_next">Next</button>
```

Naming the view file correctly does not create transitions; conversely, a valid transition cannot fix a missing template. Verify **view resolution** and **event/transition handling** separately.

## 8. Troubleshooting Checklist When the Wrong Screen Appears or a Template Is Missing

| Check step | Question to answer | Clues that narrow down the issue |
| --- | --- | --- |
| 1. Active state | Did the flow actually enter the expected `view-state`? | An event routed to another state or a transition is missing |
| 2. State ID | Is `id` accurate and unique within the flow? | Renaming a state broke transition references |
| 3. `view` attribute | Is `view` declared, and what is its exact value? | Without `view`, convention from the state ID is used |
| 4. Path | Is the view a relative resource, absolute resource, or logical name? | Pointing to the wrong flow/webapp directory |
| 5. Resolver | Which `ViewResolver` is Web Flow using? | Mismatched prefix/suffix or resolver |
| 6. Resource | Is the template packaged in the right location at runtime? | File does not exist or filename casing mismatch |
| 7. Render/event | Does the page fail immediately on render or only after submit? | Those two phases have different root causes |

If you can run integration tests, verify both layers:

1. **Flow test:** start the flow, assert the current state; send an event and verify the next state.
2. **Render test:** start the flow with the actual MVC/view configuration and verify the selected view/template. A test that only simulates events without initializing `ViewResolver` is **not sufficient** to guarantee JSP or template paths are correct.

For example, with the scenario in section 4, the expectations are:

- Enter `enterContact` → conventional view `enterContact` → template `enterContact.xhtml` in the illustrative configuration.
- Event `next` → state `reviewContact` → view `contactSummary.xhtml`.
- Event `edit` → returns to state `enterContact`, then re-renders the corresponding view.
- Rename ID to `collectContact` without updating the mapping → tests detect the resource no longer matches by convention.

## 9. Summary and Practice

In Spring Web Flow, **`state ID` is the identity of a step in the flow; `view ID` is the instruction for selecting the UI**. If `view` is omitted, the framework applies convention based on the state ID. When `view` is specified, you can point to a flow-relative resource, an absolute webapp resource, or a logical name resolved by Spring MVC. The `ViewResolver` and view factory configuration determine how that identifier becomes a rendered UI.

**Exercise:** A flow located at `/WEB-INF/flows/checkout/checkout.xml` defines this state:

```xml
<view-state id="confirmOrder" view="review.jsp">
    <transition on="edit" to="editOrder" />
</view-state>
```

Answer the following:

1. What is the ID of the current state? What is the View ID?
2. With flow-relative resource resolution configured, where will the framework look for `review.jsp`?
3. If changed to `view="/WEB-INF/views/checkout/review.jsp"`, which root is the path resolved from?
4. If you want to use `view="checkout/review"` with template `/WEB-INF/views/checkout/review.jsp`, which mechanism must you configure?
5. Which state does the `edit` event look for? Is it required to match the view file name?

Reference answers: (1) `confirmOrder` and `review.jsp`; (2) `/WEB-INF/flows/checkout/review.jsp`; (3) the webapp root; (4) an appropriate `ViewResolver` wired through `MvcViewFactoryCreator`; (5) state `editOrder`, independent of the view ID.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Rendering Views, Sections 13.1–13.2](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#rendering-views): state ID convention, relative, absolute, and logical view IDs.
- [Spring Web Flow 3.0.2 Reference Guide — Spring MVC Integration, View Resolution Section](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#spring-mvc-integration): configuring `MvcViewFactoryCreator` and `ViewResolver` integration.
