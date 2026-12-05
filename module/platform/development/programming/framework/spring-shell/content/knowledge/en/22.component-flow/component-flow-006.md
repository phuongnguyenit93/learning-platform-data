# Flow Termination Conditions and Invalid Target Steps

ComponentFlow in Spring Shell 3.x chains multiple input components into an interactive workflow. By default, components run in the order declared in the builder. When branching is needed, each component can declare a `next` function to select the ID of the next component.

Two return values of `next` have special meaning: returning `null` intentionally stops the flow; returning a non-existent ID also stops the flow immediately at the current component. The second outcome is easily mistaken for a normal terminal branch, when the actual cause might just be a typo or renaming a component while forgetting to update its target.

This lesson explains how Spring Shell 3.x controls component order, how to stop a flow, how to choose valid targets, how to read results after the flow finishes, and how to test branches. The focus is on preventing a wrong ID from silently ending the workflow early without a clear message.

## 1. ComponentFlow organizes interactive steps

A flow typically consists of multiple components such as:

- `StringInput` for entering strings.
- `PathInput` for entering paths.
- `ConfirmationInput` for confirmation.
- `SingleItemSelector` for selecting one item.
- `MultiItemSelector` for selecting multiple items.

In the builder model, each component is added using a method such as `withStringInput("projectName")` or `withSingleItemSelector("action")`. The string passed into this method is the component's ID within the flow.

Example:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("projectName")
            .name("Project name")
            .and()
        .withConfirmationInput("confirm")
            .name("Continue?")
            .and()
        .build();
~~~

In this example, `projectName` and `confirm` are IDs used to store results, reference components, and navigate. `name("Project name")` only sets the display label for the user; it does not change the ID.

Without declaring `next`, the flow runs in the order components were added to the builder: `projectName` first, then `confirm`.

## 2. Default order and navigation with next

Spring Shell 3.1.6 describes two rules:

1. Normal execution order of components matches the declaration order in the builder.
2. You can choose where to continue by returning the target component ID from the `next` function.

Example of a non-branching flow:

~~~java
ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withStringInput("firstName")
            .name("First name")
            .and()
        .withStringInput("lastName")
            .name("Last name")
            .and()
        .withConfirmationInput("confirm")
            .name("Save?")
            .and()
        .build();

ComponentFlow.ComponentFlowResult result = flow.run();
~~~

The user enters first name, last name, and confirmation in turn. This is the default order because the builder does not declare a `next` function to alter the path.

When adding `next`, the flow can skip the next sequential component or jump to another component:

~~~java
.withStringInput("firstName")
    .name("First name")
    .next(ctx -> "confirm")
    .and()
~~~

After the `firstName` component completes, the `next` function returns the ID `confirm`. The flow moves to the component with that ID if it exists in the built flow.

## 3. Contract of the next function

Spec interfaces in Spring Shell 3.x declare `next(Function<context, String>)`. The function receives the context of the component that just ran and returns a string:

| Result of next | Behavior |
|---|---|
| ID of an existing component in the flow | Moves to the component with that ID |
| `null` | Stops the flow at the current component |
| Non-existent ID | Stops the flow at the current component |

Specs that have the `next` method include:

| Spec | Context type passed in |
|---|---|
| `StringInputSpec` | `StringInput.StringInputContext` |
| `PathInputSpec` | `PathInput.PathInputContext` |
| `ConfirmationInputSpec` | `ConfirmationInput.ConfirmationInputContext` |
| `SingleItemSelectorSpec` | `SingleItemSelector.SingleItemSelectorContext` |
| `MultiItemSelectorSpec` | `MultiItemSelector.MultiItemSelectorContext` |

Therefore, the `next` function can decide the path based on the answer just received. For example, confirming `true` can transition to the deployment step, while `false` returns `null` to stop the flow.

The API documentation describes both `null` and a non-existent ID as termination conditions. The API does not state that a wrong ID will automatically throw a dedicated exception to report a navigation error. Therefore, do not rely on framework exceptions to catch typos in IDs.

## 4. Intentionally stopping the flow with null

Stopping the flow is a normal part of branch design. For example, if the user does not want to continue, you can return `null`:

~~~java
ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withStringInput("projectName")
            .name("Project name")
            .next(ctx -> "confirm")
            .and()
        .withConfirmationInput("confirm")
            .name("Create this project?")
            .next(ctx -> Boolean.TRUE.equals(ctx.getResultValue())
                    ? "createProject"
                    : null)
            .and()
        .withStringInput("createProject")
            .name("Project details")
            .next(ctx -> null)
            .and()
        .build();
~~~

If the user confirms, the flow moves to `createProject`. If the user declines, `next` returns `null` and the flow ends after the confirmation step.

In this case, `null` is an explicit business decision. It is not a configuration error. Place termination conditions on branches where readers can easily recognize them, such as from a confirmation result or a “Cancel” choice.

Do not return `null` simply because you do not know which ID to use. If the next branch cannot be determined, validate the data and report an error at the application layer rather than turning a logic bug into a silent termination.

## 5. A non-existent target step also stops the flow

A common mistake is returning an ID that does not match the declared ID:

~~~java
.withSingleItemSelector("action")
    .name("Choose action")
    .selectItems(Map.of(
            "Create project", "createProject",
            "Open project", "openProject"))
    .next(ctx -> ctx.getResultItem()
            .map(item -> item.getItem())
            .orElse(null))
    .and()
.withStringInput("create-project")
    .name("Project details")
    .and()
.withStringInput("openProject")
    .name("Project ID")
    .and()
~~~

The “Create project” option returns `createProject`, whereas the component was declared as `create-project`. The two strings do not match.

When the user selects “Create project”, the target `createProject` does not exist. Under `next`'s contract, the flow stops at the selector. The project details input component never runs.

This is a navigation bug, not a user input error. The user chose the displayed option properly; the flow configuration itself is inconsistent.

### 5.1. Invalid ID vs. component skipped by a branch

Distinguish clearly:

- **Valid terminal branch:** `next` intentionally returns `null`.
- **Valid skip branch:** `next` returns the ID of another declared component.
- **Invalid target:** `next` returns an undeclared ID; the flow also stops, but this is usually a configuration bug.
- **Component not on the chosen branch:** the component exists but is not executed because the path does not lead to it.

A component not running is not enough by itself to conclude an ID is wrong. Check the return value of `next` and the list of IDs in the builder.

## 6. Component ID and display label are two different values

One cause of target errors is confusing the ID with the display name:

~~~java
.withStringInput("environmentId")
    .name("Environment")
    .and()
~~~

In the example:

- The ID is `environmentId`.
- The display label is `Environment`.

If `next` returns `Environment`, the flow searches for a component with that ID. It does not search by display label. If no ID `Environment` exists, the flow stops.

Adopt a consistent ID naming convention:

- Use camelCase or kebab-case consistently.
- Keep IDs short and descriptive of the component's role.
- Do not change IDs arbitrarily once they are referenced in `next` functions.
- Centralize IDs into constants to reduce typos.

Example:

~~~java
private static final String STEP_ACTION = "action";
private static final String STEP_CREATE_PROJECT = "createProject";
private static final String STEP_OPEN_PROJECT = "openProject";
private static final String STEP_FINISH = "finish";
~~~

Use the same constants when declaring components and when returning targets:

~~~java
.withSingleItemSelector(STEP_ACTION)
    .name("Choose action")
    .next(ctx -> STEP_CREATE_PROJECT)
    .and()
.withStringInput(STEP_CREATE_PROJECT)
    .name("Project details")
    .and()
~~~

This gives IDE rename support and lowers the risk of a target string getting out of sync with its component.

## 7. Complete branching example using a selector

The following example builds a flow allowing the user to choose creating a new project or opening an existing one.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;

@Component
public class ProjectWizard {

    private static final String ACTION = "action";
    private static final String CREATE_PROJECT = "createProject";
    private static final String OPEN_PROJECT = "openProject";

    @Autowired
    private ComponentFlow.Builder componentFlowBuilder;

    public ComponentFlow.ComponentFlowResult run() {
        Map<String, String> actions = new LinkedHashMap<>();
        actions.put("Create a project", CREATE_PROJECT);
        actions.put("Open an existing project", OPEN_PROJECT);

        ComponentFlow flow = componentFlowBuilder.clone().reset()
                .withSingleItemSelector(ACTION)
                    .name("Choose an action")
                    .selectItems(actions)
                    .next(ctx -> ctx.getResultItem()
                            .map(item -> item.getItem())
                            .orElse(null))
                    .and()
                .withStringInput(CREATE_PROJECT)
                    .name("New project name")
                    .next(ctx -> null)
                    .and()
                .withStringInput(OPEN_PROJECT)
                    .name("Project ID")
                    .next(ctx -> null)
                    .and()
                .build();

        return flow.run();
    }
}
~~~

The map passed to `selectItems` uses the label as the key and the selected value as the item. In this example, the item is the target component's ID.

When the user selects “Create a project”, `getResultItem()` returns the item `createProject`. When selecting “Open an existing project”, it returns `openProject`.

Each branch ends with `null` after collecting the needed data. If an item in the map contains a misspelled ID, the flow stops right after the selector instead of displaying the corresponding component.

## 8. Using context to choose targets safely

The `next` function receives the component's specific context. For a single selector, `getResultItem()` returns an `Optional`. Handle the case where no item is selected instead of calling `get()` directly:

~~~java
.next(ctx -> ctx.getResultItem()
        .map(item -> item.getItem())
        .orElse(null))
~~~

For string input, you can use `getResultValue()` to read the result:

~~~java
.withStringInput("environment")
    .name("Environment")
    .next(ctx -> {
        String value = ctx.getResultValue();

        if ("production".equalsIgnoreCase(value)) {
            return "productionApproval";
        }

        if ("staging".equalsIgnoreCase(value)) {
            return "stagingReview";
        }

        return null;
    })
    .and()
~~~

If the user enters a value outside the defined cases, such as `dev`, the snippet returns `null` and the flow stops. That might be an intended terminal branch, but if `dev` needs its own step, returning `null` drops that step.

When invalid input requires re-prompting, use validation or error messages from the appropriate component. Do not use `next` as a substitute for validation.

## 9. Checking targets before returning

Because a non-existent ID also stops the flow, the application should check dynamic targets before returning them. You can create a set of valid IDs:

~~~java
import java.util.Set;

private static final Set<String> VALID_TARGETS = Set.of(
        "createProject",
        "openProject",
        "finish");

private static String checkedTarget(String target) {
    if (target == null) {
        return null; // Intentionally stop the flow.
    }

    if (!VALID_TARGETS.contains(target)) {
        throw new IllegalStateException(
                "Unknown ComponentFlow target: " + target);
    }

    return target;
}
~~~

Then use it:

~~~java
.next(ctx -> checkedTarget(
        ctx.getResultItem()
                .map(item -> item.getItem())
                .orElse(null)))
~~~

The check preserves the meaning of `null` while catching undeclared IDs. Here, the exception is thrown intentionally by the application; it is not an exception automatically thrown by Spring Shell upon receiving a non-existent target.

`VALID_TARGETS` must be kept in sync with the builder. If IDs are generated dynamically, build the set from the same data source used to declare the components so the two lists do not drift apart.

## 10. Using constants to prevent ID mismatches

Another approach is to declare IDs in a single place:

~~~java
private static final String ACTION = "action";
private static final String CREATE_PROJECT = "createProject";
private static final String OPEN_PROJECT = "openProject";
private static final String REVIEW_PROJECT = "reviewProject";
~~~

Use the constants in both the builder and navigation functions:

~~~java
.withSingleItemSelector(ACTION)
    .selectItems(Map.of(
            "Create", CREATE_PROJECT,
            "Open", OPEN_PROJECT))
    .next(ctx -> ctx.getResultItem()
            .map(item -> item.getItem())
            .orElse(null))
    .and()
.withStringInput(CREATE_PROJECT)
    .next(ctx -> REVIEW_PROJECT)
    .and()
.withStringInput(OPEN_PROJECT)
    .next(ctx -> REVIEW_PROJECT)
    .and()
.withConfirmationInput(REVIEW_PROJECT)
    .next(ctx -> null)
    .and()
~~~

This creates a converging flow: both branches move to the review step. When renaming a component, the compiler helps locate references using the constants.

Do not construct IDs from display labels via string concatenation or case conversion in multiple places. A different normalization rule between declaration and target return can produce a non-existent ID.

## 11. Flow results after stopping

`ComponentFlow.run()` returns `ComponentFlow.ComponentFlowResult`. The result has `getContext()` to obtain the flow's aggregated context.

~~~java
import org.springframework.shell.component.context.ComponentContext;

ComponentFlow.ComponentFlowResult result = flow.run();

ComponentContext<?> context = result.getContext();

if (context.containsKey("action")) {
    String action = context.get("action", String.class);
    System.out.println("Selected action: " + action);
}
~~~

Components whose `storeResult` defaults to `true` automatically save their result into `ComponentContext` under the ID passed when creating the component. You can turn off this behavior with `storeResult(false)` if the application does not want automatic result storage.

If the flow stops early, read only the values that were produced. A component skipped due to branching may not have a value in the context. Use `containsKey` before reading to avoid assuming every step ran.

Example:

~~~java
ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String projectName = context.containsKey("createProject")
        ? context.get("createProject", String.class)
        : null;
~~~

Do not infer which branch ran solely from declaration order. Read the result or store an explicit state value when post-flow processing needs it.

## 12. Reusing builders and resetting configuration

In Spring applications, `ComponentFlow.Builder` is usually injected. The builder has `clone()` and `reset()` methods.

Example from the Spring Shell documentation:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("field1")
            .name("Field1")
            .and()
        .withStringInput("field2")
            .name("Field2")
            .and()
        .build();
~~~

`clone().reset()` creates a dedicated builder for the current flow configuration and clears component configurations previously added to the clone.

When one service creates multiple different flows, start by cloning and resetting the builder. This prevents accidentally carrying over component configurations from a previous flow creation into the next one.

Resetting the builder does not validate targets in `next`. You must still ensure IDs match the components declared in that build.

## 13. Distinguishing flow termination from component errors

A flow can stop for several reasons:

| Situation | Meaning |
|---|---|
| `next` returns `null` | Intentional branch termination |
| `next` returns non-existent ID | Flow stops due to invalid target |
| `next` returns valid ID | Flow transitions to target component |
| Component finishes and has no `next` | Continues in default order |
| Component throws an exception | Error during component processing; not a navigation stop condition |
| User enters an invalid value | Should be handled in validation/input component |

Do not use these concepts interchangeably. For example, a non-existent path entered by the user is a data validation concern for `PathInput` or business logic; returning target `null` to stop the flow does not make that path valid.

Similarly, an exception from a component or callback is not a non-existent target ID. Inspect the stack trace and error message if the flow stops due to an exception.

## 14. Designing clear termination conditions

A maintainable flow should clearly separate three outcomes:

- Continue to a specific step.
- Finish normally.
- Invalid data or configuration.

You can use a dedicated routing method to avoid stuffing too much logic into a lambda:

~~~java
import org.springframework.shell.component.ConfirmationInput;

private String nextAfterConfirmation(
        ConfirmationInput.ConfirmationInputContext context) {

    if (Boolean.TRUE.equals(context.getResultValue())) {
        return "publish";
    }

    return null;
}
~~~

Attach this method to the component:

~~~java
.withConfirmationInput("confirmPublish")
    .name("Publish this release?")
    .next(this::nextAfterConfirmation)
    .and()
~~~

If there are many branches, use a switch expression or a routing method:

~~~java
private String nextAfterAction(String action) {
    return switch (action) {
        case "createProject" -> "projectDetails";
        case "openProject" -> "projectId";
        case "cancel" -> null;
        default -> throw new IllegalArgumentException(
                "Unsupported action: " + action);
    };
}
~~~

In the example, `cancel` is an intentional termination; any other unsupported value is a data error and is reported explicitly. Afterward, make sure the IDs `projectDetails` and `projectId` are actually declared in the builder.

## 15. Avoiding unintended navigation loops

When designing a flow with multiple branches, inspect paths to avoid returning to a component without a condition that changes state.

For example, routing logic might return an ID that already ran earlier. If that branch keeps returning the same ID next time, the workflow risks looping.

To stay in control:

- Sketch steps and arrows before writing the builder.
- Create backward paths only when intentionally allowing the user to revise data.
- Ensure exit conditions from any loop branch are reachable.
- Test cases where the user re-selects or re-enters the same value.
- Track iteration counts if a flow can loop based on external data.

Do not assume every valid ID leads to a terminating flow. An existing ID only proves the target component is in the flow; termination also depends on the logic of subsequent `next` functions.

## 16. Testing branches and termination conditions

Test the routing function independently first. Example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class ProjectFlowRoutingTests {

    @Test
    void createActionTargetsCreateStep() {
        assertThat(nextAfterAction("createProject"))
                .isEqualTo("projectDetails");
    }

    @Test
    void cancelStopsFlow() {
        assertThat(nextAfterAction("cancel")).isNull();
    }

    @Test
    void unsupportedActionIsReported() {
        assertThatThrownBy(() -> nextAfterAction("unknown"))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Alongside unit tests for routing logic, run flow integration tests:

| Scenario | Expected result to verify |
|---|---|
| Choose branch A | Component A runs |
| Choose branch B | Component B runs |
| Return `null` | Flow stops at the current step |
| Return wrong ID | Flow stops; test detects misconfiguration |
| Return valid ID for unexecuted component | Flow jumps to the right component |
| Converging branch | Branches both lead to the shared component |
| Skipped component | Result of that component is not assumed to exist |
| Routing callback throws exception | Error is detected and clearly reported |
| Builder creates multiple flows sequentially | New flow does not inherit components from old flow |

To test target errors, write a test that intentionally returns a wrong ID and verify the flow terminates before the expected step. In production code, add target checking so configuration bugs are not mistaken for normal terminal branches.

## 17. Diagnostic workflow when a flow stops early

When a user reports that the wizard ended right after a selection, check in order:

1. Identify the last component displayed.
2. Locate the `next` function attached to that component.
3. Note the exact string returned by `next`.
4. Compare that string against IDs passed to `with...Input(id)` and `with...Selector(id)`.
5. Check whether `null` is an intentionally designed terminal branch.
6. Check whether `name()` was confused with the ID.
7. Check whether the builder was reset before creating the new flow.
8. Inspect results in `ComponentFlowResult.getContext()` to see which steps stored data.
9. If the target is right, look for exceptions or errors inside the component instead of continuing to debug navigation.

A useful log during development is recording the target ID before returning it. Do not log sensitive input data if the context holds passwords or personal information.

## 18. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Flow stops right after selector | Item value does not match component ID | Compare map items with IDs in builder |
| Selecting right label does not reach expected step | Confused `name()` label with component ID | Return ID from `with...Input(id)` |
| Cancel branch keeps running | `next` returns an ID instead of `null` | Return `null` when termination is needed |
| Flow silently ends after renaming a step | A `next` function still holds the old ID | Use constants and validate targets |
| Component declared but never appears | Current branch does not lead to that ID | Inspect navigation graph |
| Skipped step data is `null` | Component did not run or `storeResult` is off | Check `containsKey` and result storage settings |
| New flow has leftover steps from previous run | Reusing builder without clone/reset | Start with `componentFlowBuilder.clone().reset()` |
| Cannot distinguish termination from config error | Using `null` for any unrecognized case | Use `null` only for intentional stops; report errors for unexpected data |
| `next` reads result via `get()` and fails | Context has no selected item | Use `Optional.map(...).orElse(null)` |
| Flow repeatedly returns to previous step | Routing condition does not change | Design exit condition and test loop branch |

## 19. Practice exercise: branching project creation wizard

Build a wizard with these steps:

- `action`: choose create new, open project, or cancel.
- `projectDetails`: enter new project name.
- `projectId`: enter existing project ID.
- `confirm`: confirm operation.
- `finish`: final step or display result.

Requirements:

1. Declare all components with distinct IDs.
2. Use a selector map to return branch IDs.
3. Use `next` to move from `action` to the appropriate step.
4. Return `null` when the user chooses cancel.
5. After entering details, move to the confirmation step.
6. If confirmed, move to `finish`.
7. If declined, end the flow.
8. Write unit tests for every value of the routing function.
9. Write a test with a wrong ID to observe early flow termination.
10. Add valid-target checking in production code.

Expected scenario:

~~~text
Choose an action
  1. Create a project
  2. Open an existing project
  3. Cancel

Create a project
Project name: inventory-api

Confirm?
  Yes

Project inventory-api is ready.
~~~

If “Open an existing project” is chosen, the flow asks for the project ID. If “Cancel” is chosen, the flow stops right after the selector without asking for further data.

## 20. Checklist before finalizing ComponentFlow

- [ ] Every component has a unique and stable ID.
- [ ] IDs are not confused with display labels in `name()`.
- [ ] Default builder order is understood.
- [ ] `next` is used only when branching or explicit termination is needed.
- [ ] Every non-`null` target points to a declared ID.
- [ ] `null` represents intentional termination only.
- [ ] Selector values map accurately to component IDs.
- [ ] `Optional` is used safely when reading selector results.
- [ ] Dynamic targets are checked before returning.
- [ ] `clone().reset()` is used when building flows from an injected builder.
- [ ] `storeResult` is verified if data must be read after the flow.
- [ ] Skipped components are not assumed to have results.
- [ ] All branches, cancellation branch, and invalid targets are tested.
- [ ] Termination conditions are verified if any path loops back to an earlier step.

## 21. Conclusion

In Spring Shell 3.x, `ComponentFlow` executes components in builder order when there is no custom navigation. The `next` function allows returning the ID of the next step. Returning `null` intentionally stops the flow; returning a non-existent ID also causes the flow to stop immediately at the current component.

Because both cases share the same stopping behavior, a typo in an ID can look like a valid terminal branch. Use constants for IDs, validate dynamic targets, distinguish cancellation from configuration errors, and test every path. After the flow finishes, use `ComponentFlowResult.getContext()` to read saved values and never assume skipped components produced results.

## References

- [Spring Shell 3.1.6 Reference: Components Flow](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: `ComponentFlow`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ComponentFlow.html)
- [Spring Shell 3.1 API: `ComponentFlow.Builder`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [Spring Shell 3.1 API: `ComponentFlow.ComponentFlowResult`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [Spring Shell 3.1 API: `StringInputSpec`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/StringInputSpec.html)
- [Spring Shell 3.1 API: `PathInputSpec`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/PathInputSpec.html)
- [Spring Shell 3.1 API: `ConfirmationInputSpec`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ConfirmationInputSpec.html)
- [Spring Shell 3.1 API: `SingleItemSelectorSpec`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.1 API: `MultiItemSelectorSpec`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/MultiItemSelectorSpec.html)
- [Spring Shell 3.1 API: `ComponentContext`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 3.1 API: `ResultMode`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/component/flow/ResultMode.html)
