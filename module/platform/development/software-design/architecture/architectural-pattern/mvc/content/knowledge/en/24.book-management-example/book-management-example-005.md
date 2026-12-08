# Organizing Application Services and Repositories

In the book management example, the Controller receives user requests, the View renders forms or lists, and the Model holds book state and rules. To keep these three parts from depending directly on the database or on each other, the application needs two coordinating components: the **application service** and the **repository**.

The Java snippets below illustrate a Spring MVC/JPA structure and omit imports, exception declarations, and unrelated configuration. Treat them as pieces of the same example rather than a project that compiles verbatim just by pasting everything into a single file.

An application service executes a use case such as adding a book, editing details, searching, or archiving a book title. It orchestrates the steps, defines the transaction boundary, invokes Model rules, and asks the repository to read/write data. The repository provides data access in the language of the book management domain while hiding SQL, JPA, or DBMS details.

When organized properly, the Controller does not have to call multiple repositories itself and stitch business rules together; the Model does not need to know about HTTP; and the View does not need to know about entities or SQL. Classes can be tested separately and evolve more independently.

## 1. Book Management Example Context

Suppose the application manages a book catalog with the following features:

- Add a book title with ISBN, title, author, category, and initial copies.
- View details of a book title.
- Edit descriptive information.
- Increase or decrease the number of copies in stock.
- Search and filter the book list.
- Archive a discontinued or no-longer-used book title.

A book record may contain:

| Attribute | Meaning |
|---|---|
| `id` | Internal identifier |
| `isbn` | Normalized ISBN |
| `title` | Book title |
| `author` | Author |
| `category` | Category |
| `publishedYear` | Publication year |
| `totalCopies` | Total managed copies |
| `availableCopies` | Number of copies currently available for use |
| `archived` | Whether the book has been archived |
| `version` | Version used for optimistic locking |

In a real library system, a book title and individual physical copies are usually two separate concepts. This example manages simple stock counts on the book title to focus on organizing application services and repositories. If you need to manage barcodes, individual copy conditions, borrowers, and loan history, model `BookCopy` and `Loan` separately.

## 2. Separation of Responsibilities

The processing flow should have clear boundaries:

```mermaid
flowchart TD
    U["Librarian"] --> V["View: form / list"]
    V --> C["BookController"]
    C --> A["Application Service"]
    A --> M["Book Model / Domain Rules"]
    A --> R["BookRepository"]
    R --> DB[("Database")]
    DB --> R
    R --> A
    A --> C
    C --> V
```

| Component | Responsibility | Example |
|---|---|---|
| Controller | Receive requests, bind input, call use cases, and choose responses | `BookController` |
| Application service | Orchestrate use cases, transactions, authorization, and application results | `CreateBookService` |
| Domain Model | Protect invariants and execute valid state transitions | `Book.increaseStock()` |
| Repository | Load and persist aggregates or projections | `BookRepository` |
| View/Presenter | Render data tailored to the screen | `BookListView` |

The application service should not become the place holding all book rules. It orchestrates the use case; rules such as non-negative copy counts, valid ISBNs, or rejecting negative stock increases should be protected in the Model/domain. The repository does not decide on its own whether a book can be archived; it simply performs persistence operations as requested.

## 3. Application Services Represent Use Cases

An application service typically focuses on a meaningful business action. For example:

- `CreateBookService`: add a new book.
- `UpdateBookDetailsService`: edit book information.
- `AdjustBookStockService`: change the number of copies in stock.
- `ArchiveBookService`: archive a book.
- `GetBookDetailsService`: retrieve detail data.
- `SearchBooksService`: search the catalog.

Service names should reflect the goal of the user or system. Avoid creating an overly broad `BookService` with dozens of unrelated methods, forcing every Controller to depend on the same massive class.

### Command and Result

The input of a create-book command can be represented as a command:

```java
public record CreateBookCommand(
    String isbn,
    String title,
    String author,
    String category,
    int publishedYear,
    int initialCopies
) {}

public record CreateBookResult(
    UUID bookId,
    String isbn
) {}

public interface CreateBookUseCase {
    CreateBookResult execute(CreateBookCommand command);
}
```

The command describes the data the use case needs. It should not contain `HttpServletRequest`, `Model`, `BindingResult`, `ResponseEntity`, or template engine objects. HTML forms can have a different structure from commands; the Controller or a mapper converts the form into a command before invoking the use case.

The result is application data returned to the adapter. It does not have to be a ViewModel or JSON response; each interface can format the result for its own needs.

## 4. The Model Protects Book Rules

The Model must enforce conditions that must always hold true, even when invoked by another use case or a background job.

Example of a JPA entity with domain behavior:

```java
@Entity
@Table(
    name = "books",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_books_isbn",
        columnNames = "isbn"
    )
)
public class Book {
    @Id
    private UUID id;

    @Column(nullable = false, length = 20)
    private String isbn;

    @Column(nullable = false, length = 250)
    private String title;

    @Column(nullable = false, length = 160)
    private String author;

    @Column(nullable = false, length = 80)
    private String category;

    private int publishedYear;
    private int totalCopies;
    private int availableCopies;
    private boolean archived;

    @Version
    private long version;

    protected Book() {}

    public static Book create(
            String isbn,
            String title,
            String author,
            String category,
            int publishedYear,
            int initialCopies) {

        Book book = new Book();
        book.id = UUID.randomUUID();
        book.isbn = normalizeIsbn(isbn);
        book.reviseDetails(title, author, category, publishedYear);

        if (initialCopies < 0) {
            throw new InvalidBookDataException(
                "Initial copies must not be negative"
            );
        }
        book.totalCopies = initialCopies;
        book.availableCopies = initialCopies;
        book.archived = false;
        return book;
    }

    public void reviseDetails(
            String title,
            String author,
            String category,
            int publishedYear) {
        ensureNotArchived();
        this.title = requireText(title, "Title");
        this.author = requireText(author, "Author");
        this.category = requireText(category, "Category");

        int currentYear = Year.now().getValue();
        if (publishedYear < 1450 || publishedYear > currentYear) {
            throw new InvalidBookDataException("Invalid publication year");
        }
        this.publishedYear = publishedYear;
    }

    public void increaseStock(int quantity) {
        ensureNotArchived();
        if (quantity <= 0) {
            throw new InvalidStockChangeException(
                "Increased quantity must be greater than 0"
            );
        }
        totalCopies += quantity;
        availableCopies += quantity;
    }

    public void decreaseStock(int quantity) {
        ensureNotArchived();
        if (quantity <= 0 || quantity > availableCopies) {
            throw new InvalidStockChangeException(
                "Invalid stock decrease quantity"
            );
        }
        totalCopies -= quantity;
        availableCopies -= quantity;
    }

    public void archive() {
        if (archived) {
            return;
        }
        if (availableCopies != totalCopies) {
            throw new BookHasActiveLoansException(
                "Cannot archive a book with borrowed copies"
            );
        }
        archived = true;
    }

    private void ensureNotArchived() {
        if (archived) {
            throw new ArchivedBookException("Book is already archived");
        }
    }

    private static String normalizeIsbn(String value) {
        String normalized = requireText(value, "ISBN")
            .replace("-", "")
            .replace(" ", "")
            .toUpperCase(Locale.ROOT);
        if (!normalized.matches("(97[89])?[0-9]{9}[0-9X]")) {
            throw new InvalidBookDataException("Invalid ISBN");
        }
        return normalized;
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new InvalidBookDataException(field + " must not be blank");
        }
        return value.trim();
    }

    public UUID getId() { return id; }
    public String getIsbn() { return isbn; }
    public String getTitle() { return title; }
    public String getAuthor() { return author; }
    public String getCategory() { return category; }
    public int getPublishedYear() { return publishedYear; }
    public int getTotalCopies() { return totalCopies; }
    public int getAvailableCopies() { return availableCopies; }
    public boolean isArchived() { return archived; }
}
```

This is an illustrative example of domain structure, not a complete class for every ISBN rule or library workflow. In a real application, you should verify ISBN-10/ISBN-13 checksums, publication year rules, loan history, and reserved-copy cases. Using `Year.now()` should also be routed through a clock abstraction if deterministic time-based testing is needed.

Key points:

- The constructor is protected so the entity cannot be instantiated arbitrarily.
- The `create` factory establishes a valid initial state.
- State-changing methods check domain conditions.
- `@Version` supports detecting concurrent updates.
- The unique constraint protects ISBN at the database level.

The database can also add `CHECK` constraints for `total_copies >= 0` and `available_copies >= 0`. Domain validation provides understandable errors; constraints protect data when scripts or write paths outside the application exist.

Do not place all validation in the Controller. The Controller can check required fields for early feedback, but the domain must still enforce invariants.

## 5. Designing the Repository

The repository provides persistence operations in the language of the domain. In a Spring Data JPA application, it can be defined as follows:

In a small application where a Spring Data dependency in the application layer is acceptable, the repository can be used directly:

```java
public interface BookRepository extends JpaRepository<Book, UUID> {
    boolean existsByIsbn(String isbn);

    Optional<Book> findByIsbn(String isbn);

    Optional<Book> findByIdAndArchivedFalse(UUID id);
}
```

This is a simple option for a Spring project focused on MVC; the use cases using the `BookStore` port in the following sections illustrate how to decouple the application from the framework.

Methods express use case needs:

- `existsByIsbn`: check whether the ISBN is already used before creating.
- `findByIsbn`: find a book title by normalized ISBN.
- `findByIdAndArchivedFalse`: retrieve an active book.
- `save`: persist the aggregate after creation or modification.

A repository should not contain methods such as `cancelLoanAndSendEmail` or `archiveIfUserIsAdmin`. Those are orchestration and business logic belonging to application/domain. Nor should a repository return `ModelAndView` or JSON responses.

### Repository Abstraction and Implementation

When you want the application layer to be independent of Spring Data, you can declare a dedicated port:

```java
public interface BookStore {
    Optional<Book> findActiveById(UUID id);
    boolean existsByIsbn(String normalizedIsbn);
    Book save(Book book);
}
```

The persistence adapter implements the port using Spring Data JPA:

```java
@Repository
@RequiredArgsConstructor
public class JpaBookStore implements BookStore {
    private final SpringDataBookRepository jpaRepository;

    @Override
    public Optional<Book> findActiveById(UUID id) {
        return jpaRepository.findByIdAndArchivedFalse(id);
    }

    @Override
    public boolean existsByIsbn(String normalizedIsbn) {
        return jpaRepository.existsByIsbn(normalizedIsbn);
    }

    @Override
    public Book save(Book book) {
        return jpaRepository.save(book);
    }
}
```

In a simple Spring MVC project, the application service can depend directly on the Spring Data repository to reduce the number of classes. When you need to swap persistence, test independently, or keep application/domain framework-free, separate ports and adapters are more useful. Do not create an abstraction just to rename an interface without gaining boundary benefits.

In this example, write use cases (`CreateBookService`, `UpdateBookDetailsService`, `ArchiveBookService`) depend on `BookStore`; the search query service uses `SpringDataBookRepository` directly to illustrate a Spring-specific choice. A project requiring framework independence can add a `BookSearchStore` port and adapter for read queries as well.

## 6. Create Book Use Case

The create book use case orchestrates normalizing the ISBN, checking for duplicates, creating the aggregate, and saving:

```java
@Service
@RequiredArgsConstructor
public class CreateBookService implements CreateBookUseCase {
    private final BookStore books;

    @Override
    @Transactional
    public CreateBookResult execute(CreateBookCommand command) {
        Book book = Book.create(
            command.isbn(),
            command.title(),
            command.author(),
            command.category(),
            command.publishedYear(),
            command.initialCopies()
        );

        if (books.existsByIsbn(book.getIsbn())) {
            throw new DuplicateIsbnException(book.getIsbn());
        }

        Book saved = books.save(book);
        return new CreateBookResult(saved.getId(), saved.getIsbn());
    }
}
```

The service creates the aggregate first so it can use the domain-normalized ISBN when checking for duplicates. In a larger system, ISBN can be extracted into a value object to normalize and validate once, then passed across layers.

If only library staff may add or edit books, the use case must check permissions based on the authenticated identity. `CurrentActor` and `BookPermissionPolicy` can be injected into the service and invoked before writing. Securing routes with Spring Security is an adapter-level check; the application service still needs to guard the action if the use case is also invoked from another API, batch job, or message consumer. The condensed example above focuses on the persistence flow and omits the policy part.

Checking `existsByIsbn` improves early error reporting, but it is not enough to guarantee uniqueness when two requests run concurrently. Both can see that the ISBN does not exist yet and both insert. A database unique constraint is the final safeguard. The application must catch unique constraint violations and map them to `DuplicateIsbnException` or an appropriate conflict error; identifying the constraint should rely on the specific constraint name or database error code, rather than catching every `DataIntegrityViolationException` and treating it as a duplicate ISBN.

Constraint violation errors may surface only when the ORM flushes or the transaction commits—that is, after the service method body finishes. Errors can be mapped in the persistence adapter or an exception handler outside the transaction proxy; identify the exact violated constraint and do not convert every data error into a duplicate ISBN message.

## 7. Update Book Details Use Case

When updating, the application service loads the aggregate, calls Model behavior, and saves:

```java
public record UpdateBookDetailsCommand(
    UUID bookId,
    String title,
    String author,
    String category,
    int publishedYear
) {}

public interface UpdateBookDetailsUseCase {
    void execute(UpdateBookDetailsCommand command);
}

@Service
@RequiredArgsConstructor
public class UpdateBookDetailsService
        implements UpdateBookDetailsUseCase {

    private final BookStore books;

    @Override
    @Transactional
    public void execute(UpdateBookDetailsCommand command) {
        Book book = books.findActiveById(command.bookId())
            .orElseThrow(() -> new BookNotFoundException(command.bookId()));

        book.reviseDetails(
            command.title(),
            command.author(),
            command.category(),
            command.publishedYear()
        );

        books.save(book);
    }
}
```

If `Book` is an entity managed by the persistence context, JPA dirty checking can flush changes automatically on transaction commit; calling `save` in the example clarifies the repository boundary and may be required depending on the abstraction. Do not write SQL manually inside the service.

For concurrent updates, `@Version` helps detect when another request modified the book after the current request read it. The application can return `409 Conflict` or prompt the user to reload the page. Never silently overwrite newer changes.

## 8. Adjust Book Stock Use Case

Adjusting quantities is a meaningful business action and should not be a generic setter:

```java
public record AdjustBookStockCommand(
    UUID bookId,
    int quantity,
    StockAdjustmentType type
) {}

public enum StockAdjustmentType {
    INCREASE,
    DECREASE
}

@Service
@RequiredArgsConstructor
public class AdjustBookStockService {
    private final BookStore books;

    @Transactional
    public void execute(AdjustBookStockCommand command) {
        Book book = books.findActiveById(command.bookId())
            .orElseThrow(() -> new BookNotFoundException(command.bookId()));

        switch (command.type()) {
            case INCREASE -> book.increaseStock(command.quantity());
            case DECREASE -> book.decreaseStock(command.quantity());
        }

        books.save(book);
    }
}
```

If copy counts can be changed concurrently by multiple staff members or by borrow/return flows, handle concurrency with optimistic locking, pessimistic locking, or atomic updates depending on the business requirements. Do not simply read the count, compute in Java, and write it back without protection.

In a real system, decreasing stock needs to distinguish "currently borrowed" from "lost/damaged copies". If `totalCopies` drops below the number of copies currently in circulation, specific business rules are required. The simple example above only allows reductions within `availableCopies`.

## 9. Archiving Instead of Arbitrary Deletion

Hard-deleting a book can break references from loan history, invoices, reports, or audit logs. For long-lived managed catalogs, a "discontinue" action should typically be modeled as archive/soft delete:

```java
public record ArchiveBookCommand(UUID bookId) {}

@Service
@RequiredArgsConstructor
public class ArchiveBookService {
    private final BookStore books;

    @Transactional
    public void execute(ArchiveBookCommand command) {
        Book book = books.findActiveById(command.bookId())
            .orElseThrow(() -> new BookNotFoundException(command.bookId()));

        book.archive();
        books.save(book);
    }
}
```

The domain verifies whether the book has borrowed or reserved copies. List queries exclude archived books by default; administrative screens can provide a separate filter to view them. If the business permits permanent deletion, clearly define the preconditions and impact on historical data before providing that use case.

## 10. Query Service and Projections for Lists

The list page typically needs only a subset of a book's data. There is no need to load the full entity for every row.

Projection:

```java
public interface BookSummaryProjection {
    UUID getId();
    String getIsbn();
    String getTitle();
    String getAuthor();
    String getCategory();
    int getAvailableCopies();
}
```

The repository can provide a paginated query:

```java
public interface SpringDataBookRepository
        extends JpaRepository<Book, UUID> {

    Optional<Book> findByIdAndArchivedFalse(UUID id);
    boolean existsByIsbn(String isbn);

    @Query(
        value = """
            select b.id as id,
                   b.isbn as isbn,
                   b.title as title,
                   b.author as author,
                   b.category as category,
                   b.availableCopies as availableCopies
            from Book b
            where b.archived = false
              and (:keyword is null
                   or lower(b.title) like lower(concat('%', :keyword, '%'))
                   or lower(b.author) like lower(concat('%', :keyword, '%'))
                   or b.isbn like concat('%', :keyword, '%'))
              and (:category is null or b.category = :category)
            """,
        countQuery = """
            select count(b)
            from Book b
            where b.archived = false
              and (:keyword is null
                   or lower(b.title) like lower(concat('%', :keyword, '%'))
                   or lower(b.author) like lower(concat('%', :keyword, '%'))
                   or b.isbn like concat('%', :keyword, '%'))
              and (:category is null or b.category = :category)
            """
    )
    Page<BookSummaryProjection> searchActiveBooks(
        @Param("keyword") String keyword,
        @Param("category") String category,
        Pageable pageable
    );
}
```

This is illustrative JPQL; `LIKE` syntax, collation, and index utilization depend on the database. For large-scale search, inspect execution plans and consider full-text search. Do not let clients pass arbitrary sort column names; map sort options from an allowlist.

### Search Query and Result

```java
public record SearchBooksQuery(
    String keyword,
    String category,
    int page,
    int size
) {}

public record BookListItem(
    UUID id,
    String isbn,
    String title,
    String author,
    String category,
    int availableCopies
) {}

public interface SearchBooksUseCase {
    Page<BookListItem> execute(SearchBooksQuery query);
}
```

Query service implementation:

```java
@Service
@RequiredArgsConstructor
public class SearchBooksService implements SearchBooksUseCase {
    private final SpringDataBookRepository books;

    @Override
    @Transactional(readOnly = true)
    public Page<BookListItem> execute(SearchBooksQuery query) {
        String keyword = normalizeOptional(query.keyword());
        String category = normalizeOptional(query.category());
        int page = Math.max(query.page(), 0);
        int size = Math.min(Math.max(query.size(), 1), 100);

        Pageable pageable = PageRequest.of(
            page,
            size,
            Sort.by(Sort.Direction.ASC, "title")
        );

        return books.searchActiveBooks(keyword, category, pageable)
            .map(row -> new BookListItem(
                row.getId(),
                row.getIsbn(),
                row.getTitle(),
                row.getAuthor(),
                row.getCategory(),
                row.getAvailableCopies()
            ));
    }

    private String normalizeOptional(String value) {
        return value == null || value.isBlank() ? null : value.trim();
    }
}
```

In this example, Spring Data's `Page` and `Pageable` are used in the application contract for easy integration with Spring MVC. If the application layer must be framework-independent, define custom `PageQuery` and `PageResult<T>` types and convert them in the persistence adapter.

## 11. The Controller Only Calls Use Cases

The Controller receives parameters, converts them into queries/commands, and produces responses:

The form is a UI DTO, separated from the application command:

```java
public record CreateBookForm(
    @NotBlank @Size(max = 20) String isbn,
    @NotBlank @Size(max = 250) String title,
    @NotBlank @Size(max = 160) String author,
    @NotBlank @Size(max = 80) String category,
    @Min(1450) @Max(2100) int publishedYear,
    @Min(0) int initialCopies
) {}
```

The `@Max(2100)` bound on the form is merely an example configuration for a deployment phase; the domain still needs to check against the current year and actual rules. Form, command, and domain classes can reside in separate packages.

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/books")
public class BookController {
    private final SearchBooksUseCase searchBooks;
    private final CreateBookUseCase createBook;

    @GetMapping
    public String list(
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) String category,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            Model model) {

        Page<BookListItem> result = searchBooks.execute(
            new SearchBooksQuery(keyword, category, page, size)
        );
        model.addAttribute("books", result);
        return "books/list";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateBookForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            return "books/new";
        }

        CreateBookResult result = createBook.execute(
            new CreateBookCommand(
                form.isbn(),
                form.title(),
                form.author(),
                form.category(),
                form.publishedYear(),
                form.initialCopies()
            )
        );

        redirect.addFlashAttribute("message", "Book added");
        return "redirect:/books/" + result.bookId();
    }
}
```

`CreateBookForm` is a form DTO and can use Bean Validation annotations such as `@NotBlank`, `@Size`, `@Min`, or `@Max`. These checks improve UI feedback; `Book.create` must still protect domain rules. In a real application, separate read Controllers from write Controllers when a class starts accumulating too many responsibilities.

## 12. Placing Transactions on the Application Service

A transaction should wrap a use case that modifies data:

```java
@Transactional
public CreateBookResult execute(CreateBookCommand command) {
    // Check duplicate ISBN, create Book, and save.
}

@Transactional(readOnly = true)
public Page<BookListItem> execute(SearchBooksQuery query) {
    // Query book list.
}
```

Some principles:

- Open transactions at the application service boundary so the use case steps succeed or roll back together.
- Use `readOnly = true` for queries when appropriate for the transaction manager and ORM.
- Do not open transactions in the View.
- Do not hold transactions open while waiting for user input or slow network calls.
- If a use case writes to multiple repositories, clarify whether they need the same transaction.
- External side effects such as sending emails should be processed after commit via events/outbox when reliability is needed.

Do not place `@Transactional` solely on repositories and then call multiple repositories from the Controller. Doing so allows each operation to commit independently and leaves partial data if a subsequent step fails.

## 13. Dependency Injection and Dependency Direction

The application service receives repositories via constructor injection:

```java
@Service
@RequiredArgsConstructor
public class CreateBookService implements CreateBookUseCase {
    private final BookStore books;
}
```

Spring creates the implementation and injects dependencies at bean initialization. Constructor injection makes dependencies explicit, simplifies unit testing, and prevents objects from existing in a partially initialized state.

Desired dependency direction:

```mermaid
flowchart LR
    WEB["Web Adapter"] --> APP["Application Use Cases"]
    INFRA["Persistence Adapter"] --> PORT["Repository Port"]
    APP --> PORT
    APP --> DOMAIN["Domain Model"]
    INFRA --> DOMAIN
```

When using a Spring Data repository directly, the application service depends on the abstraction provided by Spring Data. When using a custom port, the application declares `BookStore` and the persistence adapter implements the port. Both approaches can be reasonable depending on scale and framework-independence goals; what matters is that the View and Controller do not depend directly on persistence implementations.

## 14. Handling Errors at the Right Boundary

Different layers can raise different errors:

| Error | Where Detected | Handling |
|---|---|---|
| Form missing title | Form validation | Display error next to field |
| Malformed ISBN | Value object/domain | Map to input data error |
| ISBN already exists | Application/database constraint | Notify duplicate ISBN |
| Book not found | Application service | Return 404 page or API 404 |
| Book archived | Domain | Reject modification |
| Invalid stock decrease | Domain | Display business message |
| Concurrent update | Persistence/optimistic lock | Return conflict and ask to reload |
| Database unavailable | Persistence adapter | Log internally and return appropriate server error |

Do not let repositories return `null` and force the Controller to guess the cause. Use `Optional`, meaningful exceptions, or explicit result types. Do not expose stack traces, SQL queries, or database connection details to users.

`@ControllerAdvice` can map exceptions to HTML or API error responses. The application service should throw application/domain errors rather than building `ModelAndView` or `ResponseEntity` itself.

## 15. Testing Application Services and Repositories

Separating services and repositories allows testing by responsibility:

| Test Type | What to Verify |
|---|---|
| Domain unit test | ISBN, title, copy counts, and archive rules |
| Application service unit test | Repository orchestration, calling Model behavior, results, and errors |
| Repository integration test | Queries, projections, unique constraints, and ORM mapping |
| Controller test | Form binding, calling use case, and redirect/view |
| Security test | Users cannot view or modify books outside their permissions |
| Concurrency test | Two requests updating the same book are handled via version/lock |

### Unit Test for Application Service

```java
@Test
void createsBookAndReturnsIdentifier() {
    BookStore books = mock(BookStore.class);
    given(books.existsByIsbn("9780132350884")).willReturn(false);

    given(books.save(any(Book.class))).willAnswer(invocation -> {
        Book book = invocation.getArgument(0);
        return book;
    });

    CreateBookService service = new CreateBookService(books);
    CreateBookResult result = service.execute(
        new CreateBookCommand(
            "978-0132350884",
            "Clean Code",
            "Robert C. Martin",
            "Software",
            2008,
            5
        )
    );

    assertNotNull(result.bookId());
    assertEquals("9780132350884", result.isbn());
    then(books).should().save(any(Book.class));
}
```

This is an illustrative test and assumes `Book.create` normalizes the ISBN before the service checks the repository. In a full implementation, centralize normalization in a shared value object if multiple use cases process ISBNs, avoiding divergent rules across classes.

### Integration Test for Unique ISBN

Unit tests with mocked repositories do not prove the database actually prevents duplicate ISBNs. Repository integration tests should use a database matching the deployment environment to verify the unique constraint. When testing two concurrent requests, both can pass `existsByIsbn`; only the unique constraint ensures a single insert succeeds.

With Spring Boot, Testcontainers can run PostgreSQL/MySQL matching the database the application uses. H2 is useful for some fast tests, but it cannot replace testing differences in constraints, isolation, collation, and SQL dialects.

## 16. Package Structure by Feature

A feature-based structure can look like this:

```text
books/
  web/
    BookController.java
    CreateBookForm.java
    BookViewMapper.java
  application/
    create/
      CreateBookCommand.java
      CreateBookUseCase.java
      CreateBookService.java
    update/
      UpdateBookDetailsCommand.java
      UpdateBookDetailsService.java
    stock/
      AdjustBookStockCommand.java
      AdjustBookStockService.java
    archive/
      ArchiveBookService.java
    query/
      SearchBooksQuery.java
      SearchBooksService.java
      BookListItem.java
  domain/
    Book.java
    BookStore.java
    BookExceptions.java
  infrastructure/
    JpaBookStore.java
    SpringDataBookRepository.java
    BookSummaryProjection.java
  view/
    BookListViewModel.java
    BookDetailsViewModel.java
```

Package names and organization can vary by scale. For small applications, avoid creating many interfaces and folders just to follow a diagram. Start with clear boundaries and split as responsibilities or use cases grow.

## 17. Common Organizational Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Controller calls multiple repositories directly | Scattered orchestration and transactions | Call application service per use case |
| Service is just a meaningless pass-through | More classes without better boundaries | Create a service only when it adds orchestration or a useful contract |
| One `BookService` contains every feature | Hard to understand responsibilities and hard to test | Split by use case or related behavior group |
| Repository contains business rules | Persistence dictates domain behavior | Move rules into Model/application |
| Model has only getters/setters | Invariants are scattered in Controller/service | Use meaningful domain methods |
| View receives JPA entity | Coupling and lazy queries | Use DTO/ViewModel or projection |
| Using `deleteById` for everything | Lost history and references | Use an archive use case when business needs audit trails |
| Checking ISBN only before insert | Race condition can create duplicates | Unique constraint and conflict handling |
| Transactions placed on Controller | Hard to reuse use cases and prone to partial commits | Transactions at application boundary |
| Catching all exceptions and returning a generic message | Masks errors and hurts operations | Meaningful exceptions mapped at adapter |

## 18. Process for Implementing a New Feature

When adding an "increase book stock" feature, follow this sequence:

1. **Describe behavior.** Who can increase stock, what conditions are valid, and should an adjustment reason be stored?
2. **Identify invariants.** Quantity must be greater than 0; archived books cannot be adjusted.
3. **Add Model behavior.** For example, `book.increaseStock(quantity)`.
4. **Create command/use case.** `AdjustBookStockCommand` carries ID, quantity, and adjustment type.
5. **Use repository.** Load the active book inside a transaction.
6. **Orchestrate in application service.** Invoke Model behavior and save changes.
7. **Create adapter.** Controller accepts form/API request and translates to command.
8. **Create ViewModel.** Present the new stock count and result notice.
9. **Test.** Check invalid quantities, archived books, not found, and concurrent updates.

This order ensures rules are designed before UI. When a new feature is called from an API, batch job, or another interface, it still uses the same use case and rules.

## 19. Review Checklist

- Does each application service represent a clear use case or group of related behaviors?
- Are commands/queries independent of `HttpServletRequest`, Views, and templates?
- Does the Model protect book invariants instead of merely exposing setters?
- Does the repository focus on data access without deciding business rules?
- Do transactions wrap the entire use case requiring atomicity?
- Do list queries use appropriate projections, filtering, and pagination?
- Is ISBN consistently normalized and protected by a unique constraint?
- Do concurrent updates have versioning or an appropriate locking mechanism?
- Does archiving books preserve history and business references?
- Does the Controller call use cases rather than orchestrating multiple repositories itself?
- Does the View receive DTOs/ViewModels rather than persistence entities?
- Do unit tests and integration tests verify each layer's proper boundary?

## Conclusion

In the book management example, application services orchestrate individual use cases such as creating, editing, adjusting stock, archiving, and searching. Repositories provide the data read/write contract, while the Model enforces rules such as ISBN format, copy counts, and archive status. The Controller converts requests into commands/queries and the View simply presents the results. Placing transactions at the application boundary, using projections for read paths, and enforcing constraints/versions in the database make the application easier to test, prevent duplicate data, and keep MVC responsibilities clear as features grow.
