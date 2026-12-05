# Step Identification and Passing Results Between Components

A command-line wizard typically consists of multiple interrelated questions. The user might enter a project name, choose how to create the project, enter a path, or confirm an action. The result of an earlier step determines which step appears next, and the command needs to retrieve all data once the wizard finishes.

In Spring Shell 3.x, `ComponentFlow` connects interactive components into a single flow. Each component is assigned an ID when declared via `withStringInput(id)`, `withConfirmationInput(id)`, `withSingleItemSelector(id)`, or the corresponding builder methods. The ID identifies the step, serves as the default key for storing the result in `ComponentContext`, and can also be used as the navigation target of `next(...)`.

This article focuses on the Spring Shell 3.4.x API in package `org.springframework.shell.component.flow`. The main topics are choosing stable IDs, storing and reading results, passing data through context, conditional navigation, and retrieving the final results from `ComponentFlowResult`.

## `ComponentFlow` combines components into a flow

`ComponentFlow` provides a builder to declare components in sequence. Each component handles a type of interaction, for example:

- `withStringInput(id)`: string input.
- `withPathInput(id)`: path input.
- `withConfirmationInput(id)`: yes/no confirmation.
- `withSingleItemSelector(id)`: single-item selection.
- `withMultiItemSelector(id)`: multi-item selection.

The default flow runs in the order components are added to the builder. You can alter the flow using `next(...)` to jump to a component with a specific ID or end early.

```mermaid
flowchart TD
    A[Command creates ComponentFlow.Builder] --> B[Declare components and IDs]
    B --> C["build()"]
    C --> D["run()"]
    D --> E[User interacts with each step]
    E --> F[Component stores result in ComponentContext]
    F --> G{Which ID does next return?}
    G -->|Next step ID| E
    G -->|null or non-existent ID| H[Flow ends]
    H --> I["ComponentFlowResult.getContext()"]
    I --> J[Command reads results by ID]
```

## Initializing the builder and identifying each step

Spring Shell provides `ComponentFlow.Builder` to create wizards. Inside a Spring Shell command, you can inject this builder from the Spring context. Clone and reset the builder before declaring a new flow:

```java
import org.springframework.shell.component.flow.ComponentFlow;

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("projectName")
            .name("Project name")
            .defaultValue("inventory")
            .and()
        .withStringInput("description")
            .name("Description")
            .and()
        .withConfirmationInput("confirmed")
            .name("Create project with the above information?")
            .and()
        .build();
```

The argument passed to `withStringInput(...)` or `withConfirmationInput(...)` is the component's ID. IDs should be:

- Unique within the same flow.
- Concise and expressive of the step's data or purpose.
- Used consistently across `next(...)`, `ComponentContext`, and result reading.
- Independent of the display label shown to the user.

For example, `projectName` is a stable ID; `Project name` is a display label and can change across languages without altering result-reading logic.

`clone().reset()` creates a dedicated builder for the current flow declaration. This is useful when a Spring bean builds different wizards across command invocations, preventing leftover component configurations from previous runs.

## Component ID is also the result storage key

`ComponentFlow` specs have `storeResult(boolean)`. By default, the value is `true`: the component's result is stored in `ComponentContext` under the key equal to the ID passed to the builder.

Example:

```java
.withStringInput("projectName")
    .name("Project name")
    .and()
.withConfirmationInput("confirmed")
    .name("Confirm project creation?")
    .and()
```

After the flow completes, the context may contain values under keys `projectName` and `confirmed`. You can disable automatic storage for a step if the application only needs to use the result immediately inside a handler or callback:

```java
.withStringInput("temporaryNote")
    .name("Temporary note")
    .storeResult(false)
    .and()
```

When `storeResult(false)` is set, do not expect the corresponding key to appear in the final result context via automatic storage. If you still need to retain the data, explicitly call `put(...)` in a handler or save the result in an appropriate place.

## Reading results after the flow finishes

`ComponentFlow.run()` returns `ComponentFlow.ComponentFlowResult`. This interface provides `getContext()` to retrieve the flow's `ComponentContext<?>`.

```java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;

ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String projectName = context.get("projectName", String.class);
Boolean confirmed = context.get("confirmed", Boolean.class);
```

`ComponentContext` is a key/value structure and provides commonly used methods:

| Method | Purpose |
| --- | --- |
| `get(key)` | Read value by key |
| `get(key, Type.class)` | Read and cast to the expected class |
| `put(key, value)` | Write a value into the context |
| `containsKey(key)` | Check whether a key has been stored |
| `stream()` | Iterate over key/value pairs |
| `toTemplateModel()` | Convert context into a map for use in templates |

The retrieved data type depends on the component that produced the value. For instance, `StringInput` stores a string; `ConfirmationInput` stores a Boolean. For selectors, check the corresponding result type in the component's API and use the matching type when reading.

Do not assume every step has a result. When a flow branches, components that did not run will not have automatically stored keys. Use `containsKey(...)` before reading the result of an optional branch.

## Passing data between steps via `ComponentContext`

Component contexts extend the `ComponentContext` contract, so handlers can read or write values by key. One step can normalize data and place a derived value in the context; a later step reads that value to prepare a default or continue processing.

Example: the first step enters the project name, and the next step receives the normalized name to suggest a repository name.

```java
import java.util.Locale;

import org.springframework.shell.component.flow.ComponentFlow;

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("projectName")
            .name("Project name")
            .postHandler(context -> {
                String name = context.getResultValue();
                if (name != null && !name.isBlank()) {
                    String normalized = name.trim();
                    context.setResultValue(normalized);
                    context.put("normalizedProjectName", normalized);
                }
            })
            .and()
        .withStringInput("repositoryName")
            .name("Repository name")
            .preHandler(context -> {
                String projectName = context.get(
                        "normalizedProjectName", String.class);
                if (projectName != null && !projectName.isBlank()) {
                    context.setDefaultValue(projectName.toLowerCase(Locale.ROOT)
                            .replace(' ', '-'));
                }
            })
            .and()
        .build();
```

Here:

1. `postHandler(...)` runs after the user completes the `projectName` step.
2. The handler normalizes the name and writes an extra key `normalizedProjectName` into the context.
3. `repositoryName`'s `preHandler(...)` reads that key.
4. The second step uses the normalized data as the default value, which the user can still edit.

`preHandler` and `postHandler` receive the respective component's context. They are suitable for preparing or processing data right around a component's input cycle. For data needed after the entire wizard finishes, read directly from `ComponentFlowResult.getContext()`.

Do not use context as long-term application state storage. Context belongs to a single flow execution; data that must outlive the command should be passed to a service or repository after validation.

## Conditional navigation with `next(...)`

Each spec supports `next(Function<Context, String>)`. The function receives the current component's context and returns the next component's ID. Rules:

- Returns a valid ID: the flow jumps to the component with that ID.
- Returns `null`: the flow ends at the current step.
- Returns a non-existent ID: the flow also ends.
- No `next(...)` declared: the flow runs in builder order.

Example: the user chooses to create a new project or import an existing project:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.shell.component.flow.ComponentFlow;

Map<String, String> actions = new LinkedHashMap<>();
actions.put("Create a new project", "newProject");
actions.put("Import an existing project", "existingProject");

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("action")
            .name("What would you like to do?")
            .selectItems(actions)
            .next(context -> context.getResultItem().get().getItem())
            .and()
        .withStringInput("newProject")
            .name("New project name")
            .next(context -> "review")
            .and()
        .withStringInput("existingProject")
            .name("Existing project path")
            .next(context -> "review")
            .and()
        .withConfirmationInput("review")
            .name("Continue with this selection?")
            .next(context -> null)
            .and()
        .build();
```

The map passed to `selectItems(...)` uses the label for display and the value as the target ID. `getResultItem().get().getItem()` retrieves the value of the selected item, which is `newProject` or `existingProject`. Both branches then transition to `review`; the confirmation step ends the flow by returning `null`.

This is an ID-based navigation model: labels can be translated or changed while step IDs remain stable. If you want to rename a component, update both the value returned from the selector and the corresponding builder ID.

## Reading results of a branching flow

After the user completes or stops the flow, read the context and check keys before using them:

```java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;

ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

Boolean approved = context.get("review", Boolean.class);
if (!Boolean.TRUE.equals(approved)) {
    return "Operation cancelled.";
}

if (context.containsKey("newProject")) {
    String projectName = context.get("newProject", String.class);
    projectService.create(projectName);
}
else if (context.containsKey("existingProject")) {
    String path = context.get("existingProject", String.class);
    projectService.importFrom(path);
}
else {
    return "No valid project selection provided.";
}

return "Wizard completed.";
```

In this example, only one of `newProject` or `existingProject` is created because only one branch executes. `containsKey(...)` distinguishes which branch ran without guessing based on a default value.

Always verify the confirmation result before invoking business logic. A user can stop or decline at the final step; the existence of a key does not mean the operation was approved.

## How do `next(...)` and declaration order differ?

Builder declaration order determines the default execution order. `next(...)` redirects the flow from the current component to a target ID. This allows you to:

- Skip unnecessary steps.
- Choose one of multiple branches.
- End early when the user does not continue.
- Merge different branches back into a single shared step.

Example diagram:

```mermaid
flowchart TD
    A[Choose action] -->|newProject| B[Enter new project name]
    A -->|existingProject| C[Enter existing path]
    B --> D[Confirm]
    C --> D
    D -->|Continue| E[Flow ends and returns result]
    D -->|Cancel| E
```

The target of `next(...)` must match the exact ID passed to a builder like `withStringInput("newProject")`. Returning a display name like `"New project name"` will not transition to the component if the actual ID is `newProject`.

## Component types and storable data

IDs work consistently across component types. The specific result type depends on the component:

| Builder | Component context | Data example |
| --- | --- | --- |
| `withStringInput("name")` | `StringInputContext` | Name string |
| `withPathInput("source")` | `PathInputContext` | Path result per component API |
| `withConfirmationInput("approved")` | `ConfirmationInputContext` | Confirmation Boolean |
| `withSingleItemSelector("format")` | `SingleItemSelectorContext` | Selected item |
| `withMultiItemSelector("features")` | `MultiItemSelectorContext` | List of selected items |

The corresponding specs all have `storeResult(...)`, `preHandler(...)`, `postHandler(...)`, and `next(...)`. That lets you apply the same identification, result storage, and navigation model across multiple interaction types.

Do not coerce all results to `String` if a component returns another type. When reading the context, use the type matching the component and test the actual stored value on the Spring Shell version you are using.

## Organizing maintainable IDs and context keys

A large flow can have many branches and many results. Choose a clear ID naming convention:

| Step category | Example IDs |
| --- | --- |
| Core info | `projectName`, `owner`, `description` |
| Selection | `creationMode`, `environment`, `format` |
| Branch | `createNew`, `importExisting` |
| Confirmation | `review`, `confirmDelete` |
| Derived value | `normalizedName`, `resolvedPath` |

Do not use the same key for two different pieces of data. If handlers create derived keys, pick names distinct from component IDs to avoid overwriting automatically stored results. For multi-step wizards, you can group ID constants into a dedicated class to avoid typos between the builder and context reading.

Example:

```java
final class ProjectFlowKeys {
    static final String PROJECT_NAME = "projectName";
    static final String NORMALIZED_NAME = "normalizedName";
    static final String REPOSITORY_NAME = "repositoryName";
    static final String CONFIRMED = "confirmed";

    private ProjectFlowKeys() {
    }
}
```

These constants can be used in the builder and when reading results. However, the value returned from `next(...)` must still match the corresponding component ID.

## Common errors

| Error | Consequence | Resolution |
| --- | --- | --- |
| Using display label as target ID | `next(...)` cannot find component | Return the ID passed to `with...Input(id)` |
| Using duplicate IDs | Context keys may be overwritten and navigation becomes ambiguous | Use unique IDs within a flow |
| Renaming an ID but forgetting `next(...)` | Branch does not run as expected or flow stops | Update the ID in builder, selector, and callback together |
| Disabling `storeResult` then reading final key | Context has no auto-stored result | Re-enable or explicitly `put(...)` data to retain |
| Assuming every branch has a key | May receive `null` when reading an unexecuted branch | Use `containsKey(...)` before reading |
| Reading result with wrong type | May cause cast errors | Use the type corresponding to the component |
| Returning `null` from `next(...)` thinking it continues in builder order | Flow ends immediately at that step | Omit `next` if you want default order |
| Returning a non-existent ID | Flow ends instead of advancing | Check navigation targets against declared IDs |
| Reusing shared builder without clone/reset | Old configuration may affect new flows | Call `clone().reset()` each time a flow is created |
| Calling service inside handler before confirmation | Data may be written even if user cancels wizard | Collect data first, confirm, then invoke business logic |

## Testing flow and passing results

Testing should cover the default path, each branch, and result storage:

| Case | What to verify |
| --- | --- |
| Linear flow | Components run in builder order |
| Component ID | ID is used properly in context keys and navigation callbacks |
| Default `storeResult` | Result is stored in context under the ID |
| `storeResult(false)` | Result is not automatically stored under the ID |
| `postHandler` | Value is normalized or derived key is written properly |
| `preHandler` | Existing value is read and used to prepare the next component |
| `next` returns valid ID | Flow transitions to the right component |
| `next` returns `null` | Flow stops at the current step |
| `next` returns non-existent ID | Flow ends according to framework rules |
| Selector branches | Each choice leads to the right branch |
| Unexecuted branch | Keys from that branch are not assumed to exist |
| Flow result | `getContext()` contains the saved results |
| User cancels | Command does not invoke business operations requiring confirmation |

For integration testing, use Spring Shell's terminal test support to run the flow and supply keystrokes/selections. Standalone unit tests for `next(...)` can verify ID return logic, but do not replace testing the entire navigation flow and values saved in context.

## Workflow for building a `ComponentFlow`

1. List the steps to ask and choose the appropriate component type for each step.
2. Assign a unique, stable ID to each component.
3. Clone and reset `ComponentFlow.Builder`, then declare components in the desired default order.
4. Keep `storeResult(true)` if the command needs to read results at the end; disable only when an alternative storage mechanism is used.
5. Use `preHandler` and `postHandler` to prepare or normalize data between steps.
6. Use `next(...)` to navigate to the next step ID; return `null` when you want to finish.
7. Run the flow, retrieve `ComponentFlowResult.getContext()`, and read values by key and data type.
8. Check optional branch keys and confirmation before calling business logic.
9. Test each branch, cancellation cases, and final results.

`ComponentFlow` turns multiple input components into an identifiable, navigable workflow. By using consistent IDs, storing results in `ComponentContext`, and checking branches before reading, commands can pass data between steps without manually managing numerous temporary variables or hand-coding input loops.

## References

- [Flow – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [ComponentFlow API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.html)
- [ComponentFlow.Builder API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [ComponentFlowResult API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [ComponentContext API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
- [StringInputSpec API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/StringInputSpec.html)
- [SingleItemSelectorSpec API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [ConfirmationInputSpec API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ConfirmationInputSpec.html)
