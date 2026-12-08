# Building a Minimal Platform-Independent MVC Application

## 1. Practice Objectives

In this hands-on exercise, you will build a small book management application following Model–View–Controller (MVC). The application supports listing, searching, and adding books. The core is written in plain Java, without depending on Spring MVC, Servlet API, JavaFX, or any specific UI framework.

We use a command-line interface as a View adapter so the application can run immediately. Afterward, the lesson shows how to replace the console View with an HTML View and HTTP adapter without rewriting business rules.

After completing this exercise, you will be able to:

- Separate Model, View, and Controller by responsibility.
- Decouple use cases from databases and frameworks.
- Use an interface to invert the persistence dependency.
- Convert user requests or actions into commands.
- Return presentation data via a View Model.
- Validate input and business invariants at the right layers.
- Replace the UI or storage adapter without modifying the core.

**Requirements:** JDK 17 or later and a terminal. No Maven, Gradle, or external libraries required. The exercise uses Java 17 records, basic switch expressions, and the collection API.

## 2. The Application to Build

Users can choose one of the following operations:

| Choice | Behavior |
|---|---|
| 1 | View all books |
| 2 | Search books by title, author, or ISBN |
| 3 | Add a new book |
| 0 | Exit application |

Each book has an identifier, title, author, and ISBN. The application validates required fields and rejects duplicate ISBNs. Data is stored in memory so the exercise focuses on MVC; when the application exits, sample data is lost.

Processing flow:

~~~mermaid
flowchart TD
    U[User] --> V[ConsoleBookView]
    V -->|Action and input| C[BookController]
    C -->|Invoke use case| S[BookService]
    S -->|Read/write via interface| R[BookRepository]
    I[InMemoryBookRepository] -. implements .-> R
    I --> S
    S --> C
    C -->|View Model / result| V
    V --> U
~~~

In this exercise, the Model consists of the Domain Model and the application service executing use cases. The repository interface is the storage contract needed by the application; the in-memory implementation belongs to infrastructure. The Controller coordinates actions and converts results into data for the View. The View receives input and presents results.

## 3. Create the Project Structure

Create the following directories and files:

~~~text
mvc-books/
  src/
    main/
      java/
        demo/
          mvc/
            Main.java
            domain/
              Book.java
              DuplicateIsbnException.java
            application/
              BookRepository.java
              BookService.java
            infrastructure/
              InMemoryBookRepository.java
            presentation/
              BookController.java
              BookForm.java
              BookRow.java
              BookListPage.java
              CreateBookResult.java
            view/
              BookView.java
              ConsoleBookView.java
    test/
      java/
        demo/
          mvc/
            BookControllerSmokeTest.java
~~~

Packages are divided by responsibility. Not every project requires this many packages; for this exercise, this layout makes the domain, use cases, storage adapter, and UI clearly visible.

## 4. Build the Model: Domain Entity and Business Exceptions

Create `domain/Book.java`:

~~~java
package demo.mvc.domain;

import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public record Book(UUID id, String title, String author, String isbn) {
    public Book {
        Objects.requireNonNull(id, "id must not be null");
        title = required(title, "title");
        author = required(author, "author");
        isbn = required(isbn, "isbn")
                .replaceAll("[\\s-]", "")
                .toUpperCase(Locale.ROOT);
        if (isbn.isBlank()) {
            throw new IllegalArgumentException("isbn is invalid");
        }
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.trim();
    }
}
~~~

`Book` is the Domain Model. The constructor enforces minimal invariants: ID, title, author, and ISBN must have values. The ISBN is normalized by removing whitespace and hyphens and converting to uppercase. Because normalization lives in the Model, all sources creating a book share the same rule, whether data comes from the console, HTTP, or an import.

Create `domain/DuplicateIsbnException.java`:

~~~java
package demo.mvc.domain;

public final class DuplicateIsbnException extends RuntimeException {
    public DuplicateIsbnException(String isbn) {
        super("ISBN already exists: " + isbn);
    }
}
~~~

This is a business exception with specific meaning. The Controller can translate this error into a message suitable for the form; the View does not need to know how the database detects duplicates.

## 5. Declare the Storage Contract

Create `application/BookRepository.java`:

~~~java
package demo.mvc.application;

import demo.mvc.domain.Book;
import java.util.List;
import java.util.Optional;

public interface BookRepository {
    List<Book> findAll();
    Optional<Book> findByIsbn(String normalizedIsbn);
    Book save(Book book);
}
~~~

`BookService` needs to read and save books, but it does not need to know whether data resides in a `Map`, a file, PostgreSQL, or a remote service. This interface is a port of the application layer. The storage adapter implements that contract.

## 6. Write the Application Service

Create `application/BookService.java`:

~~~java
package demo.mvc.application;

import demo.mvc.domain.Book;
import demo.mvc.domain.DuplicateIsbnException;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

public final class BookService {
    private final BookRepository repository;

    public BookService(BookRepository repository) {
        this.repository = repository;
    }

    public List<Book> list() {
        return repository.findAll();
    }

    public List<Book> search(String query) {
        String term = query == null
                ? ""
                : query.trim().toLowerCase(Locale.ROOT);

        if (term.isEmpty()) {
            return list();
        }

        return repository.findAll().stream()
                .filter(book -> contains(book.title(), term)
                        || contains(book.author(), term)
                        || contains(book.isbn(), term))
                .toList();
    }

    public Book create(String title, String author, String isbn) {
        Book book = new Book(UUID.randomUUID(), title, author, isbn);

        if (repository.findByIsbn(book.isbn()).isPresent()) {
            throw new DuplicateIsbnException(book.isbn());
        }

        return repository.save(book);
    }

    private boolean contains(String value, String term) {
        return value.toLowerCase(Locale.ROOT).contains(term);
    }
}
~~~

The service implements the application's use cases:

- `list()` retrieves the list of books.
- `search()` filters by title, author, or ISBN.
- `create()` creates a Domain Entity, checks whether the ISBN already exists, and saves the book.

The service does not import `javafx`, `jakarta.servlet`, Spring MVC, or console data types. It receives data through parameters and keeps temporary variables within method scope. Therefore, the same use cases can be invoked from multiple adapters.

Checking for duplicates before saving provides early feedback. When using a real database, two concurrent requests can still both pass the check; a unique constraint on the ISBN column is needed, and constraint errors should be translated into `DuplicateIsbnException` or an equivalent business error.

## 7. Create the In-Memory Storage Adapter

Create `infrastructure/InMemoryBookRepository.java`:

~~~java
package demo.mvc.infrastructure;

import demo.mvc.application.BookRepository;
import demo.mvc.domain.Book;
import demo.mvc.domain.DuplicateIsbnException;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class InMemoryBookRepository implements BookRepository {
    private final ConcurrentMap<String, Book> books =
            new ConcurrentHashMap<>();

    @Override
    public List<Book> findAll() {
        return books.values().stream()
                .sorted(Comparator.comparing(
                        Book::title, String.CASE_INSENSITIVE_ORDER))
                .toList();
    }

    @Override
    public Optional<Book> findByIsbn(String normalizedIsbn) {
        return Optional.ofNullable(books.get(normalizedIsbn));
    }

    @Override
    public Book save(Book book) {
        Book existing = books.putIfAbsent(book.isbn(), book);
        if (existing != null) {
            throw new DuplicateIsbnException(book.isbn());
        }
        return book;
    }
}
~~~

This adapter uses `ConcurrentHashMap` to protect ISBN insertion when multiple threads are involved. `putIfAbsent` guarantees that only one book can be inserted for the same key in this adapter. The list is sorted by title so displayed results are stable.

This is an implementation for the hands-on exercise, not a durable database. When replacing it with JDBC or JPA, you only need to create another `BookRepository` implementation and configure the composition root to use the new implementation.

## 8. Create the Data Contract for the View

Do not pass Domain Entities directly to the View if the UI only needs part of the data. Create a dedicated View Model.

`presentation/BookForm.java`:

~~~java
package demo.mvc.presentation;

public record BookForm(String title, String author, String isbn) {}
~~~

`presentation/BookRow.java`:

~~~java
package demo.mvc.presentation;

import java.util.UUID;

public record BookRow(UUID id, String title, String author, String isbn) {}
~~~

`presentation/BookListPage.java`:

~~~java
package demo.mvc.presentation;

import java.util.List;

public record BookListPage(String query, List<BookRow> rows) {
    public BookListPage {
        query = query == null ? "" : query;
        rows = List.copyOf(rows);
    }

    public boolean isEmpty() {
        return rows.isEmpty();
    }
}
~~~

`presentation/CreateBookResult.java`:

~~~java
package demo.mvc.presentation;

import java.util.Map;
import java.util.UUID;

public record CreateBookResult(
        boolean success,
        UUID createdBookId,
        String message,
        Map<String, String> fieldErrors
) {
    public CreateBookResult {
        fieldErrors = Map.copyOf(fieldErrors);
    }

    public static CreateBookResult success(UUID id) {
        return new CreateBookResult(
                true, id, "Book created successfully.", Map.of());
    }

    public static CreateBookResult failure(
            String message, Map<String, String> errors) {
        return new CreateBookResult(false, null, message, errors);
    }
}
~~~

`BookRow` and `BookListPage` are presentation data. `CreateBookResult` describes the operation outcome and field-level errors. These types do not depend on HTTP statuses, template engines, or specific UI controls.

## 9. Write the Controller

Create `presentation/BookController.java`:

~~~java
package demo.mvc.presentation;

import demo.mvc.application.BookService;
import demo.mvc.domain.Book;
import demo.mvc.domain.DuplicateIsbnException;
import java.util.LinkedHashMap;
import java.util.Map;

public final class BookController {
    private final BookService bookService;

    public BookController(BookService bookService) {
        this.bookService = bookService;
    }

    public BookListPage list() {
        return toPage("", bookService.list());
    }

    public BookListPage search(String query) {
        String safeQuery = query == null ? "" : query.trim();
        return toPage(safeQuery, bookService.search(safeQuery));
    }

    public CreateBookResult create(BookForm form) {
        if (form == null) {
            return CreateBookResult.failure(
                    "Invalid form data.",
                    Map.of("form", "Please re-enter the data."));
        }

        Map<String, String> errors = new LinkedHashMap<>();
        requireText(form.title(), "title", "Title", errors);
        requireText(form.author(), "author", "Author", errors);
        requireText(form.isbn(), "isbn", "ISBN", errors);

        if (!errors.isEmpty()) {
            return CreateBookResult.failure(
                    "Please check the highlighted fields.", errors);
        }

        try {
            Book created = bookService.create(
                    form.title().trim(),
                    form.author().trim(),
                    form.isbn().trim());
            return CreateBookResult.success(created.id());
        } catch (DuplicateIsbnException exception) {
            return CreateBookResult.failure(
                    "Unable to create book.",
                    Map.of("isbn", "This ISBN is already in use."));
        }
    }

    private void requireText(
            String value,
            String field,
            String label,
            Map<String, String> errors) {
        if (value == null || value.isBlank()) {
            errors.put(field, label + " must not be blank.");
        }
    }

    private BookListPage toPage(String query, java.util.List<Book> books) {
        var rows = books.stream()
                .map(book -> new BookRow(
                        book.id(),
                        book.title(),
                        book.author(),
                        book.isbn()))
                .toList();
        return new BookListPage(query, rows);
    }
}
~~~

The Controller receives actions from the View, invokes the Service, and prepares presentation data. Validation in the Controller provides immediate input error feedback on the form. `Book` still protects its own invariants and the Service still checks ISBN uniqueness; you must not rely solely on the Controller because the Service may be called from another adapter.

The Controller returns `BookListPage` instead of returning `Book` directly. Thus, the View only depends on the data it needs to display. The `toPage` method converts Domain Entities into a View Model at the presentation boundary.

## 10. Define the View and Implement the Command-Line Interface

Create `view/BookView.java`:

~~~java
package demo.mvc.view;

import demo.mvc.presentation.BookListPage;
import demo.mvc.presentation.CreateBookResult;

public interface BookView {
    void showBookList(BookListPage page);
    void showCreateResult(CreateBookResult result);
}
~~~

This interface describes the capability to present results. The Controller does not need to know whether the View uses a terminal, HTML, JavaFX, or another UI toolkit.

Create `view/ConsoleBookView.java`:

~~~java
package demo.mvc.view;

import demo.mvc.presentation.BookController;
import demo.mvc.presentation.BookForm;
import demo.mvc.presentation.BookListPage;
import demo.mvc.presentation.BookRow;
import demo.mvc.presentation.CreateBookResult;
import java.io.PrintStream;
import java.util.Scanner;

public final class ConsoleBookView implements BookView {
    private final BookController controller;
    private final Scanner input;
    private final PrintStream output;

    public ConsoleBookView(
            BookController controller,
            Scanner input,
            PrintStream output) {
        this.controller = controller;
        this.input = input;
        this.output = output;
    }

    public void run() {
        boolean running = true;
        while (running) {
            output.println();
            output.println("=== BOOK MANAGEMENT ===");
            output.println("1. List books");
            output.println("2. Search");
            output.println("3. Add book");
            output.println("0. Exit");
            output.print("Choose: ");

            String choice = input.nextLine().trim();
            switch (choice) {
                case "1" -> showBookList(controller.list());
                case "2" -> searchBooks();
                case "3" -> createBook();
                case "0" -> running = false;
                default -> output.println("Invalid choice.");
            }
        }
        output.println("Application exited.");
    }

    private void searchBooks() {
        output.print("Enter keyword: ");
        String query = input.nextLine();
        showBookList(controller.search(query));
    }

    private void createBook() {
        output.print("Title: ");
        String title = input.nextLine();
        output.print("Author: ");
        String author = input.nextLine();
        output.print("ISBN: ");
        String isbn = input.nextLine();

        CreateBookResult result = controller.create(
                new BookForm(title, author, isbn));
        showCreateResult(result);

        if (result.success()) {
            showBookList(controller.list());
        }
    }

    @Override
    public void showBookList(BookListPage page) {
        output.println();
        output.println("--- BOOK LIST ---");
        if (page.isEmpty()) {
            output.println("No matching books found.");
            return;
        }

        for (BookRow row : page.rows()) {
            output.printf("%s | %s | %s | %s%n",
                    row.id(), row.title(), row.author(), row.isbn());
        }
    }

    @Override
    public void showCreateResult(CreateBookResult result) {
        output.println(result.message());
        result.fieldErrors().forEach((field, message) ->
                output.println("- " + field + ": " + message));
    }
}
~~~

`ConsoleBookView` depends on `BookController` to dispatch actions and receive results. It only handles terminal input/output. If switched to a web UI, input handling and rendering change; `BookService`, `Book`, the repository port, and most of the Controller/View Model can still be retained.

## 11. Composition Root: Wire the Components Together

Create `Main.java`:

~~~java
package demo.mvc;

import demo.mvc.application.BookService;
import demo.mvc.infrastructure.InMemoryBookRepository;
import demo.mvc.presentation.BookController;
import demo.mvc.view.ConsoleBookView;
import java.util.Scanner;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        var repository = new InMemoryBookRepository();
        var service = new BookService(repository);
        var controller = new BookController(service);

        var view = new ConsoleBookView(
                controller, new Scanner(System.in), System.out);
        view.run();
    }
}
~~~

`Main` is the composition root: the place where concrete implementations are instantiated and dependencies are wired. Business classes do not look up or instantiate their own dependencies. When replacing `InMemoryBookRepository` with `JdbcBookRepository`, changes mainly occur in this wiring location.

## 12. Compile and Run the Application

Open a terminal in the `mvc-books` directory.

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
$files = Get-ChildItem -Path src/main/java -Recurse -Filter *.java | ForEach-Object FullName
javac -d out $files
java -cp out demo.mvc.Main
~~~

On macOS/Linux or a shell with `find`:

~~~bash
mkdir -p out
javac -d out $(find src/main/java -name '*.java')
java -cp out demo.mvc.Main
~~~

If compilation succeeds, the book management menu appears. Try adding a book, listing, searching by a partial title, and then adding the same ISBN again to observe the duplicate error.

Example session:

~~~text
=== BOOK MANAGEMENT ===
1. List books
2. Search
3. Add book
0. Exit
Choose: 3
Title: Clean Architecture
Author: Robert C. Martin
ISBN: 978-0132350884
Book created successfully.

--- BOOK LIST ---
6c2d... | Clean Architecture | Robert C. Martin | 9780132350884
~~~

The actual ID is randomly generated so it will differ on each run.

## 13. Test Controller Behavior Without a Framework

Because `BookController` does not depend on Spring or the Servlet API, it can be tested with a small Java program. Create `src/test/java/demo/mvc/BookControllerSmokeTest.java`:

~~~java
package demo.mvc;

import demo.mvc.application.BookService;
import demo.mvc.infrastructure.InMemoryBookRepository;
import demo.mvc.presentation.BookController;
import demo.mvc.presentation.BookForm;

public final class BookControllerSmokeTest {
    private BookControllerSmokeTest() {}

    public static void main(String[] args) {
        var repository = new InMemoryBookRepository();
        var controller = new BookController(new BookService(repository));

        var invalid = controller.create(
                new BookForm(" ", "Author", "9780000000001"));
        check(!invalid.success(), "Blank form must be rejected");
        check(invalid.fieldErrors().containsKey("title"),
                "There must be an error on the title field");

        var created = controller.create(new BookForm(
                "Clean Architecture",
                "Robert C. Martin",
                "978-0132350884"));
        check(created.success(), "Valid book must be created");

        var duplicate = controller.create(new BookForm(
                "Copy", "Another Author", "9780132350884"));
        check(!duplicate.success(), "Duplicate ISBN must be rejected");
        check(duplicate.fieldErrors().containsKey("isbn"),
                "Duplicate error must be attached to the isbn field");

        var results = controller.search("clean");
        check(results.rows().size() == 1,
                "Search must return exactly one book");

        System.out.println("PASS: BookController smoke test");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Compile both main and test sources and run:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
$files = Get-ChildItem -Path src/main/java,src/test/java -Recurse -Filter *.java | ForEach-Object FullName
javac -d out $files
java -cp out demo.mvc.BookControllerSmokeTest
~~~

Expected output:

~~~text
PASS: BookController smoke test
~~~

This is a smoke test without a test framework to keep the exercise dependency-free. In a real project, these scenarios can be converted into JUnit tests, adding fakes/mocks for dependencies and testing persistence failures as well.

## 14. Replace the Console Adapter with a Web Adapter

The core has no knowledge of HTTP requests, status codes, or template engines. A Spring MVC application can create a web adapter that receives requests, calls the core Controller, and converts the result into a Model/View/redirect.

Illustrative example:

~~~java
@Controller
@RequestMapping("/books")
public class BookHttpAdapter {
    private final BookController bookController;

    public BookHttpAdapter(BookController bookController) {
        this.bookController = bookController;
    }

    @GetMapping
    public String list(
            @RequestParam(defaultValue = "") String q,
            Model model) {
        model.addAttribute("page", bookController.search(q));
        return "books/list";
    }

    @PostMapping
    public String create(
            @ModelAttribute("form") BookForm form,
            Model model,
            RedirectAttributes redirect) {
        CreateBookResult result = bookController.create(form);
        if (!result.success()) {
            model.addAttribute("result", result);
            return "books/form";
        }

        redirect.addFlashAttribute("message", result.message());
        return "redirect:/books";
    }
}
~~~

This is an illustrative adapter; it requires Spring MVC imports and registering the core `BookController` along with its dependencies as beans. In a real application, you might name the class `BookWebController` to clearly distinguish the HTTP adapter from the platform-independent Controller. You can use Bean Validation on the Form DTO and `BindingResult` in the web adapter; invariant checks and business rules must still remain in the core.

The `books/list.html` template can iterate over `page.rows()` to display the list; `books/form.html` displays `result.fieldErrors`. When replacing the console with the web, only the adapter and View change. The Domain Model, Service, and repository contract still do not need Spring MVC imports.

For a pure web project, you could also omit the core Controller and have `BookWebController` call `BookService` directly. This exercise keeps the independent Controller to clearly demonstrate how to separate coordination and presentation data from the UI platform.

## 15. Verify Architectural Boundaries

After running the application, review the imports and dependencies:

| Component | Allowed to know | Should not know |
|---|---|---|
| `Book` | Basic Java and domain rules | Spring, Servlet, console, database driver |
| `BookService` | Domain Model and `BookRepository` interface | HTTP request, template, `System.in`, specific JDBC |
| `BookRepository` | Book read/write contract | How the View displays data |
| `InMemoryBookRepository` | Repository interface and Java collections | Controller, FXML, HTML template |
| `BookController` | Service, Form, and View Model | Terminal, Servlet API, Spring annotations |
| `ConsoleBookView` | Controller and terminal I/O | SQL or ISBN uniqueness rules |
| `Main` | Concrete implementations for wiring | Detailed business rules |

Dependency direction matters more than package count. The application depends on the repository abstraction; the storage implementation depends on the abstraction to implement it. The domain does not need to know which adapter is being used.

## 16. Extension Exercises

Complete the following changes to reinforce MVC boundaries:

1. **Add book update:** create a `rename` use case and verify the book ID exists before updating.
2. **Add book deletion:** define the outcome when an ID does not exist and do not let the View access the Repository directly.
3. **Add sorting:** allow sorting by title or author; keep sorting rules in the application/query layer.
4. **Add pagination:** include page number and page size in the query model; cap page size on the server.
5. **Add a file-based repository:** create another adapter of `BookRepository`, keeping `BookService` unchanged if the contract does not change.
6. **Add a database:** implement a JDBC/JPA adapter and a unique constraint for ISBN.
7. **Add a web View:** create a Spring MVC adapter and templates; do not pass `HttpServletRequest` into `BookService`.
8. **Add authorization:** pass the authenticated Actor into the use case and check permissions per book.

For each change, identify which classes must be modified and why. If a UI change forces changes to the Domain Model or SQL, review the dependency direction.

## 17. Completion Criteria

You have completed the exercise when you can confirm:

- [ ] The application compiles and runs with JDK 17 or later.
- [ ] Books can be listed, searched, and added.
- [ ] Forms missing title, author, or ISBN are rejected with field-level errors.
- [ ] ISBNs are normalized and duplicates cannot be added.
- [ ] The Controller does not access the repository or database directly.
- [ ] The View contains no business rules or data queries.
- [ ] The Service does not depend on HTTP, console, or UI frameworks.
- [ ] The repository implementation can be swapped via the composition root.
- [ ] The smoke test runs and prints `PASS: BookController smoke test`.

## 18. Common Mistakes During Practice

- **Putting SQL in the Controller:** couples the Controller to persistence and makes it hard to test.
- **Letting the View check duplicate ISBNs itself:** the rule becomes tied to one UI and can be bypassed by another adapter.
- **Returning Domain Entities directly to the View:** the UI becomes coupled to domain structure; use a View Model when a separate presentation contract is needed.
- **Letting the Service read `System.in` or write `System.out`:** the application layer becomes tied to the console.
- **Instantiating the Repository with `new` inside the Service:** makes swapping adapters and testing difficult; inject via constructor.
- **Validating ISBN only in the Controller:** the Service can be invoked from other paths; invariants need protection in the Model/application and storage.
- **Assuming pre-insert duplicate checking alone is safe:** real databases need a unique constraint to handle concurrent requests.
- **Using a mutable singleton to hold the currently selected book:** other requests or screens can overwrite state; use local variables or clearly scoped state.
- **Creating too many pass-through classes:** each abstraction should establish a meaningful boundary or responsibility.

## 19. Conclusion

This small application demonstrates MVC with a platform-independent Java core: the Domain Model protects data, the application service executes use cases, the Controller coordinates actions and builds View Models, and the View receives input and presents results. The Repository interface decouples use cases from storage; the composition root wires concrete implementations.

The console is merely an adapter to run the exercise. When moving to Spring MVC, JavaFX, or another interface, the input/output adapter can change while the Model and use cases remain intact. The value of the design lies in clear responsibility boundaries and dependency direction, making the application easier to test, easier to change, and free from lock-in to a single platform.
