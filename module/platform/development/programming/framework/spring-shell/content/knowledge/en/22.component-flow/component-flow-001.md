# When to Combine Multiple Input Steps into a Flow

A command sometimes needs to ask the user for several related pieces of information before performing an operation. For example, to create a deployment environment, the application needs the project name, target environment, configuration path, and final confirmation. If you call each input component individually and manage the results with multiple separate variables, the command easily becomes long and hard to control in order. Spring Shell 3.x provides `ComponentFlow` to combine multiple components into an interactive flow with a shared result.

This lesson belongs to the **ComponentFlow 3.x** chapter. It helps you determine when to use a standalone component, when a flow is needed, how to declare steps, store results by ID, and navigate to the next step based on the answer.

After this lesson, you will be able to:

- Recognize scenarios that require combining multiple input steps.
- Distinguish between a standalone component and `ComponentFlow`.
- Build a flow using `ComponentFlow.Builder`.
- Combine string input, path input, confirmation, single selector, and multi selector.
- Read entered values via `ComponentFlowResult` and `ComponentContext`.
- Branch using the `next(...)` function.
- Separate input collection from business logic and prepare a non-interactive option.

## When is a single component enough?

If a command only needs to ask for one value and proceed, using the corresponding component directly is usually easiest to understand:

- `StringInput` when a string is needed.
- `PathInput` when a path is needed.
- `ConfirmationInput` when a yes/no answer is needed.
- `SingleItemSelector` when only one item can be selected.
- `MultiItemSelector` when multiple items can be selected.

For example, a command that only asks for a file name can call `PathInput` directly. Creating a `ComponentFlow` for a single simple question adds configuration without providing significant benefit.

## When should you combine them into a ComponentFlow?

`ComponentFlow` is appropriate when an operation needs multiple related answers, collected in a sequence and then processed together. A flow typically has the following characteristics:

- Two or more input steps.
- The answers together form one configuration or one business request.
- A later step may depend on the answer from an earlier step.
- You want to gather results into a single context rather than managing multiple temporary variables yourself.
- A common endpoint is needed to validate data and call a service.

For example, a deployment environment creation wizard can ask for the project name, target environment, configuration file, and confirmation before deploying. These answers are interrelated and only make sense when viewed as a complete request.

| Need | Suitable approach |
| --- | --- |
| A single independent question | Call the component directly. |
| Multiple questions always running in sequence | `ComponentFlow` with default declaration order. |
| Next step depends on the answer | `ComponentFlow` with `next(...)`. |
| Collecting configuration from multiple input types | `ComponentFlow` combining multiple component types. |
| Automated execution without a terminal for input | Use options, arguments, or configuration; do not open an interactive flow. |

`ComponentFlow` orchestrates the input UI. It does not replace business services, transactions, domain validation, or a background workflow engine.

## Components that can be combined in Spring Shell 3.3.x

In the `ComponentFlow.Builder` API of Spring Shell 3.3.x, there are five main step types:

| Builder method | Input type | Example |
| --- | --- | --- |
| `withStringInput(id)` | String input | Project name, description. |
| `withPathInput(id)` | Path input | Configuration file, output directory. |
| `withConfirmationInput(id)` | Boolean confirmation | Continue deployment? |
| `withSingleItemSelector(id)` | Single-item selection | Choose environment or profile. |
| `withMultiItemSelector(id)` | Multi-item selection | Choose modules to install. |

Step types are defined with a unique ID within the flow. For example, `projectName`, `environment`, `configPath`, and `confirm` are IDs that can be used to read results after the flow finishes.

Version note: `withNumberInput(...)` exists in the flow API of Spring Shell 4.x, but is not in the `ComponentFlow.Builder` method list of Spring Shell 3.3.0. This lesson is scoped to the 3.x API; if you need numeric input in a 3.3.x flow, you can use `StringInput` and then parse and validate the value in the business layer.

## How is ComponentFlow created and run?

In Spring Boot, `ComponentFlowAutoConfiguration` provides a `ComponentFlow.Builder` bean when the `ComponentFlow` class is on the classpath. You can inject the builder into a command bean, configure the steps, and then call `build()` and `run()`.

General flow:

```mermaid
flowchart TD
    A[Command is invoked] --> B[Clone and reset ComponentFlow.Builder]
    B --> C[Declare input steps]
    C --> D[build into ComponentFlow]
    D --> E[run: display each component]
    E --> F[Collect results into ComponentContext]
    F --> G[Command reads and validates data]
    G --> H{Data valid and confirmed?}
    H -->|Yes| I[Call business service]
    H -->|No| J[Notify or exit]
```

The builder has `clone()`, `reset()`, `terminal(...)`, `resourceLoader(...)`, and `templateExecutor(...)` methods. The common pattern in a command is `componentFlowBuilder.clone().reset()` to create a new flow configuration based on the injected builder, then add the steps and call `build()`.

## Example: deployment environment creation wizard

Suppose a command needs to collect four values: project name, environment, configuration file, and final confirmation. After the flow finishes, the command checks the confirmation before calling the service.

```java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.ComponentFlow.ComponentFlowResult;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DeploymentCommands {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final DeploymentService deploymentService;

    public DeploymentCommands(
            ComponentFlow.Builder componentFlowBuilder,
            DeploymentService deploymentService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.deploymentService = deploymentService;
    }

    @ShellMethod(key = "deploy wizard", value = "Create an environment using a wizard")
    public String deployWizard() {
        ComponentFlow flow = componentFlowBuilder.clone()
            .reset()
            .withStringInput("projectName")
                .name("Project name")
                .defaultValue("demo")
                .and()
            .withSingleItemSelector("environment")
                .name("Deployment environment")
                .selectItem("Development", "dev")
                .selectItem("Staging", "stage")
                .selectItem("Production", "prod")
                .defaultSelect("Development")
                .and()
            .withPathInput("configPath")
                .name("Configuration file")
                .defaultValue("application.yml")
                .and()
            .withConfirmationInput("confirm")
                .name("Confirm deployment?")
                .defaultValue(false)
                .and()
            .build();

        ComponentFlowResult result = flow.run();
        ComponentContext<?> context = result.getContext();

        String projectName = context.get("projectName", String.class);
        String environment = context.get("environment", String.class);
        String configPath = context.get("configPath", String.class);
        Boolean confirmed = context.get("confirm", Boolean.class);

        if (!Boolean.TRUE.equals(confirmed)) {
            return "Deployment cancelled";
        }

        deploymentService.deploy(projectName, environment, configPath);
        return "Submitted deployment request for project " + projectName;
    }
}
```

In the example:

1. `withStringInput("projectName")` collects the project name and suggests `demo` as the default value.
2. `withSingleItemSelector("environment")` allows selecting an environment; the display label differs from the stored code.
3. `withPathInput("configPath")` collects the configuration file path.
4. `withConfirmationInput("confirm")` requests confirmation before executing.
5. `flow.run()` runs the steps sequentially and returns a `ComponentFlowResult`.
6. `getContext()` returns the shared context; the command reads each value by the component's ID.
7. Only when the user confirms does the command call `DeploymentService`.

`DeploymentService` is an application service, not a Spring Shell API. Implement it to validate data, permissions, file existence, and deployment rules before creating actual resources.

## Results are stored in ComponentContext

Each step has an ID passed into `with...Input(id)`. By default, specs automatically store the component's result into `ComponentContext` under that ID. The `storeResult(true)` property is the default; you can call `storeResult(false)` if you do not want a step's result saved into the shared context.

`ComponentFlowResult.getContext()` returns a `ComponentContext<?>`. The context supports access by key and data type:

```java
ComponentContext<?> context = result.getContext();

String projectName = context.get("projectName", String.class);
String environment = context.get("environment", String.class);
Boolean confirmed = context.get("confirm", Boolean.class);
```

`ComponentContext` is a key/value structure. You can check `containsKey(...)` before reading if a flow branch might not execute that step:

```java
if (context.containsKey("configPath")) {
    String configPath = context.get("configPath", String.class);
}
```

Do not assume every key is present. If a flow has branching, skipped steps will not have stored results. Handle missing keys according to the branch the user chose.

## Default execution order

Normal components run in the exact order they are declared in the builder. For example:

```java
ComponentFlow flow = componentFlowBuilder.clone()
    .reset()
    .withStringInput("name").name("Name").and()
    .withPathInput("path").name("Path").and()
    .withConfirmationInput("confirm").name("Continue?").and()
    .build();
```

The execution flow is `name` → `path` → `confirm`. `BaseInputSpec` also provides `order(int)` to set a specific order for a step when needed. Unless there is a special requirement, declaration order keeps the flow easy to read and maintain.

## Branching with next(...)

When the next step depends on the answer, use `next(...)` on the component's spec. This function returns the ID of the next component. If it returns `null` or a non-existent ID, the flow stops there.

For example, the user chooses to create a new project or open an existing project:

```java
ComponentFlow flow = componentFlowBuilder.clone()
    .reset()
    .withSingleItemSelector("projectAction")
        .name("What would you like to do?")
        .selectItem("Create a new project", "newProject")
        .selectItem("Open an existing project", "existingProject")
        .next(context -> context.getResultItem()
            .map(item -> item.getItem())
            .orElse(null))
        .and()
    .withStringInput("newProject")
        .name("New project name")
        .defaultValue("my-project")
        .next(context -> null)
        .and()
    .withPathInput("existingProject")
        .name("Project path")
        .next(context -> null)
        .and()
    .build();
```

The two item values `newProject` and `existingProject` match the IDs of the two subsequent steps. Therefore, the selection determines which step runs. After the corresponding step completes, `next(context -> null)` ends the flow.

When using `next(...)`, ensure every returned ID matches a declared ID. If there are many branches, choose clear ID names to avoid confusion between display labels, business values, and navigation IDs.

## Standalone component or ComponentFlow?

Not every series of questions needs a flow. Consider the scale and relationship between answers:

| Scenario | Choice | Why |
| --- | --- | --- |
| Ask one confirmation question before deleting | `ConfirmationInput` | Only a single Boolean value. |
| Select an environment and return its code | `SingleItemSelector` | A standalone step, no shared context needed. |
| Ask name, select environment, enter config file, and confirm | `ComponentFlow` | Multiple answers combine to form one request. |
| Choose operation type then ask different data based on selection | `ComponentFlow` with `next(...)` | Flow has result-dependent branches. |
| Long-running business process, retries, state persisted across sessions | Separate workflow/service | `ComponentFlow` only orchestrates terminal interaction. |

## Separating input collection and business logic

A good flow should focus on collecting answers and controlling input steps. After the flow returns, the command should:

1. Read the necessary values from `ComponentContext`.
2. Verify that required keys exist.
3. Convert or validate data according to business rules.
4. Check permissions and resource state.
5. Only then call the service to create, update, or delete data.

Avoid performing major side effects inside `preHandler`, `postHandler`, or `next(...)`. These callbacks should serve component control. Keeping business operations in a service makes testing and error handling clearer.

## Builder, templates, and reuse

`ComponentFlow.Builder` can receive:

- `terminal(...)`: the terminal used to run components.
- `resourceLoader(...)`: loads templates.
- `templateExecutor(...)`: executes templates.

In an auto-configured Spring Shell application, the builder bean usually already has these dependencies. If you create or customize a builder outside the default configuration, ensure the necessary dependencies are provided.

For commands that invoke a flow multiple times, use `clone().reset()` before declaring steps so each run has an independent configuration. Do not store user answers in singleton fields of the command; results should live in the context of the current run.

## Interactive terminal and non-interactive mode

`ComponentFlow` is an interactive wizard that requires a terminal to receive input. It fits when the user is working directly in the REPL. In scripts or CI without a TTY, a flow may wait for input and cause the job to hang.

If a command needs to work in both REPL and automation, design two entry paths:

- When the user supplies sufficient options/arguments, use those values directly and skip the flow.
- When values are missing and an interactive terminal is available, open the flow to collect the remaining parts.

Example automated invocation:

```text
deploy create --project demo --environment staging --config application.yml
```

Do not force `ComponentFlow` to run on every command invocation. Let automation pass data explicitly.

## Testing ComponentFlow

You should test both flow configuration and results:

1. Components are declared with unique IDs.
2. Default execution order matches requirements.
3. Default values are displayed and stored properly.
4. `ComponentContext` contains results under the correct IDs when `storeResult` is enabled.
5. `storeResult(false)` does not put that step's result into the shared context.
6. `next(...)` navigates to the right ID and stops when returning `null`.
7. Unexecuted branches are not read as if they had results.
8. The command calls the service only when data is valid and the user confirmed.
9. A non-interactive path exists for tests and CI usage.

Spring Shell provides test support for terminals and shell sessions. For flows, simulate input/key sequences in order to verify that components actually run properly and the final context holds all values. In addition to unit tests for services, write command integration tests to verify wiring between the flow and business logic.

## Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Cannot inject `ComponentFlow.Builder` | ComponentFlow auto-configuration is not enabled or class is missing from classpath. | Check Spring Shell starter and `ComponentFlowAutoConfiguration`. |
| Flow runs steps in unexpected order | Builder order or `order(...)` is not as expected. | Check declaration order and order values. |
| Reading context returns `null` | Mismatched ID or step was skipped in a branch. | Use the exact ID and check `containsKey(...)`. |
| Result is not saved to context | Spec set `storeResult(false)`. | Enable `storeResult(true)` or read from the component's own context. |
| Flow stops immediately after a selection | `next(...)` returns `null` or a non-existent ID. | Check the return value and compare against component IDs. |
| Flow takes the wrong branch | Display label used instead of navigation ID as item value. | Separate label and value; return the exact component ID in `next(...)`. |
| Builder retains configuration from previous call | Reusing builder without clone/reset. | Use `clone().reset()` for each flow creation. |
| CI hangs at input step | Command always runs the wizard in an environment without a TTY. | Provide options/arguments for non-interactive execution. |
| Business logic runs even though user did not confirm | Command does not check the confirmation result. | Call the service only when the confirmation value is `true`. |

## Checklist before releasing a wizard

- [ ] The flow has multiple genuinely related steps.
- [ ] Each component has a unique and clear ID.
- [ ] Default order or `next(...)` branches are clearly defined.
- [ ] Default values are appropriate and safe.
- [ ] Results are stored and read under the exact IDs.
- [ ] Branches that skip steps handle missing keys.
- [ ] The command validates data and permissions before calling the service.
- [ ] Side effects occur only after the flow completes and is confirmed.
- [ ] A non-interactive execution option exists for scripts/CI.
- [ ] Each branch and the resulting context have been tested.

## Key takeaways

Use a standalone component when only a single question is needed. Use `ComponentFlow` when multiple answers are related, must run in sequence, or require branching. In Spring Shell 3.x, the builder supports string input, path input, confirmation, single selector, and multi selector. `run()` returns `ComponentFlowResult`; `getContext()` allows reading results by ID because specs store results into the context by default. `next(...)` controls the next step; returning `null` or a non-existent ID stops the flow. Let the flow collect input, while services handle validation and business execution.

## References

- [Spring Shell 3.3.4 — Flow](https://docs.spring.io/spring-shell/reference/3.3/components/flow/index.html): reasons for using ComponentFlow, default order, branching, and examples of combining components.
- [Spring Shell 3.3.0 API — `ComponentFlow`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.html): creating builders and running wizards.
- [Spring Shell 3.3.0 API — `ComponentFlow.Builder`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.Builder.html): input types, terminal, template executor, clone, reset, and build.
- [Spring Shell 3.3.0 API — `ComponentFlowResult`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html): retrieving context after a flow runs.
- [Spring Shell 3.3.0 API — `ComponentContext`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/context/ComponentContext.html): accessing values by key and data type.
- [Spring Shell 3.3.0 API — `StringInputSpec`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html): default value, next, storeResult, and handlers.
- [Spring Shell 3.3.0 API — `SingleItemSelectorSpec`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/SingleItemSelectorSpec.html): select items, defaultSelect, and navigation.
- [Spring Shell 3.3.0 API — `ComponentFlowAutoConfiguration`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/ComponentFlowAutoConfiguration.html): auto-configuring the `ComponentFlow.Builder` bean.
