# Applying MVC with JavaFX and the Boundaries of FXML

## 1. How Can JavaFX Be Organized with MVC?

JavaFX provides UI components such as `Stage`, `Scene`, `Node`, controls, and property binding mechanisms. FXML lets you describe the UI tree in XML; `FXMLLoader` reads that structure, creates the nodes, and connects them to a controller. These mechanisms can be organized according to Model–View–Controller (MVC) so that UI, interaction coordination, and business logic keep separate responsibilities.

In a library management application:

- **Model** represents data and business rules. In a layered application, the Controller typically calls an Application Service; the Service coordinates the Domain Model and Repository to execute the use case.
- **View** is the JavaFX node tree, layouts, controls, and styles. FXML usually describes the structural part of the View.
- **Controller** receives events from the View, reads input, invokes use cases, converts results into display state, and updates the View.

Typical interaction flow:

~~~mermaid
flowchart TD
    U[User] --> V[View: FXML and JavaFX Nodes]
    V -->|Action / input| C[JavaFX Controller]
    C -->|Command / use case| S[Application Service]
    S --> M[Domain Model and Repository]
    M --> S
    S -->|Result / meaningful error| C
    C -->|Update properties and controls| V
~~~

JavaFX does not enforce a single MVC architecture. `FXMLLoader` only assists with loading the View and wiring the controller; it does not create business boundaries by itself. MVC organization comes from how you design classes, dependencies, and data flow in the application.

## 2. What FXML Is and What It Is Not

FXML is an XML format describing an object graph, typically a JavaFX UI node tree. An FXML file can declare layouts, controls, properties, `fx:id` bindings, a controller, and event handlers.

FXML is suited for describing:

- `VBox`, `HBox`, `BorderPane`, `GridPane`, and other layout structures.
- TextField, Button, Label, TableView, Menu, and interactive controls.
- Properties such as spacing, padding, prompt text, text, and style classes.
- `fx:id` so the controller can access injected nodes.
- Event handlers such as `onAction="#handleSave"` to forward events to the controller.

FXML should not become the place for:

- Business rules such as pricing calculations, order approval, or permission checks.
- Database queries, HTTP client calls, or reading secrets.
- Orchestrating workflows across multiple use cases.
- Complex logic dependent on domain state.

FXML is the declarative part of the View. The Controller is the bridge between the View and use cases. The Model/Service protects business rules and state. Putting a piece of code in the controller or FXML does not automatically make it presentation logic; you must consider the responsibility that code performs.

## 3. Suggested Package Structure

A small structure can split by feature and layer:

~~~text
src/main/java/
  com/example/library/
    domain/
      Book.java
      Isbn.java
    application/
      CreateBookUseCase.java
      CreateBookCommand.java
      DuplicateIsbnException.java
    infrastructure/
      JpaBookRepository.java
    ui/
      BookFormController.java
      BookListController.java
      ViewLoader.java
src/main/resources/
  com/example/library/ui/
    book-form.fxml
    book-list.fxml
    book-form.css
~~~

This is an illustrative breakdown, not a mandatory directory structure. For larger applications, you can organize by features such as `books`, `members`, and `loans`, separating domain/application/ui/infrastructure within each feature as needed.

The key is that domain classes do not depend on `javafx.scene.*` or FXML; Controllers do not directly contain SQL; and FXML does not reference repositories or services to execute business logic directly.

## 4. Creating a View with FXML

Example `book-form.fxml` describing a create-book form:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<?import javafx.geometry.Insets?>
<?import javafx.scene.control.Button?>
<?import javafx.scene.control.Label?>
<?import javafx.scene.control.TextField?>
<?import javafx.scene.layout.VBox?>

<VBox xmlns:fx="http://javafx.com/fxml"
      fx:controller="com.example.library.ui.BookFormController"
      spacing="10">
    <padding>
        <Insets top="16" right="16" bottom="16" left="16" />
    </padding>
    <Label text="Create New Book" styleClass="page-title" />
    <TextField fx:id="titleField" promptText="Book title" />
    <Label fx:id="titleErrorLabel" styleClass="field-error" />
    <TextField fx:id="isbnField" promptText="ISBN" />
    <Label fx:id="isbnErrorLabel" styleClass="field-error" />
    <Button text="Save" onAction="#handleSave" />
    <Label fx:id="statusLabel" />
</VBox>
~~~

`fx:controller` specifies the controller class bound to the FXML file. Each `fx:id` corresponds to a matching field name in the controller. `onAction="#handleSave"` tells FXMLLoader to connect the Button's event to the handler method annotated with `@FXML`.

You do not need to put `fx:id` on every node. Only assign IDs to nodes that the controller or binding mechanism needs to access. Pure layout properties can stay in FXML to avoid forcing the controller to configure every UI detail manually.

## 5. Controller Receiving Events and Invoking Use Cases

A controller typically has two groups of dependencies:

- Dependencies injected by FXMLLoader, such as `TextField`, `Label`, and `Button` via `@FXML`.
- Application dependencies such as `CreateBookUseCase`, supplied through a constructor or factory.

Example use case contract:

~~~java
public record CreateBookCommand(String title, String isbn) {}

public interface CreateBookUseCase {
    void create(CreateBookCommand command);
}

public class DuplicateIsbnException extends RuntimeException {
    public DuplicateIsbnException() {
        super("ISBN already exists");
    }
}
~~~

Controller:

~~~java
package com.example.library.ui;

import com.example.library.application.CreateBookCommand;
import com.example.library.application.CreateBookUseCase;
import com.example.library.application.DuplicateIsbnException;
import javafx.fxml.FXML;
import javafx.scene.control.Label;
import javafx.scene.control.TextField;

public final class BookFormController {
    private final CreateBookUseCase createBook;

    @FXML
    private TextField titleField;

    @FXML
    private TextField isbnField;

    @FXML
    private Label titleErrorLabel;

    @FXML
    private Label isbnErrorLabel;

    @FXML
    private Label statusLabel;

    public BookFormController(CreateBookUseCase createBook) {
        this.createBook = createBook;
    }

    @FXML
    private void initialize() {
        titleErrorLabel.setText("");
        isbnErrorLabel.setText("");
        statusLabel.setText("");
    }

    @FXML
    private void handleSave() {
        clearErrors();

        String title = titleField.getText();
        String isbn = isbnField.getText();

        // Simple check for immediate feedback right on the form.
        if (title == null || title.isBlank()) {
            titleErrorLabel.setText("Please enter a title.");
            return;
        }
        if (isbn == null || isbn.isBlank()) {
            isbnErrorLabel.setText("Please enter an ISBN.");
            return;
        }

        try {
            createBook.create(new CreateBookCommand(title.trim(), isbn.trim()));
            statusLabel.setText("Book created successfully.");
        } catch (DuplicateIsbnException exception) {
            isbnErrorLabel.setText("This ISBN is already in use.");
        }
    }

    private void clearErrors() {
        titleErrorLabel.setText("");
        isbnErrorLabel.setText("");
        statusLabel.setText("");
    }
}
~~~

The snippet assumes the use case is implemented and throws `DuplicateIsbnException` when an ISBN collides. The Controller performs blank checks for fast feedback, but the use case and Domain Model must still enforce invariants because the same feature could be invoked from an API, import, or background job.

The Controller does not instantiate `CreateBookUseCase`, does not know which database is used, and does not execute SQL queries itself. It translates input into a command, calls the use case, and maps meaningful outcomes into display state.

## 6. FXMLLoader and When Controller Injection Happens

When loading FXML, FXMLLoader performs these main steps:

1. Reads the FXML file and constructs the nodes in the UI tree.
2. Instantiates the controller specified by `fx:controller`.
3. Injects nodes with `fx:id` into matching fields annotated with `@FXML`.
4. Calls the `initialize()` method after all `@FXML` fields have been injected.
5. Returns the root node for the application to attach to a Scene or container.

Because the constructor runs before `@FXML` fields are injected, do not access `titleField`, `statusLabel`, or other nodes in the constructor. Use the constructor to receive application dependencies; use `initialize()` to configure controls, bindings, and listeners that require injected nodes.

Example loading FXML:

~~~java
FXMLLoader loader = new FXMLLoader(
        getClass().getResource("/com/example/library/ui/book-form.fxml"));
Parent root = loader.load();
Scene scene = new Scene(root);
stage.setScene(scene);
stage.show();
~~~

If the file does not exist, `getResource(...)` may return `null` and loading will fail. Check the resource path and ensure the FXML is packaged on the classpath/module path.

## 7. Injecting Dependencies into Controllers via controllerFactory

By default, if FXML declares `fx:controller`, FXMLLoader needs a way to instantiate the controller; the default mechanism usually requires a no-argument constructor. When a controller requires constructor injection, supply a `controllerFactory`.

~~~java
FXMLLoader loader = new FXMLLoader(
        getClass().getResource("/com/example/library/ui/book-form.fxml"));

loader.setControllerFactory(controllerType -> {
    if (controllerType == BookFormController.class) {
        return new BookFormController(createBookUseCase);
    }
    throw new IllegalArgumentException(
            "Unregistered controller: " + controllerType.getName());
});

Parent root = loader.load();
~~~

`createBookUseCase` is constructed in the composition root or retrieved from the application's DI container. The factory decides which controller is created and which dependencies are supplied. With many screens, use an explicitly configured factory/DI container rather than scattered conditional branches.

If using Spring, Guice, or another container, `controllerFactory` can delegate bean creation to the container. Choose an appropriate scope: a controller bound to a screen should normally be a separate instance per load of that screen, avoiding singleton controllers that hold per-form state.

Do not simultaneously declare `fx:controller` in FXML and call `loader.setController(...)` for the same load. If you call `setController` manually, omit `fx:controller` from FXML; if you keep `fx:controller`, use `controllerFactory` to control instantiation.

## 8. Boundaries Between FXML and Controller

FXML and Controller both belong to the presentation layer, but have different roles:

| Responsibility | Appropriate Place |
|---|---|
| Declaring layouts, controls, labels, style classes | FXML |
| Declaring `fx:id` and wiring event handlers | FXML |
| Reading input from controls and converting to commands | Controller |
| Displaying field errors or loading state | Controller/View |
| Simple property binding and display formatting | FXML or Controller depending on complexity |
| Orchestrating use cases | Application Service invoked by Controller |
| Checking invariants and domain state transitions | Domain Model/Application layer |
| Querying databases or calling external services | Repositories/gateways in infrastructure |
| Authentication and authorization | Security/application policy at server-side boundary |

Do not place queries or business rules inside `onAction` in FXML. Event handlers should only point to controller methods whose names express the interaction, such as `handleSave`, `handleSearch`, or `handleCancel`.

The Controller should also not become a "God Controller." If a screen has complex operations, move business orchestration into dedicated use cases, extract mappers or presentation models, and keep the controller as a bridge.

## 9. Models Should Not Depend on JavaFX Properties

JavaFX provides `StringProperty`, `IntegerProperty`, `BooleanProperty`, `ObservableList`, and other observable types. They are useful for UI binding, but that does not mean every Domain Entity should use these types.

For example, you can keep the Domain Model in pure Java:

~~~java
public final class Book {
    private final BookId id;
    private String title;

    public Book(BookId id, String title) {
        this.id = id;
        this.title = title;
    }

    public BookId id() { return id; }
    public String title() { return title; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = newTitle.trim();
    }
}
~~~

At the presentation layer, you can create a View Model using JavaFX properties:

~~~java
import javafx.beans.property.SimpleStringProperty;
import javafx.beans.property.StringProperty;

public final class BookRowViewModel {
    private final StringProperty title = new SimpleStringProperty();

    public BookRowViewModel(String title) {
        this.title.set(title);
    }

    public StringProperty titleProperty() {
        return title; 
    }
}
~~~

The Controller or a mapper converts the Domain Model into the View Model. This separation keeps the Domain Model independent of JavaFX, easy to test, and reusable in a REST API or batch job. For small applications, you can bind a simple DTO directly; avoid letting the UI framework leak across the entire domain model without a clear need.

## 10. Data Binding for TableView

For list screens, the Controller can receive an `ObservableList` or View Model and attach the data to a TableView. For example:

~~~java
@FXML
private TableView<BookRowViewModel> bookTable;

@FXML
private TableColumn<BookRowViewModel, String> titleColumn;

@FXML
private void initialize() {
    titleColumn.setCellValueFactory(
            cell -> cell.getValue().titleProperty());
}

private void showBooks(List<Book> books) {
    ObservableList<BookRowViewModel> rows = FXCollections.observableArrayList(
            books.stream()
                    .map(book -> new BookRowViewModel(book.title()))
                    .toList());
    bookTable.setItems(rows);
}
~~~

The example requires JavaFX collection/control imports and `java.util.List`. `cellValueFactory` specifies the property displayed in the column. Fetching the book list should occur through a use case; `showBooks` only converts data into presentation form and updates the control.

Do not let TableView directly hold a mutable set of Entities if doing so exposes domain state to arbitrary edits. When the user selects a row and clicks Delete, the Controller retrieves the ID from the row model and invokes the use case; the Service loads the object and checks permissions/state before mutating it.

## 11. CSS and UI Resources

JavaFX CSS controls node styling such as colors, fonts, spacing, and pseudo-class states. Style classes can be placed in FXML:

~~~xml
<Label text="Book title" styleClass="field-label" />
<Label fx:id="titleErrorLabel" styleClass="field-error" />
~~~

Then attach the stylesheet to the Scene or root:

~~~java
scene.getStylesheets().add(
        getClass().getResource("book-form.css").toExternalForm());
~~~

CSS should describe appearance and visual state. Do not place business rules in stylesheets. Pseudo-classes or style classes can indicate error/disabled states, while the Controller or View Model determines those states based on use case results.

Paths for FXML, CSS, images, and icons should be loaded as classpath/module resources. Do not construct file paths from user input. For modular applications, packages containing controllers must be opened to `javafx.fxml` so FXMLLoader can access `@FXML` fields and methods via reflection.

## 12. Handling Long Tasks with Task and Service

JavaFX has an Application Thread responsible for processing events and updating the scene graph. Do not run database queries, HTTP calls, or large file processing synchronously on this thread, because the UI will freeze until the work completes.

Use `Task` to run background work and update the UI in callbacks executed on the JavaFX Application Thread:

~~~java
Task<BookDetails> task = new Task<>() {
    @Override
    protected BookDetails call() {
        return bookQuery.findDetails(bookId);
    }
};

task.setOnSucceeded(event -> {
    BookDetails details = task.getValue();
    titleLabel.setText(details.title());
    statusLabel.setText("Data loaded.");
});

task.setOnFailed(event -> {
    statusLabel.setText("Unable to load data.");
    logger.warn("Load book failed", task.getException());
});

executor.execute(task);
~~~

This example assumes `bookQuery`, `bookId`, `titleLabel`, `statusLabel`, `logger`, and `executor` are provided. `call()` runs on a worker thread; the `setOnSucceeded` and `setOnFailed` handlers execute on the JavaFX Application Thread so controls can be updated safely. Do not call `titleLabel.setText(...)` directly inside `call()`.

For reusable tasks requiring READY/SCHEDULED/RUNNING/SUCCEEDED/FAILED states, JavaFX `Service` can manage creating and running `Task` instances. Whether using `Task` or `Service`, handle task cancellation, errors, and cases where the screen has closed before results arrive.

## 13. Navigation Between Screens

Do not let the Controller of screen A locate and directly manipulate nodes of screen B. This couples Views together and makes layout changes difficult.

You can use a navigator component or screen coordinator responsible for loading FXML, creating controllers, and swapping the Scene/root. Controllers only issue navigation requests after a use case completes.

Example contract:

~~~java
public interface Navigator {
    void showBookDetails(BookId id);
    void showBookList();
}
~~~

`Navigator` is an abstraction at the presentation/application boundary. Its implementation knows the FXML resources and current Stage or Scene; the controller simply requests a screen transition. For small applications, a `ViewLoader` or `ScreenManager` class can be used instead of building a heavy navigation framework.

## 14. Testing JavaFX MVC

Responsibilities should be verified separately:

| Scope | What to Verify |
|---|---|
| Domain Model | Invariants and business behavior independent of JavaFX |
| Application Service | Use cases, transactions, and orchestration rules |
| Controller | Input is translated into the right command; results/errors map to View state |
| FXML loading | Valid file, controller created, `fx:id` injected, and handlers wired |
| View binding | Properties and collections render properly in controls |
| End-to-end UI | Users interact across screens and receive the expected outcome |

Controllers can be unit tested by injecting a fake/mock use case and an abstraction for View updates. If a controller directly manipulates JavaFX controls, tests can initialize the JavaFX toolkit and load FXML via FXMLLoader to verify injection and event wiring.

Example FXML loading test:

~~~java
FXMLLoader loader = new FXMLLoader(
        getClass().getResource("/com/example/library/ui/book-form.fxml"));
loader.setControllerFactory(type ->
        new BookFormController(fakeCreateBookUseCase));
Parent root = loader.load();
BookFormController controller = loader.getController();

assertNotNull(root);
assertNotNull(controller);
~~~

This is a minimal integration test for resources and controller construction; to test actual button actions or bindings, initialize the JavaFX toolkit and run interactions on the JavaFX Application Thread. Headless CI environments may need virtual display/toolkit configuration or an appropriate JavaFX test framework.

Do not verify every pixel detail in Controller unit tests. Layout/visual regression tests belong in a separate UI test layer; controller tests focus on coordination and state mapping.

## 15. Java Module System and FXML Access Permissions

If the application uses the Java Platform Module System, FXMLLoader needs reflective access to controller packages. `module-info.java` typically needs to declare JavaFX modules and open the UI package to `javafx.fxml`:

~~~java
module com.example.library {
    requires javafx.controls;
    requires javafx.fxml;

    exports com.example.library;
    opens com.example.library.ui to javafx.fxml;
}
~~~

`opens` allows FXMLLoader to access non-public `@FXML` members in the specified package. Without this declaration, modular applications may encounter reflective access errors when loading FXML. Only open necessary packages; do not open the entire module indiscriminately.

## 16. Common Mistakes

- **Putting business logic in FXML handlers or Controllers:** rules can be bypassed when the use case is invoked elsewhere.
- **Letting Controllers instantiate Services directly:** makes replacing dependencies and testing difficult.
- **Accessing `@FXML` fields in constructors:** nodes have not yet been injected by FXMLLoader at that point.
- **Using `fx:controller` together with `setController`:** two controller creation mechanisms conflict during the same load.
- **Not using controllerFactory when constructor injection is needed:** FXMLLoader by default does not know where to obtain application dependencies.
- **Using a singleton controller for multiple windows:** state and nodes across screens may be unintentionally shared.
- **Putting JavaFX Properties into the Domain Model solely for binding:** couples the domain to the UI framework.
- **Running synchronous queries or HTTP calls on the JavaFX Application Thread:** freezes the UI.
- **Updating controls from a background thread:** violates JavaFX threading rules and can cause hard-to-reproduce errors.
- **Letting one screen's controller access another screen's nodes:** creates coupling and makes UI changes harder.
- **Placing user data or secrets in public resources:** can expose contents via static URLs.
- **Forgetting `opens ... to javafx.fxml` in modular applications:** FXMLLoader cannot inject fields or invoke required handlers.

## 17. Conclusion

JavaFX can implement MVC by using FXML to describe the View, Controllers to receive events and coordinate use cases, and the Model/Application layer to hold data and business rules. `FXMLLoader` constructs nodes, creates the controller, injects `@FXML` fields, and then calls `initialize()`; `controllerFactory` enables supplying dependencies through constructors.

Keep FXML focused on declarative UI, Controllers acting as intermediaries between UI and use cases, and the Model independent of JavaFX. Use property binding for presentation state, `Task` or `Service` for background work, a navigation coordinator for screen transitions, and separate tests for controllers, FXML, and UI. These boundaries keep the UI easy to change, business logic easy to test, and JavaFX applications free from lock-in to a single screen's structure.
