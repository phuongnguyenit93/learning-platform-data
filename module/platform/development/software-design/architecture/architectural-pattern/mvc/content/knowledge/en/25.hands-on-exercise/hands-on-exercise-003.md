# Replacing the Storage Layer While Preserving UI Behavior

In this hands-on exercise, you will change how data is stored in a book catalog application without altering the user-visible behavior. The list page, detail page, add-book form, validation messages, and navigation routes must continue to work as before. The change takes place behind the storage boundary: the application can use in-process memory or a relational database without the Controller or View needing to know which implementation is active.

The exercise uses Spring MVC, Thymeleaf, and Java. You will extract a storage contract, move business logic into an application service, build two adapters—`InMemoryBookCatalogStore` and `JpaBookCatalogStore`—and then select the adapter via Spring Profiles. Finally, you will test the storage contract independently and re-run the UI tests to confirm that swapping persistence does not alter routes, View Models, or HTML responses.

## 1. Practice Objectives

After completing this exercise, you will be able to:

- Identify direct dependencies between a Controller and storage technology.
- Separate a storage contract from concrete implementations.
- Place use cases in an application service and keep the Controller focused on HTTP.
- Write an in-memory storage adapter and a JPA adapter implementing the same contract.
- Select an implementation via configuration without modifying templates or routes.
- Test the storage contract and UI behavior at separate layers.
- Explain differences in data durability, transactions, and operations between adapters.

## 2. Context and Problem Requirements

The application has a book management section with three screens:

| Screen | Route | Expected User Behavior |
|---|---|---|
| Book list | `GET /books` | View saved books, or see guidance when the list is empty |
| Book detail | `GET /books/{id}` | View a book's title and author |
| Add book | `GET /books/new`, `POST /books` | Open form, validate input, and add a new book |

Behavior to preserve after replacing the storage layer:

1. `GET /books` still returns the `books/list` page and a Model attribute named `books`.
2. The list remains sorted by title, case-insensitively.
3. An empty list still displays the empty state.
4. `GET /books/{id}` still returns `books/detail`; a non-existent ID still produces a 404.
5. The form still uses `title` and `author`; both fields are required.
6. When validation fails, the form is re-rendered with errors on the right fields and previously entered valid data is preserved.
7. When adding a book succeeds, the server redirects to `/books/{id}`.
8. HTML, View names, routes, and user messages do not change solely because the storage implementation changed.

The permitted difference is how data is persisted. The in-memory adapter loses data when the process restarts; the JPA adapter persists data durably in a database. This is a persistence difference, not a change in the UI contract.

## 3. Environment Setup

This exercise assumes the project already has:

- Java and Spring Boot.
- `spring-boot-starter-web` for Spring MVC.
- `spring-boot-starter-thymeleaf` for HTML templates.
- `spring-boot-starter-validation` for Bean Validation.
- `spring-boot-starter-data-jpa` for the JPA adapter.
- A suitable database driver; H2 can be used for local/testing and PostgreSQL or the project's database for deployment environments.

If the project lacks these dependencies, add the corresponding starters according to your current build system. There is no need to change build tools just for this exercise.

### 3.1. Target Package Structure

A reference layout:

```text
src/main/java/com/example/books/
├── domain/
│   ├── Book.java
│   └── BookNotFoundException.java
├── application/
│   └── BookCatalogService.java
├── port/
│   └── BookCatalogStore.java
├── persistence/
│   ├── memory/
│   │   └── InMemoryBookCatalogStore.java
│   └── jpa/
│       ├── BookEntity.java
│       ├── SpringDataBookRepository.java
│       └── JpaBookCatalogStore.java
└── web/
    ├── BookController.java
    ├── CreateBookForm.java
    └── BookPageExceptionHandler.java

src/main/resources/
├── templates/
│   ├── books/
│   │   ├── list.html
│   │   ├── detail.html
│   │   └── new.html
│   └── errors/404.html
├── application.yml
├── application-memory.yml
├── application-jpa.yml
└── db/migration/V1__create_books.sql
```

You can adjust packages according to project conventions. What must be preserved is that the Controller does not directly depend on `JpaRepository`, JPA entities, or an in-memory map.

## 4. Step 1 — Record the Current UI Behavior

Before swapping persistence, document the contract the pages currently provide. If the application already has tests, run them and confirm the baseline state. If not, add some MVC tests before making changes.

Example Controller contract test:

```java
@WebMvcTest(BookController.class)
class BookControllerContractTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    BookCatalogService catalog;

    @Test
    void listUsesTheExistingViewAndModelName() throws Exception {
        given(catalog.list()).willReturn(List.of(
            new Book(1L, "Clean Code", "Robert C. Martin")
        ));

        mockMvc.perform(get("/books"))
            .andExpect(status().isOk())
            .andExpect(view().name("books/list"))
            .andExpect(model().attributeExists("books"));
    }
}
```

This test locks in three parts of the contract: the route, the View name, and the Model attribute name. It mocks the application service, so it does not test persistence yet. Tests for the form, empty state, and 404 will be added in subsequent steps.

If the project uses Spring Security, POST requests in `MockMvc` must be configured with a user and CSRF token according to the current policy. Do not disable CSRF just to make tests pass.

### Action Items

- Record existing routes.
- Record View names and Model attribute names used by templates.
- Record key statuses, redirects, and error messages.
- Run existing tests and save the results as a baseline.

**Step completion criterion:** you can accurately describe what the user sees before changing the storage layer.

## 5. Step 2 — Create the Business Model and Storage Contract

First, define the `Book` business object. This object does not depend on JPA, Spring MVC, or a template engine.

```java
package com.example.books.domain;

public record Book(Long id, String title, String author) {
    public Book {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title is required");
        }
        if (author == null || author.isBlank()) {
            throw new IllegalArgumentException("Author is required");
        }

        title = title.trim();
        author = author.trim();
    }
}
```

`id` may be `null` when creating a new book; the adapter assigns an ID upon saving. The Domain Model enforces minimal invariants, while user-friendly validation messages for the form are still handled at the web boundary.

Create a port describing the operations the use cases need from the storage layer:

```java
package com.example.books.port;

import com.example.books.domain.Book;
import java.util.List;
import java.util.Optional;

public interface BookCatalogStore {
    List<Book> findAll();

    Optional<Book> findById(long id);

    Book insert(Book book);
}
```

This port does not mention `JpaRepository`, SQL, files, or map structures. It describes the application's needs: listing, finding one book, and inserting a book.

### Action Items

- Create `Book` in the domain package.
- Create `BookCatalogStore` in the port package.
- Do not add JPA annotations to `Book`.
- Do not add types like `Pageable`, `EntityManager`, or `HttpServletRequest` to this exercise's port.

**Step completion criterion:** the Model and storage contract compile without needing to know which adapter will be used.

## 6. Step 3 — Move Catalog Operations into an Application Service

The application service orchestrates use cases and depends on the port. It does not know whether data resides in memory or in a database.

```java
package com.example.books.application;

import com.example.books.domain.Book;
import com.example.books.domain.BookNotFoundException;
import com.example.books.port.BookCatalogStore;
import org.springframework.stereotype.Service;

import java.util.Comparator;
import java.util.List;

@Service
public class BookCatalogService {
    private static final Comparator<Book> TITLE_ORDER =
        Comparator.comparing(Book::title, String.CASE_INSENSITIVE_ORDER);

    private final BookCatalogStore store;

    public BookCatalogService(BookCatalogStore store) {
        this.store = store;
    }

    public List<Book> list() {
        return store.findAll().stream()
            .sorted(TITLE_ORDER)
            .toList();
    }

    public Book get(long id) {
        return store.findById(id)
            .orElseThrow(() -> new BookNotFoundException(id));
    }

    public Book create(String title, String author) {
        Book newBook = new Book(null, title, author);
        return store.insert(newBook);
    }
}
```

Domain exception:

```java
package com.example.books.domain;

public class BookNotFoundException extends RuntimeException {
    public BookNotFoundException(long id) {
        super("Book not found: " + id);
    }
}
```

In this example, title ordering is applied in the service so both adapters exhibit the same behavior. With large datasets, sorting requirements can be moved into the port/query contract so the database performs it more efficiently; in that case, the same semantics must be defined for every adapter.

This exercise only has a single insert operation. For use cases writing multiple records or needing to maintain invariants across multiple operations, place the transaction boundary at the application service so required writes commit or roll back together. Do not assume a database transaction automatically undoes external side effects like emails.

### Action Items

- Create `BookCatalogService` depending on `BookCatalogStore`.
- Translate a missing book lookup into `BookNotFoundException`.
- Prevent the Controller from accessing adapters directly.
- Do not put HTML rendering logic in the service.

**Step completion criterion:** the service can be tested with a fake implementation of `BookCatalogStore`.

## 7. Step 4 — Create the In-Memory Storage Adapter

The first adapter stores data in-process. It is useful for demos, tests, or environments that do not require data durability across restarts.

```java
package com.example.books.persistence.memory;

import com.example.books.domain.Book;
import com.example.books.port.BookCatalogStore;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;

@Repository
@Profile("memory")
public class InMemoryBookCatalogStore implements BookCatalogStore {
    private final ConcurrentMap<Long, Book> books = new ConcurrentHashMap<>();
    private final AtomicLong nextId = new AtomicLong(0);

    @Override
    public List<Book> findAll() {
        return List.copyOf(books.values());
    }

    @Override
    public Optional<Book> findById(long id) {
        return Optional.ofNullable(books.get(id));
    }

    @Override
    public Book insert(Book book) {
        if (book.id() != null) {
            throw new IllegalArgumentException("Insert expects a new book");
        }

        long id = nextId.incrementAndGet();
        Book saved = new Book(id, book.title(), book.author());
        books.put(id, saved);
        return saved;
    }
}
```

`ConcurrentHashMap` and `AtomicLong` make the example safer when multiple concurrent requests access the same instance. This adapter still exists only in process memory: restarting the application loses data. It also does not provide transaction rollback like a database.

### Action Items

- Create the class implementing `BookCatalogStore`.
- Annotate the adapter with `@Profile("memory")`.
- Ensure `insert()` returns a `Book` with an ID.
- Ensure `findById()` returns `Optional.empty()` when not found.
- Do not put `@Profile` or `ConcurrentMap` in the Controller.

**Step completion criterion:** you can instantiate the adapter with `new InMemoryBookCatalogStore()` and invoke all three methods of the port.

## 8. Step 5 — Create the JPA Adapter

The JPA adapter translates between the Domain Model `Book` and the persistence entity `BookEntity`. The two classes serve different purposes and do not need to share a single class.

### 8.1. Create the Entity

```java
package com.example.books.persistence.jpa;

import jakarta.persistence.*;

@Entity
@Table(name = "books")
public class BookEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String title;

    @Column(nullable = false, length = 120)
    private String author;

    protected BookEntity() {
    }

    public BookEntity(String title, String author) {
        this.title = title;
        this.author = author;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getAuthor() {
        return author;
    }
}
```

The no-arg constructor has `protected` visibility so JPA can instantiate the entity. The entity contains only persistence mapping; business rules remain in the Domain Model and application layer.

### 8.2. Create the Spring Data Repository

```java
package com.example.books.persistence.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface SpringDataBookRepository
        extends JpaRepository<BookEntity, Long> {
}
```

Spring Data provides the implementation for the repository interface. This interface belongs to the JPA adapter and must not be injected directly into the Controller or application service.

### 8.3. Create the Adapter Implementing the Port

```java
package com.example.books.persistence.jpa;

import com.example.books.domain.Book;
import com.example.books.port.BookCatalogStore;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
@Profile("jpa")
public class JpaBookCatalogStore implements BookCatalogStore {
    private final SpringDataBookRepository repository;

    public JpaBookCatalogStore(SpringDataBookRepository repository) {
        this.repository = repository;
    }

    @Override
    public List<Book> findAll() {
        return repository.findAll().stream()
            .map(this::toDomain)
            .toList();
    }

    @Override
    public Optional<Book> findById(long id) {
        return repository.findById(id).map(this::toDomain);
    }

    @Override
    public Book insert(Book book) {
        if (book.id() != null) {
            throw new IllegalArgumentException("Insert expects a new book");
        }

        BookEntity entity = new BookEntity(book.title(), book.author());
        return toDomain(repository.save(entity));
    }

    private Book toDomain(BookEntity entity) {
        return new Book(
            entity.getId(),
            entity.getTitle(),
            entity.getAuthor()
        );
    }
}
```

This adapter is active only when the `jpa` profile is enabled. `JpaBookCatalogStore` maps entities to domain objects before returning results to the application service. The Controller and templates do not know `BookEntity` exists.

### Action Items

- Create `BookEntity` and the Spring Data repository.
- Create `JpaBookCatalogStore implements BookCatalogStore`.
- Perform entity/domain mapping inside the adapter.
- Annotate the adapter with `@Profile("jpa")`.
- Do not return JPA entities directly from the Controller.

**Step completion criterion:** both adapters compile and implement the exact same three methods of `BookCatalogStore`.

## 9. Step 6 — Select the Adapter with Spring Profiles

Both adapters implement `BookCatalogStore`, so the application needs to select exactly one bean for each run.

In `application-memory.yml`, configure the in-memory profile. If the project includes the JPA starter, you can keep H2 as a datasource so JPA infrastructure can initialize in local environments; the active adapter remains `InMemoryBookCatalogStore`.

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:bookdb;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password:
  jpa:
    hibernate:
      ddl-auto: none
```

In `application-jpa.yml`, configure a real database via environment variables:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
```

Select the profile when running the application, for example via the environment variable `SPRING_PROFILES_ACTIVE=memory` or `SPRING_PROFILES_ACTIVE=jpa`. Profiles can be configured in the local run environment according to project conventions.

Do not activate both profiles simultaneously if both adapters produce a `BookCatalogStore` bean. With no profile or multiple beans of the same type, Spring may fail with a missing bean or injection conflict error. Let configuration uniquely determine one adapter.

### 9.1. Create the Database Migration

With Flyway, create `src/main/resources/db/migration/V1__create_books.sql`:

```sql
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(160) NOT NULL,
    author VARCHAR(120) NOT NULL
);
```

The identity type and migration syntax must match the target database. In environments using Flyway, `ddl-auto: validate` lets Hibernate verify mappings against the schema rather than automatically modifying the schema on startup.

### 9.2. Verify Configuration

- The `memory` profile must select exactly one `InMemoryBookCatalogStore`.
- The `jpa` profile must select exactly one `JpaBookCatalogStore`.
- Do not inject `SpringDataBookRepository` into the service or Controller.
- Load database credentials from secrets/environment variables; do not commit them into source control.
- Migrations must run before the JPA adapter accesses the table.

## 10. Step 7 — Keep the Controller and Views Stable

The Controller depends only on `BookCatalogService`. Swapping adapters does not require modifying routes or templates.

### 10.1. Form Object

```java
package com.example.books.web;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class CreateBookForm {
    @NotBlank
    @Size(max = 160)
    private String title;

    @NotBlank
    @Size(max = 120)
    private String author;

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getAuthor() { return author; }
    public void setAuthor(String author) { this.author = author; }
}
```

### 10.2. Controller

```java
package com.example.books.web;

import com.example.books.application.BookCatalogService;
import com.example.books.domain.Book;
import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
@RequestMapping("/books")
public class BookController {
    private final BookCatalogService catalog;

    public BookController(BookCatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping
    public String list(Model model) {
        model.addAttribute("books", catalog.list());
        return "books/list";
    }

    @GetMapping("/new")
    public String newBook(Model model) {
        model.addAttribute("form", new CreateBookForm());
        return "books/new";
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        model.addAttribute("book", catalog.get(id));
        return "books/detail";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateBookForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            return "books/new";
        }

        Book created = catalog.create(form.getTitle(), form.getAuthor());
        redirect.addFlashAttribute("notice", "Book added.");
        return "redirect:/books/" + created.id();
    }
}
```

`BindingResult` is placed immediately after the validated object so Spring attaches errors to the right form. If the project enables Spring Security, POST requests need a CSRF token per configuration. Do not remove authentication or CSRF to simplify the example.

### 10.3. Mapping Not-Found Errors

```java
import com.example.books.domain.BookNotFoundException;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;

@ControllerAdvice
public class BookPageExceptionHandler {
    @ExceptionHandler(BookNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public String notFound() {
        return "errors/404";
    }
}
```

Import `BookNotFoundException` and `HttpStatus` from their respective packages. The exception handler returns an error View for HTML requests. If the application also exposes an API, provide appropriate JSON error mapping rather than returning an HTML template to API clients.

### 10.4. List Template

`templates/books/list.html` can contain:

```html
<main>
  <h1>Book Catalog</h1>
  <a th:href="@{/books/new}">Add book</a>

  <p th:if="${#lists.isEmpty(books)}" id="empty-state">
    No books yet. Add the first book.
  </p>

  <table th:unless="${#lists.isEmpty(books)}" id="book-table">
    <thead>
      <tr><th>Title</th><th>Author</th></tr>
    </thead>
    <tbody>
      <tr th:each="book : ${books}">
        <td>
          <a th:href="@{/books/{id}(id=${book.id})}"
             th:text="${book.title}">Title</a>
        </td>
        <td th:text="${book.author}">Author</td>
      </tr>
    </tbody>
  </table>
</main>
```

### 10.5. Form Template

`templates/books/new.html`:

```html
<main>
  <h1>Add Book</h1>
  <form th:action="@{/books}" th:object="${form}" method="post">
    <label for="title">Title</label>
    <input id="title" type="text" th:field="*{title}">
    <p th:if="${#fields.hasErrors('title')}"
       th:errors="*{title}" class="field-error"></p>

    <label for="author">Author</label>
    <input id="author" type="text" th:field="*{author}">
    <p th:if="${#fields.hasErrors('author')}"
       th:errors="*{author}" class="field-error"></p>

    <button type="submit">Save book</button>
  </form>
</main>
```

The templates only read `books`, `book`, and `form`. No template needs to know about `BookCatalogStore`, JPA entities, or which profile is enabled.

### Step Completion Criterion

When switching between the `memory` and `jpa` profiles, the Controller keeps the same constructor, routes do not change, and templates continue to use the same Model attributes.

## 11. Step 8 — Test Each Adapter's Contract

Each adapter must obey the same port semantics. Verify at least:

1. `insert()` returns a book with an ID.
2. `findById(id)` finds the newly inserted book.
3. A non-existent ID returns `Optional.empty()`.
4. `findAll()` returns all inserted books.
5. Title and author contents are not altered beyond domain trimming rules.

Example direct test for the in-memory adapter:

```java
class InMemoryBookCatalogStoreTest {
    private final InMemoryBookCatalogStore store =
        new InMemoryBookCatalogStore();

    @Test
    void insertedBookCanBeFoundById() {
        Book saved = store.insert(
            new Book(null, "Clean Code", "Robert C. Martin")
        );

        assertNotNull(saved.id());
        assertEquals(saved, store.findById(saved.id()).orElseThrow());
    }

    @Test
    void missingBookReturnsEmpty() {
        assertTrue(store.findById(999L).isEmpty());
    }
}
```

For the JPA adapter, use `@DataJpaTest`, a test database, and import `JpaBookCatalogStore`. Example test skeleton:

```java
import com.example.books.domain.Book;
import com.example.books.port.BookCatalogStore;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@DataJpaTest
@ActiveProfiles("jpa")
@TestPropertySource(properties = {
    "spring.datasource.url=jdbc:h2:mem:books-test;DB_CLOSE_DELAY=-1",
    "spring.datasource.driver-class-name=org.h2.Driver",
    "spring.datasource.username=sa",
    "spring.datasource.password="
})
@Import(JpaBookCatalogStore.class)
class JpaBookCatalogStoreTest {
    @Autowired
    BookCatalogStore store;

    @Test
    void insertedBookCanBeFoundById() {
        Book saved = store.insert(
            new Book(null, "Clean Code", "Robert C. Martin")
        );

        assertNotNull(saved.id());
        assertEquals(saved, store.findById(saved.id()).orElseThrow());
    }
}
```

Ensure the test runtime includes H2 or a suitable test database and that migrations/schema are set up for the test configuration. If Flyway creates the schema, avoid letting Hibernate generate a different schema from production. `@DataJpaTest` typically runs tests in a transaction and rolls back afterward; this is useful for data isolation.

### 11.1. Create Shared Contract Tests

When there are multiple adapters, group common cases into a shared contract test suite so both implementations must satisfy the same requirements. You can create an abstract test class containing the assertions and supply the fixture/store for each implementation. For JPA, the fixture needs to be created within the Spring test context; for in-memory, a fresh instance can be created per test.

Do not add a test-only `clearAll()` method to the business port if the application has no requirement to delete the entire catalog. Use a fixture or reset mechanism in the test adapter instead.

## 12. Step 9 — Test UI Behavior After Swapping Adapters

MVC tests should continue verifying the same contract, independent of the storage adapter:

| Scenario | Assertion |
|---|---|
| GET `/books` | 200, View `books/list`, Model contains `books` |
| Empty list | HTML contains `empty-state`, does not contain `book-table` |
| Non-empty list | HTML displays exact title/author and link to detail |
| GET existing `/books/{id}` | 200, View `books/detail`, Model contains `book` |
| GET non-existent ID | 404 and error View per contract |
| POST form missing title | Re-renders `books/new`, includes field error, does not insert |
| POST valid form | Redirects to `/books/{id}` and book can be viewed |

Controller slice tests using a mock service lock down routes and mappings. Template integration tests use the real template engine to verify rendered HTML. Adapter tests verify persistence. These three test types complement each other without needing to cram everything into one massive test.

### 12.1. Testing Validation

```java
@Test
void invalidTitleReturnsTheSameForm() throws Exception {
    mockMvc.perform(post("/books")
            .param("title", " ")
            .param("author", "Robert C. Martin"))
        .andExpect(status().isOk())
        .andExpect(view().name("books/new"))
        .andExpect(model().attributeHasFieldErrors("form", "title"));

    then(catalog).shouldHaveNoInteractions();
}
```

This test verifies that validation at the web boundary runs before calling the use case. If Spring Security is enabled, include a principal and CSRF token per configuration.

### 12.2. Testing Rendered HTML

For template integration tests, send requests through an application configured with Thymeleaf and inspect the rendered HTML. Example using Jsoup:

```java
MvcResult result = mockMvc.perform(get("/books"))
    .andExpect(status().isOk())
    .andReturn();

Document html = Jsoup.parse(result.getResponse().getContentAsString());
assertEquals("Book Catalog", html.selectFirst("h1").text());
assertNotNull(html.selectFirst("#empty-state"));
```

This example covers the empty state. For a non-empty list, verify the table, row count, contents, and detail links. You do not need to compare the entire HTML string if whitespace or decorative classes are not part of the contract.

### 12.3. Run the Same UI Test Suite on Both Profiles

Create two integration test configurations or two runs of the same test suite:

- The `memory` profile to test pages with `InMemoryBookCatalogStore`.
- The `jpa` profile with a test database to test the same routes and templates through `JpaBookCatalogStore`.

Do not change UI test assertions just because the adapter changed. If you must alter a View name, Model attribute, or message due to changing persistence, revisit the design: the UI is coupled to a storage implementation somewhere.

## 13. Step 10 — Run and Observe the Application

Run the application with the `memory` profile, add a few books, and try restarting. You will see that in-memory data disappears after the process stops. This is expected behavior.

Next, run with the `jpa` profile, database configuration, and migrations. Add a book, restart the application, and reopen the list. The data must still exist.

During inspection, verify:

- Which profile is active.
- Which adapter bean Spring injects into `BookCatalogService`.
- Whether database migrations ran successfully.
- Whether GET/POST requests return the same statuses, routes, and Views as before.
- Whether database errors are handled safely without leaking SQL/credentials into HTML.
- Whether query latency and query counts are reasonable.

Do not log database passwords or sensitive content. If an error occurs, use application logs and exception types for diagnosis; do not expose connection details in user responses.

## 14. Completion Criteria

Mark the exercise complete when all of the following conditions are met:

- [ ] `Book` exists independently of JPA and Spring MVC.
- [ ] Port `BookCatalogStore` describes the required storage operations.
- [ ] `BookCatalogService` depends on the port, not on concrete adapters.
- [ ] Both `InMemoryBookCatalogStore` and `JpaBookCatalogStore` implement the port.
- [ ] Profiles select only one adapter per run.
- [ ] The Controller does not inject Spring Data repositories or JPA entities.
- [ ] Routes, View names, and Model attributes remain unchanged.
- [ ] Validation, empty state, detail 404, and redirects still work properly.
- [ ] Adapter tests verify the same contract.
- [ ] UI tests run under both profiles or have equivalent integration evidence.
- [ ] JPA data survives restarts; in-memory data is lost on restart as expected.
- [ ] Schema migrations are managed and do not rely on `ddl-auto: update` in production.

## 15. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| Spring reports `BookCatalogStore` not found | Profile not enabled or adapter not scanned | Check active profile and component scan packages |
| Two `BookCatalogStore` beans found | Both `memory` and `jpa` enabled simultaneously | Select only one profile or use explicit adapter selection config |
| Controller does not render template | Mistakenly used `@RestController` or returned body instead of View name | Check annotations and return types |
| List page has no data | Adapter using a different profile or database is empty | Confirm actual bean and seed/test data |
| Data disappears after restart | Using the in-memory adapter | Switch to the JPA profile and a durable database |
| JPA reports missing table | Migration has not run or table/column names mismatch | Check Flyway history and schema |
| JPA fails schema validation | Improper `ddl-auto` setting | Use migrations and `validate` in JPA environments |
| Validation errors do not appear | Missing `@Valid`, misplaced `BindingResult`, or wrong form name in template | Check Controller and `th:object` |
| UI tests break when switching adapters | Tests depend on seed data or inconsistent adapter semantics | Use stable fixtures and port contract tests |

### 15.1. Why Not Inject `JpaRepository` into the Controller?

If the Controller directly calls a Spring Data repository, the web layer knows the storage technology and may depend on entities. When swapping databases or adding caching, the Controller has to change. Separating ports and adapters lets the Controller depend only on use cases, while the adapter handles translation between domain and persistence.

### 15.2. Why Not Put `@Profile` in the Controller?

The Controller should not decide the storage implementation. Profiles belong to the application's composition root configuration, where Spring selects the appropriate bean. Placing profile conditions inside the Controller couples HTTP flows to the environment and duplicates UI behavior.

### 15.3. Why Doesn't an In-Memory Adapter Replace a Database in Production?

An in-memory adapter lacks durability across restarts, does not share state across multiple instances, and does not provide database-grade transactions or locking. It is suitable for demos or certain tests, not as a production choice merely because it implements the same interface.

## 16. Extension Challenges

After completing both adapters, choose one challenge:

**Challenge A — Add a JDBC Adapter:** create `JdbcBookCatalogStore` using `JdbcTemplate`, still implementing `BookCatalogStore`. Re-run contract tests and UI tests without modifying the Controller or templates.

**Challenge B — Add Pagination:** extend the port with a query taking explicit `page`, `size`, and sort. Ensure the in-memory and JPA adapters share the same semantics, cap page size, and preserve stable ordering.

**Challenge C — Add Book Update:** add an update use case. Clearly define `save`/`update` semantics, handle non-existent IDs, and test the same contract across both adapters.

**Challenge D — Add Migration Testing:** create a clean test database, run Flyway from scratch, and verify the JPA adapter works against the fresh schema. Do not rely on leftover schema from previous runs.

## 17. Self-Assessment Questions

1. Why should the Controller depend on `BookCatalogService` instead of `JpaRepository`?
2. Is `BookCatalogStore` a port or an adapter? Is `JpaBookCatalogStore` a port or an adapter?
3. Why should `Book` and `BookEntity` be kept separate in this exercise?
4. When switching from in-memory to JPA, which parts of MVC need to change and which must stay unchanged?
5. Why can the same UI tests run under both profiles?
6. Why can't an in-memory adapter prove database transaction rollback?
7. When a use case must write to multiple tables, where should the transaction boundary sit?
8. Why should schema migrations be managed independently of adapter selection?
9. If adding a JSON API, should API DTOs be reused directly as HTML View Models? Why or why not?
10. What conditions must be verified before using a new adapter in production?

## Conclusion

You replaced the storage layer by placing a port between the application service and persistence, then providing two adapters sharing the same contract. The Controller and Views continue using the same routes, Model attributes, templates, and validation; Spring Profiles decide which adapter is injected. Adapter tests verify storage semantics, while MVC/template tests protect user-visible behavior. When introducing a new storage technology, verify contracts, migrations, transactions, concurrency, and durability before deployment. The goal of layering is not just making databases easier to swap, but keeping the UI and business logic decoupled from storage details.
