# Combining Observer, Strategy, and Composite in UI Design

An interactive web interface often has to handle several concerns at once: updating when data changes, letting users choose how to sort or filter, and assembling many small components into a complete screen. If all behaviors are written directly inside the Controller or a monolithic View, the codebase quickly accumulates conditional branches, tight coupling, and becomes hard to test.

The three design patterns **Observer**, **Strategy**, and **Composite** solve three distinct problems yet collaborate cleanly within the same MVC application:

- **Observer** notifies interested components when state changes.
- **Strategy** allows swapping an algorithm or processing rule without rewriting coordination logic.
- **Composite** organizes UI components into a tree so a group of components and a single component can be handled through the same contract.

In MVC (Model–View–Controller), Observer commonly connects the Model with the View or presenter; Strategy can swap how data is filtered, sorted, or formatted; Composite typically organizes internal structure inside the View. These patterns complement MVC responsibilities rather than replacing the Model, View, or Controller.

## 1. The Problem to Solve

Consider a task management page. Users can:

- View the task list and current status.
- Mark a task as completed.
- Choose sorting by due date or priority.
- Filter by status.
- Expand a group to view subtasks.
- See the list section update after data changes.

If the Controller updates each label, row, and UI region directly, it must know the internal structure of the View. If the View queries the Model and decides business rules itself, MVC boundaries blur. If sorting algorithms are written as scattered `if/else` branches, adding a new sort option forces changes across multiple places.

We can break the problem into three questions:

1. When task state changes, how do the relevant UI regions receive updated information?
2. When the user changes sorting, how do we swap algorithms without complicating the Controller or View?
3. When a screen has multiple nested groups and components, how do we organize them under a unified structure?

Observer, Strategy, and Composite provide answers to each of those questions respectively.

## 2. Observer: Notifying When State Changes

### 2.1. Idea and roles

Observer is a behavioral pattern defining a one-to-many relationship between a notification publisher and objects subscribing to updates. When the publisher changes, it notifies observers so they can update their work.

Main roles:

| Role | Responsibility | Example in the task page |
|---|---|---|
| Subject / Publisher | Manages state or events and the subscriber list | `TaskModel` |
| Observer / Subscriber | Receives notifications and reacts to changes | `TaskListPresenter`, task counter |
| Subscription | Represents registration and unsubscription | Object returned from `subscribe()` |

Instead of letting the Model call a concrete View directly, the Model emits notifications through a common contract. A presenter can subscribe to receive state; multiple other UI regions can also subscribe if they need the same data.

### 2.2. Observer in MVC

In classic MVC, the View can observe the Model. When the Model changes, the View is notified and reads the new state to update presentation. In modern web applications, the same idea can be implemented via listeners, callbacks, event emitters, observable streams, or state management libraries.

General flow:

```mermaid
flowchart LR
    U[User] --> C[Controller]
    C --> M[Model]
    M -->|notify change| O[Observer / Presenter]
    O --> V[View]
    V --> B[Browser]
```

The Controller receives an action and asks the Model or application service to perform the change. The Model holds state and emits notifications after valid changes. The Observer receives the new state, prepares data for the View, and tells the View to update.

### 2.3. Observer example in Java

The snippet below illustrates a task Model emitting an immutable snapshot to observers. `Task` is a record so state is replaced with a new list, preventing subscribers from holding references to an object that could be silently mutated.

```java
public record Task(
    String id,
    String title,
    LocalDate dueDate,
    int priority,
    boolean completed
) {}

@FunctionalInterface
public interface Observer<T> {
    void update(T snapshot);
}

@FunctionalInterface
public interface Subscription {
    void unsubscribe();
}

public final class TaskModel {
    private final Set<Observer<List<Task>>> observers =
        new CopyOnWriteArraySet<>();

    private List<Task> tasks = List.of();

    public TaskModel(List<Task> initialTasks) {
        this.tasks = List.copyOf(initialTasks);
    }

    public synchronized List<Task> snapshot() {
        return List.copyOf(tasks);
    }

    public Subscription subscribe(Observer<List<Task>> observer) {
        observers.add(observer);
        observer.update(snapshot());
        return () -> observers.remove(observer);
    }

    public void complete(String taskId) {
        List<Task> updated;
        synchronized (this) {
            boolean exists = tasks.stream()
                .anyMatch(task -> task.id().equals(taskId));
            if (!exists) {
                throw new NoSuchElementException("Task not found");
            }

            tasks = tasks.stream()
                .map(task -> task.id().equals(taskId)
                    ? new Task(task.id(), task.title(), task.dueDate(),
                        task.priority(), true)
                    : task)
                .toList();
            updated = List.copyOf(tasks);
        }

        // Send notifications after updating state and exiting the lock.
        for (Observer<List<Task>> observer : observers) {
            observer.update(updated);
        }
    }
}
```

This is an illustrative example of an in-memory Observer mechanism. Real applications must add subscriber error handling, logging, and execution synchronization suited to the runtime environment. The example uses `CopyOnWriteArraySet` so subscribing or unsubscribing does not break an active notification loop; this structure fits when reads/deliveries outnumber subscription changes.

A presenter can subscribe to the Model:

```java
public final class TaskListPresenter implements Observer<List<Task>> {
    private final TaskListView view;
    private List<Task> latestTasks = List.of();

    public TaskListPresenter(TaskListView view) {
        this.view = view;
    }

    @Override
    public void update(List<Task> snapshot) {
        latestTasks = snapshot;
        render();
    }

    private void render() {
        List<TaskRowViewModel> rows = latestTasks.stream()
            .map(task -> new TaskRowViewModel(
                task.id(), task.title(), task.completed()
            ))
            .toList();
        view.showTasks(rows);
    }
}
```

`TaskListPresenter` only receives the snapshot and converts it into a View Model. It does not need to know which database table stores the data, and the Model does not need to know which template renders the View.

The screen-owning object retains the subscription handle and unsubscribes when the presenter is no longer used:

```java
Subscription subscription = taskModel.subscribe(taskListPresenter);

// When closing the screen or disposing the presenter:
subscription.unsubscribe();
```

### 2.4. Should Observer emit events or snapshots?

Two common notification styles exist:

- **Event notification:** e.g., `TaskCompleted(taskId)`. Subscribers know what just happened and can query needed data themselves.
- **Snapshot notification:** sends current state, e.g., the updated task list. Subscribers can render directly from the received data.

Events are compact and useful when multiple subscribers need to react differently. Snapshots are convenient for Views because they already hold the data needed to rebuild presentation state. A system can combine both, but must define clearly whether an event communicates something that happened or a command requesting an action.

### 2.5. Notes when using Observer

- Unsubscribe when the View or presenter is no longer active to prevent retained references and memory leaks.
- Do not let observers directly mutate snapshots sent by the publisher; prefer immutable data or read-only copies.
- Avoid callbacks calling back into the Subject in a way that triggers notification loops.
- Do not let an error in one subscriber drop notifications for remaining subscribers; define an appropriate error-isolation policy.
- If updating browser UI, perform updates on the UI thread or through framework-managed state update mechanisms.
- Do not use an in-memory Observer as a substitute for durable event messaging across processes or services.

In traditional server-rendered web apps, each HTTP request usually creates a short lifecycle and returns HTML; an in-memory Observer is not strictly necessary. Observer is more valuable with long-lived interactive Views, asynchronous updates, multiple widgets tracking shared state, or SPA-style interfaces.

## 3. Strategy: Swapping Algorithms Without Changing Coordination Flow

### 3.1. Idea and roles

Strategy is a behavioral pattern that encapsulates a family of algorithms into separate objects sharing the same contract. The component using the algorithm works against the common interface and can receive a different Strategy when needed.

In the task management UI, users may choose to sort:

- By earliest due date.
- By highest priority.
- Alphabetically by title.

If all algorithms reside in one long method with conditional branches, each added option makes that method more complex. Strategy separates each sorting method into an independent class or function.

| Role | Responsibility | Example |
|---|---|---|
| Strategy | Algorithm contract | `TaskSortStrategy` |
| Concrete Strategy | A specific implementation | `SortByDueDate`, `SortByPriority` |
| Context | Uses the current Strategy | `TaskListPresenter` or query service |
| Selector / Registry | Picks a Strategy from allowed options | `TaskSortStrategies` |

### 3.2. Strategy example in Java

```java
public interface TaskSortStrategy {
    List<Task> sort(List<Task> tasks);
}

public final class SortByDueDate implements TaskSortStrategy {
    @Override
    public List<Task> sort(List<Task> tasks) {
        return tasks.stream()
            .sorted(Comparator.comparing(
                Task::dueDate,
                Comparator.nullsLast(Comparator.naturalOrder())
            ))
            .toList();
    }
}

public final class SortByPriority implements TaskSortStrategy {
    @Override
    public List<Task> sort(List<Task> tasks) {
        return tasks.stream()
            .sorted(Comparator.comparingInt(Task::priority).reversed())
            .toList();
    }
}
```

To integrate Strategy, `TaskListPresenter` from the previous example is extended as follows. Within the same project, this replaces the simple presenter in section 2.3:

```java
public final class TaskListPresenter implements Observer<List<Task>> {
    private final TaskListView view;
    private List<Task> latestTasks = List.of();
    private TaskSortStrategy sortStrategy = new SortByDueDate();

    public TaskListPresenter(TaskListView view) {
        this.view = view;
    }

    @Override
    public void update(List<Task> snapshot) {
        latestTasks = snapshot;
        render();
    }

    public void setSortStrategy(TaskSortStrategy strategy) {
        this.sortStrategy = Objects.requireNonNull(strategy);
        render();
    }

    private void render() {
        List<TaskRowViewModel> rows = sortStrategy.sort(latestTasks).stream()
            .map(task -> new TaskRowViewModel(
                task.id(), task.title(), task.completed()
            ))
            .toList();
        view.showTasks(rows);
    }
}
```

When the user picks another sorting method, the Presenter swaps the Strategy and rebuilds presentation data. When the Model emits a new snapshot, the Presenter uses the active Strategy to sort the new data. The update flow does not need to know the concrete algorithm.

### 3.3. Controller selecting Strategy via an allowlist

The Controller receives the user's choice and looks up a Strategy registered by the application:

```java
public final class TaskListController {
    private final TaskModel model;
    private final TaskListPresenter presenter;
    private final Map<String, TaskSortStrategy> strategies;

    public TaskListController(
            TaskModel model,
            TaskListPresenter presenter,
            Map<String, TaskSortStrategy> strategies) {
        this.model = model;
        this.presenter = presenter;
        this.strategies = Map.copyOf(strategies);
    }

    public void onSortChanged(String option) {
        TaskSortStrategy strategy = strategies.get(option);
        if (strategy == null) {
            throw new IllegalArgumentException("Invalid sort option");
        }
        presenter.setSortStrategy(strategy);
    }

    public void onCompleteClicked(String taskId) {
        model.complete(taskId);
    }
}
```

The application can configure the registry with keys such as `due-date` and `priority`. Never accept arbitrary class names from a request and instantiate them via reflection. The client may only choose from the set of capabilities permitted by the server or application.

### 3.4. What can Strategy be applied to in UIs?

Beyond sorting, Strategy can encapsulate:

- Filtering by status, due date, or assignee.
- Pagination or result grouping rules.
- Formatting rules by locale or content type.
- Determining layout suited to screen type.
- Content visibility policies by product context.

Not every `if/else` requires Strategy. If there are only two small branches that rarely change and contain no standalone algorithm, a direct conditional can be easier to read. Strategy pays off when there are multiple variants, variants change independently, require isolated testing, or must be selected at runtime.

An important point: a Strategy serving presentation, such as list ordering on screen, can live in the presenter or query layer. If the algorithm encodes a business rule, such as fee calculation or determining whether a transaction is eligible, it must be executed in the server-side business layer. Never treat a Strategy running in the browser as a security or authorization mechanism.

## 4. Composite: Organizing the UI as a Component Tree

### 4.1. Idea and roles

Composite is a structural pattern that lets objects be composed into tree structures and treats individual objects and groups of objects uniformly through a common contract.

In a UI, a page may consist of:

- `TaskPage` containing a header bar, toolbar, and list area.
- `TaskList` containing multiple `TaskRow` elements.
- A `TaskRow` containing a title, status badge, and action button.
- A task group containing subgroups or task rows.

Leaf components perform concrete work and contain no child components. Composite components manage a list of child components and delegate shared operations to them.

| Role | Responsibility | Example |
|---|---|---|
| Component | Common contract for every node in the tree | `UiComponent` |
| Leaf | Single component with no children | `TaskRowComponent`, `TextComponent` |
| Composite | Holds and manages child Components | `TaskListComponent`, `TaskPageComponent` |
| Client | Builds or uses the tree via the shared contract | View assembler or page renderer |

### 4.2. Composite example for an HTML View

The code below illustrates how a leaf component and a composite container both implement `UiComponent`:

```java
public interface UiComponent {
    String render();
}

public final class TextComponent implements UiComponent {
    private final String text;

    public TextComponent(String text) {
        this.text = text;
    }

    @Override
    public String render() {
        return Html.escape(text);
    }
}

public final class CompositeComponent implements UiComponent {
    private static final Set<String> ALLOWED_TAGS =
        Set.of("main", "div", "ul", "section");

    private final String tag;
    private final List<UiComponent> children = new ArrayList<>();

    public CompositeComponent(String tag) {
        if (!ALLOWED_TAGS.contains(tag)) {
            throw new IllegalArgumentException("Unsupported HTML tag");
        }
        this.tag = tag;
    }

    public void add(UiComponent child) {
        children.add(Objects.requireNonNull(child));
    }

    public void remove(UiComponent child) {
        children.remove(child);
    }

    @Override
    public String render() {
        String body = children.stream()
            .map(UiComponent::render)
            .collect(Collectors.joining());
        return "<" + tag + ">" + body + "</" + tag + ">";
    }
}
```

`TextComponent` is a Leaf. `CompositeComponent` is a Composite because it holds other `UiComponent` instances and calls the same `render()` method on each child. A page can be assembled by nesting Composites:

```java
CompositeComponent taskList = new CompositeComponent("ul");
taskList.add(new TaskRowComponent("T-01", "Design API", false));
taskList.add(new TaskRowComponent("T-02", "Write tests", true));

CompositeComponent toolbar = new CompositeComponent("div");
toolbar.add(new TextComponent("Task list"));
toolbar.add(new SortControlComponent("due-date"));

CompositeComponent page = new CompositeComponent("main");
page.add(toolbar);
page.add(taskList);

String html = page.render();
```

`TaskRowComponent` and `SortControlComponent` are specialized leaf components whose implementations are omitted. The example also assumes `tag` is chosen from a fixed application-controlled tag allowlist; never pass arbitrary HTML tags from user input into the constructor. All dynamic values must be contextually escaped before insertion into HTML.

### 4.3. Why Composite fits Views

The View can render the entire page by calling `page.render()` on the root node. The root node does not need to know how many rows, groups, or nested components exist beneath it. When adding a notification area or task subgroup, the View assembler simply adds another component to the tree.

Composite supports:

- Reusing components across multiple pages.
- Breaking large UIs into small parts with clear responsibilities.
- Organizing nested structures such as menus, tables, directory trees, or form groups.
- Traversing, rendering, or applying shared operations across the entire tree.
- Testing components in isolation and testing tree assembly at the page level.

Not every View needs a custom-built Composite framework. Modern UI frameworks already provide a component tree. In those cases, you are already using Composite through the framework's nested component mechanism and do not need to build another framework layer.

## 5. Combining the Three Patterns in One MVC Flow

The three patterns can collaborate in the task management page as follows:

1. The user selects “Sort by priority” in the toolbar.
2. The View emits an interaction event to the Controller.
3. The Controller looks up the `SortByPriority` Strategy in the registry and tells the Presenter to switch Strategy.
4. The Presenter sorts the current snapshot using the new Strategy and sends the View Model to the View.
5. The View updates the Composite tree to display the list in the new order.
6. The user marks a task completed. The Controller calls the Model or corresponding use case.
7. The Model updates state and emits a new snapshot via Observer.
8. The Presenter receives the snapshot, keeps applying the selected Strategy, and tells the View to re-render.
9. The Composite tree rebuilds or updates the affected components.

Sequence diagram:

```mermaid
sequenceDiagram
    actor User as User
    participant V as View / Composite Tree
    participant C as Controller
    participant P as Presenter / Observer
    participant S as Strategy
    participant M as Model
    User->>V: Select sort order
    V->>C: sortChanged("priority")
    C->>P: setStrategy(SortByPriority)
    P->>S: sort(current snapshot)
    S-->>P: Sorted list
    P->>V: New View Model
    V->>V: Update Composite Tree
    User->>V: Mark task completed
    V->>C: completeClicked(taskId)
    C->>M: complete(taskId)
    M-->>P: Observer receives new snapshot
    P->>S: sort(new snapshot)
    S-->>P: Sorted list
    P->>V: New View Model
    V->>V: Update Composite Tree
```

### 5.1. Responsibility split in the example

| MVC Component | Supporting Pattern | Responsibility |
|---|---|---|
| Model | Observer | Emits notifications after business state changes |
| Presenter or ViewModel adapter | Observer, Strategy | Tracks snapshots, applies sorting, and builds presentation data |
| Controller | Coordination, Strategy selection | Receives user actions and invokes appropriate operations |
| View | Composite | Assembles toolbar, list, data rows, and notifications into a UI tree |

An application may place the Presenter in the presentation layer or merge part of its responsibilities into a ViewModel depending on the framework. What matters is keeping the Model free of HTML or specific component dependencies, keeping business rules out of the View, and keeping the Controller from managing individual UI tree nodes.

### 5.2. Partial UI updates

When the Model emits a new snapshot, the View does not necessarily have to rebuild the entire page. The Presenter can compare before-and-after states to produce small updates or emit per-region view models. The Composite tree makes it easy to pinpoint the affected component subtree—for instance, replacing only the task list and counter while leaving the toolbar intact.

However, optimizing per-node updates should only be done when measurable benefits exist. Re-rendering a small region using framework mechanisms is usually simpler and less error-prone than building a custom diff algorithm. For large lists, consider virtualization or pagination.

## 6. Implementation Variants in Web Applications

### 6.1. Server-rendered MVC

In a server-rendered application, the Controller receives a request, calls an application service, and returns a View Model. The view engine renders templates and fragments into HTML. Nested template structures can express the Composite idea: a layout contains header, navigation, content, and footer; a concrete page contains forms, tables, and child components.

Each HTTP request is usually an independent processing cycle. There is rarely a need to maintain an in-memory Subject to notify all Views across requests. If data changes due to another request, the page can be reloaded or updated via polling, Server-Sent Events, or WebSocket as needed.

### 6.2. SPA or asynchronously updated UIs

In an SPA, Views live longer and typically subscribe to a state store or observable. Observer can be a store subscription; Strategy can be a sorting or filtering function chosen by user action; Composite is expressed by the framework's component tree.

When a component is no longer in use, the framework or application code must cancel subscriptions and release listeners. Otherwise, old components may keep receiving updates or remain retained in memory.

### 6.3. Event-driven UI

For highly interactive interfaces, an event bus can publish events such as `TaskCompleted`, `FilterChanged`, or `SelectionChanged`. An event bus reduces direct coupling between publishers and subscribers, yet routing every interaction through a global bus makes control flow hard to trace.

Use an event bus only when there are multiple independent subscribers or events need to cross multiple UI regions. With a single View and a single Controller, direct callbacks or interfaces can be easier to understand.

## 7. Choosing the Right Place for Each Pattern

The three patterns should not be mechanically forced into every layer:

| Need | Typically Suitable Location | What to Avoid |
|---|---|---|
| Multiple regions need to know Model changed | Model/store emits notifications; presenter or View subscribes | Model directly calling a concrete View |
| Multiple interchangeable sort/filter algorithms | Presenter, query service, or application service depending on semantics | Putting critical business rules in client-side JavaScript |
| UI has nested structure and shared components | View/component tree | Having the Controller create and manipulate individual UI nodes |
| Operation has one simple branch | Direct conditional in the appropriate place | Creating a Strategy just to swap one rarely changing line |
| View has only a few fixed parts | Standard template/layout | Building an unnecessary custom Composite framework |

If a sorting algorithm only changes presentation order, it belongs in the presentation or query layer. If an algorithm determines permissions, pricing, approval conditions, or business outcomes, it must live on the server in the application/domain layer and be re-verified when handling requests.

## 8. Issues to Control When Combining Them

### 8.1. Notification loops

An observer receiving an update and then mutating the Model again, causing the Model to re-emit notifications, can create loops or multiple renders. Clearly define who issues mutation commands and who only observes, and prevent View rendering from automatically firing state-mutation commands back.

### 8.2. Inconsistent state

If multiple subscribers receive events asynchronously, they may process them at different times. For UIs, decide whether subscribers receive events or snapshots, whether event ordering is required, and how to handle stale updates arriving late. Using state versions or versioned snapshots helps detect stale data.

### 8.3. Subscription lifecycle

A View or presenter must cancel subscriptions when removed from the component tree. For listeners registered around renders, avoid duplicate registration. Keep subscription handles so unsubscribing is explicit.

### 8.4. Unsafe or invalid Strategy

Allow selecting only registered Strategies. Validate input values, provide sensible defaults, and handle nonexistent options explicitly. Never use client-side sort selections as grounds for authorization or business decisions.

### 8.5. Overly deep or overly generic Composite

A component tree with too many wrapper layers makes tracing and rendering expensive. Composite should reflect meaningful UI structure. Shared components need clean APIs; avoid adding excessive boolean flags just to serve completely different screens.

### 8.6. Handling untrusted data in Views

Composite can assemble many dynamic pieces into HTML. All data supplied by users or external systems must be contextually escaped; never concatenate raw HTML strings arbitrarily. Components must also preserve accessibility rules, labels, and proper control relationships.

## 9. Testing the Three Patterns and Combined Flows

Each pattern can be tested independently, followed by testing how they collaborate:

| Scope | Cases to Verify |
|---|---|
| Observer / Model | Subscribers receive new snapshot after state changes; unsubscribing stops further notifications |
| Observer / Presenter | New snapshot transforms into View Model; error in one subscriber does not break the whole notification flow |
| Strategy | Each strategy produces the right order; switching strategy does not mutate source data |
| Strategy Registry | Valid keys select the right strategy; invalid keys are handled explicitly |
| Composite Leaf | Single component renders proper content and escapes dynamic data |
| Composite Tree | Parent component renders all children in the right order; adding or removing children updates the tree properly |
| MVC Integration | User changes sort order, Model emits snapshot, Presenter applies Strategy, and View updates the right component tree |

An integration test scenario might be:

1. Create a Model with three tasks having different due dates and priorities.
2. Register the Presenter as an observer.
3. Select the sort-by-priority Strategy.
4. Verify the View receives the list ordered by priority.
5. Mark a task completed via the Controller.
6. Verify the Observer receives the new snapshot and the View updates while keeping the selected Strategy.
7. Cancel the subscription, mutate the Model again, and verify the old Presenter receives no updates.

Component tests do not need to boot a database. Server integration tests must still verify use cases and repositories in their own scope if the update action persists real data.

## 10. Comprehensive Example and Reading the Code Flow

For the task page, a change can be traced in sequence:

```text
User
  -> View: selects sort / clicks complete
  -> Controller: receives action
  -> Strategy Registry: retrieves allowed algorithm (on sort change)
  -> Model or Use Case: mutates state (on completion)
  -> Observer: notifies new snapshot
  -> Presenter: applies Strategy and builds View Model
  -> Composite View: updates component tree
  -> Browser: displays result
```

When reading or reviewing code, check three points:

- **Who emits notifications?** The Model/store must emit after the change takes effect; do not emit success notifications before the operation is confirmed.
- **Who chooses the algorithm?** The Controller receives the choice, the registry supplies a valid Strategy, and the presenter or use case applies it in the right place.
- **Who owns the UI tree?** The View or component framework builds and manages Composite; the Controller only sends data and interaction-level commands.

If a single class manages subscriber lists, selects algorithms, generates HTML, and writes to the database, responsibilities are mixed. Split by real reasons to change, not merely by design pattern names.

## 11. Selection and Combination Checklist

Before applying all three patterns, ask yourself:

1. Do multiple components genuinely need to know about the same change? If yes, Observer can reduce direct coupling.
2. Do algorithms share the same goal yet need independent replacement? If yes, Strategy can group them behind one contract.
3. Does the UI have nested structure where groups and single items need uniform handling? If yes, Composite can clarify structure.
4. Is emitted state immutable or versioned so subscribers do not misread stale data?
5. Are subscriptions canceled according to component lifecycles?
6. Are Strategies chosen from an allowlist with safe defaults?
7. Does Composite control adding/removing children, escaping data, and accessibility?
8. Can each pattern be tested independently and the combined flow tested through observable behavior?
9. Is the complexity added by these patterns proportional to actual needs?

## Conclusion

Observer lets components react when the Model changes without tightly coupling to one another. Strategy separates interchangeable processing rules, such as sorting or filtering, into units sharing one contract. Composite organizes UI components into trees and lets groups of components be rendered uniformly with individual elements. When combined in MVC, the Controller coordinates interaction, the Model holds state and rules, the presenter transforms data, and the View manages the component tree. Choosing clean boundaries and managing the lifecycles of subscriptions, Strategies, and components makes interactive UIs easier to extend and test without overcomplicating the architecture.
