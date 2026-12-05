# Branching on Entered Data Using the next Function

A wizard often has steps that only need to be asked in certain cases. For example, when creating a customer profile, the user selects whether the customer is an individual or a business. An individual profile requires a date of birth; a business profile requires a tax ID. After the two branches, both proceed to a shared confirmation step.

Spring Shell 3.x's `ComponentFlow` supports this structure using the `next` function. Each component can decide the next component based on the data just entered. As a result, the interactive flow can skip irrelevant steps, follow multiple branches, and converge back onto a shared step.

## 1. Default flow and conditional flow

Without configuring `next`, `ComponentFlow` runs components in the order declared in the builder. For example:

~~~java
ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withStringInput("name")
            .name("Name")
            .and()
        .withStringInput("email")
            .name("Email")
            .and()
        .withConfirmationInput("confirm")
            .name("Confirm")
            .and()
        .build();
~~~

The execution order is `name` → `email` → `confirm`. This is a linear flow, suitable when every user must answer the same set of questions.

When a component needs to decide the next step, add `next(Function<Context, String>)` to the spec:

~~~java
.withStringInput("accountType")
    .name("Account type")
    .next(context -> {
        String value = context.getResultValue();
        return "business".equalsIgnoreCase(value)
                ? "businessDetails"
                : "personalDetails";
    })
    .and()
~~~

The function receives the context of the component that just completed and returns the ID of the next component. That ID is the string passed into `withStringInput(id)`, `withPathInput(id)`, `withSingleItemSelector(id)`, or the corresponding `with...` method.

## 2. Rules of the next function

`next` has the same meaning across the specs of `StringInput`, `PathInput`, `ConfirmationInput`, `SingleItemSelector`, and `MultiItemSelector`. The parameter's context type varies by component, while the return type is always `String`.

| Result of next | Behavior |
|---|---|
| Returns the ID of a declared component | Flow moves to the component with that ID |
| Returns `null` | Flow stops at the current step |
| Returns a non-existent ID | Flow also stops at the current step |
| No `next` configured | Flow continues in the builder's declared order |

Points to remember:

- The ID must match the exact ID used in `with...`.
- The target component must be declared in the same builder.
- `next` overrides the default sequential order for the current step.
- If you want two branches to converge, the final component of each branch must return the same ID.
- Do not use a misspelled ID to represent a business error: a non-existent ID stops the flow without displaying an automatic error message.

## 3. Branching directly from SingleItemSelector

When the user selects an item from a list, the value of the selected item can directly be the ID of the next branch. This is a clean way to avoid parsing free-form strings.

For example, the map passed to `selectItems` accepts `display name → item value` pairs:

~~~java
Map<String, String> routes = new LinkedHashMap<>();
routes.put("Individual customer", "personalDetails");
routes.put("Business customer", "businessDetails");
~~~

Inside `next`, read the selected item via `getResultItem()`:

~~~java
.withSingleItemSelector("customerType")
    .name("Customer type")
    .selectItems(routes)
    .next(context -> context.getResultItem()
            .map(item -> item.getItem())
            .orElse(null))
    .and()
~~~

If the user selects “Individual customer”, the selector returns item `personalDetails` and the flow moves to the component with that ID. If the user selects “Business customer”, the flow moves to `businessDetails`.

This pattern works well when the number of branches is finite and each option can be predetermined. Display names can vary by language, while the item keeps a stable ID for navigation.

## 4. Complete example: two branches and one shared confirmation step

The following example builds a customer registration wizard. The user selects a profile type, enters branch-specific data, and then proceeds to the confirmation step.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;

@Component
class CustomerRegistrationFlow {

    private final ComponentFlow.Builder componentFlowBuilder;

    CustomerRegistrationFlow(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    public void run() {
        Map<String, String> routes = new LinkedHashMap<>();
        routes.put("Individual customer", "personalDetails");
        routes.put("Business customer", "businessDetails");

        ComponentFlow flow = componentFlowBuilder.clone().reset()
                .withSingleItemSelector("customerType")
                    .name("Customer type")
                    .selectItems(routes)
                    .next(context -> context.getResultItem()
                            .map(item -> item.getItem())
                            .orElse(null))
                    .and()
                .withStringInput("personalDetails")
                    .name("Full name and date of birth")
                    .next(context -> "review")
                    .and()
                .withStringInput("businessDetails")
                    .name("Business name and tax ID")
                    .next(context -> "review")
                    .and()
                .withConfirmationInput("review")
                    .name("Confirm profile creation")
                    .defaultValue(false)
                    .next(context -> null)
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();

        String selectedRoute =
                result.getContext().get("customerType", String.class);
        String personalDetails =
                result.getContext().get("personalDetails", String.class);
        String businessDetails =
                result.getContext().get("businessDetails", String.class);
        Boolean confirmed =
                result.getContext().get("review", Boolean.class);

        if (Boolean.TRUE.equals(confirmed)) {
            if ("personalDetails".equals(selectedRoute)) {
                // Save individual profile using personalDetails.
            }
            else if ("businessDetails".equals(selectedRoute)) {
                // Save business profile using businessDetails.
            }
        }
    }
}
~~~

Actual flow:

~~~text
customerType
    ├── personalDetails ──┐
    └── businessDetails ──┴──> review ──> stop
~~~

Explanation of navigation points:

1. `customerType` returns `personalDetails` or `businessDetails` based on the item the user chose.
2. Only the selected branch's component runs; the other component is skipped.
3. Both detail components return `review`, so the two branches converge at the same step.
4. `review` returns `null` after the user confirms, so the flow ends.

In the example, components are declared in the order `customerType`, `personalDetails`, `businessDetails`, `review`. If you omit the two `next` functions on the detail steps, the flow continues in builder order and could run both branches. Therefore, explicitly declare the convergence target at the end of each branch.

## 5. Branching with StringInput data

Input does not always come from a selector. With `StringInput`, `next` can read the string entered by the user and select a branch conditionally:

~~~java
private static String routeEnvironment(String value) {
    if ("prod".equalsIgnoreCase(value)) {
        return "productionSettings";
    }
    if ("dev".equalsIgnoreCase(value)) {
        return "developmentSettings";
    }
    return "invalidEnvironment";
}

// In builder:
.withStringInput("environment")
    .name("Deployment environment (dev/prod)")
    .next(context -> routeEnvironment(context.getResultValue()))
    .and()
~~~

The IDs `productionSettings`, `developmentSettings`, and `invalidEnvironment` must all be declared in the same builder. The `invalidEnvironment` branch should be a dedicated error-handling or cancellation step, such as showing guidance and ending the flow. Do not return an undeclared ID in place of an error message.

Because `StringInput` accepts free-form strings, handle values outside the expected set. When choices belong to a fixed set of values, `SingleItemSelector` is usually safer and easier to use than free-form text because the user can only select declared items.

## 6. Branching on a confirmation answer

`ConfirmationInput` returns a `Boolean`. You can use the result to decide whether to proceed or go to a cancellation branch:

~~~java
.withConfirmationInput("confirmDelete")
    .name("Are you sure you want to delete the data?")
    .defaultValue(false)
    .next(context -> Boolean.TRUE.equals(context.getResultValue())
            ? "performDelete"
            : "cancelDelete")
    .and()
~~~

Declare the two target IDs `performDelete` and `cancelDelete` with components suited to your application's workflow. Setting the default value to `false` helps prevent accidental confirmation if the user simply presses Enter. After the flow finishes, read the `confirmDelete` result and only call the delete service if the value is `true`. The `next` lambda only decides navigation; do not place data deletion operations inside this function.

## 7. Storing and reading results across branches

Each component has its own context. When the flow ends, `ComponentFlow.run()` returns `ComponentFlowResult`; call `getContext()` to retrieve the flow's shared context:

~~~java
ComponentFlow.ComponentFlowResult result = flow.run();

String customerType =
        result.getContext().get("customerType", String.class);
String email =
        result.getContext().get("email", String.class);
Boolean confirmed =
        result.getContext().get("confirm", Boolean.class);
~~~

`storeResult` on specs defaults to `true`. When enabled, the component's result is saved into the shared context under the ID passed to `with...`. You can disable saving for a component with `storeResult(false)` if the result is only used inside `next` or a handler and does not need to be read after the flow ends.

Example:

~~~java
.withStringInput("temporaryCode")
    .name("Temporary verification code")
    .storeResult(false)
    .next(context -> "confirmCode")
    .and()
~~~

When you need to read results after the flow, keep `storeResult` enabled. Use `get(id, Type.class)` for type-safe reads and to avoid manual casting.

## 8. Distinguishing next, preHandler, and postHandler

The three APIs serve different purposes:

| API | Timing | Purpose |
|---|---|---|
| `preHandler(...)` | Before the component runs | Prepare context, default value, or message |
| `postHandler(...)` | After the component runs | Process the entered result or update related data |
| `next(...)` | After the component completes | Choose the next component ID or stop the flow |

`preHandler` and `postHandler` do not replace navigation. If you only need to log, normalize, or inspect results, handlers are more appropriate. If you need to skip steps or jump to another branch, use `next`.

Example attaching both a handler and navigation:

~~~java
.withStringInput("email")
    .name("Email")
    .postHandler(context -> {
        // Record or normalize the result after input.
    })
    .next(context -> "review")
    .and()
~~~

## 9. Using clone and reset when building flows

In Spring applications, `ComponentFlow.Builder` is usually injected as a bean. When creating a new flow, use `clone().reset()` to start from a clean builder:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("name")
            .name("Name")
            .and()
        .build();
~~~

`clone()` creates a copy of the builder, while `reset()` clears steps configured on that copy. This prevents multiple wizard runs from accidentally reusing steps from an earlier flow.

Component IDs should be unique within a flow. If two components share the same ID, results stored in the context can overwrite each other and navigation becomes confusing.

## 10. Designing maintainable branches

When a flow has multiple branches, design it like a navigation graph:

- Each component has a clear ID reflecting the step's data or role.
- Every value returned from `next` must point to a declared ID.
- Place shared components after the branches and have each branch navigate to them.
- Use selectors for finite choices; use string inputs when free-form data is needed.
- Create a dedicated handling branch for invalid data instead of returning a non-existent ID.
- Return `null` only when you want to end the wizard.
- Do not place large business logic inside `next` lambdas; extract routing functions into separate methods when conditions become complex.

With multiple nested branches, draw a diagram before writing the builder. A readable flow usually has a selection step, short branches, and one or a few convergence steps.

## 11. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Flow stops immediately after a choice | `next` returns `null` | Check return value and intended branch |
| Next component does not run | Returned ID does not match declared ID | Compare returned string with `with...` argument |
| Individual branch also runs business step | Detail step lacks converging `next` | Return the shared step ID from the end of each branch |
| Shared step is never invoked | Branch returns wrong or undeclared ID | Declare target component and use exact ID |
| Flow skips final processing | A component returns `null` too early | Return `null` only at the actual endpoint |
| Result after flow is `null` | `storeResult(false)` or wrong ID read | Enable result storage and use exact component ID |
| Wrong branch when user types uppercase/lowercase | Case-sensitive string comparison | Normalize string or use `equalsIgnoreCase` |
| Free-form input produces undefined branch | No default branch | Validate data and define an error branch |
| Multiple flows mix configurations | Reusing a previously configured builder | Create a copy using `clone().reset()` |
| Two components overwrite results | Duplicate ID | Use unique IDs within the same flow |

## 12. Testing branching flows

Test every possible path, not just the default branch:

| Input data | Expected path |
|---|---|
| Select individual customer | `customerType → personalDetails → review` |
| Select business customer | `customerType → businessDetails → review` |
| Confirmation `true` | Continue along confirmed branch |
| Confirmation `false` | Go to cancel branch or stop |
| StringInput value `dev` | `developmentSettings` |
| StringInput value `prod` | `productionSettings` |
| Invalid value | `invalidEnvironment` |
| `next` returns `null` | Flow stops |
| `next` returns non-existent ID | Flow stops; fix incorrect ID |

If a lambda contains routing logic, extract the decision into a pure method so it can be unit tested independently:

~~~java
static String routeEnvironment(String value) {
    if ("dev".equalsIgnoreCase(value)) {
        return "developmentSettings";
    }
    if ("prod".equalsIgnoreCase(value)) {
        return "productionSettings";
    }
    return "invalidEnvironment";
}
~~~

Then reuse the method in `next`:

~~~java
.next(context -> routeEnvironment(context.getResultValue()))
~~~

Unit tests for `routeEnvironment` verify routing rules. Integration tests or interactive terminal tests verify that components actually execute in the right order and results are saved under the right IDs.

## 13. Practice exercise

Build an application deployment wizard with these requirements:

1. Select environment: development, staging, or production.
2. If development is selected, ask whether to enable debug mode.
3. If staging is selected, ask for the testing URL.
4. If production is selected, ask for the approver and require confirmation before continuing.
5. All three branches converge on a configuration review step.
6. If the user confirms, proceed to the completion step; if declined, go to the cancellation step.

Suggested IDs:

| Component ID | Role |
|---|---|
| `environment` | Select environment |
| `developmentSettings` | Configure development |
| `stagingSettings` | Configure staging |
| `productionSettings` | Configure production |
| `review` | Review configuration |
| `confirm` | Confirm deployment |
| `completed` | Complete |
| `cancelled` | Cancel deployment |

After finishing, test all three branches, declining confirmation, results after the flow, and the case of returning a non-existent ID.

## References

- [Spring Shell 3.4.3 – Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4.3 – Flow Components](https://docs.spring.io/spring-shell/reference/3.4/components/ui/)
- [Spring Shell 3.4.3 API – ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [Spring Shell 3.4.3 API – StringInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/StringInputSpec.html)
- [Spring Shell 3.4.3 API – SingleItemSelectorSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.4.3 API – ConfirmationInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ConfirmationInputSpec.html)
- [Spring Shell 3.4.3 API – ComponentFlow.ComponentFlowResult](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [Spring Shell 3.4.3 API – ComponentContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
