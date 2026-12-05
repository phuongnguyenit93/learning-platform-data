# findById, Optional, and Missing Results

## Lesson Objectives

When looking up an object by identifier, an application cannot assume the object always exists. A properly typed ID might never have been used, the object might have been deleted, or the read operation might fail due to an infrastructure issue.

Spring Data Commons expresses the presence or absence of an object through the `findById` contract returning `Optional`. Understanding this contract helps the application distinguish a normal absent result from a data-access error, and choose the right handling strategy for each business case.

This lesson belongs to the **CRUD Contract** chapter of the SPRING_DATA_COMMONS module. After this lesson, you will be able to:

- Read the signature and input preconditions of `findById` accurately.
- Handle `Optional` without relying on a `null` value or arbitrarily calling `get()`.
- Choose among preserving the optional result, transforming data, providing a default value, and throwing a business exception.
- Avoid turning connection errors or query failures into "not found" messages.
- Recognize limitations around read timing, transactions, and JPA mechanisms.

## 1. The findById Contract in Commons

Part of the `CrudRepository<T, ID>` contract has the form:

~~~java
Optional<T> findById(ID id);
~~~

With a repository:

~~~java
public interface BookRepository
        extends CrudRepository<Book, Long> {
}
~~~

the method can be understood from the caller's side as:

~~~java
Optional<Book> findById(Long id);
~~~

The two type parameters of the repository specify the domain type to look up and the accepted identifier type.

Key parts of the contract include:

| Element | Meaning |
| --- | --- |
| Input `id` | Identifier of the object; must not be null. |
| Object exists | Returns an `Optional` containing the matching object. |
| Object does not exist | Returns `Optional.empty()`. |
| Null input | Contract violation; the method may throw `IllegalArgumentException` under the CRUD contract. |
| Error accessing or processing data | May throw an exception; must not be represented as `Optional.empty()` by default. |

For a contract-compliant implementation, the returned `Optional` object itself must never be `null`.

`ListCrudRepository` inherits this lookup-by-ID contract; the word "List" does not make `findById` return a list. The result is still `Optional<T>`.

Here `Optional` is the Java type used by Commons in synchronous repository contracts. It is not an entity type and not a state stored in the data store.

## 2. Three Outcomes to Distinguish

~~~mermaid
flowchart TD
    A["Call findById with a valid ID"] --> B{"Did the read operation complete normally?"}
    B -->|"No"| C["Exception: handle the error by cause"]
    B -->|"Yes"| D{"Is there a matching object?"}
    D -->|"Yes"| E["Optional containing entity"]
    D -->|"No"| F["Optional.empty"]
~~~

### 2.1. Found

~~~java
Optional<Book> result = repository.findById(bookId);
~~~

If an object is present, `result.isPresent()` is `true`. The caller can extract or transform the object according to its goal.

Having an entity in `Optional` does not mean all related associations have been loaded, that the data is immutable, or that the entity will continue to exist forever after the read.

### 2.2. Not Found

If there is no corresponding object in the read context, the repository returns `Optional.empty()`.

This can be a normal business outcome:

- A user opens a link to an object that has been deleted.
- A synchronization job looks up an object that does not yet exist in the target system.
- A processing step runs only when data is already present.

Absence of an object is not automatically an exception at the repository level. The caller decides whether that absence violates a business requirement.

### 2.3. Read Operation Failed

If the data store cannot be reached, mapping has an issue, or the query fails, you cannot conclude that the object does not exist.

These errors can be represented by the module through Spring's data-access exception hierarchy or related exceptions. The specific exception type depends on the cause, configuration, and storage technology.

> `Optional.empty()` expresses a completed read that found no object under the contract. It is not a generic code for every failure during a read.

## 3. Valid Input Does Not Guarantee Data Exists

### 3.1. ID Must Not Be Null

Do not use:

~~~java
repository.findById(null);
~~~

to express the request "no ID." That is an invalid input, different from passing a nonexistent ID.

The service layer can proactively check:

~~~java
private static void requireId(Long id) {
    if (id == null) {
        throw new IllegalArgumentException("ID must not be null");
    }
}
~~~

This check makes the input precondition explicit at the service boundary. It does not replace all repository checks or constraints.

Do not blindly apply the rule "every ID must be greater than 0" to every repository. The type and value domain of an ID are determined by the domain, mapping, and storage mechanism; another module may use a UUID, a string, or a composite identifier type.

### 3.2. Invalid Format Differs from Nonexistence

For a repository accepting `Long`, an input string that cannot be parsed into `Long` is a conversion or input-validation error at an earlier layer.

Conversely, a properly typed `Long` value with no matching object leads to a not-found result when the read operation completes normally.

These two situations must be classified separately in the application. Do not convert every ID parsing error into an empty `Optional` and pretend the data store was queried.

### 3.3. No Need to Construct an Entity to Look Up by ID

An ID object is sufficient:

~~~java
Optional<Book> result = repository.findById(bookId);
~~~

There is no need to create an empty entity, set its ID, and call `save` just to see whether data exists. `save` is a write operation and behaves differently from a lookup.

## 4. Repository and Data Model Example

The practical section uses Spring Data JPA to illustrate the Commons contract. It assumes the application already has a datasource, mapping, and appropriate repository configuration. The DTO example uses a Java version that supports `record`.

### 4.1. Domain Book

File `domain/Book.java`:

~~~java
package com.example.library.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "library_book")
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean active;

    protected Book() {
    }

    public Book(String title, boolean active) {
        this.title = title;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

The annotations here belong to JPA, not to any shared mapping requirement of Commons. The `active` property is used in the result-filtering example below; it does not create a soft-delete mechanism by itself.

### 4.2. Repository

File `repository/BookRepository.java`:

~~~java
package com.example.library.repository;

import com.example.library.domain.Book;
import org.springframework.data.repository.CrudRepository;

public interface BookRepository
        extends CrudRepository<Book, Long> {
}
~~~

There is no need to redeclare `findById` because the repository already inherits that method.

In this application, Commons provides the contract while Spring Data JPA provides the JPA execution mechanism. Adding Commons alone without a storage module and matching configuration is not enough to create a repository that accesses a database.

### 4.3. DTO for Read Results

File `BookView.java`:

~~~java
package com.example.library;

import com.example.library.domain.Book;

public record BookView(Long id, String title) {

    public static BookView from(Book book) {
        return new BookView(book.getId(), book.getTitle());
    }
}
~~~

The DTO takes only the simple properties used in the example. `Optional` can transform an entity into a DTO while preserving the meaning of presence or absence of a result.

## 5. Three Reasonable Ways to Handle Results in the Service Layer

### 5.1. Keep the Optional Result for the Caller

If the caller is entitled to decide how to handle a missing book, the service can keep returning `Optional`.

### 5.2. Require the Object to Exist

If business logic can proceed only when the book exists, the service can turn an empty `Optional` into a meaningful exception.

File `BookNotFoundException.java`:

~~~java
package com.example.library;

public class BookNotFoundException extends RuntimeException {

    public BookNotFoundException(Long id) {
        super("Book not found: " + id);
    }
}
~~~

This exception does not decide the response protocol for HTTP, CLI, or a background job. The layer receiving the exception maps it according to the application context.

### 5.3. Illustrative Service

File `BookLookupService.java`:

~~~java
package com.example.library;

import com.example.library.domain.Book;
import com.example.library.repository.BookRepository;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class BookLookupService {

    private final BookRepository repository;

    public BookLookupService(BookRepository repository) {
        this.repository = repository;
    }

    public Optional<BookView> findView(Long id) {
        requireId(id);

        return repository.findById(id)
            .map(BookView::from);
    }

    public BookView requireView(Long id) {
        requireId(id);

        Book book = repository.findById(id)
            .orElseThrow(() -> new BookNotFoundException(id));

        return BookView.from(book);
    }

    public Optional<BookView> findActiveView(Long id) {
        requireId(id);

        return repository.findById(id)
            .filter(Book::isActive)
            .map(BookView::from);
    }

    private static void requireId(Long id) {
        if (id == null) {
            throw new IllegalArgumentException(
                "ID must not be null"
            );
        }
    }
}
~~~

The three methods express three different business contracts:

| Method | When a matching book exists | When no matching result exists |
| --- | --- | --- |
| `findView` | Returns an `Optional` containing the DTO. | Returns an empty `Optional`. |
| `requireView` | Returns the DTO directly. | Throws `BookNotFoundException`. |
| `findActiveView` | Returns the DTO if the book is active. | Returns an empty `Optional` if the book is missing or inactive. |

In all three cases, data-access failures are not turned into "not found" by this service.

### An Empty Optional Can Come from a Post-Query Step

In `findActiveView`, an empty `Optional` no longer carries only the meaning "the repository did not find the ID." It can also happen because `filter` excluded a book that exists but is inactive.

Therefore, read the contract of the service method itself rather than applying the meaning of `findById` directly to every `Optional` processing chain.

If business logic needs to distinguish "does not exist" from "deactivated," read the object and classify the two situations explicitly. If you want to combine them, returning an empty result should be an intentional decision.

## 6. Using Optional Operations for Their Intended Purpose

### 6.1. `map` to Transform a Present Result

~~~java
Optional<BookView> view = repository.findById(bookId)
    .map(BookView::from);
~~~

If an entity is present, the mapper function is called. If the initial `Optional` is empty, the result stays empty and the mapper function is not called.

There is no need to write an `if` branch and manually construct `Optional.of(...)` just to convert the result type.

One detail to remember: if the function passed to `map` returns `null`, the resulting `Optional` becomes empty. If conversion must succeed whenever an entity is present, avoid letting the mapper silently return `null` and hide the cause.

### 6.2. `orElseThrow` When Business Logic Requires Existence

~~~java
Book book = repository.findById(bookId)
    .orElseThrow(() -> new BookNotFoundException(bookId));
~~~

The exception supplier is called when the `Optional` is empty. Using a domain-meaningful exception helps the caller understand the situation better than a generic `NoSuchElementException`.

Throwing an exception here is a service decision, not evidence that the repository encountered a query error.

### 6.3. `orElse` and `orElseGet` Evaluate the Fallback at Different Times

Compare:

~~~java
Book value = result.orElse(loadFallbackBook());
~~~

with:

~~~java
Book value = result.orElseGet(() -> loadFallbackBook());
~~~

`result` is an existing `Optional`, and `loadFallbackBook` represents an application function providing a fallback value.

In the first form, the argument expression is evaluated before calling `orElse`, even when `Optional` already contains an entity. In the second form, the supplier is invoked only when `Optional` is empty.

If the fallback is just a simple pre-existing value, the difference is usually negligible. If the fallback queries data, writes business logs, or constructs objects with side effects, the difference is observable.

Do not use a fallback to automatically create and save a new entity when the business operation only calls for a read. "Create if not found" is a separate write operation that requires decisions on identity, uniqueness constraints, and concurrent races.

### 6.4. `ifPresent` When You Only Need to Act on Present Data

~~~java
repository.findById(bookId)
    .ifPresent(book ->
        System.out.println(book.getTitle())
    );
~~~

This works well when no action is needed if data is absent. It is not suitable if the caller must receive a result or an explicit absence notification.

### 6.5. Avoid `get()` Without an Absence-Handling Policy

~~~java
Book book = repository.findById(bookId).get();
~~~

If not found, this call throws `NoSuchElementException`. That error does not clearly explain which business requirement was violated.

You can usually use `map`, `orElseThrow`, or handle the empty branch explicitly. Do not call `isPresent()` followed by `get()` everywhere just because it is the first pattern you learned.

## 7. Handling Patterns That Distort the Contract Meaning

### 7.1. Catching Every Exception and Returning an Empty Optional

This is an inappropriate pattern:

~~~java
public Optional<Book> find(Long id) {
    try {
        return repository.findById(id);
    } catch (Exception exception) {
        return Optional.empty();
    }
}
~~~

This pattern makes very different situations indistinguishable:

- No book exists.
- The database is unreachable.
- The ID is null.
- Mapping or configuration has an error.

If the API layer relies on an empty `Optional` to return a "not found" message, a lost connection can be misreported as nonexistent data.

Only translate exceptions when the application has a clear reason and rule. If an infrastructure error must be wrapped into another exception, preserve the error semantics and underlying cause.

### 7.2. Returning `null` Instead of `Optional`

Do not write a wrapper that returns `null` in the absent branch when the signature is already `Optional<Book>`. Callers would have to check both `null` and an empty `Optional`, defeating the purpose of the contract.

Similarly, when writing your own implementation or stub:

- `Optional.of(value)` requires a non-null `value`.
- `Optional.ofNullable(value)` converts a possibly null value into an `Optional`.
- `Optional.empty()` represents absence directly.

There is no need to wrap the result of `repository.findById(id)` with `Optional.ofNullable`. The repository already returns an `Optional`; wrapping it again creates unnecessary nesting and can mask a contract-violating implementation.

### 7.3. Converting Back to `null` Too Early

~~~java
Book book = repository.findById(bookId).orElse(null);
~~~

This may be needed when integrating with a legacy API that requires `null`, but using it throughout a service forces the application back into managing null branches that the `Optional` contract already expressed clearly.

Keep the presence/absence semantics intact up to the layer that decides behavior.

### 7.4. Comparing `Optional` by Object Identity

Do not use:

~~~java
result == Optional.empty()
~~~

to check absence. Use `isEmpty()` or `isPresent()`.

The goal is to check the state of the result, not the identity of a specific `Optional` object.

## 8. Should You Call `existsById` Before `findById`?

A common pattern:

~~~java
if (!repository.existsById(bookId)) {
    return Optional.empty();
}

return repository.findById(bookId);
~~~

If the ultimate goal is to retrieve the entity, `findById` already expresses both presence and absence. Checking existence beforehand usually adds an extra repository call without removing the need to handle `Optional`.

Furthermore, existence can change between the two calls:

~~~text
T1: existsById returns true
T2: another operation deletes the object
T3: findById returns Optional.empty
~~~

Checking beforehand is neither a locking mechanism nor a guarantee that the entity still exists at read time.

Distinguish two needs:

| Need | Direct contract |
| --- | --- |
| Only need to know whether it exists. | `existsById`. |
| Need the entity contents if it exists. | `findById` and handle `Optional`. |

Actual data access and statement count depend on the module, caching, and transactions. You do not have to claim every call always maps to exactly one SQL statement to recognize that the pre-check pattern can be redundant.

## 9. `findById` Is an Identifier Lookup Method, Not Just Any Query Name

In Spring Data, reserved CRUD methods such as `findById` target the domain's identifier property.

Suppose a JPA domain has the illustrative structure:

~~~java
@Entity
class Customer {

    @Id
    private Long pk;

    private Long id;
}
~~~

Here:

- `pk` is the JPA identifier.
- `id` is merely a regular property named `id`.

With a CRUD repository managing `Customer` with ID type `Long`, the inherited `findById` method targets the identifier `pk`; it does not automatically switch to the regular field `id` just because of the name match.

If you want a derived query searching by the regular property named `id`, you can use a descriptive name to avoid colliding with the reserved method, such as:

~~~java
Optional<Customer> findCustomerById(Long id);
~~~

This example requires domain and module support for the corresponding query. If the regular property is not unique while the method returns a single optional result, multiple matching rows can cause a result-size error rather than an empty `Optional`.

The key takeaway is to distinguish **the domain identifier** from **a property name in a derived query**. This prevents reading the wrong data when a domain uses special naming.

## 10. Limits of a "Found" or "Not Found" Conclusion

### 10.1. Results Are Tied to the Read Context

Lookup-by-ID results depend on the data source, transaction, and access rules the application actually uses.

Some applications use multi-tenancy, filters, or soft-delete exclusion mechanisms. When those mechanisms are active, an ID may return no result in the current context even though physical data still exists elsewhere or in another scope.

Commons does not automatically enable these mechanisms. What to avoid is elevating a single read result into an absolute claim about all data in every context.

### 10.2. Being Found Does Not Mean the Next Operation Will Always Succeed

After `findById` returns an entity, another process can update or delete the data before the next operation.

If business logic needs to detect update conflicts or protect a sequence of operations, evaluate transactions, optimistic locking, or locking mechanisms suited to the module. `Optional` does not play the role of a data lock.

Merely adding a transaction annotation also does not provide the same consistency guarantee across all isolation levels, modules, and data stores.

### 10.3. JPA May Return an Entity from the Persistence Context

With JPA, looking up by ID may return an entity already managed in the persistence context. Do not assume every `findById` call issues a fresh SELECT statement.

If you are verifying external effects or re-read behavior, you must understand the active persistence context and transaction boundaries. Seeing the same value across two calls is not enough to conclude two independent database reads occurred.

### 10.4. Having an Entity Does Not Mean Every Association Is Loaded

An `Optional` containing an entity does not make the entity's entire relationship graph initialized data.

In the example, the DTO uses only the simple ID and title. If DTO mapping needs to access lazy associations in JPA, design the conversion point and data-loading strategy appropriately. `Optional` does not solve loading associations outside a persistence context.

## 11. Distinguishing from `getReferenceById` and Multi-ID Queries

### 11.1. `getReferenceById` Is a JPA-Specific API

`JpaRepository.getReferenceById` can return a reference and defer existence checking or data loading until the reference is used. Details can depend on the provider and context.

This API does not return `Optional` and does not replace `findById` when the goal is to immediately receive a presence/absence result under the contract studied here. Having a reference does not prove the entity actually exists; errors related to a nonexistent entity can appear when the reference is accessed.

This is a JPA-module-level difference. Do not project this name or behavior onto every Commons repository.

### 11.2. `findAllById` Does Not Return One `Optional` per ID

If you need to read multiple objects, `findAllById` is a different contract. Missing IDs may produce no elements in the result collection; do not expect a list of `Optional` values with the same count and positions as the input.

Result ordering is also not guaranteed to match the input ID list order. If business logic needs to identify which IDs are missing, match the results by identifier.

The fact that `findById` explicitly represents an optional result does not mean every other lookup API has the same return shape.

## 12. Choosing an Absence Policy by Business Case

| Context | Potentially suitable handling |
| --- | --- |
| Optional lookup within a processing step. | Keep `Optional` so the caller decides. |
| Opening a resource required to exist by ID. | Service throws a clear exception; HTTP layer can map to 404 if that is the API contract. |
| Perform an action only when data exists. | Use `ifPresent` or an equivalent branch. |
| Display a simple value when data is missing. | `map` then provide a meaningful fallback. |
| Distinguish nonexistence from failing business eligibility. | Read and classify explicitly; avoid collapsing with `filter` if two distinct states are needed. |
| Connection or mapping error. | Preserve and classify system errors by cause; do not convert into absence. |

Commons does not automatically return HTTP status codes, generate UI messages, or decide whether to continue or stop a background job. Those decisions belong to the application contract built on top of repository results.

If choosing a default behavior when data is missing, clarify whether it is a presentation value or an action that creates new data. Those two have very different impacts.

## 13. Self-Verification Scenarios

When practicing in a configured application, you can verify the following cases:

| Scenario | What to observe |
| --- | --- |
| ID of a book that was saved and currently exists. | Repository returns an `Optional` containing the matching identifier. |
| Valid ID with no book in the read context. | Repository returns an empty `Optional`, not `null`. |
| Null ID. | Rejected as an input precondition violation, not treated as "no book found." |
| `requireView` receives a nonexistent ID. | Service throws `BookNotFoundException` due to business policy. |
| `findActiveView` receives the ID of an inactive book. | Empty `Optional` due to `filter`, even though the repository may have found the entity. |
| Data store unreachable. | Error is preserved or translated into a meaningful system error, not an empty `Optional`. |
| `Optional` already has a value, but `orElse` is used with a fallback function. | The fallback expression is still evaluated before the call. |
| `Optional` already has a value and `orElseGet` is used. | The fallback supplier is not invoked. |
| An object is deleted between `existsById` and `findById`. | The prior check does not guarantee the subsequent read still yields a result. |

This table describes behaviors to verify; it does not replace specifying the module, transactions, and input data for a concrete practice session.

## 14. Applied Exercises

### Exercise 1: Designing Two Service Contracts

Using the same `BookRepository`, write:

- A method returning `Optional<BookView>` so the caller decides when a book is missing.
- A method returning `BookView` and throwing a business exception when the book is missing.

Explain why both methods can use the same `findById` while carrying different absence policies.

### Exercise 2: Classifying Errors

An application is returning the message "book not found" in all three cases: nonexistent ID, null ID, and lost data-store connection.

Identify the layer that is conflating states incorrectly, then design a way to distinguish input errors, absent results, and system errors. Do not fix it merely by changing the text of one generic exception.

### Exercise 3: Reading the Right Identifier

An entity has `@Id Long pk` and another property named `id`. Explain the difference between the CRUD method `findById` and the derived query `findCustomerById`.

Also identify the extra condition needed if the derived query returns `Optional`: matching data must have at most one result under that query contract.

Proper use of `findById` always clarifies three things: whether the ID is valid, whether the read completed normally, and what absence means in the business domain. `Optional` helps express the last question, while maintaining clean boundaries among inputs, results, and errors is the responsibility of application code.