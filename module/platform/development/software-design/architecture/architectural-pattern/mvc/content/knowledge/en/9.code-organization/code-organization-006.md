# Managing Dependencies with Interfaces and Dependency Injection

## 1. Why Does an MVC Application Need Dependency Management?

In a Model–View–Controller application, components do not operate in isolation. The Controller needs to invoke business logic; the Service needs to access data; the Repository needs a storage mechanism; some features also need to send emails, read files, or call external services. Each relationship where one component uses another is called a **dependency**.

If each class creates the objects it needs using `new`, the source code easily becomes tightly coupled to a specific implementation. For example, if `BookService` instantiates `JpaBookRepository` directly, it becomes difficult to switch to another data store or test business logic without initializing a database.

Managing dependencies with **interfaces** and **Dependency Injection (DI)** separates using a capability from creating that capability. Business components work against stable contracts; configuration components or a container provide the appropriate implementations.

## 2. Identifying Dependencies and Dependency Direction

Consider a feature that displays book details:

~~~mermaid
flowchart TD
    U[Browser] --> C[BookController]
    C --> S[BookService]
    S --> I[BookRepository interface]
    R[JpaBookRepository]
    R -. implements .-> I
    R --> DB[(Database)]
~~~

The Controller needs the Service to handle the use case. The Service needs the ability to read and save books. The Service does not necessarily need to know whether data resides in PostgreSQL, a file, or a remote service; it only needs a contract such as `BookRepository`.

Dependency direction must be designed intentionally. The presentation layer calls the application layer; the application layer relies on contracts needed for the use case; the infrastructure layer implements those contracts. When business classes depend directly on a framework or persistence library, changes in infrastructure can ripple into the core.

## 3. Interfaces Separate Contracts from Implementations

An interface in Java defines the behaviors a component provides. Other classes can program against the interface instead of depending on a concrete class.

For example, a book repository contract can be declared as follows:

~~~java
import java.util.List;
import java.util.Optional;

public interface BookRepository {
    Optional<Book> findById(BookId id);
    List<Book> findAll();
    Book save(Book book);
}
~~~

`BookRepository` describes what the use case needs from storage. It does not state whether data is stored using JPA, JDBC, files, or an API. `JpaBookRepository`, `JdbcBookRepository`, or `InMemoryBookRepository` can provide different implementations as long as they adhere to the same contract.

An interface is valuable when it represents a meaningful boundary: a capability that may have multiple implementations, a dependency that needs to be swapped in tests, or a boundary between architectural layers. There is no need to create an interface for every class mechanically. If a class is simple, stable, and has no need for substitution or boundary separation, injecting the concrete class directly can still be reasonable.

### Example Implementation

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
public class JpaBookRepository implements BookRepository {
    private final SpringDataBookJpaRepository jpaRepository;

    public JpaBookRepository(SpringDataBookJpaRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public Optional<Book> findById(BookId id) {
        return jpaRepository.findById(id.value())
                .map(BookEntityMapper::toDomain);
    }

    @Override
    public List<Book> findAll() {
        return jpaRepository.findAll().stream()
                .map(BookEntityMapper::toDomain)
                .toList();
    }

    @Override
    public Book save(Book book) {
        var entity = BookEntityMapper.toEntity(book);
        return BookEntityMapper.toDomain(jpaRepository.save(entity));
    }
}
~~~

The example assumes `SpringDataBookJpaRepository`, `BookEntityMapper`, `Book`, and `BookId` are already defined. The mapper converts between the persistence model and the domain model. As a result, the Service can work with `Book` without needing to know details of the JPA entity.

## 4. Dependency Inversion Principle, IoC, and DI

These three concepts are related but not synonymous:

| Concept | Meaning | Question Addressed |
|---|---|---|
| Dependency Inversion Principle (DIP) | Design principle: high-level policies do not depend directly on low-level details; both depend on appropriate abstractions | Where should dependencies point? |
| Inversion of Control (IoC) | Organization approach where part of control flow, such as object creation or invoking callbacks, is handed over to a framework/container | Who controls creating and wiring components? |
| Dependency Injection (DI) | An IoC technique: dependencies are supplied from outside instead of being created by the object itself | How are dependencies provided? |

DIP is an architectural principle; IoC is a way of transferring control; DI is a technique for implementing IoC. It is possible to use DI without following DIP—for instance, injecting a concrete infrastructure class directly into a Service. Conversely, DIP can be applied by manually wiring implementations in a composition root without using a DI framework.

### DIP in the Book Management Example

Tightly coupled design:

~~~java
public class BookService {
    private final JpaBookRepository repository =
            new JpaBookRepository(/* database configuration */);
}
~~~

`BookService` both contains application rules and decides how to create the repository. Switching to another implementation requires modifying the Service. When testing, it is also difficult to replace the real repository with a fake version.

Abstraction-based design:

~~~java
public class BookService {
    private final BookRepository repository;

    public BookService(BookRepository repository) {
        this.repository = repository;
    }
}
~~~

The Service only knows the `BookRepository` contract. An external component chooses the implementation and supplies it. This is how DIP is expressed at the data access boundary.

## 5. Constructor Dependency Injection

**Constructor injection** supplies dependencies through the constructor. This is usually the best default choice in Java and Spring because required dependencies are made explicit, can be stored in `final` fields, and the object cannot be constructed in a state missing its dependencies.

### Service Example

~~~java
import java.util.Objects;
import org.springframework.stereotype.Service;

@Service
public class BookService {
    private final BookRepository books;

    public BookService(BookRepository books) {
        this.books = Objects.requireNonNull(books);
    }

    public Book getBook(BookId id) {
        return books.findById(id)
                .orElseThrow(() -> new BookNotFoundException(id));
    }

    public Book create(Book book) {
        // Model/Service enforces appropriate business rules.
        return books.save(book);
    }
}
~~~

The constructor shows that `BookService` cannot function without `BookRepository`. Spring can automatically inject the dependency when it finds a matching bean. With a single constructor, Spring does not require adding `@Autowired` on the constructor.

### Controllers Also Receive Dependencies via Constructor

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@Controller
public class BookController {
    private final BookService bookService;
    private final BookViewMapper viewMapper;

    public BookController(
            BookService bookService,
            BookViewMapper viewMapper) {
        this.bookService = bookService;
        this.viewMapper = viewMapper;
    }

    @GetMapping("/books/{id}")
    public String detail(@PathVariable BookId id, Model model) {
        Book book = bookService.getBook(id);
        model.addAttribute("book", viewMapper.toDetailView(book));
        return "books/detail";
    }
}
~~~

The Controller does not instantiate the Service or Mapper itself. Spring supplies the beans when instantiating the Controller. In a real application, parsing an ID from a URL into `BookId` requires a converter or accepting a `UUID`/`String` and converting explicitly; the example above focuses on demonstrating dependency wiring.

### Why Field Injection Is Usually Avoided

Spring supports field injection:

~~~java
@Autowired
private BookRepository books;
~~~

However, this approach has several drawbacks: dependencies are hidden from the constructor, fields cannot be `final`, objects are harder to instantiate directly in unit tests, and reflection is needed to assign dependencies. Setter injection is better suited for genuinely optional dependencies or ones that can change after object creation; required dependencies should go through the constructor.

## 6. Who Creates and Wires the Objects?

In an application without a DI container, objects can be created at an assembly point (composition root):

~~~java
BookRepository repository = new InMemoryBookRepository();
BookService service = new BookService(repository);
BookViewMapper mapper = new BookViewMapper();
BookController controller = new BookController(service, mapper);
~~~

The composition root is the place that knows the concrete implementations and wires them into an object graph. Business classes do not need to look up or create their own dependencies.

With Spring, the IoC container handles creating beans, resolving dependencies, and managing lifecycles according to configuration. Classes can be discovered via component scanning (`@Component`, `@Service`, `@Repository`, `@Controller`) or declared explicitly with `@Bean` inside a `@Configuration` class.

### Declaring Beans via Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BookConfiguration {
    @Bean
    BookRepository bookRepository(
            SpringDataBookJpaRepository jpaRepository) {
        return new JpaBookRepository(jpaRepository);
    }
}
~~~

This is an alternative configuration approach to annotating `JpaBookRepository` with `@Repository` for automatic registration via component scanning. Avoid registering both ways for the same implementation if they create two unwanted beans.

Spring looks for a bean whose type is compatible with `BookRepository` to supply to `BookService`. If multiple implementations exist, the application must specify which one to choose.

### When Multiple Implementations Exist

`@Primary` can designate a default bean, or `@Qualifier` can select a bean by name/qualifier:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class BookService {
    private final BookRepository books;

    public BookService(
            @Qualifier("jpaBookRepository") BookRepository books) {
        this.books = books;
    }
}
~~~

The qualifier must match a registered bean. The example above assumes component scanning creates a bean named `jpaBookRepository` from the `JpaBookRepository` class; if using the `@Bean` method from the earlier example, the default name is `bookRepository` and the qualifier must be adjusted accordingly. Do not use bean names as a substitute for contract design; select implementations based on environment configuration or meaningful business roles.

## 7. DI Across Layers of the MVC Architecture

Each layer should receive only the dependencies needed for its responsibility:

| Component | Common Dependencies | Responsibility |
|---|---|---|
| Controller | Application Service, View Mapper | Receive requests, convert input, call use cases, choose response/View |
| Application Service | Repository interfaces, gateways, clock, or policies | Orchestrate use cases and business transactions |
| Domain Model | Value Objects, domain services, or required domain abstractions | Protect domain state and rules |
| Repository implementation | JPA repository, EntityManager, JDBC client | Translate storage contracts into infrastructure operations |
| View | View Model and template engine | Present data |

View templates normally do not need to be injected as objects into Controllers. The framework resolves and renders templates based on logical View names. Likewise, do not let a Controller directly receive `DataSource`, `EntityManager`, or an HTTP client when those operations belong to Service/Repository responsibilities.

~~~mermaid
flowchart TB
    subgraph Presentation
      C[Controller]
      V[View / Template]
    end
    subgraph Application
      S[BookService]
      P[BookRepository port]
    end
    subgraph Infrastructure
      A[JpaBookRepository adapter]
      D[(Database)]
    end
    C --> S
    C --> V
    S --> P
    A -. implements .-> P
    A --> D
~~~

In a ports-and-adapters view, `BookRepository` is a port needed by the application; `JpaBookRepository` is an infrastructure adapter implementing that port. This is an organizational style that expresses DIP more clearly, though not every MVC project is required to adopt full Hexagonal Architecture terminology or structure.

## 8. Testing Made Possible by Swappable Dependencies

DI makes dependencies replaceable with other implementations during testing. For `BookService`, an in-memory fake repository can be used to test rules without starting Spring or a database.

### Fake Repository Example

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public class InMemoryBookRepository implements BookRepository {
    private final Map<BookId, Book> data = new HashMap<>();

    @Override
    public Optional<Book> findById(BookId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public List<Book> findAll() {
        return List.copyOf(data.values());
    }

    @Override
    public Book save(Book book) {
        data.put(book.id(), book);
        return book;
    }
}
~~~

This is a simple fake, assuming `Book` has `id()` and `BookId` has appropriate equality/hashing. It simulates the storage contract in memory and does not replace integration tests for real database queries, transactions, or constraints.

### Service Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class BookServiceTest {
    @Test
    void createsBookThroughRepositoryContract() {
        BookRepository repository = new InMemoryBookRepository();
        BookService service = new BookService(repository);
        Book book = TestData.validBook();

        Book saved = service.create(book);

        assertEquals(book.id(), saved.id());
        assertEquals(book.id(),
                repository.findById(book.id()).orElseThrow().id());
    }
}
~~~

`TestData.validBook()` is a test suite factory returning a valid `Book` according to the domain constructor/factory. The main point is that the test constructs the Service directly with an interface implementation. Pure unit tests do not need to boot `ApplicationContext`.

Mocks are also an option when verifying specific interactions, such as confirming the Service calls `save` exactly once. Fakes are useful when realistic storage behavior is needed across multiple test cases. Choose the appropriate test double; do not mock every dependency when a simple fake suffices.

## 9. Bean Lifecycle and Thread Safety

DI containers typically manage dependency lifecycles. In Spring, the default bean scope is `singleton`: one instance is shared across the `ApplicationContext`. Therefore, singleton Services and Repositories should normally hold immutable dependencies and avoid storing per-request state in mutable fields.

For example, avoid doing the following:

~~~java
@Service
public class BookService {
    private String currentUser;
    private Book currentBook;
}
~~~

Concurrent requests can overwrite these fields and cause one user's data to affect another user. Request-specific data should be passed via method parameters or stored in an appropriately scoped context.

Spring also has scopes such as `prototype`, `request`, and `session`. When a shorter-lived bean is injected into a singleton, proxies or providers must be considered to obtain an instance with the right lifecycle; do not retain a request/session object inside a singleton in a way that keeps it alive too long.

DI does not automatically make a bean thread-safe. If a bean holds shared state, proper synchronization, immutability, or state isolation must still be designed.

## 10. Common Issues When Wiring Dependencies

### Bean Not Found

If Spring cannot find a matching implementation for a constructor parameter, the `ApplicationContext` cannot start. Check component scanning, packages containing implementations, profile conditions, and `@Bean` configurations. Do not resolve it by calling `new` directly inside the Service, as that reverts to the original tight coupling.

### Multiple Beans of the Same Type

If multiple `BookRepository` beans exist without a clear choice, Spring may report an error unable to disambiguate the bean. Use `@Primary`, `@Qualifier`, or conditional environment-based configuration with clear intent.

### Circular Dependency

If `BookService` needs `LoanService` and `LoanService` in turn needs `BookService`, the object graph contains a cycle. This is usually a sign that responsibilities or use case boundaries are poorly aligned. Consider whether an orchestrating service can be extracted, shared rules moved to a domain service, or domain events emitted at an appropriate boundary. Using `@Lazy` solely to mask a cycle usually makes the design harder to understand.

### Service Locator

Service Locator is a pattern where a class queries a container or registry to obtain dependencies on demand—for example, injecting `ApplicationContext` and calling `getBean(BookRepository.class)`. This hides true dependencies from the constructor and couples the class to the container. Constructor injection is generally clearer and easier to test.

### Creating Interfaces Without Purpose

Not every class needs an interface and a single implementation purely out of formality. Create abstractions when they name a meaningful contract, protect dependency direction, or enable real substitution. Overly broad interfaces or ones containing framework details still create coupling.

## 11. Testing Wiring and Configuration

In addition to Service unit tests, wiring should be verified when an application has DI configuration:

- **Unit test:** instantiate classes via constructors with fakes/mocks, testing logic without a container.
- **Context test:** boot a minimal `ApplicationContext` to verify beans are registered and dependencies resolve.
- **Integration test:** test real implementations against a database or dependent system, including mappings, transactions, and environment configuration.
- **MVC test:** verify that Controllers receive the right Services, convert data into View Models, and return expected statuses/Views.

Avoid using `@SpringBootTest` for every unit test because booting the full context slows down tests and can blur boundaries between unit logic and integration configuration. Use lightweight tests for logic and context tests where wiring genuinely needs verification.

## 12. Common Mistakes

- **Creating dependencies inside Services/Controllers:** couples the class to a concrete implementation and makes replacement during testing difficult.
- **Confusing DI with DIP:** injecting a concrete class is still DI, yet does not necessarily invert dependencies.
- **Using field injection for all dependencies:** hides dependencies and makes objects hard to instantiate independently.
- **Creating interfaces for every class:** increases type count without establishing meaningful architectural boundaries.
- **Letting Controllers access infrastructure directly:** causes the presentation layer to know too much about persistence or external services.
- **Using Service Locator:** hides dependencies and couples classes to the container.
- **Ignoring circular dependencies:** cycles usually indicate responsibilities or boundaries need review.
- **Storing request state in singleton beans:** can cause race conditions and data leaks between users.
- **Assuming DI guarantees thread safety:** bean lifecycle and thread safety are two separate concerns requiring explicit design.

## 13. Conclusion

Interfaces define the contracts a component needs; DI supplies implementations from outside; an IoC container can automatically instantiate and wire objects together. Combined with DIP, this organization keeps Controllers and Services dependent on appropriate abstractions while infrastructure details implement those contracts.

When designing MVC, list each class's actual dependencies, identify which boundaries require interfaces, supply required dependencies via constructors, and place wiring in the composition root or DI container. Testing with fakes/mocks verifies logic independently; context and integration tests verify configuration and real implementations. The goal is to make relationships between components explicit, swappable, and easy to control.
