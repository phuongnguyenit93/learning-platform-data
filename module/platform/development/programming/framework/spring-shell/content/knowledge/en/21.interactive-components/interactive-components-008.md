# MultiItemSelector for Multiple Selections

When a command needs the user to select multiple values from a list, asking them to type a comma-separated string is error-prone and hard to discover. Spring Shell 3.x provides `MultiItemSelector` to display an interactive list, allowing users to move through items, toggle multiple selections, and confirm the selected set.

`MultiItemSelector` is a terminal component in the `org.springframework.shell.component` package. It takes a `Terminal`, a list of items, a display name, and an optional comparator; after running, the component returns a `MultiItemSelectorContext` containing the selected items. This article covers creating items, running the selector in a command, reading typed results, handling cancellation, and edge cases.

## 1. When should you use MultiItemSelector?

Multi-item selection is useful when the user needs to choose a subset from an existing list, for example:

- Selecting multiple permissions to assign to an account.
- Selecting multiple modules to enable in a deployment.
- Selecting multiple files or tasks to enqueue.
- Selecting multiple environments or resource groups to apply an operation to.
- Selecting multiple configuration items for exporting a report.

If there is only one choice, `SingleItemSelector` is simpler. If the data has only a few values and the user already knows them, a list or enum option may suffice. `MultiItemSelector` fits when users need to explore the list directly in the terminal and pick multiple items interactively.

## 2. Data types of MultiItemSelector

Generic declaration of the component:

```java
MultiItemSelector<T, I>
```

Where:

- `T` is the business data type stored in each item, such as `String`, `Permission`, or `DeploymentTarget`.
- `I` is the display and interaction item type. This type must implement `Nameable`, `Matchable`, `Enableable`, `Selectable`, and `Itemable<T>`.
- `SelectorItem<T>` is a built-in implementation satisfying those interfaces and providing the `of(...)` factory method to create items.

Main parts:

| Component | Role |
|---|---|
| `Terminal` | Reads keyboard input and renders the UI |
| `List<I>` | List of items the user can browse |
| `name` | Title or name of the selector |
| `Comparator<I>` | Item sort order; `null` may be passed if no custom comparator is needed |
| `MultiItemSelectorContext<T,I>` | State and results after the component runs |

`MultiItemSelector` extends `AbstractSelectorComponent`, gaining shared capabilities such as setting resource loader, template executor, renderer, limiting displayed items, and pre/post-run handlers.

## 3. Creating a list of SelectorItem

`SelectorItem.of(name, item)` creates an item with a display name and a business value. Example list of permissions:

```java
import java.util.List;

import org.springframework.shell.component.support.SelectorItem;

List<SelectorItem<String>> permissions = List.of(
        SelectorItem.of("Read reports", "reports:read"),
        SelectorItem.of("Export reports", "reports:export"),
        SelectorItem.of("Manage users", "users:manage"),
        SelectorItem.of("Manage settings", "settings:manage")
);
```

The two values in each item serve different purposes:

- `name` is the human-readable label displayed in the list.
- `item` is the value returned to the command after the user selects it.

Use stable business codes for `item`, such as permission codes or IDs. Do not use the display label as an identifier if the label can change by language or product copy rules.

### Initial enabled and selected states

The second factory method accepts two extra flags:

```java
SelectorItem.of(name, item, enabled, selected)
```

| Parameter | Meaning |
|---|---|
| `enabled` | `true` if the user can toggle the item's selection state |
| `selected` | `true` if the item is marked selected as soon as the selector starts |

Example:

```java
List<SelectorItem<String>> permissions = List.of(
        SelectorItem.of("Read reports", "reports:read", true, true),
        SelectorItem.of("Export reports", "reports:export", true, false),
        SelectorItem.of("Manage users", "users:manage", false, false)
);
```

In this example, `Read reports` is pre-selected, `Export reports` is unselected and toggleable, and `Manage users` is disabled. The `selected` value is only the initial UI state; the service must still re-validate business rules when receiving the result.

## 4. Running MultiItemSelector in a command

A straightforward approach in Spring Shell 3.x is to create a command bean extending `AbstractShellComponent`. This base class provides `getTerminal()`, `getResourceLoader()`, and `getTemplateExecutor()` to initialize the component.

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.shell.component.MultiItemSelector;
import org.springframework.shell.component.MultiItemSelector.MultiItemSelectorContext;
import org.springframework.shell.component.support.SelectorItem;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class PermissionCommands extends AbstractShellComponent {

    @ShellMethod(key = "permission select", value = "Select multiple permissions")
    public String selectPermissions() {
        List<SelectorItem<String>> items = List.of(
                SelectorItem.of("Read reports", "reports:read"),
                SelectorItem.of("Export reports", "reports:export"),
                SelectorItem.of("Manage users", "users:manage"),
                SelectorItem.of("Manage settings", "settings:manage")
        );

        MultiItemSelector<String, SelectorItem<String>> selector =
                new MultiItemSelector<>(getTerminal(), items, "Choose permissions", null);
        selector.setResourceLoader(getResourceLoader());
        selector.setTemplateExecutor(getTemplateExecutor());

        MultiItemSelectorContext<String, SelectorItem<String>> context =
                selector.run(MultiItemSelectorContext.empty());

        if (!context.isResult()) {
            return "Permission selection was cancelled.";
        }

        List<String> selected = context.getResultItems().stream()
                .map(SelectorItem::getItem)
                .collect(Collectors.toList());

        if (selected.isEmpty()) {
            return "No permission selected.";
        }

        return "Selected permissions: " + String.join(", ", selected);
    }
}
```

The example uses `Collectors.toList()`; with Java 17 you can replace it with `.toList()` if preferred.

Key initialization steps:

1. Create the list of `SelectorItem`.
2. Initialize `MultiItemSelector` with the terminal, list, title, and comparator.
3. Attach Spring Shell's `ResourceLoader` and `TemplateExecutor` so the component loads the default template.
4. Call `run(MultiItemSelectorContext.empty())` to open the UI and receive the result context.
5. Check `isResult()` before reading and using the selections.

## 5. Interacting inside a multi-selection list

The selector displays items and their selection states. The user moves the cursor, toggles the state of the current item, and then confirms the selection set.

Common keyboard actions in the selector UI:

| Key | Action |
|---|---|
| Up/Down arrows | Move the cursor between items |
| Space | Toggle the selection state of the focused item |
| Enter | Confirm the selection set |
| Component exit key (usually Esc) | Leave the operation without confirming a result |

Key maps and how instructions are displayed may depend on the template, JLine, and terminal. Test on your application's target terminal and make key instructions visible to the user when the UI opens.

`enabled=false` prevents an item from being selected or deselected via normal interaction. This is useful when you want to show locked choices so users understand why they cannot be changed.

## 6. Reading results from MultiItemSelectorContext

After the component finishes, the context offers several ways to access data:

| Method | Data |
|---|---|
| `isResult()` | `true` if the context currently holds a confirmed result |
| `getResultItems()` | List of selected items, preserving type `I` |
| `getValues()` | List of `String` values mapped from the items |
| `getItems()` | Source list of items in the selector |
| `getItemStates()` | States of items in the selector |
| `getCursorRow()` | Current cursor row position |

When items hold business objects, prefer `getResultItems()` so type information is not lost:

```java
List<Permission> selectedPermissions = context.getResultItems().stream()
        .map(SelectorItem::getItem)
        .collect(Collectors.toList());
```

When items only hold strings and a quick list of values is needed, you can use:

```java
List<String> values = context.getValues();
```

Do not process results before checking `context.isResult()`. Cancelling the selector and confirming an empty list are two distinct scenarios:

- **Cancelled:** the user exited the interaction without confirming.
- **Confirmed but empty:** the user confirmed without selecting any item.

The application can handle these two scenarios differently, such as aborting the entire command in the first case and requiring at least one item in the second case.

## 7. Using business objects instead of only Strings

`MultiItemSelector` has generic type `T`, so items can hold domain objects instead of string codes. This avoids having to look up objects again after the user selects them.

Example model:

```java
public record DeploymentTarget(String id, String environment, String region) {
}
```

Creating selector items:

```java
List<SelectorItem<DeploymentTarget>> targets = deployments.stream()
        .map(target -> SelectorItem.of(
                target.environment() + " / " + target.region(), target))
        .collect(Collectors.toList());

MultiItemSelector<DeploymentTarget, SelectorItem<DeploymentTarget>> selector =
        new MultiItemSelector<>(getTerminal(), targets, "Choose deployment targets", null);
selector.setResourceLoader(getResourceLoader());
selector.setTemplateExecutor(getTemplateExecutor());

MultiItemSelectorContext<DeploymentTarget, SelectorItem<DeploymentTarget>> context =
        selector.run(MultiItemSelectorContext.empty());

if (context.isResult()) {
    List<DeploymentTarget> selectedTargets = context.getResultItems().stream()
            .map(SelectorItem::getItem)
            .collect(Collectors.toList());
}
```

The display label can include the environment name and region, while the returned value remains the full `DeploymentTarget` object. Do not put tokens, passwords, or secret data into labels because selector content is rendered on the terminal.

## 8. Sorting the list and limiting displayed items

The constructor accepts a `Comparator<I>` to sort items. You can pass `null` to use the component's default sorting behavior. If you want to sort by label case-insensitively:

```java
Comparator<SelectorItem<DeploymentTarget>> byName =
        Comparator.comparing(
                SelectorItem::getName,
                String.CASE_INSENSITIVE_ORDER);

MultiItemSelector<DeploymentTarget, SelectorItem<DeploymentTarget>> selector =
        new MultiItemSelector<>(getTerminal(), targets, "Choose targets", byName);
```

The selector inherits `setMaxItems(int)`, allowing you to limit the number of items displayed in the list area at once:

```java
selector.setMaxItems(8);
```

Note: `setMaxItems(8)` limits the number of items rendered in the list, not the total number of choices the user is allowed to select. If business rules allow at most three items, check the size of `getResultItems()` after confirmation and report an error if exceeded.

## 9. Validating results against business rules

The selector is responsible for collecting choices. The command or service must still validate results before performing side effects.

Example allowing at most three environments to be selected:

```java
if (!context.isResult()) {
    return "Selection cancelled.";
}

List<DeploymentTarget> selectedTargets = context.getResultItems().stream()
        .map(SelectorItem::getItem)
        .collect(Collectors.toList());

if (selectedTargets.isEmpty()) {
    return "Choose at least one deployment target.";
}

if (selectedTargets.size() > 3) {
    return "You can choose at most 3 targets.";
}

deploymentService.deploy(selectedTargets);
```

For sensitive operations, verify additionally:

- Does each item still exist at execution time?
- Does the user have permission on each item?
- Do the items belong to the same tenant or resource group?
- Does the selected set violate mutual exclusion or dependency rules?
- Has the resource state changed since the list was loaded?

Do not treat an item's appearance in the selector as proof that the user is authorized to act on that item. The list could be stale and permissions can change while the user is making selections.

## 10. Integrating with ComponentFlow

Spring Shell 3.x also includes `ComponentFlow` to compose multiple input components into a wizard. When a command needs both text input and multi-item selection, you can use the `withMultiItemSelector(...)` builder instead of running a standalone component manually.

Example flow configuration skeleton:

```java
import java.util.List;

import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.SelectItem;
import org.springframework.stereotype.Component;

@Component
public class PermissionWizard {

    private final ComponentFlow.Builder componentFlowBuilder;

    public PermissionWizard(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    public ComponentFlow.ComponentFlowResult run() {
        List<SelectItem> selectItems = List.of(
                SelectItem.of("Read reports", "reports:read"),
                SelectItem.of("Export reports", "reports:export"),
                SelectItem.of("Manage users", "users:manage")
        );

        ComponentFlow flow = componentFlowBuilder.clone()
                .reset()
                .withMultiItemSelector("permissions")
                    .name("Choose permissions")
                    .selectItems(selectItems)
                    .and()
                .build();

        return flow.run();
    }
}
```

`MultiItemSelectorSpec` in a flow lets you configure the `SelectItem` list, name, comparator, renderer, template, pre/post handlers, `resultMode`, `resultValues`, and visible item count. The result is stored in `ComponentFlowResult` under the component's ID if result storage is enabled.

With the default `storeResult(true)` setting, the flow saves the selector result into the context under the `permissions` ID. You can read the context after `run()` returns:

```java
Object selectedPermissions = result.getContext().get("permissions");
```

The actual data type depends on `resultMode` and `resultValues` configuration; check or cast the type before using it. If you need to work directly with `MultiItemSelectorContext` and strongly typed domain items, the standalone selector initialization shown in earlier sections is clearer.

Choosing which approach to use:

- Use `MultiItemSelector` directly when a command only needs a single multi-item selection screen.
- Use `ComponentFlow` when you need multiple input steps and branching between steps.

Do not mix the direct `MultiItemSelector` API with the `MultiItemSelectorSpec` builder. The two APIs serve related goals but have different initialization patterns and context types.

## 11. Terminal and limitations of interactive components

`MultiItemSelector` requires reading input from a terminal and rendering an interactive UI. Therefore, it fits an interactive shell with a TTY.

Do not invoke the selector in:

- Non-interactive commands running in CI or cron.
- Scripts that must execute completely without user input.
- Pipelines where stdin/stdout are redirected and no interactive terminal exists.
- Automated tests that spin up an application context without feeding keyboard input to the component.

For automation, supply choices via command options, configuration files, or structured input data. You can share the same service across both paths: the interactive command gathers the list via the selector, while the non-interactive command receives the ID list from an option/file and calls the service.

For example, two commands can both call `permissionService.assign(...)`:

- `permission select`: opens the selector for the user to choose.
- `permission assign --codes=reports:read,reports:export`: receives the code list from a script.

Thus, business logic does not depend on whether data was collected from an interactive UI or automation.

## 12. Testing MultiItemSelector

Separate data and business-rule tests from keyboard/terminal tests.

| Case | What to Verify |
|---|---|
| List with multiple items | All items display and can be navigated |
| Pre-selected items | Initial state is reflected accurately |
| Disabled items | User cannot toggle selection state |
| Selecting multiple items | `getResultItems()` contains the exact confirmed items |
| Confirming empty list | `isResult()` is true and result list is empty |
| Cancelling selector | Command does not call services with side effects |
| Long list | Scrolling/display limit works properly |
| Comparator | List displays in the expected order |
| Business objects | Result preserves objects and identifiers |
| No TTY | Command does not attempt to open selector in non-interactive mode |
| Revoked permission | Service rejects items no longer accessible |
| Exceeding selection limit | Validation rejects before executing business logic |

For interactive tests, use Spring Shell 3.x terminal test utilities to feed key sequences and inspect screen output/results. For service unit tests, pass a list of selected items directly to test limits, permissions, and business rules without opening a terminal.

## 13. Common mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| Selector does not appear | `ResourceLoader` or `TemplateExecutor` not provided | Attach both dependencies from `AbstractShellComponent` |
| Cannot read results | Only reading `getValues()` when original objects are needed | Use `getResultItems()` and `SelectorItem.getItem()` |
| User cancels but command still writes data | Not checking `context.isResult()` | Distinguish cancel from confirmed result before calling service |
| Empty list causes errors | Assuming items are always selected | Check `getResultItems().isEmpty()` |
| Locked items still show up | `enabled=false` only disables selection, does not hide items | Display a reason or filter out of the list if users should not see them |
| `setMaxItems(5)` still lets user pick more than five items | Confusing displayed item count with maximum allowed selections | Check result count yourself after confirmation |
| Unstable item order | Unordered input list or unclear comparator | Pre-sort data or pass a comparator |
| CI hangs running command | Component waits for TTY input | Use options/files for non-interactive mode |
| Wrong permissions still applied | Trusting that items in the selector are always valid | Check permissions and resource state in the service |
| UI hard to use on large lists | Loading too many items or overly long labels | Pre-filter, sort, bound display window, and use short labels |

## 14. Pre-use checklist for MultiItemSelector

- [ ] Confirmed this is a command requiring TTY interaction.
- [ ] Created `SelectorItem` instances with readable labels and stable business values.
- [ ] Explicitly specified which items are enabled and which are pre-selected.
- [ ] Passed the terminal, item list, selector name, and appropriate comparator.
- [ ] Attached `ResourceLoader` and `TemplateExecutor`.
- [ ] Called `run(MultiItemSelectorContext.empty())`.
- [ ] Checked `context.isResult()` before reading results.
- [ ] Used `getResultItems()` if typed business objects are needed.
- [ ] Distinguished cancellation from confirming an empty list.
- [ ] Did not confuse `setMaxItems()` with a maximum selection limit.
- [ ] Verified permissions and item state in the service.
- [ ] Provided a non-interactive path independent of the selector.
- [ ] Tested multi-selection, disabled items, cancellation, long lists, and no-TTY cases.

## References

1. [Spring Shell 3.3 – MultiItemSelector API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/MultiItemSelector.html) – constructors, generic types, and context of the multi-item selector.
2. [Spring Shell 3.3 – MultiItemSelectorContext API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/MultiItemSelector.MultiItemSelectorContext.html) – `getValues()` and creating an empty context.
3. [Spring Shell 3.3 – SelectorItem API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/SelectorItem.html) – creating items, enabled state, selected state, and underlying value.
4. [Spring Shell 3.3 – AbstractSelectorComponent API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/AbstractSelectorComponent.html) – selector context, item state, max displayed items, and default expose.
5. [Spring Shell 3.3 – AbstractComponent API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/AbstractComponent.html) – `run()`, terminal, renderer, resource loader, and template executor.
6. [Spring Shell 3.3 – AbstractShellComponent API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/AbstractShellComponent.html) – utilities for accessing terminal and templates inside command beans.
7. [Spring Shell 3.0.2 – Reference Documentation](https://docs.spring.io/spring-shell/docs/3.0.2/docs/index.html) – Multi Select section demonstrating creating items, running `MultiItemSelector`, and reading results.

`MultiItemSelector` helps commands gather multiple choices using a stateful terminal UI. Separate display labels from business values, read results through the context, handle cancellation distinctly, and always re-validate business rules before applying selections.
