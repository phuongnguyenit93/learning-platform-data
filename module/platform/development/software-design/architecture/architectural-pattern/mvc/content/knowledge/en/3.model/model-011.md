# Boundaries Between the Model, Application Service, and Persistence Layer

In the **MODEL_VIEW_CONTROLLER** module, the Model holds state and rules meaningful to the application. As a web application grows, the Model frequently interacts with application services and the persistence system. When these three parts are mixed together, business rules become locked into frameworks or databases; when separated mechanically, the codebase accumulates forwarding layers that add no real value.

This lesson belongs to the **Model** chapter and focuses on one design question: which part is responsible for protecting business meaning, which part coordinates a use case, and which part translates state into durable storage? We will distinguish these three boundaries, trace a write operation, and apply them to Java code structure.

## 1. Why Separate These Three Responsibilities?

Consider registering a book in a library application. The user submits a book title, author, and ISBN. The application needs to:

- Verify data is complete and valid according to library domain rules.
- Coordinate the steps of the book registration use case.
- Check existing data and save the new book.
- Handle transactions, persistence errors, and the result returned to the UI.

This is a single business task, yet it encompasses multiple kinds of responsibilities. Putting everything in the Controller makes the Controller know too much about business logic and the database. Putting everything in one Model class can cause that class to validate domain state, open transactions, and run SQL simultaneously. Letting the repository decide business rules scatters application policy across queries.

A clear design distinguishes:

| Component | Question the Component Is Responsible for Answering | Example |
|---|---|---|
| **Domain Model** | What is valid according to the business? Which state transitions are allowed? | A book must have a valid ISBN; a retired book cannot be re-published under current rules |
| **Application Service** | Which steps must this use case coordinate and how does it conclude? | Register book, check duplicate ISBN, persist change, and return result |
| **Persistence / Infrastructure Layer** | Which technology reads and writes state? | Using JPA, SQL, a document database, or a remote storage service |

These three parts collaborate while changing for different reasons. Domain rules change when business policies change; application services change when use case workflows change; persistence adapters change when data access approaches or infrastructure technologies change.

## 2. The Model in MVC Is Broader Than One Entity Class

The word "Model" in MVC can refer to the entire state and behavior portion that Views observe or Controllers coordinate. In a simple application, the Model may be just a few data and service classes. In a system with a rich business domain, the Model is typically organized into several pieces: domain models, domain rules, domain services, data access contracts, and read models.

Therefore, do not equate the following concepts:

- **Domain Model** represents business concepts, state, relationships, and rules.
- **ORM Entity** is an object mapped by an ORM framework to storage structures. It may also serve as the domain object in an appropriate design, yet the two roles are not automatically identical.
- **Database row/document** is the data representation stored in the infrastructure layer.
- **DTO / View Model** is data exchanged across a boundary or tailored for presentation; it does not necessarily carry business behavior.

For example, the `BOOK` table has columns `ID`, `ISBN`, `TITLE`, `CREATED_AT`. That is a storage structure. A `Book` domain object can protect ISBN rules, publication status, and discontinuation behavior. A `BookRow` for a list screen might hold only `ID`, `TITLE`, and `AUTHOR_NAME`. These three representations relate to the same book while serving distinct purposes.

### 2.1. State and Behavior Belong to the Domain Model

A domain object is meaningful when it enforces the rules governing its own state. If all fields are public and any caller can assign them freely, the object is merely a data bag; rules leak outward and can easily be missed.

For example, instead of letting calling code directly assign a book's status:

~~~java
book.setStatus("PUBLISHED");
~~~

we can provide an intent-expressing behavior:

~~~java
book.publish();
~~~

The `publish()` method can check whether the book has all required information and is in a state eligible for publication. The object retains control over state transitions. The caller requests an action rather than directly editing internals.

Not every object needs extensive behavior. An immutable Value Object like `ISBN` may only validate and normalize its value upon construction. A read model for display may contain only data. The degree of behavior depends on the actual complexity and rules of the domain.

### 2.2. Entity and Value Object

Two common object kinds in a Domain Model are Entity and Value Object.

| Characteristic | Entity | Value Object |
|---|---|---|
| Identity | Has a stable identity over time | Needs no separate identity; identified by value |
| Equality | Typically compared by identity | Compared by value components |
| Lifecycle | Can mutate state | Should be immutable; changed by creating a new value |
| Examples | `Book`, `Member`, `Loan` | `ISBN`, `Money`, `Address`, `DateRange` |

A `Book` may change its title or status while remaining the same book in the system because its ID does not change. A valid ISBN can be modeled as a Value Object; two ISBNs with identical normalized values are considered equal.

Value Objects put validation in the right place. If an `ISBN` can only be constructed through a validating constructor or factory, the rest of the domain can rely on the guarantee that any existing `ISBN` conforms to the chosen format.

### 2.3. Aggregates and Consistency Boundaries

When multiple domain objects must change together to preserve a set of rules, they can be organized into an **Aggregate**. An Aggregate has an Aggregate Root acting as the entry point for external modifications. Callers invoke behavior on the root rather than mutating child objects directly.

For example, a `Loan` may contain loan line items. The `Loan` Aggregate Root protects rules on maximum borrowed books, due dates, and return status. External components call `loan.returnBook(...)` rather than updating a line status and the overall loan status in two disconnected steps.

Aggregate boundaries also hint at transactional consistency scope. Do not build a giant Aggregate solely because tables share foreign key relationships. Choose boundaries around rules that must be protected together. Processes spanning multiple Aggregates typically require an orchestrating use case and may need eventual consistency rather than a single long-lived transaction.

## 3. Application Services Coordinate Use Cases

An application service exposes the operations the system offers externally. It accepts input converted into appropriate data types, coordinates the Model and infrastructure ports, defines transaction boundaries, and returns results to the caller.

For instance, the book registration use case might execute these steps:

1. Receive a `RegisterBook` command.
2. Check whether the ISBN already exists via a data access port.
3. Create a valid `Book` object.
4. Ask the repository to save `Book`.
5. Complete the transaction and return `BookId`.

The application service does not need to implement rules itself such as whether an ISBN is validly formatted or whether a `Book` can transition status. It invokes domain behavior so that rules remain concentrated in the object responsible for protecting that state.

### 3.1. Application Service vs. Domain Service

These two service types serve different purposes:

| Service Kind | Responsibility | Example |
|---|---|---|
| Application Service | Coordinates use cases, talks to ports, manages flow and transaction boundaries | `RegisterBookService`, `ReturnLoanService` |
| Domain Service | Expresses domain rules that do not naturally belong to a specific Entity or Value Object | `PricingPolicy` computing price from multiple domain factors |
| Infrastructure Service | Provides technical details such as sending emails, accessing files, or calling external services | `SmtpEmailSender`, `JpaBookRepository` |

An Application Service should generally not become a dumping ground for all rules. If a service method contains many status checks and business algorithms, consider moving that behavior into an Entity, Value Object, or Domain Service.

Conversely, do not force everything into an Entity. A rule coordinating multiple objects with no natural owner may suit a Domain Service. Decide where logic belongs based on business meaning, not on trying to minimize lines of code in a class.

### 3.2. An Application Service Is Not a Controller

The Controller belongs to the communication boundary. It understands HTTP, routes, status codes, sessions, binding, and response formatting. An Application Service understands use cases. It should not accept `HttpServletRequest`, `HttpSession`, or web framework response types.

A single use case can be invoked from multiple adapters:

- Web Controller receiving requests from browsers.
- REST Controller receiving requests from API clients.
- Message Consumer receiving messages from a queue.
- Scheduled Job running a periodic task.
- CLI Adapter receiving commands from a terminal.

Adapters may differ in protocol, yet they all invoke the same application contract. This keeps business logic from being duplicated across entry points.

## 4. The Persistence Layer Is Responsible for Durability

The persistence layer translates meaningful application operations into concrete commands for a database or storage service. It handles mapping, querying, writing, locking, access optimization, and corresponding technical errors.

Common components:

- **Repository:** provides an interface to access objects or Aggregates in the application's language.
- **Repository Adapter:** implements that interface using JPA, JDBC, SQL, or a specific technology.
- **DAO (Data Access Object):** encapsulates data access operations close to tables or queries.
- **Unit of Work / Transaction Manager:** tracks and coordinates changes within a transaction.
- **Mapper:** translates between domain representations, ORM representations, and DTOs when needed.

A repository and a database are not the same thing. A repository is a contract used by the application; the database is a storage detail. In designs using dependency inversion, the repository interface sits in the domain or application layer, while the concrete implementation lives in the infrastructure layer.

### 4.1. Repositories Should Not Contain Business Policy

A repository should expose read and save operations suited to Aggregates or queries. Example:

~~~java
public interface BookRepository {
    Optional<Book> findById(BookId id);

    boolean existsByIsbn(Isbn isbn);

    void save(Book book);
}
~~~

This contract states that the application needs to find a `Book` by ID, check whether an ISBN exists, and save a `Book`. It does not specify which SQL table holds the data, which SQL statements run, or which ORM is used.

A repository should not decide itself whether a book is allowed to be published. It can fetch data needed for the Model or Application Service to make that decision, while business rules remain in the domain or use case.

### 4.2. Repositories and DAOs Differ in Abstraction Level

A DAO usually mirrors data access mechanics: querying a table, running a SQL statement, mapping a row. A repository mirrors how the domain or application works with objects: finding an Aggregate, saving changes, or querying in business terms.

In a small application, a DAO can suffice without adding a repository just to rename methods. In a system with a distinct Domain Model, a Repository keeps the domain decoupled from table schemas and ORM APIs. Choose the level of abstraction that fits actual needs; avoid creating extra classes merely to forward calls.

### 4.3. Read Queries Can Use Separate Read Models

Not every query needs to load a full Aggregate. A reporting screen may need aggregated results across multiple tables, whereas an update operation needs an Aggregate capable of enforcing invariants.

You can separate:

- **Write path:** load the Aggregate, execute domain behavior, and save changes.
- **Read path:** query the exact needed data directly and map to a DTO or projection optimized for the screen.

This is a common way to organize reads and writes in layered applications. It does not require adopting full CQRS. The goal is to avoid loading a complex object graph for a list table or report needing only a few columns.

## 5. Dependency Direction and Runtime Control Flow

A key principle is that business-layer source code should not depend on persistence details. We achieve this by defining interfaces on the inside and letting infrastructure adapters implement those interfaces.

~~~mermaid
flowchart TB
    subgraph Web["Communication Boundary"]
        Controller["MVC Controller"]
    end

    subgraph App["Application Layer"]
        AppService["RegisterBookService"]
        AppPort["BookRepository interface"]
    end

    subgraph Domain["Domain Model"]
        Book["Book Aggregate"]
        Isbn["ISBN Value Object"]
    end

    subgraph Infra["Infrastructure Layer"]
        Adapter["JpaBookRepository"]
        ORM["ORM / JDBC"]
        DB[("Database")]
    end

    Controller --> AppService
    AppService --> AppPort
    AppService --> Book
    Book --> Isbn
    Adapter -. "implements" .-> AppPort
    Adapter --> ORM
    ORM --> DB
~~~

In the diagram, solid lines indicate calls or references to contracts; dashed lines indicate an adapter implementing an interface. At runtime, the Application Service calls `BookRepository`. Dependency Injection supplies a `JpaBookRepository` instance. The adapter executes SQL and returns results conforming to the contract. The application layer does not need to know whether the adapter uses JPA or JDBC.

This is the distinction between **source code dependency direction** and **runtime control flow**. Runtime calls flow from the application service into the adapter, yet the interface referenced by the application service can live in the application layer. The adapter depends on the interface to implement it; the application layer does not depend on the concrete adapter.

### 5.1. Do Not Let the ORM Shape the Entire Model

ORMs reduce data-access boilerplate, yet writing all business rules and APIs around ORM entities makes changing frameworks or storage expensive.

Signs of overly tight coupling include:

- Domain objects extending an ORM base class just to function.
- Business rules executing only inside persistence framework callbacks or lifecycle hooks.
- Lazy-loading associations causing a domain method call to trigger unintended database queries.
- Views directly receiving ORM entities and exposing storage schema.
- Testing domain rules requiring spinning up a Spring context or database.

Not every project needs full separation between the persistence model and domain model. For simple CRUD apps, sharing them can be reasonable. When business rules are rich, persistence and domain lifecycles diverge, or technology changes are likely, separating mappings brings clearer benefits.

### 5.2. Where Does Mapping Happen?

Mapping between the Domain Model and persistence model can occur in the repository adapter. For example, the adapter reads a `BOOK` row, constructs `Book` with its `ISBN` Value Object, and returns it to the application service. When saving, the adapter converts the Aggregate into an ORM entity and instructs `EntityManager` to persist the data.

Mapping can be done manually, with a mapper, or via ORM configuration. What must stay clear is that mapping belongs at the integration boundary. The Domain Model should not need to know column names, SQL types, or annotations of a specific technology if the design goal is infrastructure independence.

## 6. Tracing a Use Case from Controller to Database

Consider the book registration operation. HTTP data flows across boundaries as follows:

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant View as View
    participant C as BookController
    participant A as RegisterBookService
    participant R as BookRepository
    participant D as Book Domain Model
    participant DB as Database

    User->>View: Enter title and ISBN
    View->>C: POST /books
    C->>C: Bind and validate input
    C->>A: register(RegisterBookCommand)
    A->>R: existsByIsbn(isbn)
    R->>DB: SELECT check ISBN
    DB-->>R: Result
    R-->>A: Not found
    A->>D: Book.register(title, isbn)
    D-->>A: Valid Book
    A->>R: save(book)
    R->>DB: INSERT in transaction
    DB-->>R: Saved
    R-->>A: Done
    A-->>C: BookId
    C-->>View: Redirect or response
    View-->>User: Display new book
~~~

Each component performs a concrete job:

1. The Controller understands HTTP and translates the request into `RegisterBookCommand`.
2. The Application Service coordinates the use case, performs required lookups, and invokes domain behavior.
3. `Book` protects rules belonging to the state of the book itself.
4. `BookRepository` provides the read/write contract.
5. `JpaBookRepository` or an equivalent adapter executes queries and persistence.
6. The Transaction Manager ensures operations within the transaction scope obey commit/rollback policy.

If the ISBN already exists, the Application Service can return a business outcome such as `DuplicateIsbn`. The Controller maps that outcome to a form error message or API error code. The Repository only provides existence data; it does not decide what message the UI renders.

### 6.1. Pre-Checks Do Not Replace Database Constraints

Two requests can simultaneously check the same ISBN and both get "does not exist." Both then attempt `INSERT`. Thus, an upfront check in the application service helps produce friendly messages, yet it cannot guarantee uniqueness under concurrent access.

The database still needs a unique constraint on ISBN. The adapter must translate constraint violation errors into a meaningful outcome or exception for the application layer to map properly. This illustrates how a single rule may need protection in the application domain and reinforcement via integrity constraints in persistence.

### 6.2. Transaction Boundaries

A transaction should generally enclose a single write use case or a consistent Aggregate operation. The Application Service is the appropriate place to declare transaction policy because it knows all steps of the use case.

Do not hold a transaction open while waiting on user input, sending slow emails, or calling external services with unpredictable latency. If a use case must update the database and emit a message, consider a transactional outbox or appropriate coordination mechanism to avoid situations where the database commits successfully yet the message is never sent.

## 7. Java Example: Separating Domain, Application, and Persistence

The following example illustrates contracts and responsibilities. Code is condensed to focus on boundaries; Dependency Injection wiring, imports, and framework details are omitted.

### 7.1. Value Object and Aggregate

~~~java
public record Isbn(String value) {
    public Isbn {
        if (value == null || !value.matches("[0-9X-]{10,17}")) {
            throw new IllegalArgumentException("Invalid ISBN");
        }
    }
}

public final class Book {
    private final BookId id;
    private final Isbn isbn;
    private String title;
    private BookStatus status;

    private Book(BookId id, Isbn isbn, String title) {
        this.id = id;
        this.isbn = isbn;
        this.title = requireTitle(title);
        this.status = BookStatus.DRAFT;
    }

    public static Book register(BookId id, Isbn isbn, String title) {
        return new Book(id, isbn, title);
    }

    public void rename(String newTitle) {
        this.title = requireTitle(newTitle);
    }

    public void publish() {
        if (status != BookStatus.DRAFT) {
            throw new IllegalStateException("Only draft books can be published");
        }
        status = BookStatus.PUBLISHED;
    }

    private static String requireTitle(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Book title must not be blank");
        }
        return value.trim();
    }

    public BookId id() { return id; }
    public Isbn isbn() { return isbn; }
    public String title() { return title; }
    public BookStatus status() { return status; }
}
~~~

`Book` controls business-meaningful mutations. Callers cannot directly assign an arbitrary status; `publish()` validates transition conditions itself. `Isbn` guarantees values are constructed in the chosen format.

This snippet demonstrates the principle rather than a complete ISBN validator for all standards and countries. A production system should apply validation matching the ISBN standards accepted by the business.

### 7.2. Repository and Command Contracts

~~~java
public record RegisterBookCommand(
    String isbn,
    String title
) {}

public record BookId(UUID value) {}

public interface BookRepository {
    boolean existsByIsbn(Isbn isbn);
    void save(Book book);
}
~~~

`RegisterBookCommand` is the use case input. It is not an HTTP request and needs no headers, sessions, or web framework details. `BookRepository` is the contract the application service needs to access books.

### 7.3. Application Service

~~~java
public final class RegisterBookService {
    private final BookRepository books;
    private final BookIdGenerator ids;

    public RegisterBookService(
        BookRepository books,
        BookIdGenerator ids
    ) {
        this.books = books;
        this.ids = ids;
    }

    public BookId register(RegisterBookCommand command) {
        var isbn = new Isbn(command.isbn());

        if (books.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException(isbn);
        }

        var book = Book.register(
            ids.next(),
            isbn,
            command.title()
        );

        books.save(book);
        return book.id();
    }
}
~~~

The service coordinates use case steps: construct ISBN, check duplicates, instantiate `Book`, save, and return ID. Non-blank title rules and initial status live in `Book`. Duplicate checking is coordinated in the application layer because it requires querying across a collection of books.

In a real application, this method runs inside a transaction managed by the framework or a transaction runner. Unique constraint violations under concurrent requests must also be handled; the example above omits persistence exception translation to keep focus on boundaries.

### 7.4. Persistence Adapter

~~~java
public final class JpaBookRepository implements BookRepository {
    private final EntityManager entityManager;
    private final BookMapper mapper;

    public JpaBookRepository(
        EntityManager entityManager,
        BookMapper mapper
    ) {
        this.entityManager = entityManager;
        this.mapper = mapper;
    }

    @Override
    public boolean existsByIsbn(Isbn isbn) {
        var count = entityManager.createQuery(
            "select count(b) from BookEntity b where b.isbn = :isbn",
            Long.class
        ).setParameter("isbn", isbn.value())
         .getSingleResult();

        return count > 0;
    }

    @Override
    public void save(Book book) {
        entityManager.persist(mapper.toEntity(book));
    }
}
~~~

`JpaBookRepository` knows about `EntityManager` and `BookEntity`. Because it is an infrastructure detail, it is allowed to depend on JPA. `RegisterBookService` knows only `BookRepository`. `BookMapper` converts between `Book` and its persistence representation.

This illustrative code omits details for updating existing entities, optimistic locking, exception handling, or transaction configuration. When implemented, the adapter must ensure mapping preserves domain state and transactions open at the right boundary.

## 8. Options for Organizing the Model and Persistence

No single layering strategy fits every application. The degree of separation should reflect business complexity and the cost of change.

| Approach | Characteristics | Suitable When | Risks to Monitor |
|---|---|---|---|
| Active Record | Data objects typically include save/read behavior | Small CRUD apps, simple business rules, strong framework support | Model tightly coupled to database and framework |
| Data Mapper | Independent domain objects; mappers/repositories convert to/from persistence models | Business logic has distinct rules and lifecycles | Extra mapping and configuration effort |
| Transaction Script | Each use case is a procedure coordinating data and rules | Simple workflows, few complex domain behaviors | Logic can duplicate as workflows grow |
| Rich Domain Model | Entities, Value Objects, and Aggregates hold behavior and enforce invariants | Complex business domains and many state transitions | Easy to over-engineer if the actual domain is simple |

Active Record is not inherently bad design. If an application mainly manages simple catalogs and the framework provides a fitting model, it can accelerate development. Once business rules start spanning multiple objects or update paths, Data Mapper and an independent Domain Model are easier to control.

A common mistake is applying multi-layer architecture to every table even when each layer only forwards CRUD calls. Separate only when there is a real boundary to protect: business policy, technology swappability, data ownership, transactions, or integration contracts.

## 9. Signs of Misplaced Boundaries

| Sign | Problem | Adjustment |
|---|---|---|
| Controller contains SQL and status rules | HTTP boundary mixed with business logic and storage | Move use case coordination to Application Service; access data via ports |
| Application Service contains all business conditions | Model becomes a data bag; rules scatter | Move state-protecting behavior into Entities, Value Objects, or Domain Services |
| Repository decides whether an object can be published/deleted | Business policy coupled to queries and infrastructure | Repository supplies data; Model/use case decides behavior |
| Domain Model imports `EntityManager` or `HttpServletRequest` | Domain depends on external technical details | Move framework types to adapters; pass data via stable contracts |
| View receives ORM entities directly | UI couples to schema and may trigger unintended queries | Create appropriate read DTOs or View Models |
| Every table has an interface/service/mapper doing pure pass-through | Increases class count without increasing independence | Remove layers that add no meaningful boundary |
| One transaction spans slow network calls | Holds locks and connections too long; hard to recover errors | Split steps; use outbox or async workflows when needed |
| Checking existence only before insert | Race conditions can still create duplicates | Keep unique constraints and map contention errors in adapter |

When a class has too many reasons to change, identify whether it mixes business policy, use case coordination, or technical details. Grouping logic by reasons to change usually yields clearer design than splitting classes by method count.

## 10. Testing Each Boundary

Separating the Model, Application Service, and persistence enables testing matched to each responsibility.

### 10.1. Testing the Domain Model

Unit tests for Entities and Value Objects need no Spring, HTTP, or database. Test rules directly:

- Malformed ISBN is rejected at construction.
- Blank title cannot be used to register a book.
- A new `Book` starts in `DRAFT` status.
- Only a `Book` in a valid state can call `publish()`.
- Forbidden state transitions leave the current state unchanged.

These tests should focus on behavior and invariants without inspecting ORM mapping details.

### 10.2. Testing the Application Service

Use a fake or mock `BookRepository` to verify workflow:

- When ISBN does not exist, the service creates `Book` and calls `save()`.
- When ISBN already exists, the service throws a business error and does not save.
- Repository errors are handled or propagated per the chosen contract.
- The generated ID is returned properly as the use case result.

These tests do not need to know whether the repository uses JPA or SQL. If a real database must be booted just to test a simple coordination branch, the application service may be coupled too tightly to concrete infrastructure.

### 10.3. Testing the Persistence Adapter

Adapters require integration tests against an appropriate test database to verify:

- Mapping between domain and persistence models preserves required data.
- Queries find the right objects and handle missing results properly.
- Saving and reloading do not lose domain state.
- Unique constraints and data constraints behave as expected.
- Transactions roll back when an operation in the use case fails.

Adapter tests may depend on the database and ORM because their purpose is verifying infrastructure integration.

### 10.4. Architecture Tests

Beyond behavioral tests, dependency rules across packages/modules can be verified automatically. Examples:

- The `domain` package does not import `web` or `persistence` adapter packages.
- Application Services depend on repository interfaces, not `JpaBookRepository`.
- Only infrastructure packages import JPA or JDBC.
- Controllers do not access `EntityManager` directly.

These rules prevent small edits from breaking boundaries while business unit tests still pass.

## 11. Boundary Design Checklist

- [ ] Domain Model owns invariants and behaviors related to its own state.
- [ ] Entities, Value Objects, and Aggregates are used when they express real domain concepts.
- [ ] Application Services coordinate use cases rather than becoming home to all business rules.
- [ ] Controllers only convert input/output protocols and invoke application contracts.
- [ ] Repositories provide appropriate data access contracts; concrete implementations sit in infrastructure.
- [ ] Domain Model does not need to know SQL, `EntityManager`, HTTP requests, or Views.
- [ ] Mapping between domain and persistence sits at the integration boundary.
- [ ] Transactions enclose consistent units of work and are not held open while waiting on external services.
- [ ] Critical concurrency constraints are protected in the database and mapped to meaningful errors.
- [ ] Unit tests cover the domain, use case tests cover coordination, and integration tests cover adapters.

When these three boundaries are cleanly defined, the Model protects business meaning, application services coordinate use cases, and the persistence layer can evolve data storage without forcing domain rules to change alongside it.
