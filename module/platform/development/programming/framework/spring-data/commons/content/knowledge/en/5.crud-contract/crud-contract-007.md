# Input Nulls, Missing Data, and Contract Exceptions

## Lesson Objectives

Three situations frequently conflated when using a repository are: passing invalid input, a valid operation with no matching data, and an operation failing for another reason. In Spring Data Commons, they carry distinct meanings and must be handled according to each CRUD method's contract.

This lesson belongs to the **CRUD Contract** chapter of the SPRING_DATA_COMMONS module. The focus is reading repository input preconditions and results accurately, thereby building services that do not hide errors or misreport data state.

After this lesson, you will be able to:

- Recognize nulls in single arguments, input collections, and elements inside collections.
- Distinguish a new entity with a null ID from passing a null ID into a lookup or delete method.
- Explain how CRUD methods represent nonexistent data.
- Classify input errors, update conflicts, constraint errors, and infrastructure failures.
- Place input validation and transaction boundaries according to application requirements.

Shared contracts do not replace the mapping and capabilities of each storage module. The practical example uses Spring Data JPA; JPA-specific details are noted where relevant.

## 1. Classify Before Choosing How to Handle

~~~mermaid
flowchart TD
    A["CRUD Request"] --> B{"Does input satisfy the contract?"}
    B -->|"No"| C["Input error: e.g., null ID or entity"]
    B -->|"Yes"| D{"Did the operation execute successfully?"}
    D -->|"No"| E["Exception per execution cause"]
    D -->|"Yes"| F["Result per method"]
    F --> G["Data present or changes applied"]
    F --> H["No data or nothing to delete"]
~~~

No data is merely one outcome of certain validly executed operations. It is not a universal representation for bad input or failed connections.

| Situation | Example | Meaning |
| --- | --- | --- |
| Input violates contract | `findById(null)` | Not yet a valid lookup-by-ID request. |
| No data | `findById(validId)` returns empty `Optional` | Read completed, but no object matched. |
| Nothing to delete by ID | Valid ID, but object no longer exists | Behavior is governed by the delete-by-ID contract. |
| Execution error | Connection, constraint, or version conflict error | Must not be interpreted as data not existing. |

Before writing a `try/catch` or fallback default, identify which row the request falls into.

## 2. Nulls in Single CRUD Arguments

Common CRUD methods have these input preconditions:

| Method | Parameter that must not be null | Behavior when violated under CRUD contract |
| --- | --- | --- |
| `save(entity)` | Input entity. | `IllegalArgumentException`. |
| `findById(id)` | ID to look up. | `IllegalArgumentException`. |
| `existsById(id)` | ID to check. | `IllegalArgumentException`. |
| `deleteById(id)` | ID to delete. | `IllegalArgumentException`. |
| `delete(entity)` | Entity to delete. | `IllegalArgumentException`. |

This table refers to null on the **parameter object**, not that every property inside an entity must be non-null.

For example:

~~~java
repository.save(null);
~~~

violates the method's input precondition. Meanwhile:

~~~java
Book draft = new Book("Spring Data Commons");
repository.save(draft);
~~~

can be a valid creation call even though `draft.getId()` is currently null, provided the module's mapping and new-entity detection support that usage.

### 2.1. A New Entity's Null ID Differs from a Null ID Argument

With a JPA entity using an auto-generated ID:

~~~text
save(non-null entity, entity.id not yet generated)
    -> can be valid for a new entity

findById(null)
    -> no valid identifier to search for
~~~

Do not apply a blanket rule such as "no entity with a null ID may be saved" when the model uses generated IDs on creation.

Conversely, a module using application-assigned IDs may require the ID to be prepared according to its mapping. Commons does not choose an ID-generation strategy on behalf of each technology.

For `delete(entity)`, a non-null entity also does not guarantee that every ID state is handled identically. Behavior with a new or unidentifiable entity still depends on the module and domain state.

### 2.2. IllegalArgumentException Is Not NullPointerException

If you want a service to reject nulls with the same explicit input-error type, you can write:

~~~java
private static void requireId(Long id) {
    if (id == null) {
        throw new IllegalArgumentException("ID must not be null");
    }
}
~~~

`Objects.requireNonNull(id)` normally throws `NullPointerException` when `id` is null. That is the behavior of Java's helper method, not the same exception choice as above.

Not every null check preserves the exact exception type you wish to expose at the service layer.

## 3. Nulls in Input Collections

Methods taking multiple objects or multiple IDs have two distinct precondition levels:

1. The input collection itself must not be null.
2. Elements inside the collection must not be null either.

| Method | Input collection | Inner elements |
| --- | --- | --- |
| `saveAll(entities)` | Non-null. | No null entities. |
| `findAllById(ids)` | Non-null. | No null IDs. |
| `deleteAllById(ids)` | Non-null. | No null IDs. |
| `deleteAll(entities)` | Non-null. | No null entities. |

Null at either level violates the contract and can lead to `IllegalArgumentException` under the corresponding CRUD method.

### 3.1. Null Collection, Empty Collection, and Collection with a Null Element

These three values are distinct:

~~~java
Iterable<Long> missingInput = null;

Iterable<Long> emptyInput = List.of();

Iterable<Long> invalidElements = Arrays.asList(10L, null, 12L);
~~~

- `missingInput` has no valid input collection.
- `emptyInput` is a valid collection containing zero elements.
- `invalidElements` is an existing collection containing an element that violates the contract.

Collection-taking CRUD methods do not require at least one element by default. Ordinarily, an empty collection leads to an empty result or nothing to process. If the application wants to reject an empty batch, that is an additional application rule.

### 3.2. Watch Where the Exception Actually Originates

The following is not an appropriate way to observe how the repository handles null elements:

~~~java
List<Long> ids = List.of(10L, null);
repository.findAllById(ids);
~~~

`List.of` rejects null elements itself and throws an exception right when creating the list. The repository call never happens.

If you need to verify the non-null element precondition at the repository boundary, use a collection that permits constructing that value, such as `Arrays.asList` in the previous example.

When analyzing an exception, always identify whether it came from input construction, service validation, or the repository implementation.

### 3.3. A Violation on a Later Element Does Not Prove Earlier Elements Were Not Processed

A method accepting `Iterable` may iterate and process element by element. Do not infer solely from the "no null elements" contract that the implementation definitely scans the whole collection before doing any work.

If data has valid elements first and a null at the end, whether changes occur before the error is thrown depends on the implementation and transaction boundaries.

When you want to reject the entire request before calling the repository, the service can do one pass to validate and build a stable input list. Pre-validation still does not replace transactions for errors that can happen during writes.

## 4. How Is Nonexistent Data Represented?

| Method or situation | Absent result under the relevant contract |
| --- | --- |
| `findById(id)` with valid unfound ID | `Optional.empty()`, not `null`. |
| `existsById(id)` with valid nonexistent ID | `false`. |
| `findAll()` when no objects exist | Empty `Iterable` or `List` depending on interface, not `null`. |
| `findAllById(ids)` with some IDs unfound | Missing IDs produce no corresponding elements in the result. |
| `count()` when no objects exist | `0`. |
| `deleteById(id)` when object is not found | Under the contract examined here, missing cases are ignored. |
| `deleteAllById(ids)` with unfound IDs | Missing objects are ignored under the delete-by-ID contract. |

### 4.1. Empty `Optional` Differs from a `null` `Optional`

With a contract-compliant implementation:

~~~java
Optional<Book> result = repository.findById(bookId);
~~~

`result` is a valid `Optional` object. If there is no book, `result.isEmpty()` is `true`.

If a custom implementation or stub returns `null` for this signature, that violates the return contract. Do not force callers to check both `null` and an empty `Optional` to compensate for that bug.

### 4.2. `findAllById` Reserves No Placeholders for Missing IDs

Suppose the input contains IDs `10`, `99`, and `12`, while only `10` and `12` exist.

The result may contain the two found entities. It does not include a `null` element at position `99` and is not a list of `Optional`s matching the input size.

Result order is also not guaranteed to match the order of passed-in IDs. If you need to report specifically which IDs are missing, match them by identifier.

### 4.3. Deleting by a Missing ID Is Not a Mandatory Error

With `deleteById`, an ID with no remaining data is ignored under the CRUD contract examined here. Do not build business logic around an expectation that "deleting a missing ID always throws an exception."

However, that does not mean deletion never fails. Connection, constraint, or execution errors can still occur.

If the application requires distinguishing "existed and was deleted" from "already did not exist," a `void` method alone does not supply enough information. Checking beforehand with `existsById` also does not guarantee data stays unchanged between the two calls. When this distinction matters, design an operation and data-store capability suited to it.

## 5. A Non-Null Entity Can Still Be Invalid

Method contracts, domain rules, and storage constraints are three distinct layers.

| Layer | Example | Where typically checked |
| --- | --- | --- |
| Repository input contract | Null entity or ID. | Repository boundary and proactive service checks. |
| Domain rules | Title must not be blank or whitespace-only. | Constructor, domain methods, or service per design. |
| Mapping and storage constraints | Non-null column, unique values, foreign keys. | Mapping, provider, and data store. |

An entity with `title = null` is still a non-null Java object. That case is not the same as `save(null)`.

If mapping disallows a null title, saving the entity may fail when the provider or database validates data. The exact error type and detection timing also depend on the module.

Similarly, nullability annotations or IDE hints do not automatically replace runtime checks and storage constraints. Read carefully what scope an annotation describes: parameter, return value, or domain property.

## 6. Example Service Validating Input Before Calling the Repository

The example below uses JPA for mapping and `ListCrudRepository` for the CRUD contract. It assumes the application has configured the JPA module, datasource, and appropriate scanning.

### 6.1. Domain with Generated ID and Version

File `domain/Book.java`:

~~~java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "library_book")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String title;

    protected Book() {
    }

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getTitle() {
        return title;
    }
}
~~~

`@Id`, `@GeneratedValue`, and `@Version` here belong to JPA. `version` supports optimistic locking in the JPA example; not every module implements concurrency control the same way.

This constructor keeps the example simple and does not validate the title yet. The service below proactively enforces a pre-save validation policy.

### 6.2. Repository

File `repository/BookRepository.java`:

~~~java
package com.example.library.repository;

import com.example.library.domain.Book;
import org.springframework.data.repository.ListCrudRepository;

public interface BookRepository
        extends ListCrudRepository<Book, Long> {
}
~~~

The `List` variant allows `saveAll` to return a `List` in the service example. The non-null preconditions of the CRUD contract remain unchanged.

### 6.3. Exception for Business Cases Requiring the Book to Exist

File `BookNotFoundException.java`:

~~~java
package com.example.library;

public class BookNotFoundException extends RuntimeException {

    public BookNotFoundException(Long id) {
        super("Book not found: " + id);
    }
}
~~~

This is an application-defined exception. The repository does not throw this exception itself when a valid `findById` call yields no result.

### 6.4. Service

File `BookService.java`:

~~~java
package com.example.library;

import com.example.library.domain.Book;
import com.example.library.repository.BookRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class BookService {

    private final BookRepository repository;

    public BookService(BookRepository repository) {
        this.repository = repository;
    }

    public Optional<Book> findOptional(Long id) {
        requireId(id);
        return repository.findById(id);
    }

    public Book requireBook(Long id) {
        requireId(id);

        return repository.findById(id)
            .orElseThrow(() -> new BookNotFoundException(id));
    }

    public Book saveBook(Book candidate) {
        requireBookInput(candidate);
        return repository.save(candidate);
    }

    public List<Book> saveBatch(Iterable<Book> candidates) {
        if (candidates == null) {
            throw new IllegalArgumentException(
                "Book list must not be null"
            );
        }

        List<Book> validated = new ArrayList<>();

        for (Book candidate : candidates) {
            requireBookInput(candidate);
            validated.add(candidate);
        }

        if (validated.isEmpty()) {
            return List.of();
        }

        return repository.saveAll(validated);
    }

    public void deleteIfPresent(Long id) {
        requireId(id);
        repository.deleteById(id);
    }

    private static void requireId(Long id) {
        if (id == null) {
            throw new IllegalArgumentException(
                "ID must not be null"
            );
        }
    }

    private static void requireBookInput(Book book) {
        if (book == null) {
            throw new IllegalArgumentException(
                "Book must not be null"
            );
        }

        if (book.getTitle() == null
                || book.getTitle().isBlank()) {
            throw new IllegalArgumentException(
                "Book title must not be blank"
            );
        }
    }
}
~~~

The service makes clear decisions:

- Null IDs, entities, or batches are rejected.
- Every batch element is validated before calling `saveAll`.
- An empty batch is accepted and returns an empty list.
- A new entity is not rejected simply because its ID has not been generated yet.
- An optional lookup keeps `Optional`; a lookup requiring data uses a business exception.
- Deleting a missing ID is accepted, while execution errors are not swallowed.

The `validated` list locks down the input references in a single pass, avoiding the assumption that every `Iterable` can be iterated arbitrarily many times. It does not create a deep copy of entities or provide a transaction mechanism.

Nor does this code claim that validating the title in the service is the only place to keep domain rules. Another design could enforce that condition right inside the constructor or domain behavior.

## 7. Exceptions by Cause, Not Just Method Name

### 7.1. IllegalArgumentException: Invalid Input or Usage

A null in a forbidden argument is one clear cause. Other invalid usages can also raise this exception type at the application or infrastructure layer.

Do not conclude that every `IllegalArgumentException` means the user typed a bad ID. Locate where it was thrown; a null can come from a programming bug inside the application.

In the sample service, input-validation messages help pinpoint the specific violated precondition.

### 7.2. OptimisticLockingFailureException: State Conflict

Save paths and some delete paths can throw `OptimisticLockingFailureException` when an entity's version state no longer matches stored data.

The contract also mentions cases where an entity assumed to exist is no longer found while executing the operation. Do not infer from this that every implementation reports the exact same error for every missing entity; state detection and version checks depend on the module.

JPA example with two independent persistence contexts:

~~~text
Initial: stored data has version 4
Flow A reads entity with version 4
Flow B reads entity with version 4
Flow A updates successfully, stored version becomes 5
Flow B saves stale entity with version 4
    -> optimistic locking conflict can be detected
~~~

This is neither a null error nor an empty search result. The application needs a conflict-handling policy, such as reporting that data changed or re-running the business logic when appropriate.

Do not clear or overwrite the version just to force a save through. Version is information used by concurrency control.

### 7.3. DataIntegrityViolationException: Data Violates a Constraint

Constraints such as uniqueness, non-null columns, or foreign-key references can cause write operations to fail. When integrated and translated accordingly, Spring can represent this via `DataIntegrityViolationException` or a related class.

For example, a non-null `Book` entity with a null `title` can fail at the provider or data store if not blocked earlier. Do not assume every module throws the exact same exception class for every violation kind.

Service-level checks give early feedback, yet do not eliminate the need for data constraints. For example, two concurrent requests can still pass an application-level uniqueness check before racing at the data store.

### 7.4. Infrastructure and Configuration Errors

Connection errors, unavailable resources, or mapping/data-access configuration issues can arise during repository operations.

Spring's `DataAccessException` hierarchy has appropriate error categories for many data-access failures. However, not every configuration error or programming bug necessarily appears under that exact base class.

Classify by root cause; do not turn every exception raised near a repository into a "data does not exist" message.

## 8. Why Should You Not Catch Every Error and Return an Empty Value?

An information-destroying pattern:

~~~java
public Optional<Book> find(Long id) {
    try {
        return repository.findById(id);
    } catch (Exception exception) {
        return Optional.empty();
    }
}
~~~

This pattern makes null input, lost connectivity, and a missing book look identical to the caller.

A similar pattern with batches:

~~~java
try {
    return repository.saveAll(books);
} catch (Exception exception) {
    return List.of();
}
~~~

The empty list then hides whether the input batch was empty, the entire operation failed, or part of the data was already affected in some transaction context.

With `saveAll`, a normal return value has the same number of elements as the input per the contract. Silently replacing an error with an empty list for a non-empty batch invents a different contract without informing the caller.

When translating errors:

- Preserve the distinction among input errors, missing data, conflicts, and system errors.
- If wrapping in an application exception, keep the underlying cause for investigation.
- Clarify whether the transaction will complete or roll back under the actual mechanism.
- Do not use an empty value to hide a failed write.

## 9. When Can Exceptions Appear?

### 9.1. Reads and Writes Have Different Mechanics

An input error is usually detected when the method is called or when the service checks arguments.

For write operations, the moment an error occurs is not always right on the `repository.save(...)` line. In JPA, changes may be validated or synchronized during flush or when the transaction prepares to commit.

~~~text
Service starts transaction
    -> save is called
    -> continues business logic
    -> flush or commit
    -> constraint or conflict error is detected
~~~

If commit happens after the service method returns via a transaction interceptor, a `try/catch` block wrapping only the `save` line inside the method may fail to catch an error raised at commit time.

### 9.2. Flush Is Not Commit

Flushing synchronizes pending changes to the database under JPA's mechanism. It does not guarantee that the transaction completed successfully.

An operation that already flushed can still be rolled back before commit. Do not treat "`save` did not throw immediately" or "SQL was logged" as sole proof of the final business outcome.

### 9.3. Catching an Error Does Not Automatically Recover the Transaction

If an error marks the transaction rollback-only, catching the exception and continuing operations inside the same transaction does not guarantee the remaining work can commit.

Error translation, retry, or transaction-splitting policies must fit the module and business boundaries. A `catch` statement neither starts a new transaction nor clears the failed state of the old transaction.

## 10. `saveAll` and `deleteAll` Do Not Automatically Guarantee Everything You Need

Method names containing "All" indicate input scope; they do not automatically promise:

- Executing a single physical statement.
- Using driver batching.
- Identical performance across every data store.
- A shared atomic transaction across every module.
- Validating the entire input before beginning processing.

With normally configured Spring Data JPA, inherited write methods carry appropriate transaction settings. If an outer transaction exists, they can join it. However, do not turn this detail into a global Commons guarantee for every technology.

When business logic requires "all succeed or nothing changes," specify the transaction manager, transaction boundaries, data-store support, and rollback rules.

Validating the entire batch upfront like the sample service helps reject null elements before calling the repository. It does not prevent constraint or conflict errors from happening afterward.

Also distinguish `deleteAll(entities)` from zero-argument `deleteAll()`: the first takes a collection to delete, whereas the second requests deleting all objects in repository scope. A null input collection is not shorthand for "delete everything."

## 11. Choosing Responses at the Application Layer

| Cause | Potentially suitable response |
| --- | --- |
| Required parameter is null | Reject at the appropriate boundary and specify the required field. |
| Valid ID with no object on an optional lookup | Keep empty `Optional` for the caller to handle. |
| Business logic requires the object to exist | Turn absence into a clear exception or business result. |
| Delete by already-missing ID when business permits | Accept the absent-data state per contract. |
| Version conflict | Report conflict or retry business logic under a defined policy. |
| Data constraint violation | Classify constraint and respond per application contract. |
| Infrastructure failure | Preserve system-error semantics and handle at the right layer. |

Commons does not decide HTTP status codes, UI messages, or background-job statuses. An API may map a nonexistent resource to 404, but that is an API contract built on top of repository outcomes.

Do not map an overly broad exception class to a single status without checking its origin. For example, an `IllegalArgumentException` caused by an internal bug does not automatically prove the user sent bad input.

## 12. Practice Scenario Table

When verifying in a configured application, separate these cases:

| Input or condition | Outcome to distinguish |
| --- | --- |
| `findById(null)` | Input violation, distinct from empty `Optional`. |
| `findById(validMissingId)` | Empty `Optional` if the read completes normally. |
| `existsById(validMissingId)` | `false`. |
| `save(null)` | Invalid input entity. |
| New entity with null ID under suitable ID-generation mapping | Can be a valid creation call. |
| Non-null entity with null title | Domain validation or storage constraint, not equivalent to `save(null)`. |
| `saveAll(null)` | Invalid input collection. |
| `saveAll` with one null element | Element precondition violation; consider transactions when analyzing impact. |
| `findAllById` with both existing and missing IDs | Only found objects returned, no `null` placeholders. |
| `deleteById` with missing ID | Do not treat a missing-data exception as mandatory output. |
| Updating an entity with a stale version | Can detect optimistic locking error. |
| Connection error during read | Must not be turned into "no data." |
| Constraint error detected at commit | Must observe at the right transaction boundary, not just the `save` line. |

If constructing input containing `null`, make sure the observed exception comes from the layer you intend to test. An NPE from `List.of` does not test the contract of `saveAll` or `findAllById`.

## 13. Applied Exercises

### Exercise 1: Classifying Six Requests

Classify the following situations into input error, valid absence, domain error, or execution error:

1. Look up a book by a null ID.
2. Look up a book by a valid ID with no stored data yet.
3. Save a null entity.
4. Save a non-null entity whose title contains only whitespace.
5. Save an update carrying a stale version.
6. Delete by the valid ID of a book that was already deleted earlier.

For situation 4, clarify whether the application checks in the constructor, service, or lets a storage constraint catch it. The same bad data may be blocked at different layers, yet that does not merge the three contract layers into one.

### Exercise 2: Fixing a Service That Misreports Missing Data

A service currently catches every `Exception` from the repository and returns an empty `Optional` or empty list.

Redesign it so missing data keeps its true meaning, null inputs are clearly rejected, and infrastructure errors are not masked. Where a business exception is needed, state exactly which condition raises it.

### Exercise 3: Designing a Controlled Batch

Given a batch containing several valid entities and one null entity at the end:

- Decide how to validate everything before calling the repository.
- Determine whether the business case requires atomicity.
- Explain why a pre-check for nulls is not enough to guarantee error-free writes.
- Identify where exceptions must be observed if the module can defer writes until flush or commit.

Using CRUD according to contract starts by calling each state by its right name: null violates input, missing data is a method-defined outcome, and execution exceptions must be preserved and classified by cause. When these three parts are clear, the service can respond accurately without shifting domain or data-store responsibilities onto Commons.