# Passive View and Supervising Controller in MVP

## 1. MVP and Where the Two Variants Fit

Model–View–Presenter (MVP) is a pattern for structuring interactive user interfaces. It separates display rendering from screen coordination logic by placing a Presenter between the View and the Model or application use cases.

In MVP, the three roles are typically understood as follows:

- **Model:** business data and behavior, usually accessed through Entities, Repositories, or Application Services. The Model does not need to know how the screen is displayed.
- **View:** the UI component that users see and interact with. The View receives data to present and raises events when users act.
- **Presenter:** receives events from the View, invokes use cases, decides display state, and updates the View through a defined contract.

A typical flow:

~~~mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Events| P[Presenter]
    P -->|Invoke use case| M[Model / Service]
    M -->|Result| P
    P -->|Presentation data| V
    V --> U
~~~

In practice, there are several ways to implement MVP. Two commonly discussed variants are **Passive View** and **Supervising Controller**. Both keep the Presenter as the central coordinator, but they differ in how much display logic is delegated to the View.

Here, the name *Supervising Controller* is the term commonly used in Martin Fowler's description. Some MVP literature calls the corresponding role *Supervising Presenter*. What matters is understanding the division of responsibilities, not a mandatory class name.

## 2. Passive View: A Passive View

Passive View pushes most presentation logic into the Presenter. The View mainly provides operations for the Presenter to read user input and update the UI; it does not decide business flows or complex responses on its own.

For example, with a create-book form, the View might:

- Display headings, labels, and field values.
- Collect user-entered text and raise a Save event.
- Display errors provided by the Presenter.
- Enable or disable the saving state.
- Display a success message.

The Presenter is responsible for validating input according to screen rules, calling the use case, transforming the result into display data, and instructing the View to update. The View does not call the Service directly or decide on its own that an ISBN already exists.

### View Contract

In Passive View, the Presenter works against an interface instead of directly accessing Swing, JavaFX, Android Views, or DOM elements.

~~~java
import java.util.Map;
import java.util.function.Consumer;

public record CreateBookInput(String title, String isbn) {}

public interface BookFormView {
    void setTitle(String title);
    void setSaving(boolean saving);
    void showErrors(Map<String, String> errors);
    void showSuccess(String message);
    void onSave(Consumer<CreateBookInput> handler);
}

public interface BookCreator {
    void create(CreateBookInput input);
}
~~~

`BookFormView` describes what the Presenter needs from the screen. It does not expose `JTextField`, `Button`, `Node`, or HTML elements. Consequently, the Presenter can be tested using a fake View without starting a UI toolkit.

`onSave` registers a callback so the View can notify the Presenter of user actions. The View gathers values from controls and passes them as `CreateBookInput`; collecting values is a UI communication responsibility, while validation and business decisions belong to the Presenter or use case.

### Presenter Coordinates All Feedback

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class BookFormPresenter {
    private final BookFormView view;
    private final BookCreator bookCreator;

    public BookFormPresenter(
            BookFormView view,
            BookCreator bookCreator) {
        this.view = view;
        this.bookCreator = bookCreator;
    }

    public void start() {
        view.setTitle("Create New Book");
        view.onSave(this::save);
    }

    private void save(CreateBookInput input) {
        Map<String, String> errors = validate(input);
        if (!errors.isEmpty()) {
            view.showErrors(errors);
            return;
        }

        view.setSaving(true);
        try {
            bookCreator.create(input);
            view.showErrors(Map.of());
            view.showSuccess("Book created successfully.");
        } catch (DuplicateIsbnException exception) {
            view.showErrors(Map.of(
                    "isbn", "This ISBN is already in use."));
        } finally {
            view.setSaving(false);
        }
    }

    private Map<String, String> validate(CreateBookInput input) {
        Map<String, String> errors = new LinkedHashMap<>();
        if (input.title() == null || input.title().isBlank()) {
            errors.put("title", "Title cannot be blank.");
        }
        if (input.isbn() == null || input.isbn().isBlank()) {
            errors.put("isbn", "ISBN cannot be blank.");
        }
        return errors;
    }
}
~~~

The example assumes `DuplicateIsbnException` is a business error thrown by the use case. The Presenter translates that error into a form message. In a real application, rules such as ISBN validity or uniqueness must still be enforced in the Model/Service; validation in the Presenter primarily serves early feedback and screen experience.

### View Implementation Only Handles UI Communication

A Swing View might implement the interface as follows:

~~~java
public final class SwingBookFormView implements BookFormView {
    private final JTextField titleField = new JTextField();
    private final JTextField isbnField = new JTextField();
    private final JButton saveButton = new JButton("Save");
    private final JLabel heading = new JLabel();
    private final JLabel status = new JLabel();
    private Consumer<CreateBookInput> saveHandler = input -> {};

    public SwingBookFormView() {
        saveButton.addActionListener(event -> saveHandler.accept(
                new CreateBookInput(
                        titleField.getText(),
                        isbnField.getText())));
    }

    @Override
    public void setTitle(String title) {
        heading.setText(title);
    }

    @Override
    public void setSaving(boolean saving) {
        saveButton.setEnabled(!saving);
        status.setText(saving ? "Saving..." : "");
    }

    @Override
    public void showErrors(Map<String, String> errors) {
        // Display errors by field name; do not decide rules here.
    }

    @Override
    public void showSuccess(String message) {
        status.setText(message);
    }

    @Override
    public void onSave(Consumer<CreateBookInput> handler) {
        this.saveHandler = handler;
    }
}
~~~

This is an illustrative snippet omitting layout configuration and detailed error rendering; Swing and `Map` imports would need to be added. The listener simply gathers field values and forwards the event to the Presenter. It does not call Services, check ISBNs, or decide on its own whether saving is allowed.

### Characteristics of Passive View

- The View contains almost no conditional presentation logic; the Presenter decides the data and state to display.
- The View contract typically has many small methods such as `showErrors`, `setSaving`, and `showSuccess`.
- The Presenter can be tested independently of the UI framework.
- The View implementation can be swapped from Swing to JavaFX or another technology with minimal impact on the Presenter.

In return, the Presenter can become long and have to call many View methods. A small UI change sometimes requires updating both the interface and the Presenter. If overused, the View contract will contain too many widget-level operations.

## 3. Supervising Controller: View Supports Simple Binding

Supervising Controller still uses a Presenter to coordinate behavior, but allows the View to perform some simple presentation work. For example:

- Binding a data property to a text field or label.
- Binding a list of data to a table/list control.
- Displaying an empty state when a collection has no items.
- Applying basic display formatting such as dates or labels.
- Synchronizing display properties with a simple presentation state.

The Presenter remains responsible for invoking use cases, deciding interaction flows, handling complex conditions, and updating the presentation state. The View does not decide business permissions, action validity, or how multiple use cases coordinate.

### Presentation State for the Screen

Suppose a book list screen has a heading, a list of results, and an empty state. Display data can be represented by a dedicated model for the screen:

~~~java
import java.util.List;
import java.util.UUID;

public record BookRow(UUID id, String title, String author) {}

public record BookListState(
        String heading,
        String query,
        List<BookRow> rows
) {
    public BookListState {
        rows = List.copyOf(rows);
    }

    public boolean isEmpty() {
        return rows.isEmpty();
    }
}
~~~

`BookListState` is presentation state, not a Domain Entity. It holds data in the shape the View needs for display. The `isEmpty()` method is a simple derivation from the collection; business decisions should not be placed in this object.

### Bindable View Contract

~~~java
import java.util.List;
import java.util.function.Consumer;

public interface BookListView {
    void bind(BookListState state);
    void onSearch(Consumer<String> handler);
    void onOpen(Consumer<java.util.UUID> handler);
}

public interface BookSearch {
    List<Book> search(String query);
}

public interface BookRowMapper {
    BookRow toRow(Book book);
}
~~~

The View receives state and uses the framework's binding mechanism to update controls. The Presenter registers handlers for search and open-detail events.

Example of how a JavaFX View binds state to controls:

~~~java
headingLabel.setText(state.heading());
queryField.setText(state.query());
tableView.setItems(FXCollections.observableArrayList(state.rows()));
emptyLabel.visibleProperty().bind(
        Bindings.isEmpty(tableView.getItems()));
~~~

The snippet illustrates simple data binding/mapping. In JavaFX, observable properties can enable two-way synchronization or automatic updates when state changes; the snippet above creates a new list, so it suits an initial bind. If continuous updates are needed, use observable state or call `bind` again when the Presenter emits new state.

### Presenter Handles Decisions and Updates State

~~~java
import java.util.List;
import java.util.UUID;

public final class BookListPresenter {
    private final BookListView view;
    private final BookSearch search;
    private final BookRowMapper mapper;

    public BookListPresenter(
            BookListView view,
            BookSearch search,
            BookRowMapper mapper) {
        this.view = view;
        this.search = search;
        this.mapper = mapper;
    }

    public void start() {
        view.onSearch(this::searchBooks);
        view.onOpen(this::openBook);
        searchBooks("");
    }

    private void searchBooks(String rawQuery) {
        String query = rawQuery == null ? "" : rawQuery.trim();
        List<BookRow> rows = search.search(query).stream()
                .map(mapper::toRow)
                .toList();

        view.bind(new BookListState(
                "Book List", query, rows));
    }

    private void openBook(UUID id) {
        // Coordinate open-detail use case or request navigation.
    }
}
~~~

The example assumes `BookRowMapper` converts the Domain Model into a `BookRow`. The Presenter normalizes the query, invokes the use case, and creates state for the screen. The View can bind the state to labels and tables while applying simple display rules such as hiding the "No results" label when the list is non-empty.

In this variant, the View takes on more presentation responsibility than in Passive View, without becoming a home for business rules. For instance, the View can bind `isEmpty` to show an empty state; it does not decide on its own which books a user has permission to view or whether they are allowed to delete a book.

## 4. Comparing Passive View and Supervising Controller

| Criterion | Passive View | Supervising Controller |
|---|---|---|
| Logic in View | Minimal; mainly receives display commands and forwards events | Has binding and simple presentation logic |
| Presenter role | Decides almost all display content and state | Coordinates use cases and complex decisions; supplies state for View binding |
| Data binding | Presenter typically updates View through interface | View can bind simple properties and collections |
| Presenter complexity | Can grow large from controlling every display detail | Can be lighter for screens with many data fields |
| View complexity | Little logic, but potentially many UI methods | More bindings and some presentation logic |
| Testing Presenter | Very convenient with a fake View | Still convenient; also checks state and decisions |
| Testing View | Mainly checks mapping commands to controls | Needs to test binding, formatting, and display states |
| Best suited for | Screens with complex interaction rules or requiring tight control | CRUD screens, forms, and lists with many simple bindings |

Neither variant is universally better. Passive View maximizes testability and logic control, but can create oversized Presenters and interfaces. Supervising Controller reduces boilerplate display-control code, but requires keeping the View strictly within presentation boundaries to prevent business logic from leaking into the UI.

## 5. Distinguishing Presentation Logic from Business Logic

This boundary determines whether a piece of logic belongs in the View or in the Presenter/Model.

| Task | Typically Appropriate Location |
|---|---|
| Setting text on a label, binding a collection to a table | View |
| Showing/hiding an empty state based on a collection | View in Supervising Controller; Presenter in Passive View |
| Normalizing search input before calling a use case | Presenter or application layer by convention |
| Checking whether an ISBN exists in the system | Service/Model |
| Deciding whether a user has permission to edit a book | Security/application policy |
| Coordinating saving data then navigating to a results screen | Presenter |
| Formatting dates according to locale | View or presentation formatter |
| Calculating amount payable according to business policy | Domain/Application Model |
| Translating domain status codes into screen-appropriate text | Presenter/mapper or presentation layer |

For example, converting `2026-11-19` to `19/11/2026` is presentation formatting. Determining whether a contract has expired is a business rule. Showing a "Cancel" button based on a `canCancel` flag is presentation; the server must still check permissions and state when receiving the cancel command.

## 6. How Does MVP Differ from MVC?

Both MVP and MVC separate data, UI, and coordination, but the relationships between components typically differ.

| Aspect | Server-side Web MVC | MVP |
|---|---|---|
| Coordinator | Controller receives HTTP requests and selects response/View | Presenter receives events from View and coordinates the screen |
| View relationship | Controller typically returns View logic and Model attributes; template renders response | View typically holds an interface contract that the Presenter calls directly |
| Lifecycle | Typically per HTTP request | Typically tied to a screen or interactive session |
| Communication | Request/response and model binding | Callbacks/events from View and View-update commands |
| Common technologies | Spring MVC, ASP.NET MVC, server-side templates | Desktop UI, mobile UI, SPAs, or interactive UI components |

These are typical differences, not absolute boundaries. A client-side web application can use MVP on the frontend; an MVC application can have a rich presentation layer and view models. The pattern name matters less than identifying who owns state, who handles events, and where rules reside.

A Presenter is not simply a renamed Controller. In MVP, the View typically calls the Presenter via events/callbacks and the Presenter updates the View via an interface. In traditional web MVC, the Controller processes a request and returns a response; the View does not usually hold a direct reference to the Controller after rendering.

## 7. Presenter and View Lifecycle

A Presenter is usually created when a screen opens and ends when the screen closes or is replaced. Lifecycles must be managed explicitly to avoid holding references to destroyed Views.

Some principles:

- Register event handlers when the screen is initialized or when the Presenter starts.
- Unregister listeners when the screen closes if the framework or event source holds long-lived references.
- Cancel or ignore asynchronous results if the View is no longer active.
- Do not update Swing/JavaFX UI from a background thread; dispatch results back to the UI thread using the framework's mechanism.
- Do not keep screen-specific state inside a shared singleton service.
- If the Presenter outlives the View, use `detach()` or lifecycle callbacks to clear references.

Example of a contract that can be added:

~~~java
public interface ScreenPresenter {
    void start();
    void stop();
}
~~~

`stop()` can cancel subscriptions, listeners, or pending tasks. It should not close shared dependencies that the Presenter does not own, such as a singleton application service.

## 8. Handling Asynchronous Tasks

A Presenter may invoke background use cases to search or load data. When the operation completes, results must be marshaled back to the UI thread before updating the View.

For example, in JavaFX, you can use `Task` or `Platform.runLater`; in Swing, use `SwingWorker` or `SwingUtilities.invokeLater`. Never call widget-mutating methods directly from an executor thread.

The Presenter must handle loading states, errors, and stale results. If the user enters multiple queries in rapid succession, the result of an earlier query may arrive after a newer query. A request sequence/token can be used to discard outdated results.

Do not let the View call multiple Services in parallel and decide on its own which result gets displayed; coordinating order and interaction state belongs to the Presenter or application layer.

## 9. Testing Passive View

Because the View is represented by a small interface, you can write a fake to record the commands the Presenter sends to it:

~~~java
import java.util.Map;
import java.util.function.Consumer;

final class FakeBookFormView implements BookFormView {
    String title;
    boolean saving;
    Map<String, String> errors = Map.of();
    String successMessage;
    Consumer<CreateBookInput> saveHandler;

    @Override
    public void setTitle(String title) { this.title = title; }

    @Override
    public void setSaving(boolean saving) { this.saving = saving; }

    @Override
    public void showErrors(Map<String, String> errors) {
        this.errors = Map.copyOf(errors);
    }

    @Override
    public void showSuccess(String message) {
        this.successMessage = message;
    }

    @Override
    public void onSave(Consumer<CreateBookInput> handler) {
        this.saveHandler = handler;
    }

    void submit(CreateBookInput input) {
        saveHandler.accept(input);
    }
}
~~~

A test can create `FakeBookFormView`, inject it into the Presenter along with a fake `BookCreator`, call `start()`, and then trigger `submit()`. Afterward, it verifies errors, saving state, success message, and whether the use case was called.

Example testing invalid data:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void blankTitleShowsErrorWithoutCallingUseCase() {
    FakeBookFormView view = new FakeBookFormView();
    BookCreator creator = mock(BookCreator.class);
    BookFormPresenter presenter = new BookFormPresenter(view, creator);
    presenter.start();

    view.submit(new CreateBookInput("  ", "9780132350884"));

    assertEquals(
            "Title cannot be blank.",
            view.errors.get("title"));
    verifyNoInteractions(creator);
}
~~~

The test requires JUnit and Mockito. It checks that the Presenter makes the right decision on invalid input without needing to spin up a real UI. Domain rules still require separate tests in the Service/Model.

## 10. Testing Supervising Controller

With Supervising Controller, there are two groups of behaviors to test:

1. **Presenter:** use cases are called properly, state is constructed accurately, and complex conditions and interaction flows are handled correctly.
2. **View binding:** state properties are mapped properly to controls, simple formatting is accurate, and empty/loading/error states render according to the data.

Presenter unit tests can inspect `BookListState` without starting the UI toolkit. View tests use the UI framework or component test utilities to verify binding. A small integration test verifies that events travel from the View to the Presenter and new state is reflected on screen.

Do not just test that the Presenter returns the right state and assume View binding works. A property name typo or broken binding expression can prevent the UI from updating even when the Presenter is completely right.

## 11. When to Choose Each Variant

**Choose Passive View when:**

- The screen has many interaction branches and complex display rules.
- You want maximum testability of the Presenter independent of the UI framework.
- The UI has multiple implementations or may change technologies.
- You need tight control over every state and message the View displays.

**Choose Supervising Controller when:**

- The screen mainly displays data and forms with simple bindings.
- The framework already provides good, testable data binding.
- You want to reduce repetitive setter calls in the Presenter.
- Business logic and coordination are still kept in the Presenter/Service.

Both approaches can be combined within the same application. A wizard screen can use Passive View because of its many steps and complex conditions; a list screen can use Supervising Controller because most of its work is binding data to tables and filters.

## 12. Common Mistakes

- **Letting the View call Services directly:** coordination flow becomes scattered and the Presenter is no longer the point of control.
- **Letting the Presenter access concrete widgets:** the Presenter becomes coupled to the framework and hard to test.
- **Putting business rules into the Presenter:** the same rules can be bypassed when the use case is invoked from an API or background job.
- **Putting too much logic into a Supervising Controller View:** the View gradually takes over behavior decisions from the Presenter.
- **Treating every data transformation as business logic:** date formatting or empty-state display can belong to the presentation layer.
- **Treating every transformation as presentation:** price calculation, access permissions, or state-transition conditions must be enforced in the business layer.
- **Creating one giant Presenter for the entire application:** Presenters should be scoped to a screen or related use case.
- **Failing to manage listeners and async tasks:** can retain old Views in memory or update closed UIs.
- **Testing the Presenter while ignoring bindings:** a Supervising View can display incorrectly even with valid state.
- **Mechanically using Passive View for every screen:** interfaces and Presenters can bloat unnecessarily.

## 13. Conclusion

Passive View and Supervising Controller are two ways to divide responsibilities in MVP. Passive View keeps the View truly passive, letting the Presenter decide and issue commands for almost every display change. Supervising Controller allows the View to handle simple binding and presentation, while the Presenter still owns the interaction flow, use cases, and complex decisions.

When choosing a variant, look at screen complexity, the UI framework's binding capabilities, and the desired level of independent testing. Whichever approach you choose, the View should not own business rules; the Presenter should not depend directly on widgets; and the Model/Service must still protect invariants and access permissions. Clear boundaries keep the UI easy to change, the Presenter easy to test, and application behavior consistent.
