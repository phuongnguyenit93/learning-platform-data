# Customizing Messages, Labels, and Final State

An input flow in a CLI needs more than asking a question and capturing a value. Users need to know what they are entering, why it is needed, where an input error is, and whether the result has been recorded. If every component displays the same generic label, the same message, and the same completion line, the interactive flow becomes hard to follow.

Spring Shell 3.3 lets you customize the UI of interactive components through contexts, handlers, templates, and renderers. For text-based inputs such as `StringInput`, `PathInput`, and `ConfirmationInput`, the context can hold the component name, active input content, result value, message, and message level. For selectors, templates also have list states and a flag indicating whether the component is rendering the final result.

This article focuses on controlling the three parts users see:

- **Label (name):** the title or question associated with the component.
- **Message:** guidance, warnings, or errors accompanying the input.
- **Final state (result state):** how the component presents the value after the user finishes, or when an existing value is accepted.

After this lesson, you will be able to:

- Assign clear names to each component in `ComponentFlow`.
- Attach `INFO`, `WARN`, or `ERROR` messages to the context.
- Use `preHandler` and `postHandler` to prepare or update component state.
- Customize the UI with StringTemplate or a Java renderer.
- Distinguish the active input state from the result state.
- Choose `ResultMode.ACCEPT` or `ResultMode.VERIFY` based on how an existing value should be handled.
- Read flow results and produce completion messages aligned with business logic.

> Examples use Spring Shell 3.3.x's component flow API in the `org.springframework.shell.component` and `org.springframework.shell.component.flow` packages.

## 1. Display lifecycle of a component

Built-in components such as string input, path input, confirmation, and item selectors generally pass through one lifecycle:

1. Start the input-reading loop.
2. Create a component-specific context.
3. Render the interactive state.
4. End the loop when the user completes input or the component accepts a result.
5. Render the final state.

~~~mermaid
flowchart TD
    A[Flow invokes component] --> B[Create component context]
    B --> C[preHandler prepares label / message]
    C --> D[Render active input state]
    D --> E[User types or selects]
    E --> F{Completed?}
    F -->|No| D
    F -->|Yes| G[postHandler updates context]
    G --> H[Render final state]
    H --> I[storeResult into ComponentContext]
    I --> J[Flow continues or finishes]
~~~

Remember that a component may render many times as the user navigates, types, or filters a list. Upon completion, the component renders the result state once more. A good renderer must distinguish these two moments so it does not render the result value as though the user were still typing.

## 2. Setting labels with name()

In `ComponentFlow`, each component has an ID for identifying it within the flow and a `name` used as the display label. These two values serve different purposes:

| Property | Used For | Example |
|---|---|---|
| ID in `withStringInput("project")` | Storing results and navigating between steps | `project` |
| `name("Project name")` | Displaying a label to the user | `Project name` |

Example:

~~~java
ComponentFlow flow = componentFlowBuilder.clone().reset()
        .withStringInput("project")
            .name("Project name")
            .defaultValue("demo")
            .and()
        .withConfirmationInput("confirm")
            .name("Confirm project creation")
            .defaultValue(false)
            .and()
        .build();
~~~

Labels should clearly state the value to enter or action to confirm. Avoid using internal names such as `field1`, `step2`, or `inputA` as display text. The ID can remain short and stable so code can reference it easily.

`name()` is available on string input, path input, confirmation, and selector specs. When a component is rendered with a custom template or renderer, the context exposes the name via `getName()` or the `name` template variable.

## 3. Attaching messages and message levels

Contexts based on `AbstractTextComponent.TextComponentContext` support messages. You can set a message using `setMessage(...)`:

~~~java
import org.springframework.shell.component.support.AbstractTextComponent.TextComponentContext.MessageLevel;

context.setMessage("Enter a project code with lowercase letters and hyphens.", MessageLevel.INFO);
~~~

Three message levels:

| Level | When to Use | Example |
|---|---|---|
| `INFO` | Guidance or supplementary info | `Enter project code, e.g., billing-api.` |
| `WARN` | Warning about a choice or data | `This name already exists in the test environment.` |
| `ERROR` | Invalid input or operation | `Project code may only contain lowercase letters, digits, and hyphens.` |

The context also provides:

- `getMessage()` and `setMessage(String)`.
- `getMessageLevel()` and `setMessageLevel(MessageLevel)`.
- `setMessage(String, MessageLevel)` to set both text and level in a single call.

Corresponding template variables include `message`, `messageLevel`, `hasMessageLevelInfo`, `hasMessageLevelWarn`, and `hasMessageLevelError`. Templates can use these flags to choose appropriate icons or styling.

Example using level ERROR when the application already has a value the user needs to fix:

~~~java
.withStringInput("project")
    .name("Project code")
    .resultValue("Billing API")
    .resultMode(ResultMode.VERIFY)
    .preHandler(context -> context.setMessage(
            "Project code must not contain spaces or uppercase letters.",
            MessageLevel.ERROR))
    .and()
~~~

The component presents the current value for the user to verify or edit, while the message explains why a change is needed. When the command processes the input, rules must still be re-validated in the business layer.

### Setting a message before the component runs

`preHandler` is invoked before the component begins interaction. It is the right place to set guidance:

~~~java
.withStringInput("project")
    .name("Project name")
    .defaultValue("demo")
    .preHandler(context -> context.setMessage(
            "Use lowercase letters, digits, and hyphens.",
            MessageLevel.INFO))
    .and()
~~~

`preHandler` receives the component's concrete context. For `StringInput`, the context is `StringInput.StringInputContext`; for confirmation, it is `ConfirmationInput.ConfirmationInputContext`. Both extend `TextComponentContext`, so you can set name, message, message level, and result value.

### Updating a message after input

`postHandler` runs after the component finishes. You can use it to update the message associated with the result:

~~~java
.withStringInput("project")
    .name("Project name")
    .postHandler(context -> {
        String value = context.getResultValue();
        if (value != null && !value.isBlank()) {
            context.setMessage(
                    "Received project name: " + value,
                    MessageLevel.INFO);
        }
    })
    .and()
~~~

Because the component renders the final state after exiting the loop, a message updated in the handler can be used when presenting the final result. If using a custom renderer, read `getMessage()` and `getMessageLevel()` to render the state properly.

A message in the context is presentation data. It does not validate input itself and does not cause the flow to switch branches automatically. Validity rules must be checked in application logic; if branching is needed, use `next(...)` or decide whether to continue the flow based on the result.

## 4. Which messages work for which component type?

Not all contexts share the same set of attributes:

| Component Type | Notable Context Data | Customization Options |
|---|---|---|
| `StringInput` | `name`, `input`, `resultValue`, `message`, `messageLevel`, `defaultValue`, mask data | `preHandler`, `postHandler`, `renderer`, `template` |
| `PathInput` | Name, input, result, message, and message level | `preHandler`, `postHandler`, `renderer`, `template` |
| `ConfirmationInput` | Name, boolean result, default value, message, and message level | `preHandler`, `postHandler`, `renderer`, `template` |
| `SingleItemSelector` | Name, filter input, item state list, visible list, `isResult`, `cursorRow` | `preHandler`, `postHandler`, `renderer`, `template` |
| `MultiItemSelector` | Name, filter input, item states, and result state | `preHandler`, `postHandler`, `renderer`, `template` |

Selectors use `SelectorComponentContext`, not `TextComponentContext`. Therefore, do not assume a selector has `setMessage()` like `StringInput`. For selectors, you normally customize the label, list, cursor position, and result state in the template or renderer.

## 5. Customizing the final state with ResultMode

A component can be supplied with an existing `resultValue`. `ResultMode` determines how this value is handled:

| Mode | Behavior |
|---|---|
| `ResultMode.ACCEPT` | Directly accepts `resultValue`, skips the interactive loop, and uses that value as the result |
| `ResultMode.VERIFY` | Still runs the component so the user confirms the existing value; exact verification behavior depends on the component type, typically pre-populating it as the default for the user to proceed or edit |

Example accepting a known value:

~~~java
import org.springframework.shell.component.flow.ResultMode;

.withStringInput("region")
    .name("Deployment region")
    .resultValue("ap-southeast-1")
    .resultMode(ResultMode.ACCEPT)
    .and()
~~~

In this case, the component does not need to prompt the user again; the value is accepted automatically.

If you want the user to confirm or edit it:

~~~java
.withStringInput("region")
    .name("Deployment region")
    .resultValue("ap-southeast-1")
    .resultMode(ResultMode.VERIFY)
    .and()
~~~

The existing value is passed through the component for the user to verify. This is suitable when the application loads an old configuration or proposes a value that the user should still review before continuing.

`resultValue` and `defaultValue` must not be treated as the same concept:

- `defaultValue` is the initial suggested value for input.
- `resultValue` is an already-supplied result value for the component.
- `resultMode` specifies whether the component accepts that value immediately or requires the user to verify it.

## 6. Storing results to display completion messages

Flow specs enable `storeResult(true)` by default. After a component runs, the result is stored in `ComponentContext` under the ID used in `withStringInput`, `withConfirmationInput`, or a selector.

Example:

~~~java
ComponentFlow.ComponentFlowResult flowResult = flow.run();
ComponentContext<?> context = flowResult.getContext();

String project = context.get("project", String.class);
Boolean confirmed = context.get("confirm", Boolean.class);
~~~

When retrieving the chosen value, use the component's exact result type. For confirmation, the result type is `Boolean`; for string input, the type is `String`; selectors return the data type configured for the selector.

The command can build a final message based on the result:

~~~java
if (!Boolean.TRUE.equals(confirmed)) {
    return "Project creation request cancelled.";
}

return "Confirmed creation of project " + project + ".";
~~~

This message is the command's business output after the flow finishes. It is separate from the final state that the component itself renders while completing its input.

If `storeResult(false)` is called, the component will not automatically record the result in `ComponentContext` under its ID. Disable this only when the application has another way of capturing or forwarding the result, such as via a context handler or when the result is not needed in the remainder of the flow.

## 7. Customizing with templates

Spring Shell supports rendering components using ANTLR StringTemplate. This is a good choice when you want to adjust an existing layout without writing much Java code. Built-in templates reside on the classpath under `org/springframework/shell/component`.

In `ComponentFlow`, you can specify a template per component:

~~~java
.withStringInput("project")
    .name("Project name")
    .template("classpath:/templates/project-input.st")
    .and()
~~~

The template location must be resolvable via the `ResourceLoader` used by the flow. When using a builder auto-configured by Spring Shell, the builder is usually already configured with the terminal, resource loader, and template executor. If creating a standalone component, supply these dependencies to the component as shown in Spring Shell's documentation examples.

### Template variables for text inputs

Common variables of `TextComponentContext`:

| Variable | Meaning |
|---|---|
| `name` | Component label or title |
| `input` | Content the user is typing |
| `resultValue` | Value after the component completes |
| `message` | Message text |
| `messageLevel` | `INFO`, `WARN`, or `ERROR` level |
| `hasMessageLevelInfo` | `true` if message is at INFO level |
| `hasMessageLevelWarn` | `true` if message is at WARN level |
| `hasMessageLevelError` | `true` if message is at ERROR level |

Example StringTemplate template:

~~~text
$name$
$if(message)$
  $if(hasMessageLevelInfo)$[INFO]$endif$
  $if(hasMessageLevelWarn)$[WARN]$endif$
  $if(hasMessageLevelError)$[ERROR]$endif$
  $message$
$endif$
$if(resultValue)$
  Selected: $resultValue$
$else$
  Input: $input$
$endif$
~~~

The template uses context variables to render both while typing and once a result is present. Avoid rendering raw values when the component is masking sensitive data; for masked `StringInput`, the context provides `maskedInput`, `maskedResultValue`, `maskCharacter`, and `hasMaskCharacter`.

### Template variables for selectors

Selectors have their own variables:

| Variable | Meaning |
|---|---|
| `name` | Selector label |
| `input` | Filter string the user is typing |
| `itemStates` | Full states of all items |
| `itemStateView` | Items currently visible |
| `isResult` | `true` when the selector is rendering the result state |
| `cursorRow` | Row currently highlighted by the cursor |

`isResult` is especially useful for distinguishing the active selection list UI from the summary after selection completes. In the result state, the template can switch from a long list to a single confirmation line showing the choice. For multi-item selectors, you can iterate over the result state list to present the chosen items.

## 8. Customizing with a Java renderer

If a layout requires complex conditions or data needs formatting with Java logic, use `renderer(...)`. A renderer is a `Function` receiving the context and returning a list of `AttributedString`.

Example renderer for `StringInput`:

~~~java
import java.util.List;

import org.jline.utils.AttributedString;
import org.springframework.shell.component.StringInput.StringInputContext;

private List<AttributedString> renderProjectInput(StringInputContext context) {
    StringBuilder line = new StringBuilder(context.getName());

    if (context.getResultValue() != null) {
        line.append("  ✓ ").append(context.getResultValue());
    }
    else if (context.getInput() != null && !context.getInput().isBlank()) {
        line.append("  > ").append(context.getInput());
    }
    else if (context.getDefaultValue() != null) {
        line.append("  [Default: ")
                .append(context.getDefaultValue())
                .append("]");
    }

    if (context.getMessage() != null && !context.getMessage().isBlank()) {
        line.append(System.lineSeparator())
                .append(context.getMessage());
    }

    return List.of(new AttributedString(line.toString()));
}
~~~

Attach the renderer to the flow:

~~~java
.withStringInput("project")
    .name("Project name")
    .defaultValue("demo")
    .preHandler(context -> context.setMessage(
            "Enter a short name without spaces.",
            MessageLevel.INFO))
    .renderer(this::renderProjectInput)
    .and()
~~~

The renderer checks `getResultValue()` first to see whether the component has finished. When a result exists, it renders a checkmark and the final value; when there is no result yet, it renders the active input or default value. The message is placed on a separate line so it does not blend with the value.

Because the renderer returns `AttributedString`, JLine styles can be applied if needed. For simple layouts, templates are usually easier to maintain; for complex conditions and formatting, a Java renderer lets you use familiar application logic.

## 9. Customizing selectors and selection state

A single-item selector can use `name`, `defaultSelect`, `resultValue`, `resultMode`, `renderer`, or `template`:

~~~java
.withSingleItemSelector("region")
    .name("Select deployment region")
    .selectItem("Singapore", "ap-southeast-1")
    .selectItem("Tokyo", "ap-northeast-1")
    .selectItem("Frankfurt", "eu-central-1")
    .defaultSelect("Singapore")
    .template("classpath:/templates/region-selector.st")
    .and()
~~~

`name` is the display label; `defaultSelect` pre-selects an item by name; `resultValue` can provide a result value and `resultMode` determines whether to accept or verify that value. `max(...)` limits the number of items displayed in the selector.

For multi-item selectors, use `resultValues(...)` to supply a list of pre-existing results and `resultMode(...)` to control handling:

~~~java
.withMultiItemSelector("features")
    .name("Select features to enable")
    .selectItems(featureItems)
    .resultValues(List.of("audit", "metrics"))
    .resultMode(ResultMode.VERIFY)
    .max(8)
    .and()
~~~

A selector template can use `isResult` to render the active list of selectable items during interaction and a summary after completion. Use action-oriented labels, such as `Select features to enable`, rather than technical variable names.

## 10. Combining labels, messages, and final state in a flow

The example below combines entering a project name and confirming creation. The first component displays guidance; the second warns that the operation will create a resource. After the flow, the command reads the results and returns an appropriate message.

~~~java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.ComponentFlow.ComponentFlowResult;
import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.support.AbstractTextComponent.TextComponentContext.MessageLevel;

public String createProject() {
    ComponentFlow flow = componentFlowBuilder.clone().reset()
            .withStringInput("project")
                .name("Project name")
                .defaultValue("demo")
                .preHandler(context -> context.setMessage(
                        "Use lowercase letters, digits, and hyphens.",
                        MessageLevel.INFO))
                .postHandler(context -> context.setMessage(
                        "Project name received.",
                        MessageLevel.INFO))
                .and()
            .withConfirmationInput("confirm")
                .name("Confirm project creation")
                .defaultValue(false)
                .preHandler(context -> context.setMessage(
                        "This action will create a new project.",
                        MessageLevel.WARN))
                .and()
            .build();

    ComponentFlowResult result = flow.run();
    ComponentContext<?> context = result.getContext();

    String project = context.get("project", String.class);
    Boolean confirmed = context.get("confirm", Boolean.class);

    if (!Boolean.TRUE.equals(confirmed)) {
        return "Cancelled creating project " + project + ".";
    }

    projectService.create(project);
    return "Created project " + project + " successfully.";
}
~~~

In the example, `preHandler` prepares the message before the component runs. `postHandler` updates the message after input. `ComponentFlowResult.getContext()` returns the final flow context; `storeResult` is enabled by default so results can be read by component ID. The command decides the business action after confirmation.

In a real application, validate the project name in the service before creating it and handle existing-name conflicts. Messages only guide the user; they do not replace validation or permission checks.

## 11. Commonly confused options

| Need to Customize | API to Use | Do Not Confuse With |
|---|---|---|
| Title or question | `name(...)` | Component ID in `withStringInput("...")` |
| Guidance before input | `preHandler(...)` and `setMessage(...)` | `defaultValue(...)` |
| Warning or error | `setMessage(message, MessageLevel)` | Exceptions or automatic validation |
| Display layout | `template(...)` or `renderer(...)` | Business value of the command |
| Pre-existing value | `resultValue(...)` | Default input suggestion |
| Immediately accept existing value | `ResultMode.ACCEPT` | Bypassing business validation |
| Require user verification | `ResultMode.VERIFY` | A form of automatic validation |
| Store flow results | `storeResult(true)` and `ComponentFlowResult.getContext()` | Command return value |
| Business completion message | String returned from command after `flow.run()` | Component's own final state |

## 12. Common mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| User sees technical names like `field1` | Forgot `name(...)` or template ignores `name` variable | Set clear labels and inspect the renderer |
| Message does not appear | Template/renderer does not read `message` or handler sets it at the wrong time | Check context and `preHandler`/`postHandler` |
| Message has text but no level distinction | Renderer only prints message, ignoring `messageLevel` | Use `MessageLevel` and `hasMessageLevel...` flags |
| Guidance message repeats in the final state | Renderer always prints the same content without checking `resultValue` | Distinguish active input state from result state |
| Component does not prompt user | `resultValue` is set with `ResultMode.ACCEPT` | Use `VERIFY` if user confirmation is needed |
| Cannot read result from flow context | `storeResult(false)` or wrong ID/type used | Check `storeResult`, ID, and data type when calling `get` |
| Template fails to load | Wrong resource location or builder missing `ResourceLoader`/`TemplateExecutor` | Check classpath and flow configuration |
| Selector does not display messages like text input | Selector uses a different context than `TextComponentContext` | Customize selector via `name`, `isResult`, item states, and renderer/template |
| Final value is not shown | Template does not handle result state or renderer only reads `input` | Use `resultValue` or `isResult` as appropriate for the component type |
| Success message appears even though user cancelled | Command does not check confirmation value | Read Boolean result and only run business logic when value is `true` |

## 13. Component customization checklist

- Assign stable IDs for the flow and human-friendly `name` labels for users.
- Use `preHandler` to prepare guidance before interaction.
- Pick the right `MessageLevel`: INFO, WARN, or ERROR.
- Use `postHandler` to update status after the component finishes.
- Choose templates for minor layout tweaks, Java renderers for complex display logic.
- Check both active-input variables and final-result variables.
- For selectors, use `isResult`, `itemStates`, `itemStateView`, and `cursorRow`.
- Use `ResultMode.ACCEPT` only when an existing value can be accepted immediately.
- Use `VERIFY` when the user needs to review an existing value.
- Verify `storeResult` before reading results from `ComponentFlowResult`.
- Build business completion messages after checking flow results.
- Never display secret data in messages, templates, or renderers.

## 14. Practice exercise

Build a three-step `project create` flow:

1. Enter project code using `StringInput`, labeled `Project code`.
2. Choose environment using `SingleItemSelector`, labeled `Deployment environment`.
3. Confirm using `ConfirmationInput`, labeled `Confirm project creation`.
4. Use `preHandler` to show guidance for the project code at level INFO.
5. If the project code violates rules, update the message at level ERROR and ask the user to fix it via the application's validation loop.
6. Use `postHandler` to show a message confirming the received value after each component.
7. Write a custom template for the environment selection step; use `isResult` to display the list while selecting and the chosen value in the final state.
8. Test `ResultMode.VERIFY` with a pre-configured environment.
9. Test `ResultMode.ACCEPT` to confirm the component skips the input step when the value is accepted directly.
10. Read results via `ComponentFlowResult.getContext()` and create the project only when confirmed.
11. Write distinct completion messages for both confirmed and cancelled cases.

When finished, explain how `name`, `message`, `renderer/template`, and `resultMode` work together so the user understands each step as well as the final result.

## References

- [Spring Shell 3.3 – Flow Components](https://docs.spring.io/spring-shell/reference/3.3/components/ui/index.html): component lifecycle, contexts, and built-in components.
- [Spring Shell 3.3 – Flow](https://docs.spring.io/spring-shell/reference/3.3/components/flow/index.html): building multi-component flows, navigation, and reading results.
- [Spring Shell 3.3 – Component Render](https://docs.spring.io/spring-shell/reference/3.3/components/ui/render.html): template variables, renderer functions, and UI customization.
- [Spring Shell 3.3 – String Input](https://docs.spring.io/spring-shell/reference/3.3/components/ui/stringinput.html): string input context and mask data.
- [Spring Shell 3.3 – Confirmation](https://docs.spring.io/spring-shell/reference/3.3/components/ui/confirmation.html): confirmation component and context.
- [Spring Shell 3.3 – StringInputSpec API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html): labels, message handlers, renderer, template, and result mode.
- [Spring Shell 3.3 – TextComponentContext API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/AbstractTextComponent.TextComponentContext.html): name, input, result value, and message level.
- [Spring Shell 3.3 – ResultMode API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ResultMode.html): ACCEPT and VERIFY behavior.
- [Spring Shell 3.3 – ComponentFlowResult API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html): accessing context after a flow runs.
