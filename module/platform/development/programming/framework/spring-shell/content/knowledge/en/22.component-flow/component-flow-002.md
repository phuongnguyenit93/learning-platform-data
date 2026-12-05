# ComponentFlow.Builder and Per-Run Configuration

When a command needs to ask the user for multiple pieces of information in sequence, calling each component individually can make the code hard to follow. Spring Shell 3.x's `ComponentFlow` groups input steps into a single flow: declare components using a builder, build the flow, run the flow, and then read the aggregated result.

A key point is that `ComponentFlow.Builder` is stateful. Each run may require a different list of choices, default values, or processing branches. Therefore, create a separate flow configuration for each invocation by cloning the Spring-configured builder, resetting the component definitions, and then adding the steps needed for the current run.

## 1. What is ComponentFlow?

`ComponentFlow` connects multiple interactive components into a wizard. Each component collects a type of data, for example:

- `withStringInput(...)`: text input.
- `withPathInput(...)`: path input or selection.
- `withConfirmationInput(...)`: yes/no confirmation.
- `withSingleItemSelector(...)`: single-item selection.
- `withMultiItemSelector(...)`: multi-item selection.

The default order of components matches their declaration order in the builder. You can use `next(...)` to transition to a component conditionally. If the function returns `null` or a non-existent ID, the flow stops there.

A flow is useful when creating projects, configuring connections, deploying applications, importing data, or performing an operation that requires confirmation before writing changes. <Link url="https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html" title="Flow — Spring Shell 3.4.3"/>.

## 2. Lifecycle from Builder to Result

A single run typically has five steps:

1. Obtain a builder configured with the terminal and rendering services.
2. Clone the builder and reset the previous component list.
3. Declare components with IDs, names, default values, choices, and next branches.
4. Call `build()` to create `ComponentFlow`, then call `run()` to start interaction.
5. Read `ComponentFlowResult.getContext()` to retrieve the data the user entered or selected.

```mermaid
flowchart TD
    A[ComponentFlow.Builder] --> B[clone and reset]
    B --> C[Declare components]
    C --> D[build]
    D --> E[ComponentFlow.run]
    E --> F[ComponentFlowResult]
    F --> G[ComponentContext]
    G --> H[Command processes result]
```

`build()` only creates the flow; `run()` opens the terminal UI and waits for user interaction. Separating the two steps allows you to finish building the configuration and then decide when to execute it.

## 3. Injecting ComponentFlow.Builder in Spring Shell 3.x

In a Spring Shell 3.x application, you can inject `ComponentFlow.Builder` into a command component. Spring configures the builder to use the application's terminal, `ResourceLoader`, and `TemplateExecutor`.

```java
// This code runs inside a command that has componentFlowBuilder injected.
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    private final ComponentFlow.Builder componentFlowBuilder;

    public ProjectCommands(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    @ShellMethod(key = "project setup", value = "Set up a new project")
    public String setup() {
        // Create and run the flow here.
        return "Setup completed.";
    }
}
```

The Spring Shell Flow documentation illustrates injecting the builder via Spring and calling `clone().reset()` before adding components. This approach preserves the builder's infrastructure configuration while creating a fresh working copy for the current run.

## 4. Why clone and reset for each run?

The builder is a stateful object: each call to `withStringInput`, `withPathInput`, or `withSingleItemSelector` adds a component definition to the configuration. If you share a single builder and keep adding components on every command invocation, definitions from previous runs may remain in the builder and cause subsequent flows to contain extra steps or duplicate IDs.

The pattern used in the Spring Shell documentation:

```java
ComponentFlow.Builder runBuilder = componentFlowBuilder.clone().reset();
```

- `clone()` creates a copy of the builder to work with.
- `reset()` clears component configurations on the copy, preparing a fresh step list.
- The original builder continues to hold the infrastructure configuration provided by Spring.

Create `runBuilder` inside each command invocation. Do not store a builder with one user's added steps in a shared field to reuse for another user. If the application creates a builder manually with `ComponentFlow.builder()`, you must provide the appropriate `Terminal`, `ResourceLoader`, and `TemplateExecutor` before building.

## 5. Creating a simple flow with StringInput and ConfirmationInput

The following example asks for a workspace name and then asks the user to confirm creating the workspace:

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.ComponentFlow.ComponentFlowResult;
import org.springframework.shell.component.context.ComponentContext;

ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withStringInput("workspaceName")
            .name("Workspace name")
            .defaultValue("my-workspace")
            .and()
        .withConfirmationInput("confirmCreate")
            .name("Create this workspace?")
            .and()
        .build();

ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String workspaceName = context.get("workspaceName", String.class);
Boolean confirmed = context.get("confirmCreate", Boolean.class);
```

Each component has a unique ID. When `storeResult` is enabled (the default is `true`), the value after the user completes the component is saved in the context under that ID as the key. After `run()`, the command reads the results via `getContext()`.

The example above only collects data. Before calling the service to create the workspace, verify that the user confirmed and that the workspace name satisfies business rules.

## 6. Creating dynamic configuration for each run

Choices often depend on current data: the list of projects the user is allowed to access, active environments, or available regions. Query the data in the command before building the flow, then build a new `SelectItem` list for that run.

```java
import java.util.List;
import org.springframework.shell.component.flow.SelectItem;

List<SelectItem> environmentItems = environmentService.findAvailableForCurrentUser()
        .stream()
        .map(environment -> SelectItem.of(
                environment.displayName(), environment.id()))
        .toList();

if (environmentItems.isEmpty()) {
    return "You do not have any available environments.";
}

ComponentFlow.Builder runBuilder = componentFlowBuilder.clone().reset();
ComponentFlow flow = runBuilder
        .withSingleItemSelector("environment")
            .name("Select deployment environment")
            .selectItems(environmentItems)
            .and()
        .build();
```

In `SelectItem.of(name, item)`, `name` is the label displayed to the user, while `item` is the value stored as the result. Store a stable ID in `item` rather than storing the whole domain object or relying solely on a display name that may change.

Recreating the list on each run ensures choices reflect the current state. The service still needs to re-check permissions and environment state when the command executes the operation, because data may change after the flow finishes.

## 7. Reading results from ComponentFlowResult and ComponentContext

`ComponentFlow.run()` returns `ComponentFlowResult`. Call `getContext()` to obtain the flow's aggregated context. `ComponentContext` provides key/value operations:

| API | Purpose |
| --- | --- |
| `get(key)` | Retrieve value by component ID |
| `get(key, Type.class)` | Retrieve value and require the expected type |
| `containsKey(key)` | Check whether a value exists |
| `put(key, value)` | Write additional data into the context |
| `stream()` | Iterate over key/value pairs |
| `toTemplateModel()` | Convert context into a model for templates |

Example reading multiple values:

```java
ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String projectName = context.get("projectName", String.class);
String environmentId = context.get("environment", String.class);
Boolean confirmed = context.get("confirm", Boolean.class);

if (!Boolean.TRUE.equals(confirmed)) {
    return "Operation cancelled.";
}

deploymentService.deploy(projectName, environmentId);
```

`get(key, type)` makes the code express the expected result type clearly. If a component can be skipped due to a conditional branch, the corresponding key may not exist; check before using it or handle `null` values.

## 8. storeResult and component IDs

`storeResult(boolean)` determines whether a component automatically stores its result into `ComponentContext`. The default is `true`.

```java
runBuilder.withStringInput("projectName")
        .name("Project name")
        .storeResult(true)
        .and();
```

When you need to handle the result separately in `postHandler` or do not want to put the value into the shared context, you can set `storeResult(false)`. If automatic storage is disabled, the command should not assume `context.get("projectName")` has a value; store the value explicitly in an appropriate place in the handler or use the component result through the corresponding API.

The ID is the result key, so it must be unique within a flow. Use descriptive names such as `projectName`, `environment`, `confirmDeploy`; avoid generic IDs like `input1` or reusing one ID for two different components.

## 9. Conditional navigation with next

Normally, a flow runs in the order components are declared. `next(...)` lets you decide the next component based on the current result. The function must return the target component's ID; returning `null` or a non-existent ID stops the flow.

Example where the user chooses to create a new project or use an existing project:

```java
import java.util.Map;

ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withSingleItemSelector("mode")
            .name("What would you like to do?")
            .selectItems(Map.of(
                    "Create a new project", "newProject",
                    "Select an existing project", "existingProject"))
            .next(context -> context.getResultItem().get().getItem())
            .and()
        .withStringInput("newProject")
            .name("New project name")
            .next(context -> "confirm")
            .and()
        .withSingleItemSelector("existingProject")
            .name("Existing project")
            .selectItems(existingProjectItems)
            .next(context -> "confirm")
            .and()
        .withConfirmationInput("confirm")
            .name("Confirm continue?")
            .and()
        .build();
```

Here, the `item` value of the first choice matches the target component ID. If the user selects `newProject`, the flow goes to the name input step; if the user selects `existingProject`, the flow goes to the existing project selector. Both branches then proceed to the `confirm` step.

Ensure every ID returned by `next(...)` has been declared in the builder. When using `getResultItem().get()`, call it only when the component is guaranteed to have a selection result; for flows that can be cancelled or may have no selection, check `Optional` before extracting the item.

## 10. Branching based on business data

It is not mandatory for the `item` value to match the component ID. You can write an explicit mapping function:

```java
.next(context -> {
    String selectedMode = context.getResultItem()
            .map(item -> item.getItem())
            .orElse(null);

    if ("new".equals(selectedMode)) {
        return "newProjectDetails";
    }
    if ("existing".equals(selectedMode)) {
        return "existingProjectPicker";
    }
    return null;
})
```

This approach works well when business values and component IDs follow different conventions or require extra conditions. Keep the `next` function short and deterministic; if navigation decisions require complex data queries, prepare the data before building the flow instead of calling external systems inside the callback.

## 11. Using preHandler and postHandler

Each spec supports `preHandler(...)` and `postHandler(...)` to run logic around a component:

- `preHandler`: runs before the component starts accepting input; useful for setting a message or default value based on context.
- `postHandler`: runs after the component completes; useful for recording results or preparing data for the next step.

Example:

```java
runBuilder.withStringInput("projectName")
        .name("Project name")
        .preHandler(context -> {
            if (context.getInput() == null) {
                context.setMessage("Enter a new project name.");
            }
        })
        .postHandler(context -> auditService.recordInputCompleted(
                "projectName"))
        .and();
```

`preHandler` and `postHandler` receive the component's specific context, such as `StringInputContext` or `SingleItemSelectorContext`. Use only APIs appropriate for that context type. Do not place final business write operations in a handler if the user can still cancel the flow in a later step.

## 12. Customizing components and order

Each spec provides properties suited to its input type:

| Spec | Common configuration |
| --- | --- |
| `StringInputSpec` | `name`, `defaultValue`, `maskCharacter`, `renderer`, `template` |
| `PathInputSpec` | `name`, `defaultValue`, `renderer`, `template` |
| `ConfirmationInputSpec` | `name`, `resultValue`, `renderer`, `template` |
| `SingleItemSelectorSpec` | `selectItems`, `defaultSelect`, `max`, `sort`, `renderer` |
| `MultiItemSelectorSpec` | `selectItems`, `max`, `sort`, `renderer` |

Specs also support `order(...)` via `BaseInputSpec` if you need to adjust ordering. In typical cases, declare steps in their natural order and use `next(...)` only for conditional branches.

`renderer(...)` takes a function that produces a list of `AttributedString`; `template(...)` selects a display template. Prefer default configurations first, and customize renderer/template only when the default experience does not meet your application's needs.

## 13. Builder infrastructure configuration

`ComponentFlow.Builder` has infrastructure configuration methods:

```java
builder.terminal(terminal)
        .resourceLoader(resourceLoader)
        .templateExecutor(templateExecutor);
```

- `terminal(...)` provides the terminal for components to read input and render.
- `resourceLoader(...)` provides template/resource loading capability.
- `templateExecutor(...)` executes templates used for component UI.

When injecting a builder configured by Spring Shell, these services are usually already attached. There is no need to create a new terminal or template executor for every run. When calling `ComponentFlow.builder()` manually, you must supply the appropriate dependencies before building.

`clone().reset()` retains the underlying configuration of the cloned builder and clears existing flow definitions on the copy. This is why you should clone the Spring-configured builder instead of creating an empty builder and forgetting to attach rendering services.

## 14. Handling cancellation and validating results

A flow is an input collection UI, not the place to enforce all business rules. After `run()`, the command should check values that may be absent:

```java
ComponentContext<?> context = flow.run().getContext();

String projectName = context.get("projectName", String.class);
Boolean confirmed = context.get("confirm", Boolean.class);

if (projectName == null || projectName.isBlank()) {
    return "No valid project name provided.";
}
if (!Boolean.TRUE.equals(confirmed)) {
    return "Operation was not confirmed.";
}

projectService.create(projectName);
```

Default values do not guarantee the user entered a valid value. Check for empty strings and format rules after reading the context, and let the service verify whether the name already exists, whether the user has permission to create the project, and whether the system state is still valid.

Do not perform write or deployment operations before the entire flow completes and the user confirms. This avoids leaving partial data if the user exits mid-wizard.

## 15. Creating a separate path for scripts and non-interactive mode

`ComponentFlow` requires an interactive terminal to prompt the user and wait for choices. Do not invoke a flow in scripts/CI and wait for keyboard input.

For commands that need automated execution, provide corresponding options/arguments:

```text
project create --name order-service --environment staging --confirm
```

This command can share the same business service with the interactive command. One interactive command collects input via ComponentFlow; the non-interactive command receives data directly from parameters. Both invoke validation and authorization services before writing data.

## 16. Testing flow configuration and results

Separate testing of configuration data from testing the terminal experience:

| Case | What to verify |
| --- | --- |
| Simple flow | Components run in builder order |
| Multiple clone/reset calls | Later flows do not contain components from earlier flows |
| Duplicate ID | Configuration issue detected during build or test |
| String input | Value is saved under the component ID |
| Selector | Context receives the right `item`, not confused with display label |
| Multi selector | Result contains the exact selected items |
| Branching | `next` goes to the right component ID |
| Stop branch | `next` returning `null` or non-existent ID stops the flow |
| Confirmation | Service runs only when confirmation result is `true` |
| Dynamic options | List reflects current data on each invocation |
| Cancellation | Command handles missing context or incomplete results |
| Non-interactive | Script uses parameters directly, does not invoke interactive flow |

Unit tests can verify selection list generation, the `next` function, and context processing logic. Integration tests should run the flow with a simulated or interactive terminal to verify navigation keys, item selection, and properly stored results.

## 17. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Second flow run includes steps from first run | Shared builder was mutated | Create a new copy using `clone().reset()` |
| Cannot read result | `storeResult(false)` or wrong component ID | Check `storeResult` and context key |
| Got label instead of ID | Confused `SelectItem.name()` with `item()` | Use `item` as the stable business value |
| Flow takes wrong branch | `next` returns a non-existent or misspelled ID | Match target against IDs declared in builder |
| Subsequent component does not run | `next` returns `null` or non-existent ID | Check navigation conditions |
| Stale selection list | Options created once at bean initialization | Query data and build `SelectItem` on every run |
| Service called even though user did not confirm | Confirmation result not checked after `run()` | Call service only when `Boolean.TRUE.equals(...)` |
| Flow hangs in CI | Interactive flow invoked in non-interactive mode | Accept values via options/arguments |
| Template does not render | Manually created builder lacks ResourceLoader or TemplateExecutor | Inject Spring-configured builder or attach required dependencies |

## 18. Capstone exercise

Build a project deployment wizard with dynamic selections and conditional branching:

1. Inject `ComponentFlow.Builder` into a `@ShellComponent`.
2. On each command call, query the list of projects and environments the current user is allowed to use.
3. Build fresh `SelectItem` instances from the queried data.
4. Create a flow using `componentFlowBuilder.clone().reset()`.
5. Let the user choose to create a new project or select an existing project.
6. Use `next(...)` to transition to the appropriate name input or project selector component.
7. Ask for the environment and confirmation before deploying.
8. Read results via `ComponentFlowResult.getContext()` and component IDs.
9. If the user does not confirm, exit without calling the deployment service.
10. Write unit tests for branching and integration tests for the flow; add an option-based command to run the same service in CI.

After completing the exercise, you should be able to explain why the builder needs clone/reset, where dynamic data is created, how `storeResult` saves results, and why the command executes business logic only after the flow finishes.

## 19. Completion criteria

| Competency | Criterion |
| --- | --- |
| Builder lifecycle | Create a fresh builder for each run with `clone().reset()` |
| Component specs | Declare string, path, confirmation, and selector steps |
| Dynamic config | Build selection lists based on current data |
| Flow execution | Distinguish `build()` and `run()` |
| Result context | Read results via `ComponentFlowResult` and `ComponentContext` |
| Result storage | Understand `storeResult` and component IDs |
| Branching | Navigate with `next` to the right component ID |
| Handlers | Use pre/post handlers within component scope |
| Validation | Validate results and confirmation before business logic |
| Automation | Provide non-interactive invocation via options/arguments |
| Testing | Test clone/reset, results, branches, and cancellation |

## References

- [Spring Shell 3.4.3 — Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4.3 — `ComponentFlow.Builder` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [Spring Shell 3.4.3 — `ComponentFlow.BaseBuilder` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.BaseBuilder.html)
- [Spring Shell 3.4.3 — `ComponentContext` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 3.4.3 — `SingleItemSelectorSpec` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.4.3 — `PathInputSpec` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/PathInputSpec.html)
