# Identifying the Model and Business Rules

When building a book management application with MVC, the first step is not to create one class per database table. First, you need to understand what the application manages, what users are allowed to do, and what conditions must always hold true. From there, you identify the objects, states, relationships, and behaviors needed in the Model.

A common mistake is creating a Book class that only holds ISBN, title, author, price, and quantity, and then letting the Controller or Service mutate fields directly. This may cover basic CRUD initially, but rules—such as ISBN must be unique, quantity cannot be negative, discontinued books cannot receive stock, or prices cannot change in certain states—end up scattered.

This lesson uses a book catalog and stock quantity management example. The illustrated scope focuses on registering book titles, updating information, changing prices, receiving/removing stock, and archiving titles. Library borrowing/returning is a separate domain; if present, Member, Loan, and due-date rules should be modeled separately rather than cramming the entire circulation lifecycle into Book.

## 1. Objectives

After this lesson, you will be able to:

- Analyze book management requirements into business concepts and actions.
- Distinguish a book title from physical copies or stock quantities.
- Identify Entities, Value Objects, states, and Aggregate Roots.
- Write invariants such as valid ISBN, non-negative price, and non-negative stock.
- Distinguish rules that belong in the Domain Model from rules that require a Repository or Application Service.
- Design use cases for registering a book, updating information, receiving stock, removing stock, and archiving.
- Separate Request DTOs, Domain Models, Persistence Entities, and View Models.
- Connect the Model with the Controller, Application Service, and Repository in MVC.
- Test business rules independently of HTTP and the database.

## 2. Defining Scope and Domain Language

Before writing code, agree on what kinds of objects the application manages.

In this example:

- **Book:** an edition identified by ISBN, with a title, author, publisher, and publication year.
- **Stock:** the number of copies of a book title currently available in inventory.
- **Price:** the current selling price used for sales operations in this example.
- **Status:** whether the book title is active or archived.
- **Receive Stock:** increase the available quantity.
- **Remove Stock:** decrease the available quantity after a valid business operation.
- **Archive:** discontinue a book title while preserving its history.

Here, Book represents a title and an aggregated stock quantity. If you need to manage individual books with barcodes, shelf locations, physical condition, or borrowing history, add a separate Copy/BookCopy model. Do not use a quantity field to simulate individual copy identity when the business needs to track each physical item.

### 2.1. Actors and Goals

| Actor | Goal | Typical Actions |
|---|---|---|
| Catalog staff | Manage book title information | Create, edit title, author, publisher |
| Warehouse staff | Track quantities | Receive stock, remove stock, inventory count |
| Manager | Control business operations | Change price, archive, restore book titles |
| Viewer | Look up the catalog | Search by ISBN, title, author |

The roles in the table above describe business responsibilities. Actual permissions of each user must be verified in the application/security layer. Do not let the Domain Model depend directly on sessions or Spring Security.

### 2.2. Listing Use Cases Before Designing Classes

The main use cases in this example:

1. Register a new book title.
2. Update book metadata.
3. Change selling price.
4. Receive additional quantity into stock.
5. Remove a quantity from stock.
6. Archive a book title.
7. Restore an archived book title.
8. Search and view the list of book titles.

Listing actions helps uncover the behaviors required in the Model. If you only look at a list of columns, it is easy to create a passive data class and miss state transition rules.

## 3. Turning Requirements into Business Rules

A requirement like "manage books" is too broad. It must be translated into testable conditions.

### 3.1. Book Metadata Rules

- ISBN must have a valid format.
- ISBN must not duplicate another book title.
- Title must not be blank.
- There must be at least one author.
- Publication year must fall within a reasonable range.
- Publisher must have a value if required by the business.
- Selling price must not be negative.
- The price currency must be explicitly defined.

### 3.2. Stock Rules

- Stock quantity must not be negative.
- Received stock quantity must be greater than 0.
- Removed stock quantity must be greater than 0.
- Cannot remove more than the currently available quantity.
- Cannot receive or remove stock for an archived book title.
- Quantity addition must detect integer overflow.

### 3.3. State Rules

Example policy:

- Newly registered book titles start in the ACTIVE state.
- Only ACTIVE book titles can have their price or stock changed.
- Only book titles with zero stock can be archived.
- ARCHIVED book titles cannot be sold or receive stock.
- ARCHIVED book titles can be restored via an authorized operation.

This is a business choice for the example, not a mandatory rule for every application. A system might allow archiving while stock remains if there is a separate liquidation workflow. What matters is agreeing on the policy and encoding it as explicit behavior.

### 3.4. Rules Requiring Context Outside a Single Book

Some rules cannot be decided solely from the state of a single object:

- Is the ISBN unique across the entire catalog?
- Does the current user have permission to change the price?
- Which warehouse is allowed to receive/remove the book?
- Is a stock removal command being submitted repeatedly?
- Was the data modified by another request during processing?

These conditions require a Repository, Application Service, authorization policy, or database constraint. Do not force every rule into a method on Book.

## 4. Choosing the Model from Business Concepts

Within the current scope, the core model can include:

| Component | Role | Why Needed |
|---|---|---|
| Book | Entity/Aggregate Root | Has identity and manages book title state |
| BookId | Value Object | Strongly typed book identifier |
| Isbn13 | Value Object | Normalizes and validates ISBN |
| AuthorName | Value Object | Represents a validated author name |
| Money | Value Object | Monetary value and comparison rules |
| BookStatus | Enum | Allowed states |
| BookRepository | Port | Finds and persists the aggregate |
| BookQueries | Query service | Reads list/details per UI needs |

It is not necessary to create a separate Entity for Author if the application only stores author names as an attribute of a book title. If authors have independent profiles, pen names, biographies, many-to-many book relationships, and separate management workflows, then create an Author aggregate and reference it by AuthorId.

Similarly, publisher can simply be a name in a small model. When you need to manage contracts, addresses, contacts, or publisher status, it can become a concept with its own lifecycle.

## 5. Distinguishing Entity and Value Object

Book is an Entity because each book title has a stable BookId. Two books with the same title and author can still be two distinct records if their ISBNs or identifiers differ.

ISBN, author name, and money are values that can be modeled as Value Objects. They do not need separate identity within this example's scope; their meaning lies in their values and the rules governing those values.

### 5.1. BookId

~~~java
public record BookId(UUID value) {
    public BookId {
        Objects.requireNonNull(value, "Book ID is required");
    }

    public static BookId newId() {
        return new BookId(UUID.randomUUID());
    }
}
~~~

Using BookId instead of passing raw UUIDs everywhere helps the compiler distinguish a book ID from a user ID or publisher ID.

### 5.2. Isbn13

This example chooses ISBN-13 for illustration. The Value Object normalizes spaces/hyphens and verifies the check digit:

~~~java
public record Isbn13(String value) {
    public Isbn13 {
        Objects.requireNonNull(value, "ISBN is required");

        String normalized = value.replaceAll("[\\s-]", "");

        if (!normalized.matches("\\d{13}")) {
            throw new IllegalArgumentException(
                "ISBN must contain 13 digits"
            );
        }

        int sum = 0;
        for (int index = 0; index < 12; index++) {
            int digit = Character.digit(normalized.charAt(index), 10);
            sum += digit * (index % 2 == 0 ? 1 : 3);
        }

        int expectedCheckDigit = (10 - (sum % 10)) % 10;
        int actualCheckDigit =
            Character.digit(normalized.charAt(12), 10);

        if (actualCheckDigit != expectedCheckDigit) {
            throw new IllegalArgumentException(
                "ISBN check digit is invalid"
            );
        }

        value = normalized;
    }
}
~~~

Checking the checksum catches many data-entry typos, but it does not prove the ISBN was officially issued or belongs to the right book. If the system needs to verify bibliographic data, a dedicated data source or business process is required.

### 5.3. AuthorName

~~~java
public record AuthorName(String value) {
    public AuthorName {
        Objects.requireNonNull(value, "Author name is required");
        value = value.trim();

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "Author name must not be blank"
            );
        }

        if (value.length() > 150) {
            throw new IllegalArgumentException(
                "Author name is too long"
            );
        }
    }
}
~~~

Value Objects keep normalization rules in one place. If multiple books share an author and author identity must be managed, do not treat AuthorName as a substitute for an Author aggregate.

### 5.4. Money

Do not use double for money because binary representation can introduce rounding errors. Use BigDecimal and Currency:

~~~java
public record Money(BigDecimal amount, Currency currency)
        implements Comparable<Money> {

    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must not be negative"
            );
        }

        int scale = Math.max(currency.getDefaultFractionDigits(), 0);
        amount = amount.setScale(scale, RoundingMode.HALF_UP);
    }

    public static Money of(BigDecimal amount, Currency currency) {
        return new Money(amount, currency);
    }

    @Override
    public int compareTo(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Cannot compare different currencies"
            );
        }
        return amount.compareTo(other.amount);
    }
}
~~~

The example uses an illustrative rounding rule. Actual monetary policy must be agreed upon with the business and accounting systems. Do not assume all currencies have the same scale or that every calculation is rounded at the same stage.

## 6. Defining Book Status

Status represents the lifecycle stage a book title is currently in. Using an enum restricts the set of valid values:

~~~java
public enum BookStatus {
    ACTIVE,
    ARCHIVED
}
~~~

Do not store arbitrary statuses as Strings and compare them in scattered places. An enum and domain behaviors make allowed transitions explicit. If the workflow later adds statuses such as PENDING_REVIEW or DISCONTINUED, define their meaning and valid transitions before adding them to the enum.

### 6.1. State Transitions

In the example:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: register
    ACTIVE --> ARCHIVED: archive / stock = 0
    ARCHIVED --> ACTIVE: restore
~~~

A book title must not transition directly from an arbitrary state to another simply because a request submitted an enum value. Clients send actions such as archive or restore; the Domain Model decides the new state.

## 7. Book as Aggregate Root

Book manages title metadata, price, stock, and status. External code must not arbitrarily mutate these fields; changes must go through domain-named methods.

~~~java
public final class Book {
    private final BookId id;
    private final Isbn13 isbn;
    private String title;
    private List<AuthorName> authors;
    private String publisher;
    private int publicationYear;
    private Money price;
    private int stockQuantity;
    private BookStatus status;

    private Book(
            BookId id,
            Isbn13 isbn,
            String title,
            List<AuthorName> authors,
            String publisher,
            int publicationYear,
            Money price,
            int stockQuantity) {

        this.id = Objects.requireNonNull(id);
        this.isbn = Objects.requireNonNull(isbn);
        String normalizedTitle = requireText(title, "Title");
        List<AuthorName> validatedAuthors = validateAuthors(authors);
        String normalizedPublisher = requireText(publisher, "Publisher");

        this.title = normalizedTitle;
        this.authors = validatedAuthors;
        this.publisher = normalizedPublisher;
        this.publicationYear = publicationYear;
        this.price = Objects.requireNonNull(price);
        this.stockQuantity = requireNonNegative(stockQuantity);
        this.status = BookStatus.ACTIVE;
    }

    public static Book register(
            BookId id,
            Isbn13 isbn,
            String title,
            List<AuthorName> authors,
            String publisher,
            int publicationYear,
            Money price,
            int initialStock,
            int currentYear) {

        if (publicationYear < 1450 || publicationYear > currentYear + 1) {
            throw new BookRuleViolation(
                "Publication year is outside the allowed range"
            );
        }

        return new Book(
            id, isbn, title, authors, publisher,
            publicationYear, price, initialStock
        );
    }

    public static Book reconstitute(
            BookId id,
            Isbn13 isbn,
            String title,
            List<AuthorName> authors,
            String publisher,
            int publicationYear,
            Money price,
            int stockQuantity,
            BookStatus status,
            int currentYear) {

        Book book = register(
            id, isbn, title, authors, publisher,
            publicationYear, price, stockQuantity, currentYear
        );
        Objects.requireNonNull(status);

        if (status == BookStatus.ARCHIVED && stockQuantity != 0) {
            throw new BookRuleViolation(
                "An archived book cannot have stock"
            );
        }

        book.status = status;
        return book;
    }

    public void changeMetadata(
            String title,
            List<AuthorName> authors,
            String publisher,
            int publicationYear,
            int currentYear) {

        requireActive();

        if (publicationYear < 1450 || publicationYear > currentYear + 1) {
            throw new BookRuleViolation(
                "Publication year is outside the allowed range"
            );
        }

        String normalizedTitle = requireText(title, "Title");
        List<AuthorName> validatedAuthors = validateAuthors(authors);
        String normalizedPublisher = requireText(publisher, "Publisher");

        this.title = normalizedTitle;
        this.authors = validatedAuthors;
        this.publisher = normalizedPublisher;
        this.publicationYear = publicationYear;
    }

    public void changePrice(Money newPrice) {
        requireActive();
        Objects.requireNonNull(newPrice);

        if (!price.currency().equals(newPrice.currency())) {
            throw new BookRuleViolation(
                "Book price currency cannot be changed"
            );
        }

        this.price = newPrice;
    }

    public void receiveStock(int quantity) {
        requireActive();
        requirePositive(quantity, "Received quantity");
        try {
            this.stockQuantity = Math.addExact(stockQuantity, quantity);
        } catch (ArithmeticException exception) {
            throw new BookRuleViolation(
                "Stock quantity exceeds the supported limit"
            );
        }
    }

    public void removeStock(int quantity) {
        requireActive();
        requirePositive(quantity, "Removed quantity");

        if (quantity > stockQuantity) {
            throw new BookRuleViolation(
                "Not enough stock available"
            );
        }

        stockQuantity -= quantity;
    }

    public void archive() {
        requireActive();

        if (stockQuantity != 0) {
            throw new BookRuleViolation(
                "A book can be archived only when stock is zero"
            );
        }

        status = BookStatus.ARCHIVED;
    }

    public void restore() {
        if (status != BookStatus.ARCHIVED) {
            throw new BookRuleViolation(
                "Only an archived book can be restored"
            );
        }

        status = BookStatus.ACTIVE;
    }

    private void requireActive() {
        if (status != BookStatus.ACTIVE) {
            throw new BookRuleViolation(
                "The book is not active"
            );
        }
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field + " is required");
        String normalized = value.trim();

        if (normalized.isBlank()) {
            throw new BookRuleViolation(field + " must not be blank");
        }

        return normalized;
    }

    private static List<AuthorName> validateAuthors(
            List<AuthorName> authors) {
        Objects.requireNonNull(authors);

        if (authors.isEmpty()) {
            throw new BookRuleViolation(
                "A book must have at least one author"
            );
        }

        return List.copyOf(authors);
    }

    private static int requireNonNegative(int value) {
        if (value < 0) {
            throw new BookRuleViolation(
                "Stock quantity must not be negative"
            );
        }
        return value;
    }

    private static void requirePositive(int value, String field) {
        if (value <= 0) {
            throw new BookRuleViolation(
                field + " must be positive"
            );
        }
    }

    public BookId id() { return id; }
    public Isbn13 isbn() { return isbn; }
    public String title() { return title; }
    public List<AuthorName> authors() { return List.copyOf(authors); }
    public String publisher() { return publisher; }
    public int publicationYear() { return publicationYear; }
    public Money price() { return price; }
    public int stockQuantity() { return stockQuantity; }
    public BookStatus status() { return status; }
}
~~~

The example assumes imports and auxiliary exceptions have been declared. ISBN is kept immutable after registration; if an ISBN needs correction due to a typo, design a dedicated correction use case with duplicate checking and clear auditing rather than exposing a public setter.

Exception used to represent rule violations in the example:

~~~java
public final class BookRuleViolation extends RuntimeException {
    public BookRuleViolation(String message) {
        super(message);
    }
}
~~~

Normalization steps in changeMetadata are performed into local variables before assigning to Book. If any field is invalid, the aggregate preserves its previous state instead of being partially updated.

### 7.1. Protected Invariants

| Invariant | Enforced Where | Reason |
|---|---|---|
| ISBN has valid structure | Isbn13 | Rule of the ISBN value |
| Title is non-blank | Book | Required metadata of a book title |
| At least one author | Book | Registration rule in the example |
| Non-negative price | Money | Monetary value rule |
| Price currency immutable after registration | Book | Prevent mixing prices of the same book across currencies |
| Non-negative stock | Book | Aggregate state rule |
| Receive/remove stock only when ACTIVE | Book | Lifecycle rule |
| Cannot remove more than available stock | Book | Quantity protection |
| Archive only when stock is 0 | Book | State transition rule |

### 7.2. Why Not Provide Setters?

If setStockQuantity(-5) or setStatus(ARCHIVED) existed, any Controller or Service could bypass the rules. Methods like receiveStock, removeStock, and archive express business intent while enforcing the required preconditions.

Getters return an immutable copy of the author list so external code cannot mutate the internal collection without going through changeMetadata.

## 8. ISBN Uniqueness Across Multiple Objects

Book can validate the ISBN format, but it cannot know on its own whether that ISBN is already used by another Book. The uniqueness rule requires querying the Repository and is ultimately enforced by the database.

Repository contract:

~~~java
public interface BookRepository {
    Optional<Book> findById(BookId id);
    boolean existsByIsbn(Isbn13 isbn);
    void save(Book book);
}
~~~

The book registration use case checks before saving:

~~~java
public record RegisterBookCommand(
    String isbn,
    String title,
    List<String> authors,
    String publisher,
    int publicationYear,
    BigDecimal price,
    String currencyCode,
    int initialStock
) {}
~~~

~~~java
public class RegisterBookService {
    private final BookRepository books;
    private final Clock clock;

    public RegisterBookService(BookRepository books, Clock clock) {
        this.books = books;
        this.clock = clock;
    }

    @Transactional
    public BookId handle(RegisterBookCommand command) {
        Isbn13 isbn = new Isbn13(command.isbn());

        if (books.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException(isbn.value());
        }

        List<AuthorName> authors = command.authors().stream()
            .map(AuthorName::new)
            .toList();

        Money price = Money.of(
            command.price(),
            Currency.getInstance(command.currencyCode())
        );

        Book book = Book.register(
            BookId.newId(),
            isbn,
            command.title(),
            authors,
            command.publisher(),
            command.publicationYear(),
            price,
            command.initialStock(),
            Year.now(clock).getValue()
        );

        books.save(book);
        return book.id();
    }
}
~~~

Checking existsByIsbn before saving improves user error messages, but it does not eliminate race conditions: two requests can both see "not found" and then both insert. The database needs a unique constraint on ISBN; the adapter must translate unique violation errors into DuplicateIsbnException or the corresponding application error.

This is an illustrative example. The @Transactional annotation is placed at the application boundary so the check and save occur within one transaction; the database unique constraint is still necessary because standard transactions do not automatically prevent all race conditions. Do not let the Domain Model call the database directly just to check uniqueness.

## 9. Separating Domain Rules and Application Rules

Not every condition belongs in Book.

| Rule | Appropriate Location | Explanation |
|---|---|---|
| ISBN-13 has a valid checksum | Isbn13 | Depends only on the ISBN value |
| Non-negative price | Money | Value rule |
| Non-negative stock | Book | Invariant of a single book title |
| Cannot remove more than available stock | Book | Behavior on current state |
| ISBN unique across entire catalog | Application + Repository + DB | Needs knowledge of other Books |
| User has permission to change price | Authorization policy | Depends on the actor |
| Which warehouse can receive/remove stock | Application policy | Depends on context and permissions |
| Record stock adjustment history | Application/domain event/audit | Requires coordinating persistence |
| Transfer stock between two locations | Application/domain service | Involves multiple aggregates/warehouses |

The Application Service orchestrates steps, but it should not perform raw state assignments itself. The Domain Model owns the rules of the object; the Repository provides the data needed for the application to decide.

## 10. MVC Flow When Registering a Book Title

~~~mermaid
sequenceDiagram
    actor User as Staff
    participant Browser as Browser
    participant Controller as BookController
    participant App as RegisterBookService
    participant Repo as BookRepository
    participant Domain as Book
    participant DB as Database

    User->>Browser: Enter book information
    Browser->>Controller: POST /books
    Controller->>Controller: Bind and validate Request DTO
    Controller->>App: RegisterBookCommand
    App->>Repo: existsByIsbn
    Repo->>DB: Check ISBN
    DB-->>Repo: Does not exist
    App->>Domain: Book.register
    Domain-->>App: Valid Book
    App->>Repo: save(Book)
    Repo->>DB: INSERT
    DB-->>Repo: Commit
    App-->>Controller: BookId
    Controller-->>Browser: Redirect to detail page
~~~

Responsibilities of each layer:

- Controller receives requests, performs binding, and selects the response.
- Request DTO defines the data the client is permitted to submit.
- Application Service checks conditions requiring queries, orchestrates the flow, and manages transactions.
- Domain Model validates invariants and executes behavior.
- Repository loads and saves aggregates.
- Persistence adapter maps between the Domain Model and ORM Entities.

Do not let the Controller calculate prices or check stock quantities and update columns directly. Likewise, do not let Book depend on HttpServletRequest or Spring MVC annotations.

## 11. Request DTO and Controller Validation

The Request DTO is an input contract, not an Entity. It contains only the fields users are allowed to provide.

~~~java
public record RegisterBookRequest(
    @NotBlank String isbn,
    @NotBlank @Size(max = 250) String title,
    @NotEmpty List<@NotBlank String> authors,
    @NotBlank @Size(max = 180) String publisher,
    @Min(1450) int publicationYear,
    @DecimalMin("0.0") BigDecimal price,
    @NotBlank String currencyCode,
    @PositiveOrZero int initialStock
) {}
~~~

Controller:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final RegisterBookService registerBook;

    public BookController(RegisterBookService registerBook) {
        this.registerBook = registerBook;
    }

    @PostMapping
    public String register(
            @Valid @ModelAttribute RegisterBookRequest request,
            BindingResult bindingResult,
            RedirectAttributes redirectAttributes) {

        if (bindingResult.hasErrors()) {
            return "books/new";
        }

        BookId id = registerBook.handle(
            new RegisterBookCommand(
                request.isbn(),
                request.title(),
                request.authors(),
                request.publisher(),
                request.publicationYear(),
                request.price(),
                request.currencyCode(),
                request.initialStock()
            )
        );

        redirectAttributes.addFlashAttribute(
            "message",
            "Book registered successfully"
        );

        return "redirect:/books/" + id.value();
    }
}
~~~

The example assumes Spring MVC is configured with Bean Validation and has the corresponding template. If using a REST API, the Controller can accept @RequestBody and return ResponseEntity; the Domain and Application rules remain unchanged.

Validation on the DTO catches structural/formatting errors early. The Domain must still re-check critical invariants because use cases can also be invoked from jobs, message consumers, or tests that bypass the Controller.

### 11.1. Do Not Accept Server-Determined Fields

RegisterBookRequest does not contain:

- BookId generated by the server.
- Status decided by the registration workflow.
- CreatedAt or UpdatedAt.
- Database version.
- Audit actor.
- Internal flags.

Do not use hidden fields to pass data assumed to be trustworthy. Clients can modify any submitted value.

## 12. Use Cases That Mutate the Model

### 12.1. Updating Metadata

The application loads the Book and invokes its behavior:

~~~java
public class UpdateBookMetadataService {
    private final BookRepository books;
    private final Clock clock;

    public UpdateBookMetadataService(BookRepository books, Clock clock) {
        this.books = books;
        this.clock = clock;
    }

    public void handle(UpdateBookMetadataCommand command) {
        Book book = books.findById(command.bookId())
            .orElseThrow(BookNotFoundException::new);

        List<AuthorName> authors = command.authors().stream()
            .map(AuthorName::new)
            .toList();

        book.changeMetadata(
            command.title(),
            authors,
            command.publisher(),
            command.publicationYear(),
            Year.now(clock).getValue()
        );

        books.save(book);
    }
}
~~~

If ISBN is treated as an immutable bibliographic identifier after registration, do not allow updating it through a normal edit form. If the business allows editing it, check uniqueness and maintain a separate audit trail.

### 12.2. Receiving Stock

~~~java
public class ReceiveBookStockService {
    private final BookRepository books;

    public ReceiveBookStockService(BookRepository books) {
        this.books = books;
    }

    public void handle(ReceiveBookStockCommand command) {
        Book book = books.findById(command.bookId())
            .orElseThrow(BookNotFoundException::new);

        book.receiveStock(command.quantity());
        books.save(book);
    }
}
~~~

The Domain Model checks positive quantity, ACTIVE status, and overflow. The Application Service can record the actor, receipt code, and emit an audit/domain event.

### 12.3. Removing Stock

~~~java
public class RemoveBookStockService {
    private final BookRepository books;

    public RemoveBookStockService(BookRepository books) {
        this.books = books;
    }

    public void handle(RemoveBookStockCommand command) {
        Book book = books.findById(command.bookId())
            .orElseThrow(BookNotFoundException::new);

        book.removeStock(command.quantity());
        books.save(book);
    }
}
~~~

If stock is removed to fulfill a sales order, the sales use case also needs to verify permissions, the order, and related rules. Do not expose a public endpoint calling removeStock without business context.

### 12.4. Archiving a Book Title

~~~java
public class ArchiveBookService {
    private final BookRepository books;

    public ArchiveBookService(BookRepository books) {
        this.books = books;
    }

    public void handle(BookId id) {
        Book book = books.findById(id)
            .orElseThrow(BookNotFoundException::new);

        book.archive();
        books.save(book);
    }
}
~~~

Archiving preserves history and references to the book title. Physical deletion should only be considered when there are no remaining historical constraints, orders, reports, or data retention requirements.

## 13. Business Rules to Add as the System Grows

The initial Model should not try to predict every future feature. However, you need to know when a new rule requires a new concept or aggregate.

### 13.1. Managing Individual Physical Copies

If each book has its own barcode and location, add BookCopy:

- Book is the title information.
- BookCopy is an identifiable physical copy.
- BookCopy has conditions such as AVAILABLE, DAMAGED, or LOST.
- Stock can be derived from copies in eligible states.

In that case, a single stockQuantity field on Book cannot answer the location or condition of individual copies.

### 13.2. Library Borrowing/Returning

If the system is a library, you need to add:

- Member: the borrower.
- Loan: a borrowing transaction.
- DueDate: the return deadline.
- LoanStatus: the status of the loan.
- Rules for maximum borrowed books.
- Rules for renewals, overdue status, and fines.

Loan is typically a separate aggregate because it has an independent lifecycle and rules. Do not add borrowerId, dueDate, and returnedAt to Book when a title has multiple copies and multiple loans over time.

### 13.3. Multiple Warehouses

If there are multiple locations, stock must be tied to a Warehouse or StockItem by the BookId/WarehouseId pair. Stock transfers involve decreasing quantity at the source warehouse and increasing it at the destination warehouse; an appropriate transaction or consistency workflow is required.

### 13.4. Price and Stock Movement History

If traceability is required, add PriceChange or StockMovement as history/audit records. Do not simply overwrite price or quantity if the business requires knowing who changed it, when, and why.

## 14. Persistence Model and Mapping

The Domain Model does not necessarily have the same structure as database tables. Example JPA Entity:

~~~java
@Entity
@Table(
    name = "books",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_books_isbn",
        columnNames = "isbn"
    )
)
public class BookJpaEntity {
    @Id
    private UUID id;

    @Column(nullable = false, length = 13)
    private String isbn;

    @Column(nullable = false)
    private String title;

    @ElementCollection
    @CollectionTable(
        name = "book_authors",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @OrderColumn(name = "author_position")
    @Column(name = "author_name", nullable = false)
    private List<String> authors = new ArrayList<>();

    @Column(nullable = false)
    private String publisher;

    private int publicationYear;
    private BigDecimal price;
    private String currencyCode;
    private int stockQuantity;
    private String status;

    @Version
    private long version;

    protected BookJpaEntity() {}
}
~~~

The adapter can implement the Repository port and map data. Condensed example:

In this JPA example, the AuthorName list is stored as a collection of values in the book_authors table. The adapter converts each AuthorName to a String on write and reconstructs the Value Object on read. If Author is an independent aggregate, store an AuthorId reference instead of using an element collection.

~~~java
public interface SpringDataBookRepository
        extends JpaRepository<BookJpaEntity, UUID> {
    boolean existsByIsbn(String isbn);
}
~~~

The application port accepts Isbn13, and the adapter converts it to the string stored in the database:

~~~java
@Override
public boolean existsByIsbn(Isbn13 isbn) {
    return data.existsByIsbn(isbn.value());
}
~~~

The database unique constraint is the final safeguard for ISBN. @Version helps detect concurrent updates; when an optimistic locking conflict occurs, the adapter/application needs to turn the error into a handleable result. Read-then-update use cases such as receiving/removing stock and updating metadata also require proper transactions so aggregate operations remain consistent.

When reading a record, the adapter uses the reconstitute factory to reconstruct both ACTIVE/ARCHIVED states and re-verify aggregate invariants. When saving, the adapter must preserve the persistence version that was read so optimistic locking can detect conflicts; it must not construct a fresh JPA entity with the default version on every update.

Do not let the Controller return BookJpaEntity directly. Use a View Model or Response DTO to keep the UI contract independent of the schema.

## 15. View Models for List and Details

The list screen usually requires different data from the full aggregate:

~~~java
public record BookListItem(
    UUID id,
    String isbn,
    String title,
    String authorsText,
    String priceText,
    int stockQuantity,
    String statusLabel
) {}
~~~

The detail screen may also require publisher and publication year:

~~~java
public record BookDetailView(
    UUID id,
    String isbn,
    String title,
    List<String> authors,
    String publisher,
    int publicationYear,
    String formattedPrice,
    int stockQuantity,
    String statusLabel
) {}
~~~

The query service can return projections from the database rather than loading the full aggregate for every list row. For write operations, the Application still loads the Book aggregate via BookRepository to protect behavior.

A View Model may contain canEditPrice or canArchive to show/hide buttons. This is purely a UX aid; the server must still verify permissions when receiving commands.

## 16. Mapping Business Errors

When a rule is violated, the application/web adapter needs to translate the result into an appropriate response.

| Error | Example | Typical HTTP Status |
|---|---|---|
| Invalid request | Missing ISBN or non-numeric quantity | 400 Bad Request |
| Not found | BookId does not exist | 404 Not Found |
| Duplicate data | ISBN already registered | 409 Conflict |
| Invalid state | Cannot receive stock when ARCHIVED | 409 Conflict |
| Insufficient stock | Removing more than available quantity | 409 Conflict |
| Unauthorized | Staff member cannot change price | 403 Forbidden |

For HTML UIs, you can return the form with field errors or redirect with a flash message. For REST APIs, return a stable error code and content that does not leak internal data.

Do not return stack traces to users. Technical logs and business messages serve two different purposes.

## 17. Transactions and Concurrent Updates

Two staff members can remove stock from the same book simultaneously. If both read stockQuantity = 5 and each removes 4, an implementation without concurrency control can cause lost updates or invalid quantities.

Common options:

- Optimistic locking with @Version and bounded retries.
- Pessimistic locking for operations that need short-lived row locks.
- Conditional atomic update statements such as stock_quantity >= requested_quantity.
- Recording StockMovement to trace each change.

Transactions ensure an update commits or rolls back atomically, but they do not automatically solve all race conditions. Conflicts must be checked and retries must not be infinite.

If stock movement auditing is needed, record StockMovement in the same transaction as the stock change, or use an outbox when publishing events to external systems. Do not treat a log line as an inventory ledger.

## 18. Testing the Model and Business Rules

The Domain Model should be testable without starting Spring or a database.

### 18.1. Testing Value Objects

~~~java
@Test
void isbn13RejectsInvalidCheckDigit() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new Isbn13("9780306406158")
    );
}
~~~

Use a sample ISBN with a valid checksum for the success case and a value with an invalid checksum for the rejected case.

### 18.2. Testing Stock Invariants

~~~java
@Test
void cannotRemoveMoreStockThanAvailable() {
    Book book = anActiveBookWithStock(3);

    assertThrows(
        BookRuleViolation.class,
        () -> book.removeStock(4)
    );

    assertEquals(3, book.stockQuantity());
}
~~~

### 18.3. Testing Receiving Stock

~~~java
@Test
void receivingStockIncreasesQuantity() {
    Book book = anActiveBookWithStock(2);

    book.receiveStock(5);

    assertEquals(7, book.stockQuantity());
}
~~~

### 18.4. Testing Archiving

~~~java
@Test
void cannotArchiveBookWithRemainingStock() {
    Book book = anActiveBookWithStock(1);

    assertThrows(
        BookRuleViolation.class,
        book::archive
    );
}
~~~

### 18.5. Testing the Application Service

Use a fake BookRepository to verify:

- Duplicate ISBNs are rejected.
- Book is created with ACTIVE status.
- Clock is used to determine the current year.
- Repository save is called only when the Model is valid.
- Nothing is saved when Domain rules reject the operation.
- Handling unique constraint conflicts if two requests register the same ISBN.

### 18.6. Testing MVC and Persistence

- MVC tests verify DTO binding, Bean Validation, redirects, and errors.
- Repository integration tests verify unique ISBN, mapping, and optimistic locking.
- End-to-end tests verify registration or stock receipt/removal flows across layers.

No database is needed to test ISBN checksums or non-negative quantities. Conversely, unit tests do not prove that the database unique constraint works.

## 19. Common Design Mistakes

### Creating Book Just to Match a Table

A class with fields and setters does not protect rules. Define behaviors such as receiveStock, removeStock, archive, and changePrice.

### Mixing Book Titles with Individual Physical Copies

A book title can have many copies. If barcodes and per-copy conditions are needed, create BookCopy instead of stuffing everything into Book.

### Allowing the Controller to Mutate Status and Quantity Directly

The Controller only receives interactions. State transitions and quantity changes must go through Domain behaviors.

### Trusting ISBN Uniqueness Just Because It Was Checked Before Saving

Two concurrent requests can both pass existsByIsbn. A database unique constraint is still necessary.

### Using double for Prices

Use BigDecimal and explicit currency/rounding rules.

### Binding a JPA Entity Directly to a Form

Clients can submit internal fields such as status, stockQuantity, or version. Use an allowlisted Request DTO.

### Serializing Entities Directly

This can expose internal fields, cause circular relationships, and trigger lazy-loading queries. Return DTOs/View Models.

### Putting User Permissions Inside Book

Book does not need to know about HTTP sessions or Spring Security roles. Check permissions in application policies; Book protects its own invariants.

### Archiving via Physical Deletion

Deletion can lose history and break references. Prefer ARCHIVED status when the business needs to retain data.

### Cramming All Future Business Logic into the Initial Model

Borrowing/returning, multiple warehouses, individual copies, and price history may need separate aggregates. Add concepts only when requirements emerge with concrete rules.

## 20. Process for Identifying a Model for a Book Management Feature

When receiving a new requirement, follow this sequence:

1. **Clarify scope.** Managing book titles, individual copies, stock, or borrowing/returning?
2. **Identify actors.** Who can create, edit, receive/remove stock, and archive?
3. **List actions.** Use business verbs rather than starting from a list of columns.
4. **Write invariants.** What conditions must always hold true before and after an action?
5. **Choose Entities and Value Objects.** Identify identities and rule-bound values.
6. **Determine the aggregate root.** Which object owns the state and protects changes?
7. **Separate multi-object rules.** Use a Repository, Application Service, or policy when needed.
8. **Design DTOs and View Models.** Accept/return only data required by the UI contract.
9. **Add persistence constraints.** Unique constraints, versioning, and transactions protect data in the database.
10. **Write tests for invariants first.** Cover both valid and rejected cases.

Before finishing, ask yourself:

- Does Book represent a title or a physical copy?
- Where is ISBN normalized and validated?
- How is uniqueness protected under concurrent requests?
- Can negative stock be created through any behavior?
- Can an ARCHIVED book still receive or remove stock?
- Is the Controller assigning status or price directly?
- Can clients submit server-determined fields?
- Is the View serializing JPA Entities directly?
- If borrowing/returning is added, is a separate Loan aggregate needed?
- Do invariants have unit tests independent of the database?

## 21. Conclusion

Identifying the Model for a book management application starts with scope and business rules, not table structure. In this example, Book is the Aggregate Root representing a book title and its stock quantity; BookId, Isbn13, AuthorName, and Money are value types with their own rules. Book protects its status, price, and stock through domain-named behaviors.

The Application Service orchestrates use cases, checks ISBN uniqueness via the Repository, and manages transactions; the Controller handles HTTP and DTOs; the persistence adapter saves aggregates; and View Models provide appropriate data for screens. By clearly separating these responsibilities, the application can share rules across multiple interfaces, be tested easily, and extend to physical copy tracking, multiple warehouses, or borrowing/returning without making the initial Model ambiguous.
