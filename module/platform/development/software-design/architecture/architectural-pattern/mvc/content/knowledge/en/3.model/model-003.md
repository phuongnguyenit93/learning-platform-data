# Entities, Value Objects, and Invariants

## 1. What Does the Model Need to Represent?

In MVC, the **Model** represents the state and concepts of the business domain that the application is solving. For a library management system, the domain may include Book, Member, Loan, ISBN, Fine, and rules such as a loan cannot contain the same book twice.

The Model is not just a collection of classes with data fields to save to a database. A useful business model also expresses:

- Which objects have their own identity and lifecycle.
- Which values only have meaning through the data that constitutes them.
- Which states are considered valid.
- Which actions are allowed to change state.
- Which conditions must always hold true throughout the object's lifecycle.

The three concepts of **Entity**, **Value Object**, and **Invariant** help model these aspects. They commonly appear in a Domain Model and can be used inside the Model portion of an MVC application.

## 2. Entity

An Entity is an object identified by its **identity** throughout its lifecycle. An Entity's attributes may change, yet the object is still considered the same business object as long as its identity does not change.

For example, a book in a library system has an identifier `bookId`. The book's title may be edited and its circulation status may change, yet it remains the book with the same `bookId`. Two records with the same title and ISBN are not necessarily the same Entity if they have different identities in the business domain.

### Characteristics of an Entity

- **Has a stable identity:** usually has an identifier assigned by the business domain or the system.
- **Has a lifecycle:** is created, changes state, and may be retired or deleted according to business rules.
- **Has behavior:** state should be changed through meaningful actions rather than letting any caller arbitrarily write to any attribute.
- **Compared by identity:** two Entities are considered the same object when their identifiers match according to domain rules, even if their attributes differ.

Example: book `B-1024` has its title changed from "Java Programming" to "Practical Java". Changing the title does not create a new book. Conversely, two different books may share the same title yet remain two separate Entities.

### Java Entity Example

~~~java
import java.util.Objects;
import java.util.UUID;

public final class Book {
    private final UUID id;
    private final Isbn isbn;
    private String title;

    private Book(UUID id, Isbn isbn, String title) {
        this.id = Objects.requireNonNull(id);
        this.isbn = Objects.requireNonNull(isbn);
        this.title = requireTitle(title);
    }

    public static Book create(UUID id, Isbn isbn, String title) {
        return new Book(id, isbn, title);
    }

    public void rename(String newTitle) {
        this.title = requireTitle(newTitle);
    }

    private static String requireTitle(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        return value.trim();
    }

    public UUID id() { return id; }
    public Isbn isbn() { return isbn; }
    public String title() { return title; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Book book)) return false;
        return id.equals(book.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

In this example, `id` is the Entity's identity. The `rename` method is an intentional entry point to change the title and checks that the title is not blank. `equals` and `hashCode` use the identifier because the example assumes a UUID is assigned as soon as the object is created.

In an application using an ORM, the identity strategy and `equals`/`hashCode` implementation must align with the persistence lifecycle. Some systems only assign IDs when saving for the first time; in that case, using an unassigned ID in hash-based collections can cause bugs. Do not copy this example verbatim while ignoring the identity rules of your framework and business domain.

## 3. Value Object

A Value Object is an object identified by the **values of its attributes**, with no separate identity in the business domain. Two Value Objects with the same values according to that type's equality rules are considered equivalent, even if created at different times or locations.

For example, ISBN `978-0-13-235088-4` and ISBN `9780132350884` can represent the same value if system rules normalize hyphens and whitespace. What matters is the ISBN value, not which instance of the ISBN object was created.

### Characteristics of a Value Object

- **No separate identity:** does not need an identifier to distinguish individual occurrences.
- **Compared by value:** equality is based on all meaningful components of the value.
- **Should be immutable:** once created, its value is not mutated in place. To obtain a different value, create a new Value Object.
- **Self-validating:** constructors or factories validate and normalize data before allowing object creation.
- **Can combine multiple attributes:** for example, `Money` comprises an amount and a currency; comparing only the amount while ignoring currency would be wrong.

### Java Value Object Example

~~~java
import java.util.Objects;

public record Isbn(String value) {
    public Isbn {
        Objects.requireNonNull(value, "ISBN is required");
        value = value.replaceAll("[-\\s]", "").toUpperCase();

        boolean isbn10 = value.matches("[0-9]{9}[0-9X]");
        boolean isbn13 = value.matches("[0-9]{13}");
        if (!isbn10 && !isbn13) {
            throw new IllegalArgumentException("Invalid ISBN format");
        }
    }
}
~~~

A Java `record` automatically generates value-based comparison methods for the `value` component. The constructor normalizes the ISBN before storing it, so two strings written differently that share the same normalized form produce equivalent Value Objects. This example checks basic structure; a production system should also verify ISBN-10/ISBN-13 checksums if full code validity is required.

Multi-attribute Value Objects must also include every meaningful component in comparison. For instance, `Money(100, VND)` is not equivalent to `Money(100, USD)`. Two monetary amounts with the same number but different currencies cannot be added or compared as the same value.

## 4. Distinguishing Entities and Value Objects

| Criterion | Entity | Value Object |
|---|---|---|
| Identification | Stable identity | Values of its attributes |
| Equality comparison | By domain identity | By value |
| State mutation | Can change via behavior | Should be immutable; changed by creating a new value |
| Lifecycle | Has its own lifecycle | Often depends on an Entity or operation using it |
| Examples | Book, Member, Loan | ISBN, Address, Date range, Money |

You cannot decide between Entity and Value Object solely from a class name or whether a class is stored in a database table. The question to ask is: does the business domain need to distinguish individual instances over time? If yes, that concept usually needs an identity. If only the value it represents matters, a Value Object is usually a better fit.

For example, a shipping address is typically a Value Object because the system cares about the address components. But if a business manages a pickup location as an entity with its own code, operating history, and status, that location may be an Entity. The same real-world concept can be modeled differently depending on the goals and rules of the system.

## 5. Invariants

An invariant is a condition that must always hold true for an object or a business scope in every valid state. Every operation that changes state must preserve the invariant after completion.

Examples in a library system:

- A book title must not be blank.
- A book's ISBN must have a valid format.
- The number of available copies must not be negative.
- A loan cannot be marked as returned if it was never borrowed.
- A monetary amount must be paired with a currency.

An invariant is a commitment of the business model. It differs from a form error message: a message can vary by UI and language, whereas an invariant must remain true whether the operation comes from a web page, an API, a background job, or internal code.

### Invariants at Different Scopes

**Single-object invariants** can be checked directly inside an Entity or Value Object. For example, a non-blank book title and a structurally valid ISBN. Constructors, factories, and state-mutating methods are appropriate places to enforce these conditions.

**Invariants across a group of related objects** may need to be protected at a consistency boundary (often modeled as an Aggregate in Domain-Driven Design). For example, a loan manages loan lines and forbids the same book from appearing twice in that loan. The Aggregate Root coordinates changes so that conditions within the boundary hold true.

**Rules depending on existing data or multiple transactions** often require Services, Repositories, and database constraints to collaborate. For example, an ISBN must be unique across the entire catalog. Checking `existsByIsbn` before inserting can improve business error messages, but two concurrent requests can still pass that check. A unique constraint in the database is the final line of defense to guarantee uniqueness.

Do not place every rule inside a single Entity. Place each invariant where sufficient information exists and where it can be enforced consistently; for rules spanning multiple objects or transactions, use an appropriate business boundary and storage mechanism.

## 6. Combining Entities, Value Objects, and Invariants in the Model

Consider creating a new book. The user enters a title and ISBN. The system must ensure the title has content, the ISBN is valid, and the ISBN is not already in use.

The flow of responsibilities can be organized as follows:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as BookController
    participant S as BookService
    participant E as Book Entity
    participant V as Isbn Value Object
    participant R as BookRepository
    U->>C: POST /books
    C->>C: Bind and validate form
    C->>S: createBook(title, isbnText)
    S->>V: Create Isbn from string
    V-->>S: Valid Isbn or error
    S->>R: Check if ISBN already exists
    R-->>S: Check result
    S->>E: Create Book with ID and Isbn
    E-->>S: Valid Book
    S->>R: Save Book
    R-->>S: Save result
    S-->>C: Use case result
    C-->>U: Redirect or form error
~~~

In this flow, each component has a distinct responsibility:

1. **Controller** receives the HTTP request, binds data, and selects the response.
2. **Form/Request DTO** describes the UI input data; it can validate basic formatting errors for user-friendly feedback.
3. **Value Object `Isbn`** normalizes and protects ISBN format at the domain level.
4. **Entity `Book`** holds the identity and invariants of a book, such as a non-blank title.
5. **BookService** coordinates the use case and rules requiring coordination with the data store.
6. **BookRepository** stores and queries the Entity; the database enforces a unique constraint on ISBN.

This is one way to divide responsibilities in an MVC application; not every project needs a separate class for each step. The scale and complexity of the business domain determine the degree of separation.

### Coordinating Service Example

~~~java
public class BookService {
    private final BookRepository books;

    public BookService(BookRepository books) {
        this.books = books;
    }

    public Book createBook(String title, String isbnText) {
        Isbn isbn = new Isbn(isbnText);

        if (books.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException(isbn);
        }

        Book book = Book.create(UUID.randomUUID(), isbn, title);
        return books.save(book);
    }
}
~~~

This snippet illustrates the coordination role, assuming `BookRepository` and `DuplicateIsbnException` are already defined. In a real implementation, the duplicate check and save must run within an appropriate transaction, and the database must have a unique constraint. The Service needs to translate constraint violation errors into an appropriate business error so the Controller can return an understandable response.

## 7. How Do Invariants Differ from Form Validation?

UI-layer validation and Model invariants are related, yet neither replaces the other.

| Aspect | Input Validation | Model Invariant |
|---|---|---|
| Purpose | Helps users submit properly formatted data and receive understandable errors | Ensures business state is always valid |
| Common location | Form, Request DTO, Controller binding | Entity, Value Object, Aggregate, or Service depending on rule scope |
| Data source | Data coming from a specific request | Any source capable of changing the business domain |
| Can it be bypassed? | Other flows may exist that do not go through that form | Must never be bypassed when creating or mutating state within its protected scope |

For example, a book creation form may declare `@NotBlank` on the title field to show an immediate error on the page. Yet `Book` must still reject a blank title, because a book might be created via an API or a data import job that does not use this form.

Conversely, not every rule should be repeated in the Entity. A rule such as a search query having a maximum length of 100 characters may be strictly a UI or API limit. Promote it to a domain invariant only if the business truly requires every persisted value to obey that limit.

## 8. Distinguishing the Domain Model from DTOs and Persistence Models

In MVC applications, the word "Model" is often used for several different kinds of objects. Without distinguishing them, code easily turns Entities into data bags shared across Controllers, Views, and the database.

| Object Kind | Role | Example |
|---|---|---|
| Domain Entity | Represents a concept with identity and business behavior | `Book` |
| Value Object | Represents a value with rules and value-based equality | `Isbn`, `Money` |
| Form/Request DTO | Carries data submitted by the user | `CreateBookForm` |
| View Model/Response DTO | Carries selected data for presentation or return to the client | `BookDetailView` |
| Persistence Model | Serves mapping and storage according to data schema | JPA entity or storage document |

These kinds of objects may overlap in small applications, yet they serve different goals. The Domain Entity protects business rules; the Request DTO reflects the input contract; the View Model reflects data needed for presentation; the Persistence Model reflects how data is stored. When requirements evolve independently, separating them reduces coupling and prevents exposing internal data or sensitive fields to the View.

For instance, `CreateBookForm` may contain `title` and `isbn` as strings. The Service converts them into `Book` and `Isbn`. When rendering the detail page, the Controller can convert the Entity into `BookDetailView` containing only `id`, `title`, and `isbn`. The View does not need to know how the Entity is stored in the database.

## 9. Testing Entities, Value Objects, and Invariants

Clear boundaries make it possible to test the Model without booting the entire web application.

**Testing Value Objects:** verify normalization, valid values, invalid values, and value-based equality. For example, two ISBNs with and without hyphens must be equivalent after normalization.

**Testing Entities:** verify that identity remains unchanged when attributes change, update behaviors work properly, and operations violating invariants are rejected. For instance, renaming to a valid title succeeds, while renaming to whitespace throws an error.

**Testing Services or Aggregates:** verify rules requiring coordination across multiple objects or data stores, such as not creating a book with an existing ISBN or not adding the same book twice to a loan.

**Database integration testing:** verify that unique constraints and transactions actually protect data under contention. Unit tests checking repository calls are not enough to prove the database prevents two concurrent requests from creating the same ISBN.

Representative test cases:

| Component | Scenario | Expected Result |
|---|---|---|
| `Isbn` | Valid ISBN string with hyphens | Normalized to a consistent form |
| `Isbn` | Empty string or invalid structure | Rejects creation of Value Object |
| `Book` | Create book with valid title | Creates Entity with identity |
| `Book` | Rename title to whitespace | Prevents invalid state |
| `Book` | Rename title while keeping same ID | Still the same Entity |
| `BookService` | ISBN already exists | Returns appropriate business error |
| Database | Two concurrent transactions save same ISBN | Unique constraint permits only one unique entry |

## 10. Common Mistakes

- **Making every data class an Entity.** An object holding only a value such as ISBN or Money usually fits a Value Object better if it has no separate identity.
- **Comparing Entities by all attributes.** If the title or status changes, equality across all attributes can cause one Entity to be mistaken for a different object.
- **Leaving Value Objects arbitrarily mutable.** Mutating a value in place unpredictably affects other objects referencing it. Create a new value instead.
- **Validating data only in the Controller.** Other flows can bypass the Controller; invariants must be enforced in the Model or appropriate business boundary.
- **Putting all rules in the constructor.** Constructors suit single-object invariants, but rules requiring queries across multiple Entities or transaction coordination usually belong to a Service, Aggregate, or the database.
- **Confusing invariants with UI constraints.** Only conditions essential to domain correctness need to be enforced as business invariants.
- **Giving the View direct access to Entities and all data fields.** This creates coupling to the storage model and can expose unnecessary data; consider a View Model or DTO.

## 11. Conclusion

Entities enable the Model to represent objects with their own identity and lifecycle. Value Objects represent values identified by their content and should generally be immutable. Invariants define conditions that must always hold true for business state to be valid.

When designing the Model in MVC, determine which objects require identity, which values should be Value Objects, and where each invariant—whether scoped to one object, a group of objects, or the entire dataset—should be protected. Placing rules at the right boundary helps the application keep data consistent regardless of whether requests arrive from a web form, an API, or a background job.
