# Organizing MVC in Java Swing Applications

Java Swing is Java's desktop GUI toolkit. A Swing application typically consists of windows, panels, buttons, tables, lists, and listeners that receive events from users. As an application grows, if all UI operations, business rules, and data access reside in a single `JFrame` class, the codebase quickly becomes difficult to test and hard to change.

The Model–View–Controller (MVC) pattern helps organize a Swing application around three responsibilities: the Model holds state and business rules; the View presents state using Swing components; and the Controller receives actions and coordinates use cases. However, one particularity must be understood: Swing's component architecture is not a strict one-to-one classical MVC implementation. Swing uses an approach often called a *separable model architecture*, combining a component's data/state model with a UI delegate responsible for rendering and Look and Feel interaction.

Therefore, when applying MVC at the application level, we organize the feature's Model, View, and Controller while also leveraging Swing's built-in model interfaces such as `ListModel`, `TableModel`, `ButtonModel`, and `Document`. Understanding both architectural layers prevents confusing a `JTable` with a domain Model or treating `TableModel` as the place for all business rules.

## MVC at the Swing Application Level

A task management application can divide responsibilities as follows:

| Component | Responsibility | Examples in a Swing Application |
|---|---|---|
| Model | Domain state, invariants, and business behavior; may coordinate repositories/services | `Task`, `Project`, `TaskService`, `TaskRepository` |
| View | Layout and data presentation; provides interaction points | `TaskWindow`, `TaskPanel`, `JTable`, `JTextField`, `JButton` |
| Controller | Receives UI events, translates them into actions/use cases, updates presentation state | `TaskController`, `ActionListener`, `Action` |

The Controller should not decide on its own whether a task can be completed. It invokes a use case or Model behavior; the Model checks state and protects rules. The View should not query the database or mutate entities directly simply because a user clicked a button.

```mermaid
flowchart TD
    U[User] -->|Click / input| V[View: JFrame / JPanel]
    V -->|Action / Listener| C[Controller]
    C -->|Command / use case| S[Application Service]
    S --> M[Domain Model]
    S --> R[Repository]
    R --> DB[(Database)]
    M --> S
    S -->|Result / DTO| C
    C -->|Update View Model / Swing Model| V
    V -->|Repaint / render| U
```

This flow is a common organization style. Small applications may not need a separate Application Service class for every operation; what matters is that the View does not own domain rules and the Controller does not turn into the home for all business logic.

## Swing's Internal Component Architecture

Swing provides components such as `JButton`, `JList`, `JTable`, `JTree`, and `JTextField`. Many components separate data state or selection state from rendering. A component communicates with a model interface; the UI delegate handles painting and part of interaction handling according to the active Look and Feel.

### Separable Model Architecture

In Swing, a component typically has three related aspects:

- **Component:** The public API used by UI code, such as `JButton` or `JTable`.
- **Model:** An object/interface holding the state presented by the component or interaction state, such as `ButtonModel` or `TableModel`.
- **UI delegate:** A concrete UI class such as `ButtonUI` or `TableUI`, installed by the Look and Feel to paint the component and handle UI details.

A Swing model fires events when its state changes. The component/UI delegate receives these events to update its display. The UI delegate can be swapped when the Look and Feel changes without rewriting the application's domain Model.

This is why Swing should not be described as pure classical MVC where every component always has three strictly independent Model, View, and Controller objects. Swing has its own model-delegate design; at the application level, we can still organize a clear Controller and domain Model around those components.

### Several Important Swing Model Interfaces

| Component | Model Interface | Data/State Represented |
|---|---|---|
| `JButton`, `JToggleButton` | `ButtonModel` | armed, pressed, selected, enabled, and button state |
| `JList` | `ListModel<E>` and `ListSelectionModel` | List of items and current selection |
| `JTable` | `TableModel` and `ListSelectionModel` | Row/column data and row/column selection |
| `JTree` | `TreeModel` and `TreeSelectionModel` | Tree structure and selected nodes |
| `JTextField`, `JTextArea` | `Document` | Text content and content changes |
| `JSlider` | `BoundedRangeModel` | Value, min/max, and extent |
| `JComboBox` | `ComboBoxModel<E>` | Choices and currently selected item |

These models serve component state. They are not necessarily domain Models. For example, a `TableModel` can convert a list of `TaskSummary` items into cell values; it should not decide whether a user has permission to complete a task.

## Distinguishing Domain Model and Swing Model

This is the most important boundary when organizing MVC in Swing:

| Domain Model | Swing Model |
|---|---|
| Represents business concepts and rules | Supplies data/state to a component |
| Can exist independently of the desktop UI | Usually tied to component lifecycle and events |
| Examples: `Task`, `Money`, `TaskAssignmentPolicy` | Examples: `TableModel`, `ListModel`, `ButtonModel` |
| Should not depend on `JFrame`, `JTable`, or `ActionListener` | Can use `AbstractTableModel`, `DefaultListModel`, and Swing events |
| Verified with business unit tests | Verified for presentation data and model events |

A View Model or Swing adapter can convert a Domain Model into data suitable for the UI. For instance, `Task` stores `dueDate` and `assigneeId`; `TaskTableModel` presents a user-formatted date and the assignee's name in columns. If the UI switches from a `JTable` to a card list, the Domain Model does not need to change.

## Event Flow in a Swing Application

The user interacts with a component. Swing creates an event and dispatches it on the Event Dispatch Thread (EDT). A listener or Action provided by the Controller receives the action, invokes a use case, and updates the presentation model. When the Swing model fires data events, the component updates its display or requests a repaint.

```mermaid
sequenceDiagram
    actor User as User
    participant Button as JButton
    participant Controller
    participant Service as TaskService
    participant Domain as Task Model
    participant TableModel
    participant Table as JTable

    User->>Button: Click Complete
    Button->>Controller: ActionEvent on EDT
    Controller->>Service: complete(taskId, actorId)
    Service->>Domain: task.complete()
    Domain-->>Service: New state or business error
    Service-->>Controller: Use case result
    Controller->>TableModel: Update presentation data
    TableModel-->>Table: fireTableRowsUpdated(...)
    Table->>Table: Update cells and repaint
```

If the use case needs database or network access, the Controller should not block the EDT for a long time. Background work and Swing model updates must be separated across the right threads; this is covered in the Event Dispatch Thread and SwingWorker section below.

## Suggested Package Structure

For medium or large applications, you can organize by feature and split responsibilities inside:

```text
src/main/java/
  com/example/tasks/
    domain/
      Task.java
      TaskStatus.java
      TaskRuleViolation.java
      TaskRepository.java
    application/
      CompleteTaskUseCase.java
      ListTasksQuery.java
      TaskService.java
      TaskSummary.java
    infrastructure/
      JdbcTaskRepository.java
    ui/
      TaskWindow.java
      TaskPanel.java
      TaskController.java
      TaskTableModel.java
      TaskActions.java
```

This is a reference structure. Small applications can use fewer packages; large applications can split by features such as `tasks`, `projects`, and `reports`. There is no need to create an interface for every class unless there is a clear dependency boundary or replacement need.

## Small MVC Example: Counter

A counter helps clearly illustrate the flow between Model, View, and Controller without being distracted by database details.

### Model Holding State

```java
import java.beans.PropertyChangeListener;
import java.beans.PropertyChangeSupport;

public final class CounterModel {
    private final PropertyChangeSupport changes =
            new PropertyChangeSupport(this);
    private int value;

    public int value() {
        return value;
    }

    public void increment() {
        int oldValue = value;
        value++;
        changes.firePropertyChange("value", oldValue, value);
    }

    public void addPropertyChangeListener(PropertyChangeListener listener) {
        changes.addPropertyChangeListener(listener);
    }
}
```

`CounterModel` holds state and fires a property change when the value changes. In this small example, the increment action is called from a listener running on the EDT, so the event is fired synchronously on the EDT. In real applications, domain entities do not have to depend on `PropertyChangeSupport`; an application service can return a DTO or publish application events, and the Controller can then update the Swing model.

### View Only Presenting and Providing Components

```java
import java.awt.FlowLayout;
import javax.swing.JButton;
import javax.swing.JLabel;
import javax.swing.JPanel;

public final class CounterView extends JPanel {
    private final JLabel valueLabel = new JLabel("0");
    private final JButton incrementButton = new JButton("Increment");

    public CounterView() {
        super(new FlowLayout());
        add(valueLabel);
        add(incrementButton);
    }

    public JButton incrementButton() {
        return incrementButton;
    }

    public void showValue(int value) {
        valueLabel.setText(Integer.toString(value));
    }
}
```

The View does not increment the counter and does not enforce rules. It simply provides the button for the Controller to register an action and a method to display the value.

### Controller Receiving Actions and Updating View

```java
import java.awt.event.ActionEvent;
import java.awt.event.ActionListener;
import java.beans.PropertyChangeEvent;
import java.beans.PropertyChangeListener;

public final class CounterController
        implements ActionListener, PropertyChangeListener {

    private final CounterModel model;
    private final CounterView view;

    public CounterController(CounterModel model, CounterView view) {
        this.model = model;
        this.view = view;
        view.incrementButton().addActionListener(this);
        model.addPropertyChangeListener(this);
        view.showValue(model.value());
    }

    @Override
    public void actionPerformed(ActionEvent event) {
        model.increment();
    }

    @Override
    public void propertyChange(PropertyChangeEvent event) {
        if ("value".equals(event.getPropertyName())) {
            view.showValue((Integer) event.getNewValue());
        }
    }
}
```

The Controller connects the View with the Model. It does not hold the count state; when the Model fires an event, the Controller updates the label. In larger applications, manage listener lifecycles and unregister listeners when a View closes if the Model outlives the View, avoiding unnecessary retained references.

### Initializing the UI on the EDT

```java
import javax.swing.JFrame;
import javax.swing.SwingUtilities;

public final class CounterApplication {
    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> {
            CounterModel model = new CounterModel();
            CounterView view = new CounterView();
            new CounterController(model, view);

            JFrame frame = new JFrame("MVC Counter");
            frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
            frame.setContentPane(view);
            frame.pack();
            frame.setLocationRelativeTo(null);
            frame.setVisible(true);
        });
    }
}
```

`SwingUtilities.invokeLater` schedules component creation and display on the EDT. In Swing, most operations that create/update components and component-bound models must occur on the EDT. This rule must be maintained throughout the entire application.

## Controller in Swing: Listener or Action?

Swing provides many listeners such as `ActionListener`, `MouseListener`, `KeyListener`, `ListSelectionListener`, `DocumentListener`, and `TableModelListener`. A Controller can implement listeners directly, or create `Action` objects to represent an action usable in multiple places.

### When to Use ActionListener?

`ActionListener` fits a simple action attached to a button or menu item. For example:

```java
saveButton.addActionListener(event -> controller.save());
```

A short lambda keeps event wiring in the View clear, but if logic inside the lambda begins to include business validation, data queries, or complex conditions, move the coordination into the Controller/use case.

### Using AbstractAction for Shared Actions

`Action` extends the listener concept by bundling an action with properties such as name, icon, enabled state, mnemonic, and accelerator. The same Action can be attached to a button, menu item, or toolbar.

```java
import java.awt.event.ActionEvent;
import javax.swing.Action;
import javax.swing.AbstractAction;

public final class SaveTaskAction extends AbstractAction {
    private final TaskController controller;

    public SaveTaskAction(TaskController controller) {
        super("Save");
        this.controller = controller;
        putValue(SHORT_DESCRIPTION, "Save the current task");
    }

    @Override
    public void actionPerformed(ActionEvent event) {
        controller.saveCurrentTask();
    }
}
```

Then the same Action can be reused:

```java
Action saveAction = new SaveTaskAction(controller);
JButton saveButton = new JButton(saveAction);
JMenuItem saveMenuItem = new JMenuItem(saveAction);
```

When `saveAction.setEnabled(false)` is called, components using that Action can reflect the disabled state. This is useful for keeping menus, toolbars, and buttons synchronized. Do not place domain rules in `Action`; an Action is a UI interaction adapter, while the use case/Model must still check conditions.

### Using InputMap and ActionMap for Keyboard Shortcuts

For keyboard shortcuts, Swing generally recommends combining `InputMap` and `ActionMap` rather than writing a `KeyListener` for each component. This respects Swing focus conditions and key-binding mechanisms:

```java
KeyStroke shortcut = KeyStroke.getKeyStroke("control S");
rootPane.getInputMap(JComponent.WHEN_IN_FOCUSED_WINDOW)
        .put(shortcut, "save-task");
rootPane.getActionMap().put("save-task", saveAction);
```

The shortcut points to the same Action as the menu and button, so one action has a single coordination point. Choose the appropriate input condition such as `WHEN_FOCUSED`, `WHEN_ANCESTOR_OF_FOCUSED_COMPONENT`, or `WHEN_IN_FOCUSED_WINDOW` according to the desired scope.

## Using Swing Models to Display Data

For components with collection data, use model interfaces rather than adding data directly into components or subclassing components to hold domain state.

### JList and ListModel

`JList<E>` retrieves data from `ListModel<E>`. For a simple mutable list, `DefaultListModel<E>` can be used:

```java
DefaultListModel<String> listModel = new DefaultListModel<>();
listModel.addElement("Prepare documentation");
listModel.addElement("Review design");

JList<String> taskList = new JList<>(listModel);
```

When adding or removing items via `DefaultListModel`, the model fires events so `JList` updates. If data comes from a domain service, the Controller fetches a list of DTOs and updates the Swing model. Do not store ORM entities directly in `DefaultListModel` if the View only needs a few display fields.

### JTable and AbstractTableModel

`JTable` uses `TableModel` to get row count, column count, column names, and cell values. For business tables, a class extending `AbstractTableModel` is typically created to convert DTOs into row/column structure.

```java
public final class TaskTableModel extends AbstractTableModel {
    private final String[] columns = {"ID", "Title", "Status"};
    private List<TaskSummary> rows = List.of();

    public void setRows(List<TaskSummary> rows) {
        this.rows = List.copyOf(rows);
        fireTableDataChanged();
    }

    public TaskSummary rowAt(int modelRow) {
        return rows.get(modelRow);
    }

    @Override
    public int getRowCount() {
        return rows.size();
    }

    @Override
    public int getColumnCount() {
        return columns.length;
    }

    @Override
    public String getColumnName(int column) {
        return columns[column];
    }

    @Override
    public Object getValueAt(int rowIndex, int columnIndex) {
        TaskSummary task = rows.get(rowIndex);
        return switch (columnIndex) {
            case 0 -> task.id();
            case 1 -> task.title();
            case 2 -> task.statusLabel();
            default -> throw new IndexOutOfBoundsException(columnIndex);
        };
    }
}
```

`TaskSummary` is an immutable DTO intended for the screen, possibly a record containing `id`, `title`, and `statusLabel`. `setRows()` replaces the data snapshot and fires `fireTableDataChanged()` so JTable knows the content changed. For small updates, use `fireTableRowsInserted`, `fireTableRowsUpdated`, or `fireTableRowsDeleted` for more precise notifications.

Do not call `fireTableDataChanged()` for every cell if only one row changed; granular events help JTable and listeners update more efficiently. Methods that mutate Swing models must be called on the EDT.

### Selection Model Is Separate State

`JTable` has a data model and a selection model. Row/column data is not the same as the currently selected row. When handling a row action, the Controller must convert the view row index to the model row index if the table uses a sorter/filter:

```java
int viewRow = table.getSelectedRow();
if (viewRow >= 0) {
    int modelRow = table.convertRowIndexToModel(viewRow);
    TaskSummary selected = taskTableModel.rowAt(modelRow);
    controller.openTask(selected.id());
}
```

This snippet assumes `TaskTableModel` has a `rowAt(int)` method returning the DTO at the model index. Without converting the index when a `RowSorter` is present, the wrong task may be opened after the user sorts or filters the table.

## Keeping View Models Separate from Domain Models

A screen often needs formatted or aggregated data. For example, `TaskSummary` can hold a localized status name, the assignee's name, and a `canComplete` flag to decide whether to show an action. This data can be built by a query service or presenter/view-model assembler.

```java
public record TaskSummary(
        long id,
        String title,
        String statusLabel,
        String assigneeName,
        boolean canComplete) {
}
```

`canComplete` only helps the View present the right button state. When the user triggers the action, the use case must still check permissions and current state. Do not treat a flag in a View Model as a business guarantee, because it can become stale after data changes.

A table loading flow can be:

1. Controller calls `ListTasksQuery`.
2. Application service fetches data through the repository and creates `TaskSummary`.
3. Controller receives the list of DTOs.
4. Controller updates `TaskTableModel` on the EDT.
5. `JTable` receives events from the model and displays the data.

A View Model can be shared across multiple Views if the presentation contract is identical, but it should not be turned into a domain entity or persistent state store.

## Event Dispatch Thread and Safe UI Updates

Swing is not thread-safe in the sense of allowing any component to be called from any thread. Most component creation, reads/updates, and Swing model changes must happen on the Event Dispatch Thread (EDT). The EDT receives mouse/keyboard events, runs listeners, updates components, and handles repaints.

If a listener runs a database query or long API call on the EDT, the window becomes unresponsive because the EDT is blocked. Users may see the UI freeze, animations stop, or the operating system report the application as not responding.

### Using SwingWorker for Background Tasks

`SwingWorker<T, V>` helps run long work in the background and receive results on the EDT:

```java
new SwingWorker<List<TaskSummary>, Void>() {
    @Override
    protected List<TaskSummary> doInBackground() throws Exception {
        return listTasksQuery.handle(currentUserId);
    }

    @Override
    protected void done() {
        try {
            List<TaskSummary> tasks = get();
            taskTableModel.setRows(tasks);
            statusLabel.setText("Loaded " + tasks.size() + " tasks");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            showLoadError("Task was interrupted");
        } catch (ExecutionException ex) {
            showLoadError("Unable to load task list");
            logger.error("Failed to load list", ex.getCause());
        }
    }
}.execute();
```

This example assumes `listTasksQuery`, `currentUserId`, `taskTableModel`, `statusLabel`, `showLoadError`, and `logger` are provided. `doInBackground()` runs on a worker thread; `done()` is invoked on the EDT so Swing components/models can be updated there. Calling `get()` inside `done()` does not block for long because the task has already finished.

Do not call `get()` immediately after `execute()` on the EDT, as that blocks the UI until the task finishes. For tasks with progress, use `publish()` in `doInBackground()` and `process()` on the EDT to update progress. Support cancellation if users can close the window or switch screens before the task finishes.

### Thread Rules for Swing Models

- Create and update `JFrame`, `JPanel`, components, and Swing models on the EDT.
- Do not run queries or large file processing directly inside an `ActionListener`.
- Background workers can load data or perform I/O, then hand snapshots back to the EDT.
- Do not allow multiple threads to modify `DefaultTableModel` or `DefaultListModel` concurrently.
- If domain models are shared across threads, manage concurrency at the domain/application layer; the EDT does not automatically make domain models thread-safe.
- Avoid synchronously calling from the EDT to a worker and waiting while the worker calls back to the EDT, as this can cause a deadlock.

`SwingUtilities.isEventDispatchThread()` can be used in internal assertions or tests to detect wrong-thread updates. `SwingUtilities.invokeLater()` schedules a `Runnable` on the EDT; `invokeAndWait()` waits for the EDT to execute and must not be called from the EDT itself.

## Handling Validation and Errors in the View

The View can give immediate feedback on easily checked data such as required fields or numeric formats, but business-meaningful rules must still be verified in the Model/use case. For instance, a date field may parse as `LocalDate` yet still be invalid because the date is in the past or the project is closed.

One way to organize this:

- The View marks malformed fields and displays errors next to inputs.
- The Controller converts data into a command and invokes the use case.
- The application service/Model validates rules and returns coded errors.
- The Controller maps errors to UI messages.
- The View displays the message and retains user-entered data where appropriate.

Do not display stack traces or SQL details in `JOptionPane`. Technical errors should be logged with context; users receive understandable messages and safe recovery guidance. Business rejections should be presented by business reason rather than being generically labeled "system error."

## Testing Swing MVC Applications

Separating MVC makes it possible to test parts individually without opening a real window for every rule.

| Component | How to Test | Verification Example |
|---|---|---|
| Domain Model | Pure unit tests | A canceled task cannot be completed |
| Application Service | Unit tests with fake/mock repositories/ports | Use case calls the right repository and returns the result |
| Controller | Tests with fake Model/service and a View abstraction or lightweight real component | Triggering an action builds the right command and displays the result |
| Swing Model | Unit tests on the EDT when needed | `TableModel` returns correct rows/columns and fires events |
| View | Component/UI tests | Labels, button states, selections, and layout |
| Integration | Repository and end-to-end flow tests | Load data, update, and save through the database |

### Testing the Model Without Initializing Swing

Business rules should be tested with JUnit directly against entities/value objects/services. If testing `Task.complete()` requires creating a `JFrame`, `JButton`, or `JTable`, it is usually a sign that domain logic is mixed into the UI.

### Testing Swing on the EDT

When testing component interactions, create and manipulate components on the EDT. You can use:

```java
SwingUtilities.invokeAndWait(() -> {
    TaskTableModel model = new TaskTableModel();
    model.setRows(List.of(
            new TaskSummary(1, "Write documentation", "In Progress", "An", true)));

    assertEquals(1, model.getRowCount());
    assertEquals("Write documentation", model.getValueAt(0, 1));
});
```

This example assumes the `TaskSummary` record and `TaskTableModel` class are defined. In real tests, you can register a `TableModelListener` to verify the event type and changed row range. Do not call `invokeAndWait()` from the EDT, as it will cause an error or deadlock.

### Testing the Controller

The Controller should depend on a use case abstraction and a minimal View interface. Fake services can be supplied to verify:

- the action is called properly when triggered by the user;
- data is converted into the right command;
- a successful result updates the View/Swing model;
- a business error displays an appropriate message;
- a technical error does not hang the application or leak internal details;
- an invalid operation does not update the UI as if it had succeeded.

There is no need to mock every method of `JFrame` or test every getter. Verify observable behavior and keep tests independent of pixel layout unless performing visual UI testing.

### End-to-End Testing

For critical flows, AssertJ Swing or a suitable desktop UI automation tool can open windows, click, enter text, and verify results. E2E tests are more expensive than unit tests, so focus on main flows such as login, create, edit, complete, and search.

GUI tests can depend on display environment, screen size, Look and Feel, and timing. Keep most rules in unit tests; use GUI tests to verify components are genuinely wired together and user flows work.

## Common Mistakes When Applying MVC with Swing

- **Putting everything in JFrame:** the window paints, processes business logic, and accesses the database. Separate View, Controller, and use cases.
- **Letting the View mutate the Domain Model directly:** components become the place deciding rules. Route actions through the Controller/use case.
- **Confusing TableModel with Domain Model:** cell data is treated as the business source of truth. Use TableModel as a presentation adapter.
- **Controller containing all business logic:** listeners grow long and hard to test. Move rules into the Model or service.
- **Using static fields to share UI state:** multiple windows or tests interfere with one another. Manage dependencies and lifecycles explicitly.
- **Blocking the EDT with I/O:** the window stops responding. Use `SwingWorker` or an executor and marshal updates back to the EDT.
- **Updating Swing models from a background thread:** components may render errors or inconsistent state. Perform Swing-bound model changes on the EDT.
- **Using KeyListener for all shortcuts:** behavior depends on focus and is hard to share. Use `InputMap`, `ActionMap`, and `Action`.
- **Not converting view index to model index:** acting on the wrong row after sorting/filtering in a JTable. Use `convertRowIndexToModel()`.
- **Not unregistering listeners:** a long-lived Model retains references to closed Views. Manage listener registration/unregistration.
- **Trusting disabled button state:** UI state can be stale or altered. Use cases must re-check permissions and rules.
- **Testing everything through the GUI:** tests are slow and hard to diagnose. Prefer Model/service unit tests, adding component and E2E tests for essential flows.

## When to Use MVC, MVP, or MVVM in Swing?

MVC is an appropriate organization when the Controller can coordinate actions and the View can be updated through methods or Swing models. However, some applications have complex Views requiring higher independent testability:

- **MVP (Model–View–Presenter):** The View is typically a passive interface; the Presenter receives events and decides displayed content. Easy to test the Presenter with a fake View, fitting UIs with complex state and coordination logic.
- **MVVM (Model–View–ViewModel):** The ViewModel provides state and commands to the View. Swing lacks broad built-in data binding like some other UI frameworks, so property change listeners or a binding library are usually needed to connect state.
- **MVC:** The Controller receives events and coordinates Model/View; suitable for forms, windows, and features with relatively clear interaction flows.

Do not apply multiple patterns simultaneously to a single screen unnecessarily. Choose the structure that makes boundaries clear, reduces dependencies, and remains testable. You can use MVC across the application and a small presenter/view-model for a complex screen if the practical benefit is clear.

## Process for Building a Swing Screen with MVC

When adding a feature, follow this sequence:

1. **Describe the use case:** What action does the user want to perform, and what are the success/failure conditions?
2. **Identify the Model:** Which entities, value objects, policies, and application services are responsible?
3. **Design presentation data:** Which fields does the View Model/DTO need; avoid passing entire entities into components unnecessarily.
4. **Create the Swing View:** Lay out components and presentation methods; avoid repository access.
5. **Create Swing Models where appropriate:** `TableModel`, `ListModel`, `Document`, or corresponding default models.
6. **Wire the Controller:** Use listeners or Actions to translate interactions into commands/use cases.
7. **Determine threading:** I/O runs in the background; create and update components/Swing models on the EDT.
8. **Handle errors and states:** loading, empty, validation, business rejection, and technical errors.
9. **Test each boundary:** Model, service, Controller, Swing model, and critical UI flows.
10. **Manage lifecycle:** unregister listeners, cancel workers, and release resources when the window closes.

## Swing MVC Review Checklist

- Domain Model does not depend on Swing components or listeners.
- View primarily handles layout and presentation; does not query the database or hold business rules.
- Controller receives events and invokes use cases rather than executing all business logic directly.
- Swing models are used in their proper role of component data/state.
- Domain Model and `TableModel`/`ListModel` are clearly distinguished.
- Presentation data is passed via appropriate DTOs/View Models.
- Long-running I/O operations do not run on the EDT.
- Components and Swing models are updated on the EDT.
- JTable properly converts view/model row indices when a sorter is present.
- Listeners and workers have lifecycles and are canceled or removed when no longer needed.
- Business rules have unit tests independent of the GUI.
- Critical UI flows have component or end-to-end tests.

## Self-Assessment Questions

1. What responsibilities do Model, View, and Controller assume in a Swing application?
2. Why is Swing's component architecture often described as a separable model architecture rather than pure classical MVC?
3. How does `TableModel` differ from a Domain Model?
4. How do UI delegates relate to Look and Feel?
5. Why should the Controller call a use case instead of mutating entities and saving to the database itself?
6. When should you use `Action` instead of an isolated `ActionListener`?
7. Why must view row indices be converted to model row indices in a JTable with a sorter?
8. What is the Event Dispatch Thread responsible for, and why should it not be blocked with I/O?
9. How does `SwingWorker` split work between `doInBackground()` and `done()`?
10. Which parts should be tested with unit tests, component tests, and GUI end-to-end tests?

Organizing MVC in Java Swing requires looking at two levels: MVC for application features and the internal model-delegate architecture within Swing. The Domain Model holds rules; the Controller/Action coordinates events; the View presents through components; and Swing models such as `TableModel` or `ListModel` supply data to components. By keeping these boundaries clear, respecting the EDT, and testing each layer appropriately, desktop applications become easier to extend, less coupled to the UI, and easier to maintain.
