# Default Execution Order of Steps

A ComponentFlow typically collects multiple pieces of information in sequence: asking for a workspace name, receiving a path, selecting an environment, and then confirming the operation. In Spring Shell 3.x, the default order of components is simply the order in which you declare them with ComponentFlow.Builder. When calling flow.run(), Spring Shell executes the steps in that sequence one by one.

If branching is needed, you can configure next(...) for individual steps to choose the ID of the next component. This mechanism alters the path at runtime; if the function returns null or a non-existent ID, the flow stops at that step. Additionally, each spec has order(int) to explicitly specify component ordering. Understanding these three mechanisms makes flows easy to read, avoids running unintended steps, and simplifies testing.

## 1. Where does the default order come from?

ComponentFlow.Builder accepts steps in the order you call methods such as:

- withStringInput(id) to ask for a string.
- withPathInput(id) to ask for a path.
- withConfirmationInput(id) to ask for confirmation.
- withSingleItemSelector(id) to select one item.
- withMultiItemSelector(id) to select multiple items.

When no custom navigation is set, the normal execution order matches the declaration order of components in the builder. For example, if the builder adds workspace, then branch, then deploy, the flow executes in that exact order.

```mermaid
flowchart TD
    A["workspace<br/>Enter workspace name"] --> B["branch<br/>Enter Git branch"]
    B --> C["deploy<br/>Confirm deployment"]
    C --> D["Complete flow"]
```

Note: this order applies to components within a single flow. It is unrelated to the order in which commands are registered in the application, the order of options on the command line, or the display order of items inside a selector.

## 2. Example of a flow running in declaration order

The following example prompts the user to enter a workspace name, enter a Git branch, choose a source directory, and confirm whether to deploy:

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class WorkspaceCommands {

    private final ComponentFlow.Builder componentFlowBuilder;

    public WorkspaceCommands(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    @ShellMethod(key = "workspace setup", value = "Set up a workspace step by step.")
    public String setup() {
        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("workspace")
                    .name("Workspace name")
                    .defaultValue("demo")
                    .and()
                .withStringInput("branch")
                    .name("Git branch")
                    .defaultValue("main")
                    .and()
                .withPathInput("source")
                    .name("Source directory")
                    .defaultValue("./")
                    .and()
                .withConfirmationInput("deploy")
                    .name("Deploy after setup?")
                    .defaultValue(false)
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        ComponentContext<?> context = result.getContext();
        String workspace = context.get("workspace", String.class);
        String branch = context.get("branch", String.class);
        return "Collected workspace " + workspace + " on branch " + branch;
    }
}
```

When running workspace setup, prompts appear in sequence:

| Step | ID | Component | Data to enter |
| ---: | --- | --- | --- |
| 1 | workspace | StringInput | Workspace name |
| 2 | branch | StringInput | Git branch |
| 3 | source | PathInput | Source directory |
| 4 | deploy | ConfirmationInput | Whether to deploy |

In the example, and() returns configuration control back to ComponentFlow.Builder to declare the next component. This method only chains configuration; it does not run the component at the call site. The entire flow executes only when flow.run() is called.

clone().reset() creates a separate cleaned builder before adding steps. This is helpful when the builder is injected from Spring and one command can build different flows.

## 3. What is a component ID used for?

Each component is declared with an ID, such as workspace, branch, or deploy. The ID serves two roles:

1. Identifies the component's result inside ComponentContext.
2. Acts as the navigation target when a component returns the next ID via next(...).

Therefore, choose short, clear IDs that are unique within the same flow and consistent between declaration and result reading. Do not use a display name like Workspace name as an ID; display names may change or be translated, whereas an ID is a technical identifier.

By default, a spec stores its result in ComponentContext under the declared ID. Once the flow finishes, you can read results from the context:

```java
import org.springframework.shell.component.context.ComponentContext;

ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String workspace = context.get("workspace", String.class);
String branch = context.get("branch", String.class);
String source = context.get("source", String.class);
Boolean deploy = context.get("deploy", Boolean.class);
```

If you call storeResult(false) on a spec, that step's result will not be automatically stored in the context by ID. Disable storage only when you have another way to capture and use the result, such as handling it in postHandler.

## 4. Declaration order vs. order(int)

In addition to the default builder order, BaseInputSpec provides order(int) to set a component's order. Specs such as StringInputSpec, PathInputSpec, ConfirmationInputSpec, and selectors inherit this capability.

Example:

```java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("workspace")
            .name("Workspace name")
            .order(10)
            .and()
        .withStringInput("branch")
            .name("Git branch")
            .order(20)
            .and()
        .withConfirmationInput("deploy")
            .name("Deploy?")
            .order(30)
            .and()
        .build();
```

Here, the order is explicitly set using values 10, 20, and 30. When not calling order(...), rely on the builder's default order. Once you set order(...), treat it as part of the flow's ordering configuration and re-test the actual order.

Use distinct, ascending values with gaps, such as 10, 20, 30. This makes inserting a new step in between easier without renumbering all values. Avoid duplicate order values unless there is a clear reason, as the intended sequence becomes hard to read and maintain.

Avoid mixing reliance on declaration order and scattered order(...) values without documenting the convention. Readers of the code should immediately see the intended sequence.

## 5. next(...) changes the runtime path

The default order is linear. When you need to skip a step or choose a branch depending on the answer, configure next(...) on the component.

The next(...) function receives the context of the component that just ran and returns the ID of the next component. Example:

```java
.withStringInput("environment")
    .name("Environment")
    .next(context -> {
        String value = context.getResultValue();
        if ("production".equalsIgnoreCase(value)) {
            return "confirmProduction";
        }
        return "confirmTest";
    })
    .and()
```

In this example, the flow chooses the confirmation step based on the entered environment. The IDs confirmProduction and confirmTest must be declared in the same flow. If null or a non-existent ID is returned, the flow stops at the current step per Spring Shell rules.

### Branching example using a selector

A common pattern is using SingleItemSelector to ask whether the user wants to create a new workspace or open an existing one. Each choice maps to the ID of a subsequent step:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, String> actions = new LinkedHashMap<>();
actions.put("Create new workspace", "workspaceName");
actions.put("Open existing workspace", "workspacePath");

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("action")
            .name("What would you like to do?")
            .selectItems(actions)
            .next(context -> context.getResultItem()
                    .map(item -> item.getItem())
                    .orElse(null))
            .and()
        .withStringInput("workspaceName")
            .name("New workspace name")
            .next(context -> null)
            .and()
        .withPathInput("workspacePath")
            .name("Workspace path")
            .next(context -> null)
            .and()
        .build();
```

The selection result returns the ID of the branch to run:

```mermaid
flowchart TD
    A["action<br/>Choose action"] -->|Create new| B["workspaceName<br/>Enter name"]
    A -->|Open existing| C["workspacePath<br/>Enter path"]
    B --> D["Stop flow"]
    C --> D
```

Both branches declare next(context -> null) to finish after collecting data. If you omit next(...) at the end of a branch, the flow applies its next-step rule; it may then continue to the following component in default order and accidentally enter the other branch.

## 6. How do next(...) and default order work together?

Think of next(...) as deciding the next step at runtime. When a component does not declare a next function, the flow uses the normal order. When a next function is present, its return value decides which component to jump to or whether to stop.

| Configuration on current component | Behavior |
| --- | --- |
| No next(...) configured | Continues in the flow's normal order |
| next(...) returns a valid ID | Jumps to the component with that ID |
| next(...) returns null | Stops the flow at the current step |
| next(...) returns a non-existent ID | Stops the flow at the current step |

In branching flows, explicitly declare next(...) at the end of every branch. This prevents the flow from proceeding into components that do not belong to the branch the user chose.

Do not let next(...) return IDs based on unchecked display strings. Use constants to avoid typos:

```java
private static final String STEP_WORKSPACE_NAME = "workspaceName";
private static final String STEP_WORKSPACE_PATH = "workspacePath";
```

Then use these constants in both component declarations and navigation logic.

## 7. Operations that do not change flow order

Several configuration methods commonly appear in the builder but do not change the execution sequence on their own:

| Method | Effect | Changes order by itself? |
| --- | --- | --- |
| name(...) | Sets the component's display name | No |
| defaultValue(...) | Sets the default value | No |
| selectItems(...) | Provides the list of choices | No |
| preHandler(...) | Registers logic before component runs | No |
| postHandler(...) | Registers logic after component runs | No |
| and() | Returns to parent builder to declare next step | No |
| next(...) | Selects the next component ID at runtime | Yes, alters path |
| order(...) | Explicitly sets component order | Yes, participates in ordering config |

A default value does not mean skipping the component. It only provides an initial value for the input step; the user still passes through the component in flow order unless the path is changed by navigation configuration.

preHandler and postHandler are suitable for preparing context, validating, or processing a step's result. Do not use them to simulate navigation via side effects; keep step transition rules inside next(...) so the flow stays readable and testable.

## 8. Designing maintainable flow order

For linear flows, declare components in the business sequence the user needs to complete:

1. Collect information needed to identify the target object.
2. Collect parameters that depend on that object.
3. Display options or a confirmation step.
4. Return results to the command so the service executes business logic.

Deployment flow example:

```text
project       Enter project code
environment   Select environment
version       Enter version
confirm       Confirm deployment
```

If a step is needed only in a specific case, split it into a branch instead of adding many steps and asking users to enter unused values. Branches should have clear endpoints.

Several principles help reduce bugs:

- Pick IDs that reflect the step's data or role rather than generic names like step1, step2.
- Keep builder declarations ordered top-to-bottom for a readable default flow.
- Use order(...) only when explicit component ordering is needed; document why if the order differs from declaration position.
- Add next(...) only where conditional branching or early termination is required.
- Ensure every target ID in next(...) is declared in the same flow.
- Put next(context -> null) at the end of a branch to avoid falling through into the next component.
- Use constants for IDs when a flow has many branches.
- Avoid long business logic inside next lambdas; call a service or precompute data and return only the target ID.

## 9. Testing execution order

Flow testing should verify both the default order and conditional paths.

**For linear flows:**

- Verify the first component appears according to its declaration position.
- Verify subsequent components appear in the right order.
- Verify each step's result is stored under its corresponding ID.
- Verify the flow returns results only after all steps have completed.

**For flows with order(...):**

- Verify ordering when all steps have explicit order values.
- Verify adding a new step does not alter ordering unexpectedly.
- Avoid duplicate order values unless there is an explicit handling rule.

**For flows with next(...):**

- Test every selection branch.
- Test branches returning a valid ID.
- Test branches returning null to stop.
- Test non-existent IDs to verify the flow does not proceed to unintended steps.
- Verify the last component of a branch does not fall through into the next branch.

You can extract the next-ID decision function into a small Java method for unit testing without opening a terminal. Then use shell testing to verify that the integrated flow presents components in the right sequence. For interactive flows, test accepting defaults, changing selections, and cancelling operations.

## 10. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Component appears out of expected sequence | Order of with... calls does not reflect business order | Reorder steps in the builder |
| Flow skips a component | next(...) returns another step's ID | Check the returned ID value |
| Flow stops immediately after a choice | next(...) returns null or a non-existent ID | Return a declared ID if you want to continue |
| Flow enters an unselected branch | End of branch lacks next(null) | Define a clear stopping point for the branch |
| Adding a component changes order | order(...) is configured or builder order changed | Review order settings and declaration positions |
| Cannot read result after flow ends | Reading ID mismatches or storeResult(false) was set | Use the exact ID and check result storage settings |
| Flow path is hard to follow | Generic IDs and nested navigation lambdas | Use meaningful IDs, constants, and extract decision logic |

## 11. Checklist before finalizing a ComponentFlow

- List steps in business order.
- Declare components in that order for a readable default flow.
- Assign a unique, meaningful ID to each step.
- Use order(int) only when explicit component ordering is needed.
- Verify every next(...) returns a declared ID.
- Return null when you want to end the flow.
- Place stopping points on each branch to avoid running components outside the branch.
- Do not confuse and() with component execution.
- Read results via ComponentFlowResult.getContext() using the exact ID.
- Test default order, explicit order, and every navigation branch.

## References

- [Spring Shell 3.4.3 — Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4.3 — ComponentFlow API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.html)
- [Spring Shell 3.4.3 — ComponentFlow.BaseBuilder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.BaseBuilder.html)
- [Spring Shell 3.4.3 — BaseInputSpec API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/BaseInputSpec.html)
- [Spring Shell 3.4.3 — SingleItemSelectorSpec API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.4.3 — StringInputSpec API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/StringInputSpec.html)
