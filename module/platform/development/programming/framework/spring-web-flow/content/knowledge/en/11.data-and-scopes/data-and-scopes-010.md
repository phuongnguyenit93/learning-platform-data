# Variable Lookup Order When Scope Is Omitted

In the **Data and Scopes** chapter, this lesson explains how Spring Web Flow resolves a variable when an expression references its name without a scope prefix. This rule matters when a flow holds data across multiple lifecycles: `request`, `flash`, `view`, `flow`, and `conversation`. The **SPRING_WEB_FLOW** module uses states, events, transitions, and subflows to drive multi-step journeys; understanding lookup order ensures expressions always retrieve the right data throughout that journey.

## 1. Why Can One Variable Name Point to Multiple Objects?

A flow can simultaneously hold multiple objects with the same name in different scopes. For instance, `customer` could be temporary data from the current request, data carried across a redirect, screen-specific display data, the customer being edited in the flow, or a customer shared with a subflow.

When writing `customer.name`, readers cannot see which scope holds the variable. If multiple scopes contain `customer`, the outcome depends on Spring Web Flow's search order. A variable in a higher-priority scope can shadow a same-named variable in a lower-priority scope.

To prevent confusion, master two things: the lookup order when scope is omitted, and how to specify scope explicitly whenever business meaning depends on a specific data lifecycle.

## 2. Lookup Order for Unqualified Variables

In expressions evaluated by Spring Web Flow, when referencing a variable name without a scope prefix, Web Flow searches in the following order:

1. `requestScope`
2. `flashScope`
3. `viewScope`
4. `flowScope`
5. `conversationScope`

**The first scope containing that variable name is used.** If a scope does not contain the variable, Web Flow continues searching the next scope. If none of the scopes above contain it, the expression cannot resolve the variable and typically triggers an expression evaluation error.

You can visualize the lookup order like this:

```mermaid
flowchart TD
    A["Expression references customer"] --> B{"Does requestScope have customer?"}
    B -- "Yes" --> R["Use requestScope.customer"]
    B -- "No" --> C{"Does flashScope have customer?"}
    C -- "Yes" --> F["Use flashScope.customer"]
    C -- "No" --> D{"Does viewScope have customer?"}
    D -- "Yes" --> V["Use viewScope.customer"]
    D -- "No" --> E{"Does flowScope have customer?"}
    E -- "Yes" --> L["Use flowScope.customer"]
    E -- "No" --> G{"Does conversationScope have customer?"}
    G -- "Yes" --> K["Use conversationScope.customer"]
    G -- "No" --> X["Variable cannot be resolved"]
```

This is the variable-resolution rule inside Web Flow expressions. Do not generalize it to Java, Spring bean injection, every template engine, or other expression languages. A Thymeleaf/JSP template may use its own model-access mechanism; pass display data through the model and use your template's exact syntax.

## 3. Example When Multiple Scopes Share the Same Name

Suppose a running flow holds the following values at once:

| Scope | Variable `customer` holds |
|---|---|
| `requestScope` | Temporary customer object taken from the current request |
| `flashScope` | Customer just carried across a redirect |
| `viewScope` | Customer draft currently displayed |
| `flowScope` | Customer belonging to the application under processing |
| `conversationScope` | Shared customer used by parent flow and subflows |

When an expression says `customer.name`, Web Flow reads `requestScope.customer.name` because `requestScope` is searched first. The other values are ignored during that lookup. If `requestScope` lacks `customer`, Web Flow checks `flashScope`, followed in order by `viewScope`, `flowScope`, and `conversationScope`.

Example in flow XML:

```xml
<view-state id="editCustomer" view="customer/edit">
    <on-render>
        <evaluate expression="customer.name"
                  result="viewScope.displayName"/>
    </on-render>
</view-state>
```

The expression `customer.name` depends on which scope happens to hold `customer` at render time. If the goal is the customer name of the record being processed in the flow, write it explicitly:

```xml
<evaluate expression="flowScope.customer.name"
          result="viewScope.displayName"/>
```

Once `flowScope.customer` is specified, Web Flow does not need to search request, flash, or view scope to pick `customer`. This makes data intent clear and prevents a temporary variable from accidentally shadowing a business object.

## 4. Distinguishing Variable Lookup from Result Storage Target

The lookup order above applies when **reading an unqualified variable name**. When storing an action's result or creating data that must live for a specific lifecycle, always specify the target scope explicitly.

Example:

```xml
<evaluate expression="customerQuery.findById(flowScope.customerId)"
          result="flowScope.customer"/>

<evaluate expression="slotQuery.findAvailable(flowScope.bookingDate)"
          result="viewScope.availableSlots"/>
```

In the first example, the customer result is saved into `flowScope.customer` because multiple states in the same flow need it. In the second example, the slot list serves only the current screen, so it is saved into `viewScope.availableSlots`.

Do not rely on an unqualified variable name to infer where a result will be stored. Using explicit scopes in `result` makes clear to readers how long data stays alive and who can access it.

## 5. Reach and Lifecycle of Each Scope

| Scope | Overview of lifecycle | Example usage |
|---|---|---|
| `requestScope` | Within the current request | Temporary data serving only one request processing turn. |
| `flashScope` | Temporary data retained across a redirect or until the next render | Completion notice or info carried after a redirect. |
| `viewScope` | Within the lifecycle of one `view-state`, including postbacks/re-renders of that state | Selection lists and auxiliary screen data. |
| `flowScope` | Throughout the entire flow execution | Business forms and data needed across multiple states. |
| `conversationScope` | Within the conversation of the flow and related subflows | Context shared between parent flow and child flows. |

The shorter a scope's lifetime, the less likely its data is to interfere with other steps. Conversely, data in `flowScope` or `conversationScope` lives longer and is reachable from many states. Put data in longer scopes only when the business logic genuinely requires it.

Do not confuse Web Flow's `requestScope` with the full HTTP request API. When you need to read HTTP parameters, headers, or session via servlet infrastructure, use the appropriate API on `externalContext`. `requestScope` is Web Flow's expression data map with its own lifecycle.

## 6. When Is Using an Unqualified Variable Name Acceptable?

Omitting the scope prefix can be convenient in short expressions, especially when a variable name exists in only one scope or scope does not affect business meaning. However, in multi-step flows, data spans multiple lifecycles, so omitting scope easily creates hidden dependencies.

You may omit the scope name when all of the following hold:

- The variable name appears in only one scope when the expression is evaluated.
- The data's lifecycle is obvious from nearby context.
- Adding a same-named variable to a higher-priority scope would not alter business results.

For critical data such as customer, booking, permissions, pricing, payment status, or confirmation results, write the scope explicitly. An explicit expression is slightly longer, yet prevents subtle bugs as the flow grows.

## 7. Example in a Multi-Step Booking Flow

Suppose a booking flow holds a `booking` form in flow scope. The slot-selection screen holds `availableSlots` in view scope. When the user confirms, the service must operate on the flow's booking form, not a same-named variable injected into the request.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking"
         class="com.example.booking.BookingForm"/>

    <view-state id="chooseSlot"
                view="booking/choose-slot"
                model="flowScope.booking">
        <on-render>
            <evaluate expression="slotQueryService.findAvailable(flowScope.booking.date)"
                      result="viewScope.availableSlots"/>
        </on-render>

        <transition on="continue" to="review">
            <evaluate expression="bookingValidator.validate(flowScope.booking, messageContext)"/>
        </transition>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="chooseSlot"/>
        <transition on="confirm" to="completed">
            <evaluate expression="bookingCommandService.confirm(flowScope.booking)"/>
        </transition>
    </view-state>

    <end-state id="completed" view="booking/confirmation"/>
</flow>
```

In this example, `booking` is declared via `<var>`, making it flow data. Expressions use `flowScope.booking` to pinpoint the form being confirmed. `availableSlots` is display data private to the view, so it lives in `viewScope`. Even if a request happens to introduce a variable named `booking`, the explicit reference still points to the form in flow scope.

This XML snippet illustrates how to write scopes in expressions; bean names, form classes, validators, services, and views must be replaced with your application's real components.

## 8. What Bugs Can Duplicate Variable Names Cause?

When multiple scopes share the same name, bugs often do not appear immediately. The flow may run fine until a request, redirect, or subflow introduces a variable with the same name in a higher-priority scope. At that moment, the exact same `customer` expression can return a different object than before.

| Situation | Risk |
|---|---|
| Request adds `booking` sharing name with `flowScope.booking` | Expression `booking` can mistakenly read request data. |
| Flash scope has `message` sharing name with screen data | An unqualified expression may read the flash notice instead of intended data. |
| Both view scope and flow scope hold `selectedPlan` | Rendering may pick the view's temporary choice instead of the business choice kept in the flow. |
| Subflow and parent flow share generic names in conversation | Readers struggle to tell which lifecycle holds the shared data. |
| Refactoring adds a temporary variable to request scope | Earlier unqualified expressions change behavior without modifying the expressions themselves. |

Specifically, never use unqualified lookups for authorization decisions, resource ownership checks, or pricing calculations. Fetch the authoritative object from its explicit scope or reload it from a service using a verified identifier, then check permissions in the business layer.

## 9. Naming Conventions and Data Organization

In addition to explicit scopes, reduce collisions by picking role-revealing names:

| Suggested name | Meaning | Typical scope |
|---|---|---|
| `bookingForm` | Form data for the booking journey | `flowScope` |
| `availableSlotOptions` | Time-slot options for display | `viewScope` |
| `confirmationNotice` | Post-action transition notice | `flashScope` |
| `currentStepInput` | Temporary data used only in the request | `requestScope` |
| `sharedCustomerContext` | Customer context shared with subflows | `conversationScope` |

You do not need to prefix every variable name with a scope name if the name is already clear, though expressions accessing critical data should still state the scope. Variable names convey content; scope prefixes convey lifecycle and storage location.

## 10. Testing the Lookup Order

You can verify the rule using a test flow that places the same variable name in multiple scopes. Assign each a distinct recognizable value, then evaluate an unqualified expression alongside explicitly scoped expressions.

Sample test data:

```text
requestScope.label       = "request"
flashScope.label         = "flash"
viewScope.label          = "view"
flowScope.label          = "flow"
conversationScope.label  = "conversation"
```

Expected results:

| Expression | Expected result |
|---|---|
| `label` | `request` |
| `requestScope.label` | `request` |
| `flashScope.label` | `flash` |
| `viewScope.label` | `view` |
| `flowScope.label` | `flow` |
| `conversationScope.label` | `conversation` |

Next, remove `requestScope.label` and re-evaluate `label`; the result must be `flash`. Continue removing the highest-priority scope's variable one by one to verify the search order. Also test when the variable exists in no scope to confirm the app handles resolution errors cleanly.

When testing real flows, include these cases:

1. Start a new flow and confirm variables initialize in the intended scope.
2. Re-render the same `view-state` and verify view-scoped variables follow the expected lifecycle.
3. Fire an event causing a state transition and verify flow-scoped data survives.
4. Pass through a redirect carrying flash data and confirm it lasts only for the expected window.
5. Invoke a subflow and verify conversation-scoped data is shared properly.
6. Introduce a same-named variable in a higher-priority scope and verify unqualified expressions are shadowed per the rule.

## 11. How to Debug When an Expression Picks the Wrong Variable

When a view or transition receives the wrong value, investigate in this order:

1. Find every place where a variable with the same name is created or written into any scope.
2. Determine which scopes actually hold the variable when the expression executes.
3. Check against the order: `request`, `flash`, `view`, `flow`, `conversation`.
4. Rewrite the expression with an explicit scope if the business logic requires a specific object.
5. Inspect `result` targets to confirm data is being saved into the intended scope.
6. Re-test paths involving redirects, back navigation, subflows, and repeated requests.

Do not fix bugs by arbitrarily deleting a variable from another scope if another part of the flow still relies on it. Identify each piece of data's lifecycle first, then rename or qualify the scope explicitly at the access site.

## 12. Checklist When Writing Expressions

- [ ] Know clearly which scope creates each variable and which states it must survive across.
- [ ] Understand the unqualified lookup order: `request`, `flash`, `view`, `flow`, `conversation`.
- [ ] Ensure no unexpected same-named variable sits in a higher-priority scope.
- [ ] Use explicit scopes for business data, permissions, pricing, and transaction status.
- [ ] Specify the target scope in `result` when storing action outputs.
- [ ] Do not confuse Web Flow scopes with HTTP request/session or template engine EL mechanics.
- [ ] Test duplicate variable names, missing variables, redirects, and subflows.
- [ ] Handle variable resolution errors with diagnostic messages and logs.

## 13. Conclusion

When a Web Flow expression references a variable without a scope prefix, Web Flow searches `requestScope`, `flashScope`, `viewScope`, `flowScope`, and finally `conversationScope`; the first scope containing the variable determines the result. This rule is handy when names are unambiguous, yet can cause shadowing when multiple scopes share a name. For important data, specify scopes explicitly when reading and writing, choose scopes matching real lifecycles, and test shadowed-name scenarios so multi-step flows behave predictably.
