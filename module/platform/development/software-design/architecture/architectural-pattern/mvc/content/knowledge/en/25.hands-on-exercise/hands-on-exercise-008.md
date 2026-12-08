# Adding Tests to Protect MVC Boundaries

In this hands-on exercise, you will add a create-book flow to a library management application and write tests that protect each boundary of MVC. The goal is not to mock every class or verify every internal method call. Each test group verifies a contract that its component is responsible for: the Controller receives HTTP requests and returns proper responses, the Application Service enforces business rules, the Repository maps data accurately, and an integration test confirms the pieces work together.

When finished, you will have a test suite fast enough to run frequently and close enough to the real system to catch bugs at the boundaries between layers.

## 1. Practice Objectives

After this exercise, you will be able to:

- Distinguish unit tests, MVC slice tests, repository integration tests, and full application integration tests.
- Verify routes, HTTP methods, form binding, validation, View names, and redirects using MockMvc.
- Test business rules in an Application Service without starting a Spring context.
- Test Repository mappings and queries using a test database.
- Verify that a request flowing through Controller, Service, and Repository produces durable data.
- Choose contract-focused assertions and avoid coupling tests to implementation details.

## 2. Context and Functional Requirements

The library management application needs to let librarians create a new book title. A book has the following fields:

| Field | Rules |
|---|---|
| `title` | Required, max 200 characters |
| `author` | Required, max 160 characters |
| `isbn` | Required, max 20 characters; stored normalized without hyphens or spaces |

User flow:

1. Open `GET /books/new` to view the form.
2. Enter title, author, and ISBN.
3. Submit `POST /books`.
4. If the data is valid and the ISBN does not exist yet, save the book and redirect to `/books`.
5. If validation fails, re-render `books/form` and display field errors.
6. If the ISBN already exists, re-render the form with an error on the ISBN field.

Assume the application uses Spring Boot, Spring MVC, Thymeleaf, Spring Data JPA, and Spring Security. Test examples use Spring Boot 3.4+ with `@MockitoBean`; if your project uses an older Spring Boot version, substitute `@MockBean` accordingly.

## 3. Identifying Boundaries to Protect

Before writing tests, trace the request path and identify the contract at each boundary:

```mermaid
flowchart TD
    B[Browser: POST /books] --> C[BookController]
    C --> V[Bind form + validate]
    V -->|Invalid| H[Return books/form with errors]
    V -->|Valid| S[BookApplicationService]
    S --> P[Normalize ISBN + duplicate rule]
    P --> R[BookRepository]
    R --> DB[(Database)]
    DB --> R
    R --> S
    S --> C
    C --> D[Redirect /books]
```

| Boundary | Contract to Protect | Suitable Test Type |
|---|---|---|
| HTTP → Controller | URL, method, parameter binding, validation, status, and View | `@WebMvcTest` + MockMvc |
| Controller → Application Service | Call use case only when request is valid; pass accurate data | MVC slice test with mocked Service |
| Application Service → Domain/Repository | Normalize ISBN, reject duplicates, save accurate data | JUnit + Mockito |
| Repository → Database | Entity mapping, unique constraint, and derived queries | `@DataJpaTest` |
| Full request lifecycle | Filters, MVC, Service, transactions, and persistence working together | `@SpringBootTest` + MockMvc |

Each test should focus on a single boundary. A full integration test does not replace fast unit tests; an MVC test mocking the Service does not prove data was actually persisted.

## 4. Preparing the Source Structure

You can organize components by feature:

```text
src/main/java/com/example/library/
  book/
    web/
      BookController.java
      CreateBookForm.java
    application/
      BookApplicationService.java
      CreateBookCommand.java
      DuplicateIsbnException.java
    domain/
      Book.java
    persistence/
      BookRepository.java

src/main/resources/
  templates/
    books/
      form.html

src/test/java/com/example/library/book/
  web/
    BookControllerWebTest.java
  application/
    BookApplicationServiceTest.java
  persistence/
    BookRepositoryTest.java
  BookCreationFlowIT.java
```

Package names can vary by project. What matters is that tests clearly reflect the boundary they verify.

### Required Dependencies

Commonly used starters:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-thymeleaf</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If the project manages dependencies with Gradle or a version catalog, add the equivalent dependencies instead of copying Maven XML. If production uses PostgreSQL or another engine, include tests against the same engine using Testcontainers for database-dependent behavior.

## 5. Creating the Form Object for the Web Boundary

Do not bind requests directly to JPA entities. The form object contains only fields the user is permitted to enter:

```java
public class CreateBookForm {
    @NotBlank(message = "Book title must not be blank.")
    @Size(max = 200, message = "Book title must be at most 200 characters.")
    private String title;

    @NotBlank(message = "Author must not be blank.")
    @Size(max = 160, message = "Author name must be at most 160 characters.")
    private String author;

    @NotBlank(message = "ISBN must not be blank.")
    @Size(max = 20, message = "ISBN must be at most 20 characters.")
    private String isbn;

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getAuthor() { return author; }
    public void setAuthor(String author) { this.author = author; }
    public String getIsbn() { return isbn; }
    public void setIsbn(String isbn) { this.isbn = isbn; }
}
```

The form object belongs to the presentation boundary. It uses validation annotations to check surface input before calling the use case. ISBN normalization and duplicate checks reside in the Application Service.

## 6. Creating the Model and Repository

Entity:

```java
@Entity
@Table(
    name = "books",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_books_isbn",
        columnNames = "isbn"))
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 160)
    private String author;

    @Column(nullable = false, length = 20)
    private String isbn;

    protected Book() {
    }

    public Book(String title, String author, String isbn) {
        this.title = title;
        this.author = author;
        this.isbn = isbn;
    }

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public String getAuthor() { return author; }
    public String getIsbn() { return isbn; }
}
```

Repository:

```java
public interface BookRepository extends JpaRepository<Book, Long> {
    boolean existsByIsbn(String isbn);
}
```

A database unique constraint is the final defense preventing two concurrent requests from creating the same ISBN. Checking `existsByIsbn` in the Service improves normal feedback, but pre-insert checking alone does not eliminate race conditions between two transactions.

## 7. Creating the Application Service and Command

The Command expresses the data the use case needs:

```java
public record CreateBookCommand(
        String title,
        String author,
        String isbn) {
}
```

Business exception:

```java
public class DuplicateIsbnException extends RuntimeException {
    public DuplicateIsbnException() {
        super("A book with this ISBN already exists.");
    }
}
```

Application Service:

```java
@Service
public class BookApplicationService {
    private final BookRepository bookRepository;

    public BookApplicationService(BookRepository bookRepository) {
        this.bookRepository = bookRepository;
    }

    @Transactional
    public void create(CreateBookCommand command) {
        String isbn = normalizeIsbn(command.isbn());

        if (bookRepository.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException();
        }

        Book book = new Book(
                command.title().trim(),
                command.author().trim(),
                isbn);
        bookRepository.save(book);
    }

    private String normalizeIsbn(String value) {
        return value.replace("-", "").replace(" ", "").trim();
    }
}
```

The Service enforces application rules: normalizing input and rejecting already existing ISBNs. In a real system, unique constraint errors raised by two racing requests must also be mapped into an appropriate business response; do not rely solely on `existsByIsbn` to guarantee uniqueness.

## 8. Creating a Thin Controller

The Controller handles HTTP, form binding, and selecting Views or redirects:

```java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookApplicationService bookService;

    public BookController(BookApplicationService bookService) {
        this.bookService = bookService;
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("form", new CreateBookForm());
        return "books/form";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateBookForm form,
            BindingResult bindingResult) {

        if (bindingResult.hasErrors()) {
            return "books/form";
        }

        CreateBookCommand command = new CreateBookCommand(
                form.getTitle(),
                form.getAuthor(),
                form.getIsbn());

        try {
            bookService.create(command);
            return "redirect:/books";
        } catch (DuplicateIsbnException exception) {
            bindingResult.rejectValue(
                    "isbn", "duplicate", "This ISBN already exists.");
            return "books/form";
        }
    }
}
```

`BindingResult` immediately follows the form object so Spring binds binding and validation errors to the right object. When the form is invalid, the Service is never called. When the ISBN duplicates, the error is attached to the `isbn` field for the View to display.

This example handles the domain exception `DuplicateIsbnException` thrown inside the Service. Unique constraint violations from race conditions may happen at flush/commit time outside the Service method body; production code needs an exception handler at the proper transaction boundary to map that error to the same response contract.

Minimal template `templates/books/form.html`:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Create Book</title>
</head>
<body>
<main>
    <h1>Create New Book</h1>
    <form th:action="@{/books}" th:object="${form}" method="post">
        <label for="title">Book Title</label>
        <input id="title" type="text" th:field="*{title}">
        <p th:if="${#fields.hasErrors('title')}" th:errors="*{title}"></p>

        <label for="author">Author</label>
        <input id="author" type="text" th:field="*{author}">
        <p th:if="${#fields.hasErrors('author')}" th:errors="*{author}"></p>

        <label for="isbn">ISBN</label>
        <input id="isbn" type="text" th:field="*{isbn}">
        <p th:if="${#fields.hasErrors('isbn')}" th:errors="*{isbn}"></p>

        <button type="submit">Save book</button>
    </form>
</main>
</body>
</html>
```

If Spring Security enables CSRF, the form must submit a CSRF token. Thymeleaf/Spring Security may insert the token automatically in integrated configurations; otherwise, add a hidden field according to your application configuration. The POST tests below use `.with(csrf())` to supply a test token.

## 9. Testing the Controller with `@WebMvcTest`

MVC slice tests focus on the presentation boundary. Spring loads the Controller and necessary MVC infrastructure; the Application Service is mocked so tests do not depend on a database.

```java
@WebMvcTest(BookController.class)
class BookControllerWebTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    BookApplicationService bookService;

    @Test
    @WithMockUser(roles = "LIBRARIAN")
    void getNewFormReturnsFormView() throws Exception {
        mockMvc.perform(get("/books/new"))
                .andExpect(status().isOk())
                .andExpect(view().name("books/form"))
                .andExpect(model().attributeExists("form"));
    }

    @Test
    @WithMockUser(roles = "LIBRARIAN")
    void invalidFormDoesNotCallApplicationService() throws Exception {
        mockMvc.perform(post("/books")
                        .with(csrf())
                        .param("title", " ")
                        .param("author", "Nguyen An")
                        .param("isbn", "9780000000000"))
                .andExpect(status().isOk())
                .andExpect(view().name("books/form"))
                .andExpect(model().attributeHasFieldErrors("form", "title"));

        then(bookService).shouldHaveNoInteractions();
    }

    @Test
    @WithMockUser(roles = "LIBRARIAN")
    void validFormCallsUseCaseAndRedirects() throws Exception {
        mockMvc.perform(post("/books")
                        .with(csrf())
                        .param("title", "Software Design")
                        .param("author", "Nguyen An")
                        .param("isbn", "9780000000000"))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/books"));

        then(bookService).should().create(new CreateBookCommand(
                "Software Design", "Nguyen An", "9780000000000"));
    }

    @Test
    @WithMockUser(roles = "LIBRARIAN")
    void duplicateIsbnReturnsFieldError() throws Exception {
        willThrow(new DuplicateIsbnException())
                .given(bookService)
                .create(any(CreateBookCommand.class));

        mockMvc.perform(post("/books")
                        .with(csrf())
                        .param("title", "Software Design")
                        .param("author", "Nguyen An")
                        .param("isbn", "9780000000000"))
                .andExpect(status().isOk())
                .andExpect(view().name("books/form"))
                .andExpect(model().attributeHasFieldErrors("form", "isbn"));
    }
}
```

Common static imports:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willThrow;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

Common annotation/type imports in test classes include `org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest`, `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.test.context.bean.override.mockito.MockitoBean`, `org.springframework.security.test.context.support.WithMockUser`, and `org.springframework.test.web.servlet.MockMvc`.

`@MockitoBean` was introduced in Spring Framework 6.2 and is used in Spring Boot 3.4+. For older Spring Boot projects, use `@MockBean` from Spring Boot Test. `@WithMockUser` and `.with(csrf())` require the `spring-security-test` dependency; roles must match the route security rules in the application.

For the `roles = "LIBRARIAN"` examples to be meaningful, assume the application has a route security rule similar to:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/books/**").hasRole("LIBRARIAN")
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
```

This configuration snippet requires imports `org.springframework.context.annotation.Bean`, `org.springframework.security.config.Customizer`, `org.springframework.security.config.annotation.web.builders.HttpSecurity`, and `org.springframework.security.web.SecurityFilterChain`.

If your project configures URL authorization or method security differently, keep your real policy and adjust the test users/roles to match.

These tests protect what users and clients rely on: GET form works, invalid forms do not call the use case, valid forms call the right command and redirect, and duplicate ISBNs display field errors. They do not verify whether the template has nice CSS or whether the Service actually writes to the database; those belong to other tests.

## 10. Testing the Application Service with JUnit and Mockito

Service tests do not need to start Spring. We mock the Repository and verify normalization rules, duplicate ISBN rejection, and persisted data.

```java
@ExtendWith(MockitoExtension.class)
class BookApplicationServiceTest {
    @Mock
    BookRepository bookRepository;

    @InjectMocks
    BookApplicationService bookService;

    @Test
    void normalizesIsbnAndTrimsBookFieldsBeforeSaving() {
        given(bookRepository.existsByIsbn("9780000000000"))
                .willReturn(false);

        bookService.create(new CreateBookCommand(
                " Software Design ",
                " Nguyen An ",
                "978-0-000000-00-0"));

        ArgumentCaptor<Book> captor = ArgumentCaptor.forClass(Book.class);
        then(bookRepository).should().save(captor.capture());

        Book saved = captor.getValue();
        assertThat(saved.getTitle()).isEqualTo("Software Design");
        assertThat(saved.getAuthor()).isEqualTo("Nguyen An");
        assertThat(saved.getIsbn()).isEqualTo("9780000000000");
    }

    @Test
    void duplicateIsbnIsRejectedWithoutSaving() {
        given(bookRepository.existsByIsbn("9780000000000"))
                .willReturn(true);

        assertThatThrownBy(() -> bookService.create(new CreateBookCommand(
                "Software Design",
                "Nguyen An",
                "978-0-000000-00-0")))
                .isInstanceOf(DuplicateIsbnException.class);

        then(bookRepository).should(never()).save(any(Book.class));
    }
}
```

Common static imports:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.never;
```

Add `import org.mockito.ArgumentCaptor` for the `captor` variable in the first test.

The first test verifies normalization rules and the data sent across the persistence boundary. The second test verifies duplicate ISBNs are rejected before saving. There is no need to test the private `normalizeIsbn` method directly; verify the public outcome of the use case.

## 11. Testing the Repository with `@DataJpaTest`

Repository tests verify entity mapping and derived queries against real JPA. `@DataJpaTest` creates a persistence slice and typically uses an embedded database if present on the classpath.

```java
@DataJpaTest
class BookRepositoryTest {
    @Autowired
    BookRepository bookRepository;

    @Test
    void existsByIsbnFindsPersistedBook() {
        bookRepository.saveAndFlush(new Book(
                "Software Design",
                "Nguyen An",
                "9780000000000"));

        assertThat(bookRepository.existsByIsbn("9780000000000"))
                .isTrue();
        assertThat(bookRepository.existsByIsbn("9781111111111"))
                .isFalse();
    }

    @Test
    void databaseRejectsDuplicateIsbn() {
        bookRepository.saveAndFlush(new Book(
                "First Book", "Author A", "9780000000000"));

        assertThatThrownBy(() -> {
            bookRepository.saveAndFlush(new Book(
                    "Second Book", "Author B", "9780000000000"));
        }).isInstanceOf(DataIntegrityViolationException.class);
    }
}
```

This test protects both the derived query `existsByIsbn` and the database unique constraint. `saveAndFlush` forces SQL execution immediately during the test so the constraint is checked at the assertion site. `@DataJpaTest` typically rolls back test transactions after execution.

The test class needs `import org.springframework.dao.DataIntegrityViolationException` to assert the Spring-translated constraint error.

If production uses PostgreSQL, H2 may not reproduce every nuance regarding data types, collations, constraints, or transactions. When behavior depends on the database engine, run additional tests using Testcontainers with the same database type.

## 12. Full Integration Test for the Create-Book Flow

The tests above verify individual boundaries. Add a test that boots the full application to confirm wiring, filters, MVC, Service, Repository, and database work together.

```java
@SpringBootTest
@AutoConfigureMockMvc
class BookCreationFlowIT {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    BookRepository bookRepository;

    @Test
    @WithMockUser(roles = "LIBRARIAN")
    void createsBookThroughHttpAndPersistsIt() throws Exception {
        String isbn = "978" + ThreadLocalRandom.current()
                .nextLong(1_000_000_000L, 10_000_000_000L);

        mockMvc.perform(post("/books")
                        .with(csrf())
                        .param("title", "Software Design")
                        .param("author", "Nguyen An")
                        .param("isbn", isbn))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/books"));

        assertThat(bookRepository.existsByIsbn(isbn)).isTrue();
    }
}
```

This test uses `java.util.concurrent.ThreadLocalRandom` to generate a 10-digit numeric suffix; add the corresponding import in the test file. Data is generated uniquely per run while preserving the numeric format of the example ISBN.

The test uses a unique ISBN so it can run repeatedly without data collisions. Do not annotate this test with `@Transactional` if the goal is to observe request commits; let the Service transaction commit and then query back via the Repository. The test profile configuration must use a dedicated database and never connect to production.

Full integration tests are slower than slice/unit tests, so only a few tests representing critical journeys are needed. Do not convert every Controller test into `@SpringBootTest`.

## 13. Protecting Error and Security Contracts

Beyond the happy path, add boundary tests that directly affect users:

| Scenario | Where to Test? | Key Assertions |
|---|---|---|
| Missing title | MVC slice | Field error appears; Service is not called |
| Title exceeds limit | MVC slice | Form is returned with `title` error |
| Duplicate ISBN after normalization | Service + MVC | Service throws domain error; Controller shows `isbn` error |
| POST missing CSRF token | MVC/security integration | Request is rejected per Spring Security config |
| Unauthenticated user accesses protected route | MVC/security integration | Redirects to login or `401` per contract |
| User without librarian role | MVC/security integration | `403 Forbidden` |
| Database rejects unique constraint | Repository/integration | Error maps to proper response, no stack trace returned |

For security tests, use principals and roles matching real configuration. `@WithMockUser` creates a mock user for testing; it does not prove that real login configuration or external identity providers work. Testing real login flows requires a separate integration/E2E test.

## 14. Assertions You Should and Should Not Write

Good tests protect stable behavior. Good examples:

- `status().is3xxRedirection()` and `redirectedUrl("/books")`.
- `view().name("books/form")`.
- `model().attributeHasFieldErrors("form", "title")`.
- `BookApplicationService` is not called when the form is invalid.
- The Repository receives a `Book` with a normalized ISBN.
- The database rejects duplicate ISBNs.

Assertions that make tests brittle:

- Checking the exact invocation order of every private/helper method.
- Checking exact call counts for `save()` when the contract does not require it.
- Comparing full HTML strings when only View and Model matter.
- Mocking the Controller inside Service tests or mocking the Repository inside Repository tests.
- Using `@SpringBootTest` for every test solely because initial setup feels simpler.

Verifying collaborator calls at the Controller–Service or Service–Repository boundary is fine when it represents an important contract. Avoid asserting internal steps that do not affect outcomes.

## 15. Extension Exercises

Once the baseline test suite is complete, extend it yourself:

1. Add a book list page and verify GET returns the right View and Model attributes.
2. Add pagination; test page number, page size, and sorting per the public contract.
3. Restrict book creation to `LIBRARIAN`; test that users without the role receive `403`.
4. Simulate a race condition creating the same ISBN; confirm the unique constraint protects the database and the error maps properly.
5. Add a REST endpoint for creating books; reuse the Application Service while separately testing JSON responses, status `201`, and `Location`.
6. Add a browser E2E test for opening the form, entering data, and seeing the success notice.

Do not add new abstractions or tests merely to inflate counts. Every added test should protect a specific contract or risk.

## 16. Completion Criteria

Mark this exercise complete when:

- [ ] `GET /books/new` returns the form and proper Model attribute.
- [ ] Invalid forms are returned with field errors.
- [ ] The Controller does not call the Service when validation fails.
- [ ] Valid forms invoke the right `CreateBookCommand` and redirect per contract.
- [ ] Duplicate ISBNs produce an error on the ISBN field.
- [ ] The Service normalizes ISBNs and rejects duplicates.
- [ ] Repository tests confirm derived queries work.
- [ ] Database tests confirm the unique constraint.
- [ ] Full integration tests confirm requests persist real data in the test database.
- [ ] Security tests cover CSRF and access permissions if Spring Security is enabled.
- [ ] Tests can run independently without depending on execution order or another test's data.

## 17. Running and Reading Test Results

Run the entire suite using the project wrapper. With Maven:

```bash
./mvnw test
```

With Gradle:

```bash
./gradlew test
```

The name `BookCreationFlowIT` is commonly used for integration tests executed by Maven Failsafe or a dedicated `integrationTest` task. If the project uses Maven Failsafe, run `./mvnw verify`; if using Gradle, run the configured integration test task. If there is no separate test group yet, rename the class to match your current test convention or configure the runner so `*IT` classes actually execute. When a test fails, read the first meaningful assertion and log; do not hastily increase timeouts or add sleeps to turn tests green.

Verify three things in the report:

1. MVC slice tests run fast and do not require a database.
2. Service unit tests do not start a Spring context.
3. Repository and full integration tests use a test database with isolated data and clear cleanup.

## 18. Practice Summary

A solid MVC test suite does not need a single test traversing every layer for every scenario. Protect each contract at its proper boundary: MockMvc verifies HTTP, binding, validation, and Views; unit tests verify use cases and business rules; `@DataJpaTest` verifies persistence; and a small number of full integration tests verify real wiring and transactions. This separation makes failures quick to pinpoint, keeps tests decoupled from internal structure, and lets the application evolve layer by layer while preserving promised user behavior.
