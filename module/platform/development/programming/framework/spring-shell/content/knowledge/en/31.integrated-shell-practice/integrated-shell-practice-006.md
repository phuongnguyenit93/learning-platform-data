# Multi-Step Input Using ComponentFlow with Branching Support

## 1. The Multi-Step Input Problem

A CLI command sometimes needs several pieces of information before executing business logic. For example, a project setup operation may need a name, description, and confirmation; an import operation may need to pick a file and then confirm. Packing everything into a single command line makes the syntax long and hard to remember. Writing multiple manual input-reading loops forces the code to manage prompts, state, navigation, cancellation, and error display.

Spring Shell provides UI components such as `StringInput`, `PathInput`, `ConfirmationInput`, `SingleItemSelector`, and `MultiItemSelector`. `ComponentFlow` connects these components into an ordered wizard that can branch based on the result of a previous step.

This lesson uses the stable Spring Shell 3.4.3 API in the `org.springframework.shell.component.flow` package. The example implements a project configuration wizard: the user chooses to create a new project, import data, or exit; each choice leads to a different input branch.

## 2. How Does ComponentFlow Work?

Each component handles one specific interaction. When run, a component receives input, creates a context holding its result, and renders its final state. `ComponentFlow` chains those executions into a single flow.

Key components:

| Component | Role |
|---|---|
| `ComponentFlow.Builder` | Declares components, IDs, display names, default values, and navigation. |
| `ComponentFlow` | The wizard created from the builder and executed via `run()`. |
| `ComponentFlow.ComponentFlowResult` | Result returned after the flow finishes. |
| `ComponentContext` | Key/value context storing the results of components. |
| `next(...)` | Selects the next component ID or stops the flow. |
| `storeResult(...)` | Controls whether the result is automatically stored in the context under the component ID. |

By default, execution follows the order in which components were added to the builder. When a component declares `next(...)`, the returned value determines the next step. If the callback returns `null` or an ID that does not exist, the flow stops there.

```mermaid
flowchart TD
    A["First component"] --> B{"Has next callback?"}
    B -->|"No"| C["Next component in builder order"]
    B -->|"Yes: returns ID"| D["Jump to component with that ID"]
    B -->|"Yes: null or unknown ID"| E["End flow"]
    C --> B
    D --> B
```

Crucially, the ID used in `next(...)` must match the ID passed to `withStringInput(...)`, `withPathInput(...)`, `withConfirmationInput(...)`, or the corresponding selector. The display label in `.name(...)` is only for the user, not the navigation ID.

## 3. Components Available in a Flow

Spring Shell 3.4.3 provides the following commonly used component types:

| Builder Method | Received Data | Use Case |
|---|---|---|
| `withStringInput(id)` | `String` | Name, description, identifier, or note. |
| `withPathInput(id)` | `Path` | Selecting a file or directory path. |
| `withConfirmationInput(id)` | `Boolean` | Confirming before an operation with side effects. |
| `withSingleItemSelector(id)` | One selected value | Choosing an operation, environment, or configuration type. |
| `withMultiItemSelector(id)` | Multiple selected values | Choosing multiple modules, features, or files. |

For example, a linear flow can ask for a project name, target directory, and then confirmation:

~~~java
ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withStringInput("project-name")
            .name("Project name")
            .and()
        .withPathInput("target-directory")
            .name("Target directory")
            .and()
        .withConfirmationInput("confirm")
            .name("Create project with the above details?")
            .defaultValue(false)
            .and()
        .build();

ComponentFlow.ComponentFlowResult result = flow.run();
~~~

Each `with...Input(id)` returns a spec builder. Call `.and()` to return to `ComponentFlow.Builder` and declare the next component. Once all declarations are complete, `.build()` creates the flow and `.run()` starts the interaction.

## 4. Registering ComponentFlow.Builder in the Application

In Spring Shell 3.4.3, auto-configuration provides a `ComponentFlow.Builder` to inject into beans. Official documentation injects this builder and then calls `clone().reset()` before building a flow.

~~~java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class SetupCommands {

    private final ComponentFlow.Builder componentFlowBuilder;

    public SetupCommands(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    @ShellMethod(key = "setup demo", value = "Run the demo configuration wizard")
    public String setup() {
        ComponentFlow flow = componentFlowBuilder.clone().reset()
                .withStringInput("environment")
                    .name("Environment")
                    .defaultValue("dev")
                    .and()
                .withConfirmationInput("confirm")
                    .name("Apply configuration?")
                    .defaultValue(false)
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        return "Configuration collected";
    }
}
~~~

This is an abbreviated structural example; in a real application, read `result.getContext()` and invoke the service only when the user confirms. `clone().reset()` creates a fresh builder for the current invocation, preventing configuration from one call from leaking into the next.

## 5. Declaring Steps and Reading Results

Each component has an ID. By default, the component automatically stores its result into `ComponentContext` under that ID (`storeResult` defaults to `true`). After the flow ends, obtain the context from `ComponentFlowResult` and read values by ID:

~~~java
ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> values = result.getContext();

String environment = values.get("environment", String.class);
Boolean confirmed = values.get("confirm", Boolean.class);
~~~

For `PathInput`, the result type is `Path`:

~~~java
Path target = values.get("target-directory", Path.class);
~~~

You can check whether a branch ran using `containsKey(...)`:

~~~java
if (values.containsKey("environment")) {
    // The branch with the environment input step was executed.
}
~~~

Do not assume every key is present. In a branching flow, components on unselected branches do not run and therefore have no corresponding entries in the context.

## 6. Branching with the next Callback

A selector can return the ID of the next step to execute. For instance, the user picks one of three actions:

- Create project: jump to `project-name`.
- Import data: jump to `import-path`.
- Exit: end the flow.

Declaring the selector:

~~~java
import java.util.List;
import org.springframework.shell.component.flow.SelectItem;

builder.withSingleItemSelector("operation")
        .name("Which operation would you like to perform?")
        .selectItems(List.of(
                SelectItem.of("Create project", "project-name"),
                SelectItem.of("Import data", "import-path"),
                SelectItem.of("Exit", "exit")))
        .next(context -> context.getValue()
                .filter(value -> !"exit".equals(value))
                .orElse(null))
        .and();
~~~

`SingleItemSelectorContext.getValue()` returns `Optional<String>`. In the example, the selected value is the ID of the next component. The `exit` value is mapped to `null`, so the flow ends immediately after the selector.

If you need the full selected item object, use `context.getResultItem()`. This API returns an `Optional` of the selected item; you can extract the value with `getResultItem().map(item -> item.getItem())`.

## 7. Diagram of a Two-Branch Wizard

The integrated example below creates two independent branches. The project creation branch asks for a name, description, and confirmation. The import branch asks for a data file and confirmation. Only after the flow finishes does the command call the business service.

```mermaid
flowchart TD
    A["Select operation"] -->|"Create project"| B["Enter project name"]
    B --> C["Enter description"]
    C --> D{"Confirm creation?"}
    A -->|"Import data"| E["Select file"]
    E --> F{"Confirm import?"}
    A -->|"Exit"| Z["End flow"]
    D --> R["Read ComponentContext"]
    F --> R
    Z --> R
    R -->|"Confirmed"| S["Call business service"]
    R -->|"Cancelled or exited"| T["Return message"]
```

## 8. Complete Example: Wizard to Create a Project or Import a File

The following example uses Spring Shell 3.4.3 with legacy command annotations to focus on `ComponentFlow`. `ProjectService` and `ImportService` are application business services; they must be registered as Spring beans.

~~~java
package com.example.cli.commands;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.SelectItem;
import org.springframework.shell.component.support.AbstractTextComponent.TextComponentContext.MessageLevel;
import org.springframework.shell.context.ShellContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectWizardCommands {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final ShellContext shellContext;
    private final ProjectService projectService;
    private final ImportService importService;

    public ProjectWizardCommands(
            ComponentFlow.Builder componentFlowBuilder,
            ShellContext shellContext,
            ProjectService projectService,
            ImportService importService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.shellContext = shellContext;
        this.projectService = projectService;
        this.importService = importService;
    }

    @ShellMethod(key = "project wizard", value = "Configure a project step by step")
    public String runWizard() {
        if (!shellContext.hasPty()) {
            return "The wizard requires an interactive terminal. Please run it in the REPL.";
        }

        ComponentFlow flow = componentFlowBuilder.clone().reset()
                .withSingleItemSelector("operation")
                    .name("Which operation would you like to perform?")
                    .selectItems(List.of(
                            SelectItem.of("Create project", "project-name"),
                            SelectItem.of("Import data", "import-path"),
                            SelectItem.of("Exit", "exit")))
                    .next(context -> context.getValue()
                            .filter(value -> !"exit".equals(value))
                            .orElse(null))
                    .and()

                .withStringInput("project-name")
                    .name("Project name")
                    .next(context -> {
                        String name = context.getResultValue();
                        if (name == null || name.isBlank()) {
                            context.setMessage(
                                    "Project name must not be blank",
                                    MessageLevel.ERROR);
                            return "project-name";
                        }
                        return "project-description";
                    })
                    .and()

                .withStringInput("project-description")
                    .name("Project description")
                    .defaultValue("")
                    .next(context -> "confirm-create")
                    .and()

                .withConfirmationInput("confirm-create")
                    .name("Create project with the above details?")
                    .defaultValue(false)
                    .next(context -> null)
                    .and()

                .withPathInput("import-path")
                    .name("Select file to import")
                    .next(context -> {
                        Path path = context.getResultValue();
                        if (path == null || !Files.isRegularFile(path)
                                || !Files.isReadable(path)) {
                            context.setMessage(
                                    "File does not exist or is not readable",
                                    MessageLevel.ERROR);
                            return "import-path";
                        }
                        return "confirm-import";
                    })
                    .and()

                .withConfirmationInput("confirm-import")
                    .name("Import this file?")
                    .defaultValue(false)
                    .next(context -> null)
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult flowResult = flow.run();
        ComponentContext<?> values = flowResult.getContext();

        if (values.containsKey("project-name")) {
            Boolean confirmed = values.get("confirm-create", Boolean.class);
            if (!Boolean.TRUE.equals(confirmed)) {
                return "Cancelled project creation";
            }

            String name = values.get("project-name", String.class).trim();
            String description = values.get("project-description", String.class);
            projectService.create(name, description == null ? "" : description.trim());
            return "Created project " + name;
        }

        if (values.containsKey("import-path")) {
            Boolean confirmed = values.get("confirm-import", Boolean.class);
            if (!Boolean.TRUE.equals(confirmed)) {
                return "Cancelled import operation";
            }

            Path path = values.get("import-path", Path.class);
            importService.importFrom(path);
            return "Imported data from " + path;
        }

        return "Exited wizard";
    }
}
~~~

Points to observe:

1. `ShellContext.hasPty()` checks whether the shell has a real PTY terminal. If the command runs in CI or input/output is redirected, the wizard returns a message instead of blocking for input.
2. The selector returns the ID of the first step in the selected branch. The other branch does not run.
3. `project-name` validates the name right after the user enters it. If blank, the callback sets an error message and returns the same ID `project-name` to prompt again.
4. `import-path` verifies that the file exists, is a regular file, and is readable before advancing to confirmation.
5. Confirmation steps default to `false`. The user must explicitly agree before the service is called.
6. `ComponentContext` contains results only for steps that ran. The command checks `containsKey(...)` to identify the active branch.

In a real project, `ProjectService.create(...)` and `ImportService.importFrom(...)` must enforce business rules themselves as the final gate. Wizard validation improves the input experience; the service remains the place that protects business correctness.

## 9. Understanding Default Order and Explicit Navigation

If `next(...)` is not declared, the flow advances to the next component in builder order. This is convenient for linear forms:

~~~java
builder.withStringInput("first")
        .name("Step 1")
        .and()
    .withStringInput("second")
        .name("Step 2")
        .and()
    .withConfirmationInput("finish")
        .name("Finish?")
        .and();
~~~

When branches exist, declare `next(...)` explicitly for key steps. A component can skip over multiple components or loop back to an earlier one. Returning a nonexistent ID stops the flow; this can serve as an exit path, though its intent should be clearly documented in code.

Do not rely on implicit ordering when a flow has multiple branches. When adding a new component, builder order can silently shift the default path. Declaring `next(...)` makes navigation intent clear.

## 10. Storing Results and Controlling ResultMode

Each input spec provides `storeResult(boolean)`. The default is `true`, meaning the component result is saved to `ComponentContext` under the declared ID. If set to `false`, the component still runs but does not automatically write its result into the context. In that case, handle the result via a handler or custom context.

`resultValue(...)` and `resultMode(...)` are useful when the application already has a suggested value:

| ResultMode | Behavior |
|---|---|
| `VERIFY` | Displays the value as a default for the user to inspect or change. |
| `ACCEPT` | Automatically accepts `resultValue`, skipping the component interaction. |

Example:

~~~java
import org.springframework.shell.component.flow.ResultMode;

builder.withStringInput("region")
        .name("Region")
        .resultValue("ap-southeast-1")
        .resultMode(ResultMode.VERIFY)
        .and();
~~~

When you want the user to confirm a precomputed value, `VERIFY` is usually appropriate. Use `ACCEPT` only when the application genuinely intends to skip prompting the user.

## 11. Using preHandler and postHandler Appropriately

Specs expose `preHandler(...)` and `postHandler(...)`:

- `preHandler` runs before the component begins interacting, suitable for preparing data or adjusting initial context.
- `postHandler` runs after the component completes, suitable for recording results, adding metadata, or performing lightweight processing.

Example of attaching a handler to record a normalized value:

~~~java
builder.withStringInput("project-name")
        .name("Project name")
        .postHandler(context -> {
            String value = context.getResultValue();
            if (value != null) {
                context.put("normalized-name", value.trim());
            }
        })
        .and();
~~~

`postHandler` does not replace navigation logic. If you need to validate data and re-prompt, use `next(...)` to loop back to the component, or validate results after `flow.run()` before calling the service.

Do not put important data-writing operations inside a handler merely because it runs after an input step. Keep business side effects where the full flow result and final confirmation state can be verified.

## 12. Handling Cancellation and Confirmation Before Side Effects

A multi-step wizard typically collects inputs before performing mutations. Separate the two phases:

1. Collect and validate data inside the flow.
2. After the flow finishes, inspect the confirmation result and only then invoke the service.

For delete or import operations:

- Do not delete a file immediately after the user picks a path.
- Do not import data immediately after picking a file.
- Do not create a project immediately after entering the name.
- Call the service only when the confirmation result is `Boolean.TRUE`.

If the user declines, the command returns a cancellation message and performs no mutation. If they choose Exit on the first selector, the flow ends without any branch data keys.

For tasks with multiple side effects, construct a request object from the flow result, validate the request, and call a single service method. This makes transaction boundaries and testing cleaner.

## 13. ComponentFlow Requires an Interactive Terminal

`ComponentFlow` is a UI wizard for interactive users. It requires a terminal capable of receiving keystrokes and rendering UI components. When running in scripts or CI without a PTY, do not start the flow and wait for user input.

In Spring Shell 3.4.x, the interactive runner must be enabled if the application defaults to non-interactive mode. You can enable it in `application.properties`:

~~~properties
spring.shell.interactive.enabled=true
~~~

When running the application in automation environments, pass data via options/arguments or provide a separate non-interactive command. For instance, `project create --name demo --description "Demo project"` can call the same service as the wizard without prompting.

If a command needs to support both modes, check `ShellContext.hasPty()` before running the flow. Do not check only whether `Terminal` exists: a terminal may be connected to a pipe or CI environment without an interactive user.

## 14. Testing Flows with ShellTestClient

Spring Shell 3.4.3 provides `ShellTestClient` with `interactive()` to simulate a REPL session. `InteractiveShellSession` offers `write(...)`, `writeSequence()`, and `screen()` to send input, build key sequences, and inspect the screen.

Example starting an interactive session:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectWizardTests {

    @Autowired
    private ShellTestClient shellTestClient;

    @Test
    void wizardCanBeStarted() {
        InteractiveShellSession session = shellTestClient
                .interactive()
                .run();

        session.write(session.writeSequence()
                .text("project wizard")
                .carriageReturn()
                .build());

        // Wait for the screen to update and then assert the selector prompt.
        // Use Awaitility in tests instead of assuming updates are synchronous.
    }
}
~~~

To thoroughly test a branch, send selection keys, typed inputs, and confirmation keys sequentially using `writeSequence()`. Selectors may require up/down arrow keys before Enter depending on the default item and UI configuration. Use `ShellAssertions.assertThat(session.screen())` to assert screen contents after waiting for output to stabilize.

Mock `ProjectService` and `ImportService` and verify:

| Scenario | Expected Outcome to Verify |
|---|---|
| Choose create project and confirm | `projectService.create(...)` is called exactly once. |
| Choose create project but decline | Service is not called. |
| Project name is blank | Wizard prompts again; service is not yet called. |
| Choose import with valid file | `importService.importFrom(...)` is called only after confirmation. |
| Choose import with invalid path | Wizard asks to pick a file again. |
| Decline import | Service is not called. |
| Choose Exit | Flow ends without calling any service. |
| No PTY present | Command returns guidance message without starting the wizard. |

`ShellTestClient` simulates a terminal but does not completely replace a real terminal emulator. For multi-key selectors or customized UI layouts, include smoke tests in a real terminal as well.

## 15. Common Errors When Building ComponentFlow

**ID mismatch in `next(...)`:** the flow stops early because the returned ID does not exist. Compare the string in the callback against the ID passed to `with...Input(...)`.

**Using `.name(...)` as the ID:** `.name(...)` is only the display label. Use the ID passed to `withStringInput`, `withPathInput`, or the selector.

**Forgetting `.and()`:** the builder has not returned to `ComponentFlow.Builder`, causing the next chained call to fail against the wrong API. Call `.and()` after every spec.

**Reusing a mutated builder:** previous flow configuration can affect subsequent runs. Use `componentFlowBuilder.clone().reset()` every time you build a wizard.

**Reading results from a branch that did not run:** the context does not contain keys for skipped components. Check `containsKey(...)` before calling `get(...)`.

**Not checking the confirmation result:** the service may execute even when the user declined. Proceed only when the confirmation value is `Boolean.TRUE`.

**Allowing the command to prompt in CI:** the flow blocks indefinitely waiting for input or fails because the terminal has no PTY. Check `ShellContext.hasPty()` and provide an option-driven command for automation.

**Putting side effects inside individual input steps:** if the user exits at a later step, data is left partially modified. Collect, validate, confirm, and only then call the service.

**Mixing packages between 3.4 and 4.x:** the ComponentFlow API moved packages in Spring Shell 4.0.3. Update imports to match your major version.

## 16. Package Differences in Spring Shell 4.x

The examples in this lesson target Spring Shell 3.4.3. When upgrading to Spring Shell 4.0.x, ComponentFlow still exists, but its packages moved under the JLine TUI branch:

| Spring Shell 3.4.x | Spring Shell 4.0.x |
|---|---|
| `org.springframework.shell.component.flow.ComponentFlow` | `org.springframework.shell.jline.tui.component.flow.ComponentFlow` |
| `org.springframework.shell.component.flow.StringInputSpec` | `org.springframework.shell.jline.tui.component.flow.StringInputSpec` |
| `org.springframework.shell.component.context.ComponentContext` | `org.springframework.shell.jline.tui.component.context.ComponentContext` |
| `org.springframework.shell.component.PathInput` | `org.springframework.shell.jline.tui.component.PathInput` |

Do not mix imports from both major versions in the same example. When upgrading, consult the API docs for your exact version and verify the dependencies providing JLine/TUI components. The core design around flow, component IDs, `next(...)`, and context remains intact, while packages and surrounding APIs may change.

## 17. Workflow for Building a Branching Wizard

1. List the operations the user can select in the first step.
2. Assign a unique ID to each input step.
3. Draw the branching diagram before writing the builder.
4. Declare the initial selector and return the ID of the selected branch.
5. Add components per branch; use `next(...)` to chain or terminate each branch.
6. Add a final confirmation step for every operation with side effects.
7. Run the flow and obtain `ComponentFlowResult.getContext()`.
8. Check which branch key is present, validate all data, and check confirmation.
9. Call the business service after confirmation succeeds.
10. Test every branch, exit path, invalid input, and non-PTY environment.

## 18. Pre-Release Checklist for Adding a Wizard

- [ ] Target Spring Shell version is identified and matching packages are used.
- [ ] Every component has a unique, stable ID.
- [ ] Display names are not confused with navigation IDs.
- [ ] Branches in `next(...)` return exact IDs or `null` to stop.
- [ ] `clone().reset()` is used when constructing the flow per invocation.
- [ ] Needed results are stored in `ComponentContext`.
- [ ] `containsKey(...)` is checked before reading branch results.
- [ ] Required inputs are validated; file paths are checked before processing.
- [ ] Every operation with side effects has a confirmation step.
- [ ] Services are called only after the flow finishes and confirmation succeeds.
- [ ] Commands check PTY availability or provide a non-interactive alternative.
- [ ] Every branch is tested with `ShellTestClient`.
- [ ] Behavior is verified in a real terminal.

## Conclusion

`ComponentFlow` helps organize multi-step input into an ordered, branching wizard. In Spring Shell 3.4.3, inject `ComponentFlow.Builder`, construct a flow with `clone().reset()`, add components with `with...Input(id)`, and chain steps via `.and()`. Use `next(...)` to choose the next ID; return `null` or a nonexistent ID to stop. After `run()`, read `ComponentFlowResult.getContext()` and invoke services only when data is valid, the intended branch completed, and the user confirmed. For scripts or CI without a PTY, provide a non-interactive command rather than waiting on a wizard.

## References

- [Spring Shell 3.4.3 – Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4.3 – Flow Components](https://docs.spring.io/spring-shell/reference/3.4/components/ui/)
- [Spring Shell 3.4.3 API – ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [Spring Shell 3.4.3 API – StringInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/StringInputSpec.html)
- [Spring Shell 3.4.3 API – SingleItemSelectorSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.4.3 API – ConfirmationInputSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ConfirmationInputSpec.html)
- [Spring Shell 3.4.3 API – ComponentContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 3.4.3 API – PathInput.PathInputContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/PathInput.PathInputContext.html)
- [Spring Shell 3.4.3 API – ConfirmationInput.ConfirmationInputContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ConfirmationInput.ConfirmationInputContext.html)
- [Spring Shell 3.4.3 API – ShellContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/context/ShellContext.html)
- [Spring Shell 3.4.3 – Testing Basics](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html)
- [Spring Shell 3.4.3 – Test Terminal Settings](https://docs.spring.io/spring-shell/reference/3.4/testing/settings.html)
- [Spring Shell 4.0.3 API – ComponentFlow](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/flow/ComponentFlow.html)
- [Spring Shell 4.0.3 API – ComponentFlow package](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/flow/package-summary.html)
