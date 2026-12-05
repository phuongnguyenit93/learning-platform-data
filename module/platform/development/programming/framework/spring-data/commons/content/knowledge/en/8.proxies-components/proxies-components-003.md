# Distinguishing Base Methods, Query Methods, Default Methods, and Fragments

A repository interface can contain several methods that look fairly similar yet execute through different mechanisms. `findById` typically uses the base CRUD implementation; `findByStatus` can be turned into a query; a `default` method has a Java body right inside the interface; and a custom method can be routed to a repository fragment.

In the **Proxies and Components** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson maps out those four groups. Distinguishing them properly helps you choose where to place behavior, understand repository initialization errors, and know which parts truly depend on the store when using CRUD, derived queries, pagination, projections, or auditing.

The running example uses a book library with Spring Data JPA. Types from Commons express the shared contract; JPA provides the concrete persistence layer. The code uses Jakarta Persistence and assumes the project already has compatible dependencies, repository configuration, and a database. The snippets do not form a standalone runnable project on their own.

## 1. One Proxy Can Serve Multiple Implementation Sources

When injecting `BookRepository`, the application typically receives a repository proxy created by the Spring Data infrastructure. The proxy does not necessarily forward every call to a single class containing all method bodies.

```mermaid
flowchart TD
    CLIENT[Service or calling component] --> PROXY[BookRepository proxy]
    PROXY --> BASE[Module base implementation]
    PROXY --> QUERY[Query method infrastructure]
    PROXY --> DEFAULT[Default method body in interface]
    PROXY --> FRAGMENT[Repository fragment implementation]
    BASE --> STORE[(Store)]
    QUERY --> STORE
    FRAGMENT --> STORE
    DEFAULT --> AGAIN[May invoke further repository methods]
    AGAIN --> PROXY
```

The diagram illustrates responsibility paths, not a fixed interceptor order across all modules and versions. Other mechanisms such as transactions or exception handling can participate around the corresponding execution path.

| Group | Who provides the primary behavior? | Examples |
| --- | --- | --- |
| Base method | Standard implementation supplied by the repository module. | `save`, `findById`, `count`, `deleteById`. |
| Query method | Module query infrastructure built from the repository declaration. | `findByPublishedTrueOrderByTitleAsc`, methods with declared queries. |
| Default method | Java method body inside the interface. | `requireById` wrapping `findById` and defining how missing data is reported. |
| Fragment method | A custom contract slice composed with a corresponding implementation class. | `searchTitle` with a query algorithm written by the developer. |

The most useful question is **where the body or execution mechanism comes from**, not merely "which file declares the method".

## 2. Seeing All Four Groups in One Repository

Suppose there is a fragment contract:

```java
package com.example.library.book;

import java.util.List;

public interface BookTitleSearch {
    List<Book> searchTitle(String text, int limit);
}
```

Primary repository:

```java
package com.example.library.book;

import java.util.List;
import java.util.NoSuchElementException;
import org.springframework.data.repository.CrudRepository;

public interface BookRepository
        extends CrudRepository<Book, Long>, BookTitleSearch {

    List<Book> findByPublishedTrueOrderByTitleAsc();

    default Book requireById(Long id) {
        return findById(id).orElseThrow(() ->
            new NoSuchElementException("Book not found: " + id)
        );
    }
}
```

The four calls can be read as follows:

```java
Book saved = books.save(input);                         // Base
List<Book> published = books.findByPublishedTrueOrderByTitleAsc(); // Query
Book required = books.requireById(saved.getId());       // Default
List<Book> matches = books.searchTitle("commons", 10); // Fragment
```

The `save` method is inherited from the CRUD contract. `searchTitle` is also inherited, but from the fragment interface. Therefore, "inherited method" is not synonymous with "base method".

Similarly, `requireById` invokes a data read operation, yet that does not make it a derived query. It has an explicit Java body.

## 3. Base Methods: Contracts with a Standard Implementation

### 3.1. No Need to Write CRUD Bodies per Repository

With `CrudRepository<Book, Long>`, operations such as the following already have contracts and corresponding module implementations:

```java
<S extends Book> S save(S entity);
Optional<Book> findById(Long id);
boolean existsById(Long id);
long count();
void deleteById(Long id);
```

These are the signature shapes after substituting the domain and ID types, not the entire interface definition.

In a typical JPA application, you may encounter a base implementation such as `SimpleJpaRepository`. In MongoDB, the standard implementation and persistence interaction differ. Applications should work through the appropriate contract rather than depending directly on internal implementation class names.

"Base" does not mean every store runs the same statement or writes at the same moment. New-entity detection, ID assignment, mapping, versioning, and transactions still depend on the module and configuration.

### 3.2. Do Not Classify by Name Prefix

`findById` looks like a query name derived from a property, yet this standard CRUD signature is a base method. In that contract, ID is the domain type's identifier; do not look at the name alone and assume it filters an arbitrary business property named `id`.

A separate query method like `findByExternalCode` can query the corresponding business property if the module supports it and the model has that property.

Depending on design, you can redeclare or selectively pick compatible signatures from a base contract inside a repository interface. Redeclaring its location does not automatically turn the operation into an arbitrary query. Inspect the signature and how the module recognizes base methods.

### 3.3. Module Extension APIs Also Have Base Methods

For example, `JpaRepository` adds capabilities tailored to JPA. Methods for which the module supplies a standard implementation do not become name-derived query methods just because they appear on an extended interface.

Likewise, an executor such as `QueryByExampleExecutor` provides shared query contracts supported by the module. Do not call every operation taking an `Example` a name-derived query; the way criteria are expressed here differs from method-name parsing.

## 4. Query Methods: Declare the Need, the Module Prepares the Query

### 4.1. Derived Queries Are One Form of Query Method

In the example:

```java
List<Book> findByPublishedTrueOrderByTitleAsc();
```

It can be read as:

```text
findBy          -> start of criteria section
PublishedTrue   -> published property must be true
OrderByTitleAsc -> sort by title ascending
```

Spring Data parses the declaration; the specific module builds the appropriate query. `Book` must have the corresponding property, and the store must support the capabilities being used.

There is no single universal SQL statement generated by Commons that runs identically across every database and document store.

### 4.2. Query Methods Do Not Have to Have Long Names

A method can use a module-specific declared query. A JPA-specific example:

```java
import org.springframework.data.jpa.repository.Query;

@Query("select b from Book b where b.published = true order by b.title asc")
List<Book> loadPublished();
```

Here, the name `loadPublished` does not describe the criteria via derived query naming. The annotation supplies the query in the language supported by the JPA module in this case.

Another module's `@Query` annotation has its own package and query language. Do not move a JPQL string verbatim to MongoDB expecting the proxy to translate it automatically.

Depending on configuration, a module can also use other declared query mechanisms such as named queries or configured query lookup strategies. Therefore, do not claim that every abstract method without a body is always resolved by parsing its name.

### 4.3. Return Type Is Part of the Query Contract

A query method can return an entity, collection, `Page`, `Slice`, projection, or other module-supported type. The return type affects how results are constructed and what metadata accompanies them; it is not a mechanism that selects a fragment implementation class on its own.

For instance, a method returning a projection can still be a query method. Conversely, a fragment can explicitly return a DTO. The data shape alone is not enough to classify the execution path.

### 4.4. A Plausible-Looking Query Name Can Still Fail to Run

Reasons include:

- The property does not exist or the property path is invalid.
- A keyword, special parameter, or result type is not supported by the module.
- A declared query uses the wrong language or binds parameters improperly.
- The module cannot locate a query under the active lookup strategy.

Errors may appear when the repository is initialized or later depending on bootstrap mode and invocation path. A query method is not a promise that every valid Java declaration turns into a valid query.

## 5. Default Methods: Java Behavior Directly in the Contract

### 5.1. The Body Does Not Need to Be Derived from the Name

```java
default Book requireById(Long id) {
    return findById(id).orElseThrow(() ->
        new NoSuchElementException("Book not found: " + id)
    );
}
```

This is Java code supplied by the interface author. The behavior here consists of:

1. Calling the repository method `findById`.
2. Returning the entity if present.
3. Converting the missing case into an exception chosen by the contract.

There is no need for a `require` property or a query parser that understands the name `requireById`. The body already defines the behavior.

When a default method is called on a repository proxy, calls to repository methods inside its body can continue passing through the proxy's corresponding routing mechanism. Thus, a default method can wrap a base operation or combine with a query method.

### 5.2. When Is It Appropriate?

Default methods fit concise behavior close to the interface contract that can be expressed in terms of existing methods, such as handling a missing result or performing a simple transformation.

Do not turn a default method into a home for a long business workflow, multiple dependencies external to the repository, or store-specific persistence code needing an injected `EntityManager`/template. An interface does not provide a constructor to manage such dependencies like a regular component.

If multiple steps form a use case, a service can be a clearer place to orchestrate them and set transaction boundaries. If you need to implement a custom data-access capability, a fragment is usually more appropriate.

### 5.3. Default Methods Do Not Automatically Create an Enclosing Transaction

A default method calling two save methods does not automatically mean both operations sit inside a single business transaction. Transaction policy may come from a service, infrastructure-supported annotations, or module-specific defaults.

In JPA, the fact that certain CRUD methods have default transaction configuration is not proof that every declared query or default method shares that configuration. When atomicity across multiple operations is needed, define the transaction boundary intentionally and verify it.

## 6. Fragments: A Custom Contract Paired with a Composed Implementation

A repository fragment typically consists of:

```text
Custom capability interface
          +
Class implementing that capability
          +
Primary repository extending the capability interface
```

In the example:

```text
BookTitleSearch
      └── BookTitleSearchImpl

BookRepository extends CrudRepository<Book, Long>, BookTitleSearch
```

A fragment is not a query method simply because it returns data from the database. It has a developer-provided implementation and is composed into the repository composition.

### 6.1. Minimal Model for the JPA Example

```java
package com.example.library.book;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Book {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    private boolean published;

    protected Book() {
    }

    public Book(String title, boolean published) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.title = title;
        this.published = published;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public boolean isPublished() {
        return published;
    }
}
```

### 6.2. Fragment Implementation

```java
package com.example.library.book;

import java.util.List;
import java.util.Locale;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

public class BookTitleSearchImpl implements BookTitleSearch {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    public List<Book> searchTitle(String text, int limit) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Search text must not be blank");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Limit must be between 1 and 100");
        }

        String needle = text.strip().toLowerCase(Locale.ROOT);

        return entityManager.createQuery(
                "select b from Book b "
                    + "where locate(:needle, lower(b.title)) > 0 "
                    + "order by b.title asc, b.id asc",
                Book.class
            )
            .setParameter("needle", needle)
            .setMaxResults(limit)
            .getResultList();
    }
}
```

The code validates inputs, binds parameters, and limits results in the implementation class. The JPQL uses the entity name `Book` and Java property names, not arbitrary table names.

`locate` in the example expresses substring matching within JPQL capabilities. Case folding, Unicode, and collation rules still need evaluation when an application has specific language requirements; the illustration does not define a full-featured text search engine.

The fragment interface may be reused where appropriate, but an implementation using `EntityManager` does not automatically become executable on MongoDB. Contract reusability and implementation reusability are two different things.

## 7. Fragments Must Be Discovered and Composed Properly

### 7.1. Having an Implementation Class Is Not Enough

For `searchTitle` to reach the intended implementation, all links must align:

| Component | In the example |
| --- | --- |
| Fragment contract | `BookTitleSearch` declares `searchTitle`. |
| Primary repository | `BookRepository` extends `BookTitleSearch`. |
| Implementation | `BookTitleSearchImpl` implements the exact interface and signature. |
| Discovery convention | Name, postfix, and location fall within the scope the module scans for implementations. |
| Implementation dependency | An `EntityManager` compatible with the provided JPA path. |

The standard fragment convention is the fragment interface name plus the `Impl` suffix. If the configuration changed the implementation postfix, the class name must match that configuration. Placing the implementation in the same package area as the repository, as in the example, makes the discovery path clearer.

A helper class named `BookSearchService` existing in the context does not automatically become a fragment of every repository with a book-search method. Conversely, merely adding `@Repository` to a class does not replace the need for the primary repository to compose the proper contract.

There are module-specific ways to register or supply implementations explicitly, but that mechanism must be configured properly. Do not infer "a bean exists" means "the bean is already part of the repository composition".

### 7.2. Avoid Mixing with Legacy Customization Conventions

You may encounter projects using a class like `BookRepositoryImpl` to add behavior under the historical repository customization model. The fragment model in this lesson intentionally names classes after the **capability interface**: `BookTitleSearch` and `BookTitleSearchImpl`.

When reading an older project, determine which mechanism and postfix are actually in effect. Do not create multiple similarly named classes at the same time and hope the framework picks the intended one.

### 7.3. If the Implementation Is Not Found

When `searchTitle` remains a declaration without a valid execution path, the infrastructure may try to process it as a query method under the active strategy and report a property error or failure to create a query. Some errors only surface when the method is initialized or invoked.

Check the fragment interface, class name, signature, package, and discovery configuration. Do not add a `searchTitle` property to the entity just to silence the parser error when the true intent is to use a fragment.

## 8. Method Signatures and Composition Order Matter

### 8.1. Same Name Does Not Mean Same Method

Overloads can have different execution paths:

```java
List<Book> searchTitle(String text, int limit);
List<Book> searchTitle(String text);
```

If the fragment only implements the two-argument overload, do not assume the one-argument overload has the same implementation. It needs a default body, a matching implementation, or another valid declaration mechanism.

When diagnosing, match the name, parameter list, generic types, and compatible return contract—do not just look for a method with the same name in the project.

### 8.2. Fragments Can Override Base Behavior

In Spring Data's composition mechanism, custom implementations take precedence over the base implementation in supported override scenarios. For example, a fragment can intentionally provide a `save` signature to replace the standard save path.

That is a much larger change than adding `searchTitle`. When replacing `save` behavior, the implementer must preserve necessary parts of the contract, such as:

- Type binding `<S extends T>` on input and output.
- Handling of new versus already-persisted entities.
- Post-save state and use of the returned instance.
- Related transactions, versioning, callbacks, or auditing in the module.

Do not inject the repository proxy itself into the overriding implementation and call the same method back without control; the call can re-enter the custom path and cause a loop. Choose an extension or delegation mechanism suited to the specific module and design.

### 8.3. Multiple Fragments with the Same Signature

If a repository composes multiple fragments, declaration order and composition rules can determine which implementation is chosen when signatures overlap. The framework does not guess based on which class name looks "more specialized".

Design capabilities with clear responsibilities. If you intentionally override behavior, document signature ownership and verify the execution path. Do not let adding a parent interface accidentally change which method gets called.

Do not collapse every case into a simplistic rule like "any name starting with `find` runs a query" or "a custom class always beats every annotation". Default methods, explicit query declarations, base implementations, and fragments follow mechanisms that must be inspected thoroughly when intentionally overlapping signatures.

### 8.4. A Practical Classification Guide

| Observation | Conclusion to consider |
| --- | --- |
| Method has a `default` body in the interface | Has explicit Java behavior; do not treat purely as an abstract query by name. |
| Signature matches a base operation with no custom override | Uses the module's base implementation path. |
| Signature belongs to a properly composed fragment | Has a custom implementation to inspect. |
| Query declared via a module-supported mechanism | Has query metadata to be processed by the module. |
| Remaining abstract method without a clear implementation | Must check whether it is a valid query method under the configuration. |

This table is a code-reading guide, not a replacement for the entire internal routing algorithm. When a method carries multiple signals simultaneously, avoid inferring solely from one annotation or prefix.

## 9. Choosing Where to Put Behavior Based on Need

| Need | Suitable starting point | Reason |
| --- | --- | --- |
| Standard CRUD | Base method. | Contract and standard implementation already provided by the module. |
| Filtering by a few properties with supported syntax | Derived query. | Concise criteria, easy to read directly from the declaration. |
| Expressing a store-specific query | Query method with declared query. | Control over the query without needing a separate algorithm class. |
| Wrapping results or brief composition of existing methods | Default method. | Small behavior can stay directly in the interface. |
| Dynamic queries, access algorithms, or injecting persistence APIs | Fragment. | Dedicated implementation class and explicit dependencies. |
| Coordinating multiple repositories and multi-step business logic | Use-case service. | Easy to define business and transaction boundaries. |

Do not choose a fragment merely because there is more than one condition; a derived query or declared query may already be clear enough. Conversely, do not force a long algorithm into an unreadable query method name just to avoid creating an implementation class.

### 9.1. Projections Do Not Dictate Where Algorithms Live

A query method can return a projection interface built by the module. A fragment can also return a DTO built by a custom query. Choose based on query capabilities and execution needs, not merely on "not returning an entity".

Similarly, `Page` or `Slice` are result-shape contracts. If a fragment returns `Page`, its implementation must supply content and metadata matching the declared semantics; the return type does not make counting or pagination appear automatically.

### 9.2. Auditing and Callbacks Follow the Actual Persistence Path

A standard CRUD call can participate in the lifecycle the module uses for auditing when properly configured. If a fragment explicitly uses a direct update or bulk API, do not assume every callback, version, and auditing behavior still matches the standard entity save path.

The repository proxy name does not promise that all underlying code traverses the same lifecycle. Inspect the actual persistence operation being invoked.

### 9.3. Transactions Must Be Designed Intentionally

A fragment having an implementation class does not prove its methods always share the same transaction metadata as base CRUD. Nor does a default method automatically create an enclosing boundary covering all inner calls.

For multi-step writes, place the transaction where the entire use case is expressed. When placing annotations on a repository or implementation, verify how the module and proxy actually apply them. Avoid inferring transaction behavior from methods residing in the same interface.

## 10. Tracing the Four Calls in the Example

### 10.1. `save(input)`

Without a custom override, the proxy routes to the base implementation supplied by the module. In JPA, persist/merge mechanics, mapping, and transaction synchronization govern the actual save.

Callers should use the returned object when post-save state is needed. The generic contract does not require the result to always be the exact same Java instance as the input.

### 10.2. `findByPublishedTrueOrderByTitleAsc()`

The query method infrastructure handles the condition on `published`, sorts by `title`, and builds a `List<Book>` result using JPA capabilities.

If a property is added, a field is renamed, or the signature changes, verify the query declaration still matches the model. There is no hand-written `BookRepositoryImpl` class for this derived query.

### 10.3. `requireById(id)`

The proxy executes the default method body. That body calls `findById`, receives `Optional<Book>` from the base operation, and applies the missing-item rule written there.

The `NoSuchElementException` in the example is the default method's choice. It is not evidence that every standard `findById` throws an exception when data is missing; `findById` returns an empty `Optional` for that case.

### 10.4. `searchTitle(text, limit)`

The call is served by the fragment composed with `BookTitleSearchImpl`. Inside that class, the code validates parameters and runs JPQL using `EntityManager`.

The method name does not need to express full criteria as a derived query because it already has an implementation. If the implementation disappears from composition, that name does not automatically remain a valid query.

## 11. Verifying the Four Execution Paths with an Integration Scenario

The test example below assumes a JPA application context has scanned the repositories, entities, and fragments properly; the test profile uses a recreatable database with no external seed beyond fixtures. JUnit Jupiter, AssertJ, and compatible test dependencies are present.

The test uses a test transaction to isolate data. The goal is to verify repository and fragment behavior, not to verify transaction boundaries of a business service.

```java
package com.example.library.book;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.NoSuchElementException;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("repository-methods-test")
@Transactional
class BookRepositoryMethodsTest {

    @Autowired
    private BookRepository books;

    @PersistenceContext
    private EntityManager entityManager;

    @Test
    void executesBaseQueryDefaultAndFragmentMethods() {
        Book first = books.save(new Book("01 - Commons", true));
        books.save(new Book("02 - Java", true));
        books.save(new Book("03 - Advanced Commons", false));
        entityManager.flush();
        entityManager.clear();

        assertThat(books.findById(first.getId())).isPresent();

        assertThat(books.findByPublishedTrueOrderByTitleAsc())
            .extracting(Book::getTitle)
            .containsExactly("01 - Commons", "02 - Java");

        assertThat(books.requireById(first.getId()).getTitle())
            .isEqualTo("01 - Commons");

        assertThat(books.searchTitle("commons", 10))
            .extracting(Book::getTitle)
            .containsExactly("01 - Commons", "03 - Advanced Commons");
    }

    @Test
    void defaultMethodDefinesTheMissingResultPolicy() {
        Book removed = books.save(new Book("Book to delete", false));
        Long id = removed.getId();
        books.deleteById(id);
        entityManager.flush();
        entityManager.clear();

        assertThat(books.findById(id)).isEmpty();
        assertThatThrownBy(() -> books.requireById(id))
            .isInstanceOf(NoSuchElementException.class);
    }
}
```

The first test observes all four behaviors with matching and non-matching data. The second test distinguishes the base method's `Optional` contract from the exception policy added by the default method.

`flush` and `clear` in the JPA snippet help avoid merely observing the exact saved instance already sitting in the persistence context. They are not a commit and do not make this technique required or available on every store.

A mock returning canned data can verify a slice of isolated logic, yet it does not prove the framework composed `BookTitleSearchImpl`, parsed derived queries, or succeeded in mapping.

If switching to MongoDB or JDBC, keep the appropriate business expectations while replacing the infrastructure, mapping, and fragment implementation. Do not carry an `EntityManager` test verbatim to another store.

## 12. Diagnosing Easily Misclassified Errors

| Symptom | What to inspect |
| --- | --- |
| Property error when calling a method intended to use a fragment | Was the implementation discovered, does the signature match, and does the repository extend the fragment interface? |
| Custom class exists, yet calls never reach it | Was the class composed into the repository composition, or is it just a standalone bean? |
| `findById` does not execute as expected | Is there a replacement signature or fragment overriding base behavior? |
| Default method does not change for a new declared query | Are you overlooking that the method already has a Java body? Avoid assigning conflicting execution sources. |
| One overload runs, another overload fails the parser | Are both signatures actually provided by the implementation? |
| Adding a fragment changed an old method | Are there overlapping signatures and relevant composition precedence/order rules? |
| Fragment writes data, yet auditing differs from CRUD | Is it using a direct update path that bypasses the entity lifecycle? |
| Two writes in a default method do not roll back together | Is there an enclosing transaction or are they separate boundaries? |
| Query method runs on JPA but fails on another store | Do query annotations, keywords, result types, and module capabilities align? |

A useful error-reading sequence:

1. Identify the exact signature being invoked.
2. Locate the intended behavior source: base, query, default, or fragment.
3. Verify that source was properly discovered and composed by the infrastructure.
4. Only then inspect queries, mappings, transactions, and store errors on that execution path.

Do not fix a fragment composition error by arbitrarily renaming the method until the parser accepts it. When a method name accidentally becomes a different derived query, the application may start up yet no longer run the intended algorithm.

## 13. Classification Exercises

### Exercise 1: Inherited Methods

`BookRepository` inherits `save` from `CrudRepository` and `searchTitle` from `BookTitleSearch`. Can both be called base methods merely because both are inherited?

**Hint:** No. Look for the implementation source. One uses the module's base implementation, while the other needs a custom fragment implementation.

### Exercise 2: Names Starting with `find`

An interface has a default method `findFeaturedBooks()` whose body calls two other methods. Must it be parsed as a derived query?

**Hint:** No. It has a Java body. A name starting with `find` does not determine the execution path on its own.

### Exercise 3: Query Method with a Short Name

A method `loadPublished()` has no body but carries a valid JPA query annotation. Why is the name `findByPublishedTrue` unnecessary?

**Hint:** A query method can use a declared query. Derived queries are only one way to build a query.

### Exercise 4: Missing One Fragment Link

`BookTitleSearchImpl` implements the right interface, yet the primary repository does not extend `BookTitleSearch`. Should you assume the fragment method automatically appears on the repository?

**Hint:** No. The contract must be composed and discovery properly configured; a class existing in the project does not automatically extend every repository.

### Exercise 5: Dynamic Search Algorithm

Requirements call for variable criteria, parameter processing, and store-specific persistence APIs. Should you prefer a very long default method or a fragment?

**Hint:** A fragment allows a dedicated implementation class and clear dependencies. Still check whether a declared query already expresses the need before adding custom algorithm code.

### Exercise 6: Write Use Case Across Two Repositories

A business operation updates a book and another object within the same consistency boundary. Is placing the two calls in a default method enough to prove the transaction is right?

**Hint:** Not yet. Identify an appropriate service or transaction boundary, module support, and verify rollback across the full business scope.

When reading a repository method, connect three things: **where the contract is declared, who supplies the execution, and which persistence infrastructure the call passes through**. Base methods, query methods, default methods, and fragments can coexist on one proxy, yet each group carries a distinct source of behavior and responsibility.
