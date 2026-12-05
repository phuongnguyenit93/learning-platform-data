# `StringInput` for Strings and Default Values

A command sometimes needs to ask for additional information after the user has invoked it. For example, a profile creation command might ask for a display name; a configuration command might ask for an environment name or a resource label. If a commonly used value is already known, the application can provide a default value for the user to accept or edit.

Spring Shell 3.x provides the `StringInput` component to read a string in the terminal. The component displays the field name, the default value if any, allows the user to enter or edit the text, and returns the result via `StringInputContext`. For a workflow with multiple questions, `ComponentFlow` can combine multiple components and store results by ID.

This article uses the Spring Shell 3.4.x API in the `org.springframework.shell.component` package. This is an interactive input component used while a command is running, not an annotation declaring a command option.

## What is `StringInput` used for?

`StringInput` is a component for a single text value. It is suitable for data such as:

- Display name or project name.
- Short description, label, or note.
- Environment name or deployment region.
- A configuration string that the user can modify before saving.

Basic usage flow:

```mermaid
flowchart TD
    A[User invokes command] --> B[Command creates StringInput]
    B --> C[Set field name and default value]
    C --> D[Component displays prompt]
    D --> E[User enters or keeps value]
    E --> F[StringInputContext]
    F --> G[getResultValue()]
    G --> H[Validate and handle business logic]
```

The component has its own key-reading loop. After the user finishes, `run(...)` returns a `StringInputContext` containing information from that input session. The command reads the final value from the context and proceeds to the business logic step.

## Creating a simple `StringInput`

In Spring Shell 3.x, `StringInput` resides in the `org.springframework.shell.component` package. The common constructor accepts the terminal, field name, and default value:

```java
new StringInput(terminal, name, defaultValue)
```

Example command prompting the user to enter a display name:

```java
import org.springframework.shell.component.StringInput;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.util.StringUtils;

@ShellComponent
public class ProfileCommands extends AbstractShellComponent {

    @ShellMethod(key = "profile ask-name", value = "Enter display name")
    public String askName() {
        StringInput input = new StringInput(
                getTerminal(), "Display name", "John Doe");
        input.setResourceLoader(getResourceLoader());
        input.setTemplateExecutor(getTemplateExecutor());

        StringInputContext context = input.run(StringInputContext.empty());
        String name = context.getResultValue();

        if (!StringUtils.hasText(name)) {
            return "Display name must not be blank.";
        }

        return "Selected name: " + name;
    }
}
```

`AbstractShellComponent` provides the resources that the component needs:

- `getTerminal()` returns the current JLine `Terminal`.
- `getResourceLoader()` provides the template loader.
- `getTemplateExecutor()` provides Spring Shell's template execution engine.

After creating the component, set `ResourceLoader` and `TemplateExecutor` before calling `run(...)`. `StringInputContext.empty()` creates an initial context with no entered value. When the component finishes, `getResultValue()` returns the result string for the command to validate and use.

## Setting a default value

The default value is passed into the constructor:

```java
StringInput input = new StringInput(
        getTerminal(), "Environment name", "development");
```

This value helps the user recognize a common choice and either keep it unchanged or edit it before finishing. If there is no suitable value to suggest, pass `null`:

```java
StringInput input = new StringInput(
        getTerminal(), "Description", null);
```

`StringInputContext` also has factory methods to initialize a context:

```java
StringInputContext.empty();
StringInputContext.of("development", null);
```

`empty()` creates an empty context. `of(defaultValue, maskCharacter)` creates a context with a default value and a mask character if needed. When the component has already been created with a default value in the constructor, the common pattern is to pass `StringInputContext.empty()` to `run(...)`, as shown in the official examples.

A default value should be a safe and meaningful suggestion. Do not put passwords, tokens, API keys, or secrets into the default value because the component may display that value in the terminal or in templates.

### Distinguishing default value, input, and result

`StringInputContext` extends `TextComponentContext`, so you can read the following information:

| Method | Meaning |
| --- | --- |
| `getName()` | Name or label of the input field |
| `getDefaultValue()` | Configured default value |
| `getInput()` | Content the user is typing during the interaction |
| `getResultValue()` | Final value after the component completes |
| `getMaskedInput()` | Input content masked with the mask character, if any |
| `getMaskedResultValue()` | Result masked with the mask character, if any |

In business commands, you usually only need `getResultValue()`. `getInput()` is useful when writing a custom renderer because it reflects what is currently being typed before a final result exists.

Do not treat `getDefaultValue()` directly as the business result. Read `getResultValue()` after `run(...)`, and then apply validation to the actual value returned by the component.

## Detecting and validating empty strings

`StringInput` reads data as a `String`; the component itself does not know whether that string is valid according to business rules. After input, the command needs to check conditions such as:

- Must not be null or empty.
- Must not contain only whitespace.
- Length constraints.
- Must conform to an allowed format or character set.

Example validating a name before saving:

```java
String name = context.getResultValue();

if (!StringUtils.hasText(name)) {
    return "Please enter a name with at least one non-whitespace character.";
}

String normalizedName = name.trim();
if (normalizedName.length() > 80) {
    return "Name must not exceed 80 characters.";
}

profileService.rename(normalizedName);
```

`StringUtils.hasText(...)` checks whether the string has at least one non-whitespace character. `trim()` normalizes leading and trailing whitespace if your application's data rules require it. Preserve internal whitespace if it is meaningful for names or descriptions.

In Spring Shell 3.4.x, the standalone `StringInput` API does not replace Bean Validation. Validate the result in the command or application service. With `ComponentFlow`, you can use `preHandler` and `postHandler` to add processing before and after a component; critical business rules should still be enforced in the service.

## Masking characters when entering sensitive data

`StringInput` supports `setMaskCharacter(Character)` to mask the typed input and displayed result:

```java
StringInput input = new StringInput(
        getTerminal(), "Access code", null);
input.setResourceLoader(getResourceLoader());
input.setTemplateExecutor(getTemplateExecutor());
input.setMaskCharacter('*');

StringInputContext context = input.run(StringInputContext.empty());
String accessCode = context.getResultValue();
```

The context provides these methods:

- `hasMaskCharacter()` indicates whether a mask character is set.
- `getMaskCharacter()` returns the mask character.
- `getMaskedInput()` returns the masked input.
- `getMaskedResultValue()` returns the masked result.

Masking only controls display. `getResultValue()` still holds the real value for the application to process; masking characters does not encrypt or protect the string in memory. Therefore:

- Do not concatenate `accessCode` into the output message.
- Do not write the real value into logs or command history.
- Do not expose secrets in custom templates.
- Keep the value only within the necessary scope and pass it securely to the service.

If the application handles passwords or tokens, consider a dedicated secret input mechanism and do not retain the `String` longer than necessary. `StringInput` is useful for fields needing masked display, but it does not replace secret management.

## Customizing presentation with a renderer

The fourth constructor accepts a renderer of type:

```java
Function<StringInputContext, List<AttributedString>>
```

The renderer takes the context and returns a list of `AttributedString` for the component to display. You can use the default renderer if the built-in UI already fits. When you need to change the presentation, create a dedicated function:

```java
import java.util.List;
import java.util.function.Function;

import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStringBuilder;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.springframework.util.StringUtils;

public class NameInputRenderer
        implements Function<StringInputContext, List<AttributedString>> {

    @Override
    public List<AttributedString> apply(StringInputContext context) {
        AttributedStringBuilder builder = new AttributedStringBuilder();
        builder.append(context.getName());
        builder.append(": ");

        if (context.getResultValue() != null) {
            builder.append(context.getResultValue());
        }
        else if (StringUtils.hasText(context.getInput())) {
            builder.append(context.getInput());
        }
        else if (context.getDefaultValue() != null) {
            builder.append("[Default: ");
            builder.append(context.getDefaultValue());
            builder.append("]");
        }

        return List.of(builder.toAttributedString());
    }
}
```

Attach the renderer when creating the component:

```java
StringInput input = new StringInput(
        getTerminal(),
        "Display name",
        "John Doe",
        new NameInputRenderer());
input.setResourceLoader(getResourceLoader());
input.setTemplateExecutor(getTemplateExecutor());

StringInputContext context = input.run(StringInputContext.empty());
```

A renderer should only be responsible for presentation. Do not put database queries, network API calls, or business data mutations inside `apply(...)`, because the renderer may be invoked many times during input. For sensitive fields, do not display `getResultValue()` or `getDefaultValue()` in plaintext; use `getMaskedInput()` and `getMaskedResultValue()` when displaying the masked state.

## Using `StringInput` in `ComponentFlow`

When a command needs to ask for multiple fields, you can create each component independently, but managing order and results becomes fragmented. `ComponentFlow` groups components into a wizard. Inside a flow, `withStringInput(id)` creates a string input field; `.name(...)` sets the label and `.defaultValue(...)` sets the default value.

Example flow asking for display name and note:

```java
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProfileWizardCommands extends AbstractShellComponent {

    private final ComponentFlow.Builder componentFlowBuilder;
    private final ProfileService profileService;

    public ProfileWizardCommands(
            ComponentFlow.Builder componentFlowBuilder,
            ProfileService profileService) {
        this.componentFlowBuilder = componentFlowBuilder;
        this.profileService = profileService;
    }

    @ShellMethod(key = "profile create", value = "Create profile using a wizard")
    public String create() {
        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withStringInput("displayName")
                    .name("Display name")
                    .defaultValue("John Doe")
                    .and()
                .withStringInput("note")
                    .name("Note")
                    .defaultValue("New customer")
                    .and()
                .build();

        ComponentFlow.ComponentFlowResult result = flow.run();
        String displayName = result.getContext()
                .get("displayName", String.class);
        String note = result.getContext()
                .get("note", String.class);

        profileService.create(displayName, note);
        return "Created profile for " + displayName;
    }
}
```

In the example, each component has an ID (`displayName`, `note`). By default, `storeResult` on `StringInputSpec` is `true`, so results are stored into `ComponentContext` under the corresponding ID. `flow.run()` returns a `ComponentFlowResult`; the command obtains the context via `getContext()` and reads values by key along with their data types.

The builder is injected by Spring Shell. Call `clone().reset()` before declaring a new flow to create an independent configuration from the provided builder. Components run in declaration order unless `next(...)` is used to branch or terminate the flow conditionally.

## Distinguishing `defaultValue`, `resultValue`, and `ResultMode`

In `ComponentFlow`, a default value and an already-known result are two different concepts:

| API | Meaning |
| --- | --- |
| `defaultValue(value)` | Provides an initial value that the user can keep or edit |
| `resultValue(value)` | Supplies an existing result for the component |
| `resultMode(ResultMode.VERIFY)` | Runs the component so the user confirms or edits the supplied result; the component typically uses the result as the default value |
| `resultMode(ResultMode.ACCEPT)` | Immediately accepts `resultValue` and skips running the component |

`ResultMode` has two values in the 3.4.x API:

- `VERIFY`: verifies `resultValue` through the component UI. The component typically sets that result as the default value for the user to continue.
- `ACCEPT`: directly accepts `resultValue`, skipping the input loop and placing that result into the context.

Example re-confirming a saved name:

```java
import org.springframework.shell.component.flow.ResultMode;

builder.withStringInput("displayName")
        .name("Display name")
        .resultValue(existingName)
        .resultMode(ResultMode.VERIFY)
        .and();
```

If you want to skip the prompt and use the existing result:

```java
builder.withStringInput("displayName")
        .name("Display name")
        .resultValue(existingName)
        .resultMode(ResultMode.ACCEPT)
        .and();
```

Do not use `resultValue(...)` in place of `defaultValue(...)` when the goal is only to suggest an initial value. `resultValue` indicates that the application already has a result and wants to verify or accept it according to `ResultMode`.

## Handling results and cases where the user enters nothing

After the component runs, process the result before calling the service:

```java
String value = context.getResultValue();

if (!StringUtils.hasText(value)) {
    return "You need to enter a value before continuing.";
}

String normalized = value.trim();
if (normalized.length() > 120) {
    return "Value must not exceed 120 characters.";
}

configurationService.updateLabel(normalized);
```

In a multi-step flow, you can use `preHandler(...)` to prepare the context before running and `postHandler(...)` to process the context after the component finishes. `next(...)` allows deciding the next component based on the value just entered; returning `null` or a nonexistent ID terminates the flow.

In Spring Shell 3.4.x, `StringInputSpec` provides `defaultValue`, `maskCharacter`, `renderer`, `template`, `preHandler`, `postHandler`, `resultValue`, `resultMode`, `storeResult`, and `next`. Do not assume a `required()` builder method exists in every 3.4.x release; if a field is required, check the string after input and return an appropriate message.

## Limitations in non-interactive mode

`StringInput` requires a terminal capable of receiving user interaction. When a command runs in CI, a script, or a process without a TTY, you cannot assume a user will answer prompts.

`AbstractComponent.hasTty()` is a `protected` method intended for internal component logic; external commands cannot call it directly to check. For commands that need to support both interactive users and automation, design a clear non-interactive branch according to the application's runner configuration and provide command-line options to pass values in scripts. Only open `StringInput` in the interactive branch when the user can answer prompts.

## Common mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Forgetting `setResourceLoader` or `setTemplateExecutor` | Default template may fail to load properly | Set both dependencies before `run(...)` |
| Reading `getInput()` after component completion to get the result | May read intermediate content instead of the final result | Use `getResultValue()` |
| Treating the default value as a validated result | Default data may no longer satisfy current rules | Validate the result after input |
| Using `resultValue` instead of `defaultValue` | Component may run in verify or accept mode for an existing result | Choose the right API and `ResultMode` |
| Not checking blank strings | Empty data is saved as a valid name or label | Use `StringUtils.hasText` and normalize per rules |
| Thinking `maskCharacter` encrypts data | Real value remains in context and memory | Treat masking as display protection only; do not log or echo the real data |
| Invoking `StringInput` in CI without a TTY | Command may fail to receive input | Use options or a non-interactive handling branch |
| Using one mutable `ComponentFlow.Builder` for multiple flows without resetting | Previous component config may affect later flows | Clone and reset the builder before declaring a new flow |
| Overwriting results with a custom renderer | User sees data that does not reflect actual state | Only render the context; let the component manage input/result |

## Testing `StringInput`

Testing should cover default values, user-entered data, and how the command processes results:

| Case | What to Verify |
| --- | --- |
| With default value | Context receives the default value properly and renderer displays it appropriately |
| Without default value | `getDefaultValue()` returns `null` |
| User modifies value | `getResultValue()` contains the final value |
| User keeps suggested value | Result follows the component's default behavior |
| Empty string or whitespace | Command rejects if business rules require content |
| Masking enabled | Input/result is rendered with the mask character |
| Custom renderer | Label, input, default, and result are presented properly |
| Multi-field flow | Results are stored under each ID in `ComponentContext` |
| `ResultMode.VERIFY` | Existing value is passed into the verification step |
| `ResultMode.ACCEPT` | Component skips input and accepts the result |
| No TTY | Command uses fallback or reports that an interactive terminal is required |

For unit tests, you can test the renderer and string validation using a pre-constructed context. For key input, default value, and TTY behavior, use Spring Shell's terminal test harness to run the component in a simulated terminal environment. A unit test that merely constructs a context does not prove the user can actually edit or accept values in the REPL.

## Workflow for using `StringInput`

1. Determine whether the data to ask is a single string or part of a multi-field wizard.
2. For a single field, create `StringInput` with the terminal, field name, and default value.
3. Set `ResourceLoader` and `TemplateExecutor`, then call `run(StringInputContext.empty())`.
4. Read `getResultValue()` and validate null, blank string, length, or format.
5. If character masking is needed, use `setMaskCharacter()` and do not echo the real value.
6. If multiple fields are needed, use `ComponentFlow.Builder`, setting the ID and `defaultValue()` for each `StringInputSpec`.
7. Distinguish `defaultValue`, `resultValue`, and `ResultMode` when verifying existing data.
8. Test both interactive terminal sessions and non-TTY scenarios.

`StringInput` enables commands to ask for a string directly in the terminal and suggest a default value to reduce typing. When multiple questions are needed, `ComponentFlow` combines fields into one flow and stores results by ID. Always validate results before saving data, use masking for its intended purpose, and provide an alternate path for scripts without an interactive terminal.

## References

- [StringInput API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/StringInput.html)
- [StringInputContext API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/StringInput.StringInputContext.html)
- [BaseStringInput API – Spring Shell 3.4.2](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/BaseStringInput.html)
- [StringInputSpec API – Spring Shell 3.4.3-SNAPSHOT](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/component/flow/StringInputSpec.html)
- [ComponentFlow – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/components/flow/index.html)
- [ComponentFlow API – Spring Shell 3.4.3-SNAPSHOT](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/component/flow/ComponentFlow.html)
- [ComponentFlowResult API – Spring Shell 3.4.3-SNAPSHOT](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [ResultMode API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ResultMode.html)
- [Component Rendering – Spring Shell](https://docs.spring.io/spring-shell/reference/components/ui/render.html)
