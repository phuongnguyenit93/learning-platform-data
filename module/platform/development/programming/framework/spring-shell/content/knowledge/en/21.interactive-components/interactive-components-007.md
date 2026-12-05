# SingleItemSelector for Single Selection

When a command needs the user to select exactly one item from a list, Spring Shell 3.x provides `SingleItemSelector`. This component renders options in the terminal, lets the user navigate to the desired item, and confirms a single selection. The command retrieves the selected item via `SingleItemSelectorContext` and continues business processing.

This lesson belongs to the **Interactive Components 3.x** chapter. It focuses on creating a list of `SelectorItem`, initializing `SingleItemSelector`, displaying a default selection, disabling items, reading results, and customizing how the selector presents data.

After this lesson, you will be able to:

- Explain the role of `SingleItemSelector` in interactive commands.
- Create choices with `SelectorItem.of(name, item)`.
- Distinguish between the display label and the returned business value.
- Initialize a selector with a terminal, item list, and comparator.
- Set a default item and limit the number of displayed rows.
- Read results safely via `Optional`.
- Prepare a selector for terminals, templates, and test environments.

## What problem does SingleItemSelector solve?

If a command requires the user to type an environment name, deployment region, or report type as free text, users can make typos or enter invalid values. A selector replaces free-form input with a predefined list of choices.

Example deployment command needing to choose an environment:

```text
Select deployment environment

  > Development
    Staging
    Production
```

The user selects exactly one item. The command receives the corresponding value, such as `dev`, `stage`, or `prod`, and passes it to the deployment service.

`SingleItemSelector<T, I>` is a single-item selection component. `T` is the business data type of the item; `I` is the display item type, which must implement the `Nameable`, `Matchable`, `Enableable`, `Selectable`, and `Itemable<T>` contracts. `SelectorItem<T>` is a built-in implementation for creating items quickly.

## Dependencies and runtime environment

In a Spring Boot application using Spring Shell 3.3.x, the `spring-shell-starter` dependency supplies the necessary shell components, including the JLine-based terminal:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
</dependency>
```

Manage versions using the Spring Shell dependency BOM or configure a version matching your project's Spring Boot version. `SingleItemSelector` requires a terminal capable of reading interactive input; run the component in a real terminal when verifying keyboard behavior and rendering.

## Creating SelectorItem

`SelectorItem.of(name, item)` creates a choice consisting of two parts:

- `name`: the label displayed in the list.
- `item`: the actual value the command receives after the user selects it.

Example:

```java
import org.springframework.shell.component.support.SelectorItem;

SelectorItem<String> development =
    SelectorItem.of("Development", "dev");

SelectorItem<String> staging =
    SelectorItem.of("Staging", "stage");

SelectorItem<String> production =
    SelectorItem.of("Production", "prod");
```

The display name can be user-friendly, while the item value holds a stable code for the service to process. Do not use the display label as a business key if the label might vary by language or formatting.

### Enabled and selected states

`SelectorItem.of` has an overload accepting two additional flags:

```java
SelectorItem<String> production =
    SelectorItem.of("Production", "prod", true, true);

SelectorItem<String> maintenance =
    SelectorItem.of("Maintenance", "maintenance", false, false);
```

The third parameter is `enabled`: `false` marks the item as unavailable for selection. The fourth parameter is `selected`: indicates the initial selected state of the item. If you want to explicitly expose an item in focus when the selector starts, you can use `setDefaultExpose(...)` on the selector.

Only disable an item when there is a clear business reason, such as an environment under maintenance or a user lacking deployment permissions. The service must still check permissions and state before executing the action; a disabled state in the UI does not replace business-layer checks.

## Initializing SingleItemSelector

The constructor takes four parameters:

```java
new SingleItemSelector<>(terminal, items, name, comparator)
```

| Parameter | Meaning |
| --- | --- |
| `terminal` | JLine `Terminal` used to read keystrokes and render the component. |
| `items` | List of selectable items. |
| `name` | Component name, used in context/templates. |
| `comparator` | Optional comparator to sort items. |

In a Spring Shell 3.x command, the command class can extend `AbstractShellComponent` to obtain necessary dependencies such as terminal, resource loader, and template executor.

## Complete example in a command

The following example creates a selector for three environments and returns the selected environment code:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

import org.springframework.shell.component.SingleItemSelector;
import org.springframework.shell.component.SingleItemSelector.SingleItemSelectorContext;
import org.springframework.shell.component.support.SelectorItem;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DeploymentCommands extends AbstractShellComponent {

    @ShellMethod(key = "deploy choose", value = "Select deployment environment")
    public String chooseEnvironment() {
        SelectorItem<String> development =
            SelectorItem.of("Development", "dev");
        SelectorItem<String> staging =
            SelectorItem.of("Staging", "stage");
        SelectorItem<String> production =
            SelectorItem.of("Production", "prod");

        List<SelectorItem<String>> items = Arrays.asList(
            development, staging, production);

        SingleItemSelector<String, SelectorItem<String>> selector =
            new SingleItemSelector<>(getTerminal(), items, "environment", null);

        selector.setResourceLoader(getResourceLoader());
        selector.setTemplateExecutor(getTemplateExecutor());

        SingleItemSelectorContext<String, SelectorItem<String>> context =
            selector.run(SingleItemSelectorContext.empty());

        Optional<String> selected = context.getResultItem()
            .map(SelectorItem::getItem);

        return selected
            .map(value -> "Selected environment: " + value)
            .orElse("No environment selected");
    }
}
```

When `deploy choose` is invoked, the component starts a key-reading loop on the terminal. After the user confirms, `run(...)` returns a context containing the result. `getResultItem()` returns an `Optional` of the selected item; call `getItem()` on the item to extract the business value.

In the example, `comparator` is `null`, so the application does not pass a custom comparator. If sorting by name or business rules is needed, provide an appropriate comparator.

## Reading results and handling no selection

`SingleItemSelectorContext` provides two ways to read the result:

| Method | Return Value | When to Use |
| --- | --- | --- |
| `getResultItem()` | `Optional<I>` | Need access to the item, its label, and its business value. |
| `getValue()` | `Optional<String>` | Need the mapped string result produced by the component. |

Example retrieving the item and values:

```java
Optional<SelectorItem<String>> resultItem = context.getResultItem();
Optional<String> selectedValue = resultItem.map(SelectorItem::getItem);
Optional<String> selectedName = resultItem.map(SelectorItem::getName);
```

Do not call `.get()` on the `Optional` without checking whether a result is present. The user might exit the component or produce no valid selection. Handle the empty case with a message, default value, or appropriate business branch.

Example using `getValue()`:

```java
String value = context.getValue()
    .orElse("not-selected");
```

`getResultItem()` is suitable when you need the selected object. `getValue()` is suitable when the component has configured an item mapper or when the command only needs the string result.

## Setting a default choice

If a command has a commonly used choice, you can expose that item when the selector starts. The user only has to confirm if the default choice is appropriate.

```java
SingleItemSelector<String, SelectorItem<String>> selector =
    new SingleItemSelector<>(getTerminal(), items, "environment", null);

selector.setDefaultExpose(staging);
```

In the example, `staging` is exposed as the default choice. Choose defaults according to a safety policy. For high-impact operations such as deploying to production or deleting data, do not default to a dangerous value just to save keystrokes.

You can also create an item already marked selected using the `SelectorItem.of(name, item, enabled, selected)` overload. `setDefaultExpose(...)` has a clearer intent when designating the default item exposed at component startup.

## Limiting displayed items

When a list is long, the selector can limit the number of rows displayed at once using `setMaxItems(int)`:

```java
selector.setMaxItems(6);
```

This limit prevents the UI from taking over the entire terminal. Users can still navigate through the item list; the component manages the visible window according to the configured limit.

Choose a value suited to the terminal height. If there are very many options, consider filtering the list before creating the selector instead of simply increasing the visible row count.

## Sorting and mapping items

The constructor accepts a `Comparator<I>` to determine item order. For example, if you want to sort by name:

```java
import java.util.Comparator;

Comparator<SelectorItem<String>> byName =
    Comparator.comparing(SelectorItem::getName);

SingleItemSelector<String, SelectorItem<String>> selector =
    new SingleItemSelector<>(getTerminal(), items, "environment", byName);
```

If the business order is already predetermined, you can pass `null` as in the basic example so no separate comparator is needed.

`setItemMapper(Function<T, String>)` lets you supply a function mapping an item value to a string. Use it when the representation or matching string needs to differ from the value's default `toString()`. For example:

```java
selector.setItemMapper(value -> value.toUpperCase());
```

Only use a mapper when a consistent representation rule is needed. Do not turn the mapper into a place to run queries or mutate business data; prepare items before opening the selector.

## Customizing templates and renderers

`SingleItemSelector` inherits template and renderer configuration capabilities from `AbstractComponent`. In Spring Shell 3.x examples, you must provide `ResourceLoader` and `TemplateExecutor` so the component can load and process templates:

```java
selector.setResourceLoader(getResourceLoader());
selector.setTemplateExecutor(getTemplateExecutor());
```

The selector's context provides template variables:

| Variable | Meaning |
| --- | --- |
| `value` | The value returned when the component produces a result. |
| `rows` | Currently displayed items; each row holds name and selection state info. |
| `model` | Parent context variables inherited from the selector context. |

You can set a custom template with `setTemplateLocation(...)` or set a renderer with `setRenderer(...)`. When customizing the UI, keep the current item focus, selected/disabled state, and navigation hints clear so users understand how to choose.

## Component lifecycle and handlers

`AbstractComponent` provides handlers before and after the component runs:

```java
selector.addPreRunHandler(context -> {
    // Prepare data or record the start time.
});

selector.addPostRunHandler(context -> {
    // Record the result after the selector finishes.
});
```

Pre-run handlers are suited for preparing the context before rendering; post-run handlers are suited for logging results or cleaning up resources. Keep handlers brief and avoid long network operations while the UI is waiting on the user.

The base class `AbstractComponent` has a `protected` method `hasTty()` for component implementations to check TTY availability. `SingleItemSelector` is an interactive component requiring keyboard input; therefore it should be used in a terminal session capable of reading input. For scripts, CI, or environments without a TTY, supply the choice via a command option, argument, or configuration instead of waiting for the user to navigate a selector.

## Keyboard experience

The selector uses JLine to read terminal input. Navigation, confirmation, and exit actions are mapped to specific operations such as `UP`, `DOWN`, `SELECT`, and `EXIT` in the component API.

In a typical terminal, users navigate with arrow keys, confirm selection with Enter, and exit with the exit key supported by the key map. Exact mappings can depend on the terminal and key map; test in the actual target environment and display usage instructions on screen.

If navigation keys do not work, verify that terminal/JLine is initialized properly, the session has a TTY, and input is not being consumed by another process before the component.

## When should you use SingleItemSelector?

| Scenario | Suitable? | Reason |
| --- | --- | --- |
| Choosing a deployment environment | Yes | User must pick exactly one environment. |
| Choosing a profile or configuration | Yes | Finite list, single unique selection. |
| Choosing multiple modules at once | No | Use `MultiItemSelector`. |
| Running automated commands in CI without a TTY | No | Should pass the value via an option or configuration. |
| List with thousands of items | Needs consideration | Filter or search before building the displayed list. |

Selectors fit manual interaction in a terminal. If you need a command that runs consistently both in a terminal and in scripts, design an option to bypass the interactive step:

```text
deploy choose --environment prod
```

When the option is omitted, the application can open the selector if running in an interactive terminal. When the option is provided, the command uses the supplied value directly without prompting the user.

## Testing SingleItemSelector

You should test each aspect independently:

1. The item list is created with the correct labels and business values.
2. Disabled items cannot be selected in the UI.
3. The default item is properly exposed when calling `setDefaultExpose(...)`.
4. Confirming returns the right item and `getItem()` returns the right value.
5. Cases where the user exits or produces no result are handled safely.
6. Long lists respect `setMaxItems(...)`.
7. Custom templates or renderers show item names and states accurately.
8. The command has a non-interactive path when run in CI or scripts.

For integration testing, use a test terminal/JLine test support to simulate keyboard actions and verify context results. In addition, test the command in a real terminal to catch differences in navigation keys, TTY, and rendering.

## Common mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Selector is not displayed | Terminal not injected or no suitable TTY. | Check `getTerminal()` and run in an interactive terminal. |
| `NullPointerException` when rendering template | `ResourceLoader` or `TemplateExecutor` not set. | Call `setResourceLoader(...)` and `setTemplateExecutor(...)`. |
| Received code instead of desired label | Command reads `getItem()` when it wanted `getName()`. | Pick the right field: `getName()` for label, `getItem()` for value. |
| `NoSuchElementException` when reading result | Calling `Optional.get()` without checking presence. | Use `map`, `orElse`, or `ifPresent`. |
| Item cannot be selected | Item was created with `enabled=false`. | Check enabled state before adding to list. |
| Default choice does not appear | Forgot `setDefaultExpose(...)` or passed an item not in the list. | Pass the exact item instance present in the selector list. |
| List takes up too much terminal space | Visible row count not limited. | Use `setMaxItems(...)` and pre-filter data before creating the selector. |
| Script/CI hangs waiting for input | Command always launches selector even without a terminal. | Provide an option/argument and only open the selector in interactive runs. |

## Pre-release command checklist

- [ ] Every item has a clear display label and a stable business value.
- [ ] Disabled and selected states are configured properly.
- [ ] Default item aligns with business safety policies.
- [ ] `ResourceLoader` and `TemplateExecutor` are configured.
- [ ] Results are read via `Optional` with empty-case handling.
- [ ] Long lists have a display limit or are pre-filtered.
- [ ] Real target terminals support key input and component rendering.
- [ ] Command has a non-interactive path for scripts/CI.
- [ ] Service still validates permissions and state before performing actions.

## Key takeaways

`SingleItemSelector` in Spring Shell 3.x displays a list for the user to choose exactly one item. `SelectorItem` separates the display label from the business value; `setDefaultExpose(...)` sets the default item; `setMaxItems(...)` limits the row count; `SingleItemSelectorContext` returns the result via `Optional`. When integrating into a command, retrieve terminal, resource loader, and template executor from `AbstractShellComponent`, and handle the no-result case. This component is meant for interactive terminals; commands used in scripts or CI should provide an option to pass the choice directly.

## References

- [Spring Shell 3.3.4 — Single Select](https://docs.spring.io/spring-shell/reference/3.3/components/ui/singleselect.html): official examples, template variables, and default selection.
- [Spring Shell 3.3.0 API — `SingleItemSelector`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/SingleItemSelector.html): constructor, `run`, and inherited methods.
- [Spring Shell 3.3.0 API — `SelectorItem`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/SelectorItem.html): creating items, labels, values, enabled and selected states.
- [Spring Shell 3.3.0 API — `SingleItemSelectorContext`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/SingleItemSelector.SingleItemSelectorContext.html): `getResultItem()`, `getValue()`, and context.
- [Spring Shell 3.3.0 API — `AbstractSelectorComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/AbstractSelectorComponent.html): `setDefaultExpose`, `setMaxItems`, and item mapper.
- [Spring Shell 3.3.0 API — `AbstractShellComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/AbstractShellComponent.html): accessing terminal, resource loader, and template executor.
- [Spring Shell 3.3.0 API — `AbstractComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/AbstractComponent.html): lifecycle, TTY, renderer, template, and pre/post-run handlers.
