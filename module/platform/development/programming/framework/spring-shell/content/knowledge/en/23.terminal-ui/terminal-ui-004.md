# `InputView`, `ListView`, and Data Selection

A command-line tool may need more than reading an option and returning a result. Users may want to type keywords to filter a list of customers, move through results with arrow keys, and select an item to inspect or process. Spring Shell's Terminal UI provides `InputView` and `ListView` to build this style of interaction.

`InputView` is a text input region with a cursor and editing keys. `ListView<T>` displays objects vertically, supporting navigation, checking, and opening the selected item. Both views emit events so the application can react to user input or selections. This article uses the Spring Shell 3.4.3 API in the `org.springframework.shell.component.view` and `org.springframework.shell.component.view.control` packages.

## Role of `InputView` and `ListView`

The two views serve distinct parts of an interactive screen:

| View | Role | Key Data |
| --- | --- | --- |
| `InputView` | Captures and edits a string within a bounded region | `getInputText()` and `InputViewTextChangeEvent` |
| `ListView<T>` | Displays items of type T and supports list navigation | Item list, active item, and selection/open events |

`InputView` extends `BoxView`, so you can configure a title, borders, and box presentation attributes. `ListView<T>` also extends `BoxView`, and includes a `CellFactory` to decide how each item is rendered.

These are low-level views. They handle rendering and receiving events; the application is responsible for filtering data, validating input, storing the selected item, and deciding when to close the screen. If you only need a single string prompt or a simple selector inside a wizard, higher-level components like `StringInput`, `SingleItemSelector`, and `ComponentFlow` usually require less code.

## Initializing `TerminalUI`

`TerminalUI` coordinates the terminal, event loop, keyboard, mouse, and view tree. In a Spring Shell 3.4.x application, inject the auto-configured `TerminalUIBuilder` instead of manually wiring every supporting service:

```java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.stereotype.Component;

@Component
public class CustomerBrowser {

    private final TerminalUIBuilder terminalUIBuilder;

    public CustomerBrowser(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void show() {
        TerminalUI ui = terminalUIBuilder.build();
        // Declare and attach views before calling ui.run().
    }
}
```

After creating the root view, configure and run the UI:

```java
ui.configure(rootView);
ui.setRoot(rootView, true);
ui.run();
```

- `configure(view)` attaches required integrations such as the event loop, theme resolver, and view service.
- `setRoot(view, true)` sets the root view and requests full-screen mode.
- `run()` starts the UI loop and blocks until an exit is requested.

If full-screen mode is not needed, pass `false` to `setRoot`. `TerminalUI.redraw()` requests a screen repaint via the event loop; avoid clearing the terminal and redrawing manually with ANSI codes inside callbacks.

## `InputView`: Capturing and Editing Text

Create an `InputView` using its no-argument constructor:

```java
import org.springframework.shell.component.view.control.InputView;

InputView input = new InputView();
input.setTitle("Find customer");
```

`InputView` renders text inside a `Rectangle` region and supports text editing operations. Default bindings:

| Key | Effect |
| --- | --- |
| `Left` | Moves the cursor left |
| `Right` | Moves the cursor right |
| `Backspace` | Deletes the character to the left of the cursor |
| `Delete` | Deletes the character to the right of the cursor |

To read the current content, use `getInputText()`:

```java
String currentText = input.getInputText();
```

This method returns the string known to the view at the time of the call. `InputView` does not automatically parse numbers, validate email formats, or persist data to services. Let the command or application service validate the content before using it.

### Observing Changes with `InputViewTextChangeEvent`

Whenever its content changes, `InputView` emits an `InputViewTextChangeEvent`. The event provides `args()` of type `InputViewTextChangeEventArgs`, containing:

- `oldText()`: text before the change.
- `newText()`: text after the change.

Register a listener via `TerminalUI`'s event loop:

```java
import org.springframework.shell.component.view.control.InputView;
import reactor.core.Disposable;

Disposable inputChanges = ui.getEventLoop()
        .viewEvents(InputView.InputViewTextChangeEvent.class, input)
        .subscribe(event -> {
            String previous = event.args().oldText();
            String current = event.args().newText();
            logger.debug("Input changed from '{}' to '{}'", previous, current);
        });

ui.getEventLoop().onDestroy(inputChanges);
```

The `input` argument in `viewEvents(..., input)` filters events to the exact view being observed. When a screen has multiple input fields, this filter prevents mistakenly handling events from another field. `onDestroy(disposable)` registers the subscription so the event loop disposes it automatically when the lifecycle ends.

Do not run synchronous database queries or network API calls on every keystroke. For searching large datasets, debounce/throttle events, limit result counts, or offload the search to an asynchronous task. When asynchronous results return, update the view through the event loop and request a redraw.

### `InputView` Has No Built-In Submit Button

`InputView`'s default bindings focus on cursor movement and character deletion. The view does not define a contract for saving results or completing a command. If you need a confirmation trigger, pair it with a `ButtonView` or register an appropriate key binding in the UI. When the user confirms, read `getInputText()`, validate the value, and proceed to the business logic step.

Do not treat a text-change event as a signal that the user has confirmed input. The user may continue editing after each event; only trigger business logic upon an explicit confirmation action.

## `ListView<T>`: Displaying Lists of Objects

`ListView<T>` displays a vertical list. The generic type `T` can be `String` or a domain object such as `Customer`, `Environment`, or `DeploymentTarget`.

Example string list:

```java
import java.util.List;

import org.springframework.shell.component.view.control.ListView;

ListView<String> list = new ListView<>();
list.setTitle("Deployment environments");
list.setItems(List.of("development", "staging", "production"));
```

Without a configured `CellFactory`, the default implementation renders each item using `toString()`. Therefore, domain objects should provide a short, clear, terminal-friendly `toString()`, and should not expose internal dumps or sensitive fields.

Example customer record:

```java
public record CustomerRow(String code, String name, String email) {

    @Override
    public String toString() {
        return code + " - " + name;
    }
}
```

Then:

```java
ListView<CustomerRow> customersView = new ListView<>();
customersView.setTitle("Customers");
customersView.setItems(customerRows);
```

### Updating the List When Input Changes

`setItems(...)` replaces the view's item list. Use this method when filtering by keyword, changing pages, or receiving new data:

```java
import java.util.List;
import java.util.Locale;

String query = filter.getInputText().strip();

List<CustomerRow> filtered = customerRows.stream()
        .filter(customer -> customer.name()
                .toLowerCase(Locale.ROOT)
                .contains(query.toLowerCase(Locale.ROOT)))
        .toList();

customersView.setItems(filtered);
ui.redraw();
```

If data is loaded from a service, pass only the subset of results needed for display into the view. For large datasets, avoid loading all records into a single `ListView`; paginate or pre-filter in the service layer to keep rendering and navigation responsive.

## Choosing How Item Selection State Is Rendered

The `ListView` constructor can accept `ListView.ItemStyle`. This enum controls the selection marker shown on each item:

| `ItemStyle` | Rendering | Suitable When |
| --- | --- | --- |
| `NOCHECK` | Plain item, no selection marker | Navigation lists or opening item details |
| `CHECKED` | Shows checked/unchecked state | Lists allowing multiple items to be marked |
| `RADIO` | Displays radio-style selection | Selecting one item from a group |

Example selecting an environment:

```java
ListView<String> environmentView = new ListView<>(
        ListView.ItemStyle.RADIO);
environmentView.setItems(List.of(
        "development", "staging", "production"));
```

Example list with checkboxes:

```java
ListView<String> featureView = new ListView<>(
        ListView.ItemStyle.CHECKED);
featureView.setItems(List.of(
        "authentication", "audit-log", "notifications"));
```

`CHECKED` controls how an item's checked state is displayed; `RADIO` represents single selection. If business logic needs to collect multiple checked items, clearly define the application state model and test how it stays synchronized with the Space key action. For cases that only require a wizard to pick one or more items and return a structured result, higher-level `SingleItemSelector` or `MultiItemSelector` components may be a better fit.

## Navigation Keys and Mouse Actions in `ListView`

`ListView` provides built-in `LINE_UP` and `LINE_DOWN` view commands to move the active row.

| Key/Action | Default Behavior |
| --- | --- |
| `Up` | Moves the active item up |
| `Down` | Moves the active item down |
| `Enter` | Requests opening the active item |
| `Space` | Toggles the checked state of the active item |
| Mouse wheel up/down | Moves selection up/down |
| Left mouse release on item | Selects/opens item according to view bindings |

Two key events:

- `ListViewSelectedItemChangedEvent`: the active item changed, typically when the user navigates with arrow keys.
- `ListViewOpenSelectedItemEvent`: the user requested to open the active item, typically via Enter or the corresponding mouse action.

These two events do not carry the same meaning. The item-changed event suits updating a preview pane; the open-item event suits confirming a selection or navigating to a details screen.

## Receiving the Item Selected by the User

`ListView` events carry `ListViewItemEventArgs<T>` in `args()`. This record exposes `item()`, returning the selected object.

Example customer-selection view:

```java
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.ListView;
import reactor.core.Disposable;

public Optional<CustomerRow> chooseCustomer(
        TerminalUIBuilder terminalUIBuilder,
        List<CustomerRow> customerRows) {

    TerminalUI ui = terminalUIBuilder.build();
    ListView<CustomerRow> list = new ListView<>(ListView.ItemStyle.RADIO);
    list.setTitle("Select customer - Enter to confirm");
    list.setItems(customerRows);

    ui.configure(list);
    ui.setRoot(list, true);

    AtomicReference<CustomerRow> selected = new AtomicReference<>();
    Disposable selection = ui.getEventLoop()
            .viewEvents(ListView.ListViewOpenSelectedItemEvent.class, list)
            .subscribe(event -> {
                CustomerRow item = (CustomerRow) event.args().item();
                selected.set(item);
                ui.getEventLoop().dispatch(ShellMessageBuilder.ofInterrupt());
            });

    ui.getEventLoop().onDestroy(selection);
    ui.run();

    return Optional.ofNullable(selected.get());
}
```

`ui.run()` blocks until the event loop receives an interrupt message. When the user opens an item, the callback stores the object in an `AtomicReference` and dispatches `ShellMessageBuilder.ofInterrupt()` to end the loop. The method then returns an `Optional` so the caller can distinguish between a chosen item and the user exiting without selecting.

In application code, handle `Optional.empty()` as a cancellation or exit. Do not invoke data-modifying services unless an item has been selected and confirmed.

## Distinguishing the Highlighted Item from the Confirmed Item

When the user presses Up or Down, `ListViewSelectedItemChangedEvent` signals that the active item changed. You can use that event to display a preview:

```java
import java.util.function.Consumer;
import reactor.core.Disposable;

Disposable preview = ui.getEventLoop()
        .viewEvents(ListView.ListViewSelectedItemChangedEvent.class, list)
        .subscribe(event -> {
            CustomerRow active = (CustomerRow) event.args().item();
            updatePreview.accept(active);
            ui.redraw();
        });

ui.getEventLoop().onDestroy(preview);
```

`ListViewOpenSelectedItemEvent` is the signal that the user requested to open or confirm the item. If the command performs an impactful action such as deletion, publishing, or configuration changes, add a separate confirmation step before calling the service. Moving the cursor or previewing data does not mean the user has approved the operation.

## Customizing Item Rendering with `CellFactory`

By default, `ListView` displays each item's `toString()`. When you need to present multiple fields, use `setCellFactory(...)` to create a custom `ListCell` for each item.

```java
import org.springframework.shell.component.view.control.ListView;
import org.springframework.shell.component.view.control.cell.AbstractListCell;

static class CustomerCell extends AbstractListCell<CustomerRow> {

    CustomerCell(CustomerRow item, ListView.ItemStyle itemStyle) {
        super(item, itemStyle);
    }

    @Override
    protected String getText() {
        CustomerRow customer = getItem();
        return customer.code() + " | " + customer.name();
    }
}
```

Register the cell factory:

```java
list.setCellFactory((view, item) ->
        new CustomerCell(item, view.getItemStyle()));
```

`AbstractListCell` already provides rendering for indicators and selection states; subclasses only need to customize the text if desired. Its constructor accepts `itemStyle` so the cell knows how to render the list's `NOCHECK`, `CHECKED`, or `RADIO` state.

If full drawing control is needed, you can override `draw(Screen)` and use Spring Shell's `Screen`, `Rectangle`, and writer to render content. Only draw manually when the UI genuinely needs a custom layout; default cells are easier to maintain and adapt better to themes.

## Combining `InputView` and `ListView` to Search and Select

A common pattern places a filter box above a list. As the user types, `InputViewTextChangeEvent` updates the items in `ListView`; when the user presses Enter on a result, the open-item event returns the corresponding object.

Example building the layout with `GridView`:

```java
import org.springframework.shell.component.view.control.GridView;
import org.springframework.shell.component.view.control.InputView;
import org.springframework.shell.component.view.control.ListView;

InputView filter = new InputView();
filter.setTitle("Search by code or name");

ListView<CustomerRow> results = new ListView<>(ListView.ItemStyle.RADIO);
results.setTitle("Results");
results.setItems(customerRows);

GridView root = new GridView();
root.setRowSize(3, -1);
root.addItem(filter, 0, 0, 1, 1, 0, 0);
root.addItem(results, 1, 0, 1, 1, 0, 0);

ui.configure(root);
ui.setRoot(root, true);
ui.setFocus(filter);
```

Subscribe to filter text changes:

```java
import java.util.List;
import java.util.Locale;

import reactor.core.Disposable;

Disposable filterChanges = ui.getEventLoop()
        .viewEvents(InputView.InputViewTextChangeEvent.class, filter)
        .subscribe(event -> {
            String query = event.args().newText()
                    .strip()
                    .toLowerCase(Locale.ROOT);

            List<CustomerRow> filtered = customerRows.stream()
                    .filter(customer -> customer.code()
                            .toLowerCase(Locale.ROOT).contains(query)
                            || customer.name()
                            .toLowerCase(Locale.ROOT).contains(query))
                    .toList();

            results.setItems(filtered);
            ui.redraw();
        });

ui.getEventLoop().onDestroy(filterChanges);
```

In screens with multiple views, manage focus explicitly. For example, you can use Tab to move focus from the input field to the list and Backtab to move back:

```java
import org.springframework.shell.component.view.event.KeyEvent;

import reactor.core.Disposable;

Disposable focusNavigation = ui.getEventLoop().keyEvents()
        .subscribe(event -> {
            if (event.getPlainKey() == KeyEvent.Key.Tab) {
                ui.setFocus(results);
            }
            else if (event.getPlainKey() == KeyEvent.Key.Backtab) {
                ui.setFocus(filter);
            }
        });

ui.getEventLoop().onDestroy(focusNavigation);
```

Then subscribe to the list's open-item event just like the customer selection example above. When filter results change, the list may become empty; handle that case with a "No results found" state or a dedicated status view. Never let the command assume an active item is always present.

`GridView` only arranges the views. It does not filter data or confirm selections automatically. Filtering, focus, events, and final results remain coordinated by the application.

## Event Loop and Subscription Lifecycle

`EventLoop` dispatches events during a component or UI lifecycle. Commonly used methods:

| Method | Purpose |
| --- | --- |
| `keyEvents()` | Stream of keyboard events |
| `mouseEvents()` | Stream of mouse events |
| `viewEvents(Class)` | Filters view events by type |
| `viewEvents(Class, View)` | Filters events by type and emitting view |
| `dispatch(Message)` | Dispatches a message into the event loop |
| `onDestroy(Disposable)` | Automatically disposes the subscription when the event loop ends |

A subscription that outlives its view can continue receiving events after the view is no longer in use. Register every `Disposable` with `onDestroy(...)` or actively dispose of it during cleanup. For callbacks executing asynchronous queries, ensure stale results cannot overwrite newer results if the user has already typed another keyword.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing `InputView` with `StringInput` | Expecting high-level component context and result | Use `getInputText()` and events; manage confirmation and validation yourself |
| Forgetting `ui.configure(view)` | View lacks event loop, theme, or view service | Configure the view before setting root and running UI |
| Forgetting `ui.setRoot(...)` | Terminal UI has no root view to draw | Set the root view before calling `run()` |
| Treating `getInputText()` as confirmed | Data may still be undergoing edits | Wait for an explicit confirmation action |
| Confusing `SelectedItemChangedEvent` with open-item event | Moving the cursor is treated as finalizing selection | Use changed event for preview, open event to confirm |
| Using `toString()` with too many fields | List rows become hard to read or leak data | Create a `CellFactory` and render only needed fields |
| Not filtering events by view | Callback handles events from another view by mistake | Use `viewEvents(Event.class, view)` |
| Forgetting redraw after updating the list | New content may not be repainted | Call `ui.redraw()` after state updates |
| Not managing focus | User types into the wrong view or cannot navigate | Use `ui.setFocus(view)` and focus-switching bindings |
| Not disposing subscriptions | Listeners stay alive after the UI closes | Register with `EventLoop.onDestroy(...)` |
| Loading too many items at once | Slow rendering and awkward navigation | Filter or paginate before calling `setItems(...)` |
| Treating `CHECKED` as persisted business data | UI state does not mean data has been committed | Sync with the application model and test the final outcome |

## Testing `InputView` and `ListView`

Testing should cover input behavior, navigation, and selected outcomes:

| Case | What to Verify |
| --- | --- |
| Text entry | `getInputText()` returns the current content |
| Mid-string editing | Left/Right/Backspace/Delete behave properly |
| Text change event | `oldText` and `newText` are accurate |
| Empty list | View does not error and UI shows an appropriate message |
| List navigation | Up/Down changes the active item |
| Opening an item | Enter emits `ListViewOpenSelectedItemEvent` with the right item |
| `NOCHECK` item style | No selection indicator is shown |
| `CHECKED` item style | Shows checked/unchecked state |
| `RADIO` item style | Shows single-selection indicator |
| Filtering data | `setItems(...)` receives the expected filtered list for the query |
| Cell factory | Content and selection state render properly |
| Focus | Tab/Backtab switches to the right view |
| Exiting UI | Interrupt ends `ui.run()` and subscriptions are disposed |
| Narrow terminal | Content does not break layout or obscure selection |

You can test filtering functions independently with regular unit tests. For keys, mouse input, focus, event loop, and rendering, use Spring Shell's terminal test support to simulate interaction. A unit test calling `setItems()` does not prove users can navigate and open the right item in a real terminal.

## Workflow for Building a Search-and-Select Screen

1. Identify the data to enter or filter and choose `InputView` for the search string.
2. Choose the item type for `ListView<T>`; provide a concise `toString()` or a custom `CellFactory`.
3. Pick `ItemStyle.NOCHECK`, `CHECKED`, or `RADIO` according to selection semantics.
4. Arrange the views using `GridView` or an appropriate container view.
5. Create `TerminalUI`, call `configure(...)`, `setRoot(...)`, and set initial focus.
6. Listen to `InputViewTextChangeEvent` to filter and update `ListView.setItems(...)`.
7. Use `ListViewSelectedItemChangedEvent` for preview and `ListViewOpenSelectedItemEvent` to confirm selection.
8. Manage focus, interrupts, and subscriptions within the event loop lifecycle.
9. Test empty lists, large datasets, narrow terminals, and exiting without selecting.

`InputView` and `ListView` form the foundation for terminal screens featuring search and data selection. By handling events according to their roles, managing focus, and saving results through the application model, users can filter lists and pick items with keyboard or mouse while commands retain clear control flow.

## References

- [Terminal UI – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/tui/index.html)
- [Views – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/tui/views/index.html)
- [InputView – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/tui/views/input.html)
- [ListView – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/tui/views/list.html)
- [InputView API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/InputView.html)
- [InputViewTextChangeEventArgs API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/InputView.InputViewTextChangeEventArgs.html)
- [ListView API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ListView.html)
- [ListView.ItemStyle API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ListView.ItemStyle.html)
- [ListViewOpenSelectedItemEvent API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ListView.ListViewOpenSelectedItemEvent.html)
- [ListViewSelectedItemChangedEvent API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ListView.ListViewSelectedItemChangedEvent.html)
- [GridView API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/GridView.html)
- [TerminalUI API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUI.html)
- [TerminalUIBuilder API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUIBuilder.html)
- [EventLoop API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.html)
- [ShellMessageBuilder API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/message/ShellMessageBuilder.html)
- [AbstractListCell API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/cell/AbstractListCell.html)
