# Input Lifecycle, Context, and Rendering of a Component

## 1. An interactive component is more than just a question

In Spring Shell 3.x, an interactive component handles a specific input task such as entering text, selecting a path, confirming yes/no, or choosing one or multiple items from a list. The component controls the key-reading loop, maintains input state, updates the context, and renders the UI while the user interacts.

Built-in components generally follow a common lifecycle:

1. Start the input reading loop.
2. Create or update the component's own context.
3. Render the current state while the user types or moves the selection.
4. End the loop when the action completes.
5. Render the component's final state.

By separating input, context, and rendering, an application can change how things are displayed without rewriting all the key-reading logic. A component can also be run standalone in a command or combined into multiple steps using `ComponentFlow`.

## 2. Commonly used components in Spring Shell 3.x

Spring Shell 3.x provides components serving common interaction patterns:

| Component | Purpose | Typical Result |
|---|---|---|
| `StringInput` | Enter a text string, optionally masking sensitive characters | `String` |
| `PathInput` | Enter and select a file or directory path | `Path` |
| `ConfirmationInput` | Confirm a yes/no question | `Boolean` |
| `SingleItemSelector` | Select a single item from a list | Value of the selected item |
| `MultiItemSelector` | Select multiple items from a list | List of selected values |

Components have specialized contexts. For example, `StringInputContext` holds data about the input, default value, result, and message; a selector context additionally holds item states and the cursor position.

## 3. Lifecycle of a component

A component is executed via the `run(...)` method. For text components, the input parameter is typically an empty context created by `StringInputContext.empty()` or `PathInputContext.empty()`.

At the API level, `AbstractComponent` provides `run(ComponentContext<?>)` to execute the logic and return the updated context. Specific components implement the internal handling and input reading. The `addPreRunHandler(...)` and `addPostRunHandler(...)` hooks allow running work before and after the component execution.

~~~mermaid
flowchart TD
    A[Create component and configure] --> B[Create initial context]
    B --> C[Pre-run handler]
    C --> D[Key-reading loop]
    D --> E[Update context]
    E --> F[Render active input state]
    F --> G{Completed?}
    G -->|No| D
    G -->|Yes| H[Component finishes]
    H --> I[Post-run handler]
    H --> J[Render final state]
    I --> K[Return updated context]
    J --> K
~~~

The diagram describes the lifecycle at a conceptual level. Key-reading and rendering details depend on the component type. The important thing to remember is that `run(...)` returns the context carrying the result; the application should read the result from the context after the component finishes running.

## 4. Example: running StringInput standalone

The following example uses `StringInput` to ask for a project name. The component receives the terminal, field name, default value, `ResourceLoader`, and `TemplateExecutor` so it can load the UI template.

~~~java
package com.example.cli;

import org.jline.terminal.Terminal;
import org.springframework.context.ResourceLoaderAware;
import org.springframework.core.io.ResourceLoader;
import org.springframework.shell.component.StringInput;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.springframework.shell.style.TemplateExecutor;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands implements ResourceLoaderAware {

    private final Terminal terminal;
    private final TemplateExecutor templateExecutor;
    private ResourceLoader resourceLoader;

    public ProjectCommands(Terminal terminal, TemplateExecutor templateExecutor) {
        this.terminal = terminal;
        this.templateExecutor = templateExecutor;
    }

    @Override
    public void setResourceLoader(ResourceLoader resourceLoader) {
        this.resourceLoader = resourceLoader;
    }

    @ShellMethod(key = "project ask-name", value = "Enter project name")
    public String askProjectName() {
        StringInput component = new StringInput(
                terminal, "Project name", "demo-project");

        component.setResourceLoader(resourceLoader);
        component.setTemplateExecutor(templateExecutor);

        StringInputContext context = component.run(StringInputContext.empty());
        return "Selected project name: " + context.getResultValue();
    }
}
~~~

When the user invokes `project ask-name`, the component displays the prompt, reads the input string, and returns `StringInputContext`. `getResultValue()` retrieves the accepted value. If business rules require a non-empty string, validate the value after the component returns the context and display an appropriate re-prompt before proceeding.

The example uses `ResourceLoaderAware` to receive `ResourceLoader` from Spring. In another component, `ResourceLoader` can be injected directly via the constructor if the application provides that bean. `Terminal` and `TemplateExecutor` are the required infrastructure for reading input and rendering the component.

## 5. Context holds component state

`ComponentContext` is the base context contract. It provides a key/value store for the component to hold common data, while allowing each component type to add its own attributes.

Common operations:

| API | Purpose |
|---|---|
| `ComponentContext.empty()` | Creates an initially empty context. |
| `get(key)` | Retrieves a value by key. |
| `get(key, type)` | Retrieves a value and requests casting to the specified type. |
| `put(key, value)` | Puts data into the context. |
| `containsKey(key)` | Checks whether the context has a key. |
| `stream()` | Iterates over key/value pairs. |
| `toTemplateModel()` | Converts context data into a map to pass to a template. |
| `getTerminalWidth()` | Gets the terminal width if it has been set. |

Specialized contexts also have their own properties:

**Text component context** such as `StringInputContext` and `PathInputContext:

- `name`: the name or title of the component.
- `input`: the content the user is currently typing.
- `resultValue`: the value after the component completes.
- `message`: the message displayed alongside the component.
- `messageLevel`: the message level `INFO`, `WARN`, or `ERROR`.

**Selector component context**:

- `name`: the list title.
- `input`: the search or filter content for the list.
- `itemStates`: the states of all items.
- `itemStateView`: the list of items currently being displayed.
- `isResult`: indicates whether the component is in result display mode.
- `cursorRow`: the current cursor position in the list.

The context tells the renderer what needs to be displayed at each moment. For example, while the user is typing, the renderer can display `input`; after completion, the renderer uses `resultValue`.

## 6. Message and message level in the context

Text component contexts allow setting a message and its severity level. This is useful when you need to guide the user or give error feedback right at the input prompt.

The snippet below adds a hook to the component in section 4. You need to import `AbstractTextComponent`:

~~~java
import org.springframework.shell.component.support.AbstractTextComponent;

component.addPreRunHandler(context -> {
    context.setMessage("Enter a short name without leading or trailing spaces",
            AbstractTextComponent.TextComponentContext.MessageLevel.INFO);
});
~~~

`addPreRunHandler(...)` and `addPostRunHandler(...)` accept a `Consumer` of the corresponding context. You can use handlers to prepare the name, message, or auxiliary data before running, then inspect the result or record state after the component finishes.

If you need to categorize messages, use `MessageLevel.INFO`, `MessageLevel.WARN`, or `MessageLevel.ERROR`. The default renderer can use these attributes to choose appropriate presentation styling.

Do not use `message` as a place to store business data. Read values from `resultValue` or context keys; `message` is strictly for communicating with the user.

## 7. Pre-run and post-run handlers

`AbstractComponent` provides two hooks:

- `addPreRunHandler(handler)`: registers processing before the component begins the input phase.
- `addPostRunHandler(handler)`: registers processing after the component completes its execution.

Example:

This excerpt illustrates how to attach handlers; `auditService` is an application service and needs to be injected into the command:

~~~java
StringInput component = new StringInput(terminal, "Workspace name", "default");

component.addPreRunHandler(context -> {
    context.setName("Workspace to use");
    context.setMessage("You can press Enter to use the default value");
});

component.addPostRunHandler(context -> {
    String workspace = context.getResultValue();
    auditService.recordWorkspacePrompt(workspace);
});

StringInputContext context = component.run(StringInputContext.empty());
~~~

Pre-run handlers are suited for preparing the context before rendering. Post-run handlers are suited for recording results, updating state, or performing post-input work.

Handlers receive a strongly typed context, so you can call methods such as `getInput()`, `setMessage()`, or `getResultValue()` without manually casting from a `Map`.

If a post-run handler needs to use the result for core business logic, consider processing it after the `run(...)` call so the control flow stays clear. Handlers should not contain large business logic or long-running network operations that make the component hard to test.

## 8. Rendering a component with a template

Spring Shell supports two ways to render a component:

1. Using a template based on ANTLR StringTemplate.
2. Writing a custom renderer in Java.

Templates are suitable when you only need minor layout adjustments to existing UI or want to separate presentation from code. Built-in templates reside on the classpath under `org/springframework/shell/component`.

`AbstractComponent` provides template-related APIs:

- `setResourceLoader(...)`: provides the mechanism to locate and load resources.
- `setTemplateExecutor(...)`: provides the template execution engine.
- `setTemplateLocation(...)`: selects the template location for the component.
- `renderTemplateResource(attributes)`: renders a template with an attribute map.

The context can be converted into a template model using `toTemplateModel()`. As a result, templates can read `name`, `input`, `resultValue`, `message`, and component-specific attributes.

When customizing a template, keep the context variables needed to display both the active input state and the result state. If only `resultValue` is rendered, the user may not see what they are typing while the component is running.

## 9. Rendering a component with a Java renderer

If you need complex layouts or special display rules, you can set a renderer with `setRenderer(...)`. A renderer is a `Function` that takes a context and returns a list of `AttributedString`.

Example renderer for `StringInput`:

~~~java
import java.util.List;
import java.util.function.Function;

import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStringBuilder;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.springframework.util.StringUtils;

Function<StringInputContext, List<AttributedString>> renderer = context -> {
    AttributedStringBuilder line = new AttributedStringBuilder();
    line.append(context.getName());
    line.append(": ");

    if (context.getResultValue() != null) {
        line.append(context.getResultValue());
    }
    else if (StringUtils.hasText(context.getInput())) {
        line.append(context.getInput());
    }
    else {
        line.append("[Default: " + context.getDefaultValue() + "]");
    }

    return List.of(line.toAttributedString());
};

component.setRenderer(renderer);
~~~

The renderer handles three scenarios:

- If `resultValue` is present, display the final result.
- If not finished yet but `input` has text, display what the user is currently typing.
- If there is no input yet, display the default value so the user knows what value can be accepted.

`AttributedString` supports terminal styling such as colors and text attributes. Multiple lines can be returned by including multiple elements in the list. A renderer should only transform the context into display content; it must not mutate data or call business services.

## 10. Controlling final result printing

`AbstractComponent.setPrintResults(boolean)` controls whether the component automatically prints the result section to the console. The default value is `true`.

~~~java
component.setPrintResults(false);
StringInputContext context = component.run(StringInputContext.empty());
String value = context.getResultValue();
~~~

Set it to `false` when the application wants to decide how to present results after the component finishes, such as combining multiple values into a table or printing a summary message. Turning off result printing does not lose data in the context; the application can still read `resultValue`.

Do not disable result printing unless the command provides alternative output, because otherwise the user may not receive visual confirmation that the input operation completed.

## 11. Combining multiple components with ComponentFlow

When you need to ask for several pieces of information sequentially, you can create each component individually. However, managing order and results becomes verbose. `ComponentFlow` connects multiple components into an interactive flow.

Spring Shell provides `ComponentFlow.Builder`, which can be injected from the Spring context. You should use `clone().reset()` before declaring a new flow to get a fresh builder that carries no configuration from previous uses.

Example workspace creation wizard:

~~~java
package com.example.cli;

import java.util.List;

import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.ComponentFlow.ComponentFlowResult;
import org.springframework.shell.component.flow.SelectItem;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class WorkspaceCommands {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final WorkspaceService workspaceService;

    public WorkspaceCommands(
            ComponentFlow.Builder componentFlowBuilder,
            WorkspaceService workspaceService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.workspaceService = workspaceService;
    }

    @ShellMethod(key = "workspace setup", value = "Create a workspace through interactive steps")
    public String setup() {
        List<SelectItem> types = List.of(
                SelectItem.of("Service project", "service"),
                SelectItem.of("Library project", "library"));

        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("name")
                    .name("Workspace name")
                    .defaultValue("my-workspace")
                    .and()
                .withSingleItemSelector("type")
                    .name("Project type")
                    .selectItems(types)
                    .and()
                .withConfirmationInput("confirm")
                    .name("Create workspace with the selected details?")
                    .defaultValue(true)
                    .and()
                .build();

        ComponentFlowResult result = flow.run();

        String name = result.getContext().get("name", String.class);
        String type = result.getContext().get("type", String.class);
        Boolean confirmed = result.getContext().get("confirm", Boolean.class);

        if (!Boolean.TRUE.equals(confirmed)) {
            return "Workspace creation cancelled";
        }

        workspaceService.create(name, type);
        return "Created workspace " + name;
    }
}
~~~

`WorkspaceService` is the example application's business service. The example shows three components with IDs `name`, `type`, and `confirm`, respectively. By default, the flow stores component results in the context using the ID as the key; they can be read back via `ComponentFlowResult.getContext()`.

Key points:

- `ComponentFlow.Builder` constructs the flow using chained builder calls.
- `withStringInput`, `withSingleItemSelector`, and `withConfirmationInput` add input steps.
- `name(...)` sets the display title of each step.
- `defaultValue(...)` sets the initial value.
- `and()` returns to the parent builder to declare the next component.
- `build()` creates the flow; `run()` executes it and returns the result.

The default execution order is the order in which components are added to the builder. The flow aggregates the resulting contexts and returns a shared `ComponentContext` for the command to process once the user finishes.

## 12. Branching the flow with next(...)

Not every wizard needs to run every step. With `next(...)`, a component can decide the ID of the next component based on the current result.

For example, the user selects a workspace type and then only enters details specific to that type:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("type")
            .name("Workspace type")
            .selectItems(List.of(
                    SelectItem.of("Service project", "service"),
                    SelectItem.of("Library project", "library")))
            .next(context -> context.getResultItem()
                    .map(item -> item.getItem().equals("service")
                            ? "serviceDetails" : "libraryDetails")
                    .orElse(null))
            .and()
        .withStringInput("serviceDetails")
            .name("Service module name")
            .next(context -> null)
            .and()
        .withStringInput("libraryDetails")
            .name("Library artifact name")
            .next(context -> null)
            .and()
        .build();
~~~

The `next(...)` function returns the ID of the component to run next. If it returns `null` or an ID that does not exist in the flow, the flow stops there. This makes it possible to build branching wizards without writing an external control loop manually.

For branching flows, give components clear IDs and verify all possible paths. If a selector might not return a result, handle `Optional` before calling `get()` to avoid `NoSuchElementException`.

## 13. preHandler, postHandler, and storeResult in a flow

The specs on `ComponentFlow.Builder` support per-component hooks:

- `preHandler(...)`: runs processing before the component starts.
- `postHandler(...)`: runs processing after the component completes.
- `storeResult(boolean)`: enables or disables automatically storing the result into the shared flow context.
- `next(...)`: determines the next component.
- `renderer(...)` or `template(...)`: customizes how the component is displayed.

Example:

This snippet illustrates using `auditService` injected into the command:

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("email")
            .name("Admin email")
            .preHandler(context -> context.setMessage(
                    "Use an email address that can receive notifications"))
            .postHandler(context -> auditService.recordInput("email"))
            .storeResult(true)
            .and()
        .build();
~~~

`storeResult(true)` is the default for flow specs. When result storage is disabled, the component still has its own context after running, but it does not automatically add the result to the aggregated flow context by ID. Keep result storage enabled if the command needs to read that value via `ComponentFlowResult.getContext()`. With `StringInputSpec` in Spring Shell 3.x, whether a field is required is not configured via `required()`; validate the received value before calling the business service.

Do not put critical data-writing operations into `preHandler` or `postHandler` merely because they are convenient hooks. Use them for context preparation, messages, lightweight logging, or UI adjustments; core business logic should execute after the flow returns its result and the command has validated the required data.

## 14. When to use standalone components vs. ComponentFlow

| Scenario | Appropriate Choice |
|---|---|
| Only asking for one string or one path | Run `StringInput` or `PathInput` directly. |
| Needing one confirmation before an operation | Standalone `ConfirmationInput`. |
| Needing to select one or multiple items | `SingleItemSelector` or `MultiItemSelector`. |
| Needing to ask multiple fields in order | `ComponentFlow`. |
| Having branches dependent on a prior choice | `ComponentFlow` with `next(...)`. |
| Needing to reuse context and results across steps | `ComponentFlow` with `storeResult(true)`. |

Standalone components give direct control over a single step. A flow is a better fit when multiple steps are related and the command needs to receive a unified result context.

## 15. Common mistakes

**Unable to read the value after input:** use the context returned by `component.run(...)`, or `ComponentFlowResult.getContext()` after `flow.run()` completes. Do not read the initial context because it does not contain the result yet.

**Flow does not store results:** check whether `storeResult(false)` was configured. In a flow, the ID passed to `withStringInput("name")` or a selector is the default key used to store the result.

**Template fails to load:** check `ResourceLoader`, `TemplateExecutor`, and `templateLocation`. If using a Java renderer, confirm the renderer returns a non-null list of `AttributedString`.

**Final result is not visible:** check `setPrintResults(false)`. When this option is disabled, the command must display appropriate output itself.

**Message does not appear:** verify that the context was updated before rendering and that the template/renderer reads `message` and `messageLevel`.

**Flow takes the wrong branch:** check that the ID returned from `next(...)` matches the exact ID declared in the builder. A `null` value or nonexistent ID terminates the flow.

**Builder carries configuration from a previous flow:** create a fresh builder with `componentFlowBuilder.clone().reset()` before declaring another flow.

## 16. Testing lifecycle and rendering

Tests should not only assert the final value. Verify the stages and context data as well:

1. The component receives an initially empty context and returns an updated context.
2. Pre-run handlers are called before the input phase and can set the message or display name.
3. Post-run handlers receive the completed result.
4. The renderer displays `input` while typing and `resultValue` in the final state.
5. `message` and `messageLevel` are accurately reflected in the output.
6. `setPrintResults(false)` does not lose the value in the context.
7. The flow executes in builder order when `next(...)` is absent.
8. The flow follows the right branch and stops cleanly when `next(...)` returns `null`.
9. Results are saved under the step ID when `storeResult(true)`.
10. Templates and renderers work across different terminal widths.

You should perform real interactive testing in a terminal or pseudo-terminal when verifying key behavior, selector navigation, and rendering. Context/renderer unit tests are useful for verifying data and display logic, but they do not replace terminal testing for the input loop.

## Conclusion

An interactive component in Spring Shell 3.x has a lifecycle consisting of receiving input, updating context, rendering the active state, completing, and rendering the final result. `ComponentContext` holds common data and specialized fields such as `input`, `resultValue`, `message`, or selector state. `AbstractComponent` provides pre-run/post-run handlers, renderers, templates, and result printing options. When multiple steps need to be combined, `ComponentFlow` manages ordering, stores results by ID, and supports branching via `next(...)`. Understanding these three pillars—lifecycle, context, and rendering—makes components easy to customize, test, and reuse.

## References

- [Spring Shell 3.4 – Flow Components](https://docs.spring.io/spring-shell/reference/3.4/components/ui/)
- [Spring Shell 3.4 – Flow](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [Spring Shell 3.4 – Component Render](https://docs.spring.io/spring-shell/reference/3.4/components/ui/render.html)
- [Spring Shell 3.4 API – AbstractComponent](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/support/AbstractComponent.html)
- [Spring Shell 3.4 API – AbstractTextComponent](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/support/AbstractTextComponent.html)
- [Spring Shell 3.4 API – StringInput](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/StringInput.html)
- [Spring Shell 3.4 API – ComponentFlow.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.Builder.html)
- [Spring Shell 3.4 API – ComponentContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 3.4 API – TemplateExecutor](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/style/TemplateExecutor.html)
