# Version Scope of Flow Components in the 3.x Branch

Flow Components are not a new feature introduced exclusively in Spring Shell 3.x. The official documentation records this component model starting from Spring Shell 2.1.x; therefore, 3.x releases inherit the ability to build interactive prompts directly inside commands. In the 3.x branch, an application can ask for text, request a path, confirm an operation, or let the user select one or multiple items. **ComponentFlow** combines multiple steps into an ordered interactive flow that supports branching.

The key point to grasp when reading the 3.x documentation is the scope of each API. Standalone components can be run individually inside a command; **ComponentFlow.Builder** only provides a specific set of input types. You should not infer that every standalone component has a corresponding method in the flow builder.

## 1. Which version introduced Flow Components?

Spring Shell introduced the interactive component model starting from the 2.1.x line. The Spring Shell 3.1.5 documentation has two dedicated sections for Flow and Flow Components; the 3.4.3 documentation continues to maintain both sections. The API Javadocs for the 3.0, 3.2, 3.3, and 3.4 lines also list ComponentFlow, its builders, and related components.

| Version | Flow Components Status | Things to Note |
| --- | --- | --- |
| 2.1.x | Component model introduced | The milestone explicitly noted in the Spring Shell documentation |
| 3.0.x | Includes Flow Components and ComponentFlow | Uses packages org.springframework.shell.component and org.springframework.shell.component.flow |
| 3.1.x | Continued support | The 3.1.5 documentation includes flow and component examples; the 3.1 line also added the new annotation command model |
| 3.2.x | Continued support | Javadoc still includes ComponentFlow.Builder, ComponentFlowResult, and the specs |
| 3.3.x | Continued support | Component APIs remain in the 3.x packages; changing the default runner does not remove Flow Components |
| 3.4.x | Continued support | The 3.4.3 documentation and Javadoc fully describe the flow builder, selectors, and components |

Therefore, when a project uses Spring Shell 3.x, you can rely on the Flow Components model. However, verify the API of the exact minor version in use before copying examples or upgrading dependencies. Do not use the 4.x documentation to infer that every builder method exists in 3.x.

## 2. Distinguishing standalone components and ComponentFlow

Flow Components are interactive UI elements that can run inside a command. ComponentFlow is the class that orchestrates multiple such components into a wizard:

| Component | Role | Usage |
| --- | --- | --- |
| **StringInput** | Receives a string, optionally masking typed characters | Created and run directly inside a command |
| **PathInput** | Prompts the user to enter a path | Created and run directly inside a command |
| **PathSearch** | Searches for paths from a root directory and lets the user choose a result | Created and run directly inside a command |
| **ConfirmationInput** | Asks for yes/no confirmation | Created and run directly inside a command |
| **SingleItemSelector** | Selects a single item from a list | Created and run directly inside a command |
| **MultiItemSelector** | Selects multiple items from a list | Created and run directly inside a command |
| **ComponentFlow** | Connects multiple input steps into one flow | Uses ComponentFlow.Builder to declare the steps |

Components typically run a loop receiving keystrokes and user input, create a context for the run, display status while typing, finish, and then display the final result. Each type has its own context while inheriting common fields such as component name, input content, message, and message level.

A standalone component is suitable when a command only needs a single question. When you need to ask for a workspace name, choose an environment, and then confirm deployment, ComponentFlow helps group the steps into one flow and retain the results in a shared context.

## 3. Input types supported by the 3.x Flow Builder

In the Spring Shell 3.4.3 Javadoc, ComponentFlow.BaseBuilder provides the following step creation methods:

| Method | Returned Spec | Purpose |
| --- | --- | --- |
| **withStringInput(id)** | StringInputSpec | String input |
| **withPathInput(id)** | PathInputSpec | Path input |
| **withConfirmationInput(id)** | ConfirmationInputSpec | Yes/no confirmation |
| **withSingleItemSelector(id)** | SingleItemSelectorSpec | Single-item selection |
| **withMultiItemSelector(id)** | MultiItemSelectorSpec | Multi-item selection |

Each step has a unique ID within the flow. You can configure the display name, default value, item list, pre/post-run handling, result storage behavior, template, or next-step navigation function. Call **and()** to return to the parent builder and declare the next step.

**Important limitation of the 3.x branch:** ComponentFlow.Builder in the 3.4.3 API does not have **withNumberInput**. The Flow Components 4.x API added NumberInput and withNumberInput, but those methods must not be used in 3.x code. If you need to receive a number in 3.x, you can use StringInput and then parse and validate the value, or use a numeric command option if a step-by-step interactive prompt is not required.

PathSearch is also a standalone component in the 3.x component package, but there is no **withPathSearch** method in the ComponentFlow.Builder 3.4.3 method list. If you need to search for files in a flow, use PathInput inside the flow and validate the path yourself, or invoke the standalone PathSearch component at the appropriate step.

## 4. API packages in the 3.x branch

The main packages used in Spring Shell 3.x:

| Group | Package |
| --- | --- |
| Standalone components | org.springframework.shell.component |
| Shared context | org.springframework.shell.component.context |
| Flow and builder specs | org.springframework.shell.component.flow |
| Support classes and base context | org.springframework.shell.component.support |

Example imports in 3.x:

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.context.ComponentContext;
```

Packages are an important indicator when upgrading. In Spring Shell 4.x, the component API is moved to packages prefixed with org.springframework.shell.jline.tui.component. Do not mix 4.x imports into a 3.x project, even if interface or class names may look the same.

## 5. How Spring provides ComponentFlow.Builder

When using Spring Shell configuration with Spring Boot, ComponentFlowAutoConfiguration registers the builder for injection into component or command beans. The common usage in the 3.x documentation is:

```java
@Autowired
private ComponentFlow.Builder componentFlowBuilder;
```

The builder is used to create the flow configuration. You should call clone().reset() before adding the steps of a new flow:

```java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("workspace")
            .name("Workspace")
            .defaultValue("demo")
            .and()
        .withConfirmationInput("deploy")
            .name("Deploy now?")
            .defaultValue(false)
            .and()
        .build();
```

clone() creates a separate builder for the flow being constructed; reset() clears previous step configurations on the newly cloned builder. This prevents one flow's configuration from affecting another flow when the builder is injected by Spring.

build() creates the ComponentFlow; run() starts the interaction and returns a ComponentFlowResult. You can read the result context:

```java
ComponentFlow.ComponentFlowResult result = flow.run();
ComponentContext<?> context = result.getContext();

String workspace = context.get("workspace", String.class);
Boolean deploy = context.get("deploy", Boolean.class);
```

Flow specs store results by step ID into ComponentContext by default; you can adjust this with storeResult(false) if you do not want automatic storage. Use stable and unique IDs to read results after the flow completes.

## 6. Example command using Flow Components in Spring Shell 3.x

The example below uses the legacy annotation model present in Spring Shell 3.x. The command asks for a workspace name and confirms whether to deploy:

```java
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class WorkspaceCommands {

    private final ComponentFlow.Builder componentFlowBuilder;

    public WorkspaceCommands(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    @ShellMethod(key = "workspace setup", value = "Set up a workspace through interactive prompts.")
    public String setup() {
        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("workspace")
                    .name("Workspace name")
                    .defaultValue("demo")
                    .and()
                .withConfirmationInput("deploy")
                    .name("Deploy after setup?")
                    .defaultValue(false)
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        ComponentContext<?> context = result.getContext();

        String workspace = context.get("workspace", String.class);
        Boolean deploy = context.get("deploy", Boolean.class);

        if (Boolean.TRUE.equals(deploy)) {
            return "Set up workspace " + workspace
                    + " and requested deployment.";
        }
        return "Set up workspace " + workspace
                + "; deployment not requested.";
    }
}
```

This is an example for Spring Shell 3.x: using the org.springframework.shell.component.flow package and the withStringInput/withConfirmationInput steps. Starting from Spring Shell 3.1.x, applications also have a new annotation command model; changing how commands are declared does not change the principles for creating ComponentFlow inside a method.

## 7. Execution order and conditional navigation

If navigation is not configured, the flow runs steps in the exact order declared in the builder. For example:

```java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("project")
            .name("Project name")
            .and()
        .withPathInput("source")
            .name("Source directory")
            .and()
        .withConfirmationInput("publish")
            .name("Publish now?")
            .and()
        .build();
```

To branch, configure next(...) on the current step. The function receives the context of the component that just ran and returns the ID of the next step. If it returns null or a nonexistent ID, the flow stops there.

```java
import java.util.Map;

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("action")
            .name("Choose an action")
            .selectItems(Map.of(
                    "Create workspace", "workspaceName",
                    "Inspect workspace", "workspacePath"
            ))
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

In the example, the value selected in the action step is the ID of the next step. If the user chooses create, the flow moves to workspaceName; if they choose inspect, the flow moves to workspacePath. Both final steps return null to terminate after collecting data.

When writing the next function, ensure the returned ID matches an ID declared in the builder. Use constants or enums to avoid typos in long flows.

## 8. Customizing renderers and templates

The 3.x components have their own contexts and use templates to display the status while the user is typing as well as the final result. Default templates for built-in components are located on the classpath under org/springframework/shell/component.

There are two customization approaches:

- **Template:** changes the presentation without having to write the entire rendering logic. Suitable when you only need to change labels, layout, or how results are displayed.
- **Java Renderer:** provides a function that takes a component context and returns a list of AttributedString. This approach is suitable when complex formatting or display logic is needed.

Specs in ComponentFlow can supply template(...) or renderer(...) depending on the component type. For standalone components, you can set ResourceLoader and TemplateExecutor before calling run().

Do not customize the UI before identifying the exact component type and its context. StringInputContext has input and default value fields; selector context has the item list, cursor position, and selection state. Using the wrong context will prevent the template from displaying the expected data.

## 9. Environment conditions and usage limitations

Flow Components are interactive interfaces that require user input or selection. Therefore, they are suitable for commands running in a terminal capable of reading input. For CI pipelines, scripts, or non-interactive modes, you should not depend on prompts that require the user to press keys.

For automated tasks:

- Prefer receiving data via command options or arguments.
- Use meaningful default values when business logic permits.
- Require explicit confirmation via an option such as --confirm if the operation has a major impact.
- Separate business logic from interactive prompting so the same service can be invoked from either an interactive command or an automated command.

Flow Components do not replace business validation. Data selected by the user must still be validated before writing or executing tasks; for example, the path must exist and the user must have access permissions.

## 10. Things not to infer when working with 3.x

| Misconception | Reality in the 3.x branch |
| --- | --- |
| Flow Components were introduced in 3.x | Documentation records the component model from 2.1.x |
| Every standalone component has a corresponding builder method | ComponentFlow.Builder only exposes a specific set of methods |
| You can call withNumberInput in 3.4 | The 3.4.3 API does not have this method; NumberInput/withNumberInput appear in the 4.x API |
| There is withPathSearch in the flow builder | PathSearch is a standalone component; the 3.4 builder does not list withPathSearch |
| ComponentFlow executes business logic itself | Flow only collects and coordinates interaction; commands/services still handle business logic |
| Flows automatically fit CI or scripts | Flows require interactive input; automation should use explicit options/arguments |
| An injected builder can be freely reused without resetting | Use clone().reset() to create a separate configuration for each flow |

## 11. Notes when migrating from Spring Shell 3.x to 4.x

Spring Shell 4.x changes the package of the component API to org.springframework.shell.jline.tui.component and org.springframework.shell.jline.tui.component.flow. Version 4.x also includes NumberInput and withNumberInput, so 3.x code needs to be reviewed before copying new examples.

When upgrading:

1. Update dependencies according to the corresponding Spring Shell 4.x and Spring Boot version set.
2. Update component, context, and flow imports to the 4.x packages.
3. Review numeric input steps; if needed, switch to NumberInput/withNumberInput from 4.x.
4. Review templates and renderers since contexts/packages have moved.
5. Re-run commands in a real terminal and run shell tests.

Do not swap imports mechanically and assume the flow behaves identically. Compare builder methods, result types, and template contexts in the Javadoc of the exact target version.

## 12. Testing Flow Components

You should test both data collection and navigation flow:

- Entering a string and accepting the default value.
- Confirming both true and false branches.
- Selecting a single item and multiple items.
- Verifying the flow runs in order when next is not configured.
- Verifying next transitions to the right ID and stops when returning null.
- Verifying results are present in ComponentFlowResult.getContext() under the step ID.
- Verifying behavior when the user cancels or closes the terminal.
- Verifying the command does not invoke the service if input data is invalid.
- Confirming automation commands do not hang waiting for interactive input.

Spring Shell provides @ShellTest and ShellTestClient to test commands through the shell infrastructure. For interactive components, prepare appropriate terminal input or extract business logic into a service for independent unit testing. A test that only checks whether the command returns a string is insufficient to prove flow navigation is correct.

## 13. Checklist for scoping 3.x Flow Components

- Remember that the component model has existed since Spring Shell 2.1.x.
- Confirm the exact 3.x minor version in use before referencing the Javadoc.
- Use packages org.springframework.shell.component and org.springframework.shell.component.flow.
- Distinguish standalone components from ComponentFlow.Builder.
- For the 3.x builder, use only string, path, confirmation, single selector, and multi selector.
- Do not call withNumberInput or withPathSearch in the 3.x flow builder.
- Create a separate builder using clone().reset().
- Assign a unique ID to each step and return the exact ID in next.
- Read results via ComponentFlowResult.getContext().
- Use a template or renderer matching the component's context.
- Do not depend on Flow Components in environments without interactive input.
- Test ordering, branching, results, and cancellation behavior.

## References

- [Spring Shell 3.1.5 — Components, Flow, and Flow Components](https://docs.spring.io/spring-shell/docs/3.1.5/docs/index.html)
- [Spring Shell 3.4.3 — Flow Components](https://docs.spring.io/spring-shell/reference/3.4/components/ui/)
- [Spring Shell 3.4.3 — Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4.3 — ComponentFlow.BaseBuilder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.BaseBuilder.html)
- [Spring Shell 3.4.3 — ComponentFlow.ComponentFlowResult API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [Spring Shell 3.4.3 — ComponentContext API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 4.0.3 — ComponentFlow.BaseBuilder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/flow/ComponentFlow.BaseBuilder.html)
