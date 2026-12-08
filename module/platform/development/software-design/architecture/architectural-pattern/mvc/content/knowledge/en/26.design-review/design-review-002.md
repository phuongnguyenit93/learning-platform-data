# Reviewing Dependency Direction and Independent Changeability

In the **MODEL_VIEW_CONTROLLER** module, separating Model, View, and Controller helps organize state, business logic, and UI interaction. However, merely splitting code into three packages or three groups of classes does not guarantee well-defined architectural boundaries. A Controller might depend directly on a JPA repository, a View might read entities and invoke services, and a Model might import HTTP classes or framework annotations. In that case, components remain tightly coupled even though class names look like proper MVC.

A modifiable design requires inspecting **dependency direction**: which class is allowed to know about which, and what contracts sit at the boundaries between them. It also requires inspecting **independent changeability**: when changing a template, database, API protocol, or business policy, is the scope of code changes reasonably contained?

This lesson uses the book management example to analyze compile-time dependencies, runtime call flows, Dependency Inversion, Ports and Adapters, DTOs, boundary-based testing, and architectural signs to watch for in an MVC application.

## 1. Distinguishing runtime flow from source code dependency direction

During a web request, execution flow typically moves from outside inward:

~~~mermaid
flowchart LR
    B[Browser] --> C[Controller]
    C --> A[Application Use Case]
    A --> D[Domain Model]
    A --> P[Repository Port]
    P --> R[Persistence Adapter]
    R --> DB[(Database)]
    A --> C
    C --> V[View / Response]
    V --> B
~~~

The diagram above depicts **runtime control flow**: the browser sends a request, the Controller calls the use case, the use case works with the Model and accesses data, and then results return for the View to produce a response.

Source code dependency direction is a different question: which class imports or references types from which other class? If the application service calls a repository interface defined by the application layer itself, and the persistence adapter implements that interface, source code dependencies can point inward even though runtime calls go outward to the database.

~~~mermaid
flowchart TB
    WEB[Web Adapter<br/>Controller + Form]
    APP[Application Service]
    IN[Input Port]
    OUT[Repository Port]
    DOMAIN[Domain Model]
    INFRA[Persistence Adapter<br/>JPA + Database]
    WEB --> IN
    APP -. implements .-> IN
    APP --> DOMAIN
    APP --> OUT
    INFRA -. implements .-> OUT
~~~

In the dependency diagram, arrows indicate that source code must know the contract or type at the arrowhead. The application should not depend on a concrete JPA class; the persistence adapter depends on the port it implements. The domain sits at the core and does not need to know Spring MVC, template engines, or databases.

Never infer dependency direction solely from call order. Inspect actual imports, constructor parameters, field types, annotations, and module dependencies.

## 2. Goals of dependency direction in MVC

A commonly used layering scheme:

| Layer | Responsibility | Should depend on |
| --- | --- | --- |
| View | Render data and forward interactions | Presentation-oriented data contracts |
| Controller / Web Adapter | Receive HTTP, bind, validate requests at boundary, create responses | Application input ports, request/response DTOs |
| Application | Orchestrate use cases, transactions, and required ports | Domain and ports |
| Domain | Protect business rules, state, and invariants | Core domain types; avoid framework/infrastructure dependencies |
| Infrastructure Adapter | Connect to database, message broker, or external services | Ports to implement and technical libraries |

This is not a rule requiring every project to have exactly five modules. Small applications can use fewer packages. What matters is preventing external details from dictating internal structure and policy.

For example, the rule "an archived book cannot be borrowed" must continue to hold whether the action arrives from an HTML page, a REST API, a background job, or a mobile app. Therefore, this rule must be enforced in the server-side domain/use case, not only in the template.

## 3. Tight coupling example: Controller knows too many details

A Controller might call a Spring Data repository directly and pass a persistence entity into the response:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final SpringDataBookRepository repository;

    public BookController(SpringDataBookRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable Long id, Model model) {
        BookJpaEntity book = repository.findById(id).orElseThrow();
        model.addAttribute("book", book);
        return "books/detail";
    }
}
~~~

The snippet is simple, but the Controller depends on Spring Data and the storage entity structure. Templates may also begin using persistence property names directly. If the ORM, schema, or storage mechanism changes, many web classes may have to change along with it.

Another variant is the domain model depending on a framework:

~~~java
@Entity
public class Book {
    @Id
    private Long id;

    @Column(nullable = false)
    private String title;
}
~~~

This is a pragmatic choice acceptable in some Spring/JPA applications. However, it creates a compile-time dependency from the domain class to the persistence API. If the goal is an infrastructure-independent domain, separate domain objects from JPA entities. Do not split mechanically when the cost is disproportionate; record this as an intentional architectural trade-off.

## 4. Dependency Inversion: depending on contracts

The Dependency Inversion Principle (DIP) encourages high-level policies and low-level details to both depend on stable abstractions. Infrastructure details implement those abstractions, rather than forcing business logic to depend directly on a specific technology.

In the book management example:

- The use case needs the ability to look up and save books.
- The application defines a port describing that capability.
- The JPA adapter implements the port using Spring Data and the database.
- The Controller calls the use case input port, not the persistence repository.

~~~mermaid
flowchart TB
    CTRL[BookController] --> IN[CreateBookUseCase]
    SVC[CreateBookService] -. implements .-> IN
    SVC --> OUT[BookRepository Port]
    SVC --> DOM[Book Domain]
    JPA[JpaBookRepository Adapter] -. implements .-> OUT
    JPA --> SPRING[Spring Data JPA]
    SPRING --> DB[(Database)]
~~~

Dashed arrows show which class implements the corresponding port: the application service implements the input port, and the persistence adapter implements the output port. The application service invokes the output port at runtime; dependency injection wires the appropriate implementation at startup.

## 5. Designing input ports for use cases

The Controller only needs to know the contract for creating a book:

~~~java
public record CreateBookCommand(
        String isbn,
        String title,
        String author
) {}

public interface CreateBookUseCase {
    BookId execute(CreateBookCommand command);
}
~~~

An input port represents an application action. It does not contain HttpServletRequest, Spring MVC Model, template names, or JPA types.

The application service implements the use case:

~~~java
public class CreateBookService implements CreateBookUseCase {
    private final BookRepository books;

    public CreateBookService(BookRepository books) {
        this.books = books;
    }

    @Override
    public BookId execute(CreateBookCommand command) {
        Isbn isbn = Isbn.of(command.isbn());
        if (books.existsByIsbn(isbn)) {
            throw new DuplicateBookIsbnException(isbn);
        }

        Book book = Book.create(
                isbn,
                BookTitle.of(command.title()),
                AuthorName.of(command.author())
        );
        return books.save(book).id();
    }
}
~~~

This example omits some details around transactions and concurrency handling. If ISBN must be unique, the database still needs a unique constraint to protect against two concurrent requests; checking exists before saving does not replace database constraints.

The domain model protects valid data:

~~~java
public final class Book {
    private final BookId id;
    private final Isbn isbn;
    private BookTitle title;
    private AuthorName author;
    private BookStatus status;

    private Book(
            BookId id,
            Isbn isbn,
            BookTitle title,
            AuthorName author,
            BookStatus status) {
        this.id = id;
        this.isbn = isbn;
        this.title = title;
        this.author = author;
        this.status = status;
    }

    public static Book create(
            Isbn isbn,
            BookTitle title,
            AuthorName author) {
        return new Book(
                BookId.newId(),
                isbn,
                title,
                author,
                BookStatus.ACTIVE
        );
    }

    public void archive() {
        if (status == BookStatus.ARCHIVED) {
            throw new BookAlreadyArchivedException(id);
        }
        status = BookStatus.ARCHIVED;
    }

    public BookId id() { return id; }
    public Isbn isbn() { return isbn; }
    public BookTitle title() { return title; }
    public AuthorName author() { return author; }
}
~~~

The domain does not need to know whether the request came from an HTML form or JSON. It only protects the invariants of a book.

## 6. Defining output ports and persistence adapters

The application defines the repository port in business terms:

~~~java
public interface BookRepository {
    boolean existsByIsbn(Isbn isbn);
    Book save(Book book);
    Optional<Book> findById(BookId id);
}
~~~

The persistence adapter implements the port. The adapter can use a separate entity tailored to the schema:

~~~java
@Entity
@Table(name = "books")
public class BookJpaEntity {
    @Id
    private UUID id;
    private String isbn;
    private String title;
    private String author;
    private String status;
}
~~~

~~~java
public interface SpringDataBookRepository
        extends JpaRepository<BookJpaEntity, UUID> {
    boolean existsByIsbn(String isbn);
}
~~~

~~~java
@Repository
public class JpaBookRepositoryAdapter implements BookRepository {
    private final SpringDataBookRepository jpa;
    private final BookPersistenceMapper mapper;

    public JpaBookRepositoryAdapter(
            SpringDataBookRepository jpa,
            BookPersistenceMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public boolean existsByIsbn(Isbn isbn) {
        return jpa.existsByIsbn(isbn.value());
    }

    @Override
    public Book save(Book book) {
        BookJpaEntity entity = mapper.toEntity(book);
        return mapper.toDomain(jpa.save(entity));
    }

    @Override
    public Optional<Book> findById(BookId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }
}
~~~

The adapter knows about JPA entities and Spring Data. The application only knows BookRepository. When replacing the database or ORM, changes are mostly confined to the adapter and mapper, provided the business contract still fits.

In projects that use JPA entities as domain models, two-way mappers like the example may not be needed. In return, the domain depends on the persistence API. A review should weigh specific benefits and costs rather than treating one layout as universally right for every scale.

## 7. Web Adapters depend on input ports, not persistence

The Controller receives the form, converts it to a command, and calls the use case:

~~~java
public record BookForm(
        @NotBlank String isbn,
        @NotBlank @Size(max = 200) String title,
        @NotBlank @Size(max = 120) String author
) {}
~~~

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final CreateBookUseCase createBook;

    public BookController(CreateBookUseCase createBook) {
        this.createBook = createBook;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") BookForm form,
            BindingResult result,
            RedirectAttributes flash) {
        if (result.hasErrors()) {
            return "books/new";
        }

        BookId id = createBook.execute(
                new CreateBookCommand(
                        form.isbn(),
                        form.title(),
                        form.author()
                )
        );
        flash.addFlashAttribute("message", "Book created.");
        return "redirect:/books/" + id.value();
    }
}
~~~

The Controller depends on the application's input port and command. It does not need to import SpringDataBookRepository or BookJpaEntity. Dependency injection configuration at the composition root wires CreateBookUseCase to CreateBookService and BookRepository to JpaBookRepositoryAdapter.

If a REST API exists, a new adapter can use the same input port while accepting JSON and returning its own response DTO. Book creation rules do not need to be rewritten in a second controller.

## 8. DTOs are boundary contracts, not copies of every class

DTOs prevent one layer's data types from leaking into another layer. However, there is no need to create a new DTO for every internal call. Create a contract when it protects a meaningful boundary:

| Contract | Who uses it | Purpose |
| --- | --- | --- |
| BookForm | Web Adapter | Binding and validating form data |
| CreateBookCommand | Input port/application | Describing the request to create a book |
| Book domain object | Domain/application | Protecting business state and behavior |
| BookJpaEntity | Persistence adapter | Mapping database schema and relations |
| BookDetailResponse | REST Adapter | Stabilizing JSON contract for the API |
| BookDetailView | Web presentation | Providing exact data needed to render a template |

Do not return JPA entities directly from APIs or pass HttpServletRequest into the domain. Nor should one giant DTO act as request, command, persistence object, and response when those roles have differing rules.

A DTO is part of a contract. Renaming or removing a field can impact callers. Therefore, expose only necessary data and consider backward compatibility for external APIs.

## 9. Evaluating independent changeability with scenarios

A good design allows changing one detail without propagating changes to unrelated policies. You can review with scenarios:

| Change scenario | Part usually needing change | Part that should stay stable |
| --- | --- | --- |
| Switch Thymeleaf to another template engine | Web View, Controller adapter, or presentation mapper | Domain and use cases |
| Add a REST API alongside HTML | Add input adapter and response DTO | Existing use cases/domain |
| Switch PostgreSQL to another database | Persistence adapter, mapping, migrations, and config | Domain and input ports |
| Switch JPA to JDBC | Persistence adapter and integration tests | Repository contract if semantics stay unchanged |
| Change book archiving rules | Domain policy/use case and business tests | Controller/View if contract stays unchanged |
| Change URL or HTTP response | Web adapter and web tests | Domain |
| Change notification delivery mechanism | Integration adapter and config | Business rules, unless use case semantics change |

This is a target to aim for, not a guarantee that any change touches only one file. If a change alters business meaning or public contracts, affected layers must be updated. What to avoid is having a database change force template edits, or a CSS change force domain edits.

## 10. Signs of inverted dependencies or infrastructure leakage

During a design review, look for these signs:

- Domain imports Spring MVC, Servlet, Thymeleaf, or Spring Data packages.
- Application services take HttpServletRequest, Model, ResponseEntity, or concrete JPA repositories.
- Controllers build persistence queries themselves or depend on entity graphs.
- Views invoke business services or access repositories directly.
- Public DTOs expose internal types such as Hibernate proxies or persistence entities.
- Domain requires starting a Spring context to run unit tests.
- Replacing a framework forces changes to unrelated business classes.
- Packages have circular dependencies, e.g., domain imports application and application imports domain via an implementation class.
- Web and persistence modules depend directly on each other.
- An interface is placed in the adapter just so the application must import back into that adapter.

Some annotations do not automatically make an architecture wrong. For example, using @Transactional on an application service is a common Spring trade-off. If a framework-pure domain/application is needed, transactions can be placed in a decorator or adapter. A review should identify which dependencies are intentional and which lock core policies to implementation details.

## 11. Package and module boundaries should reflect dependency direction

An illustrative package structure:

~~~text
book/
  domain/
    Book.java
    BookId.java
    Isbn.java
    BookStatus.java
    BookPolicy.java
  application/
    port/
      in/
        CreateBookUseCase.java
        CreateBookCommand.java
      out/
        BookRepository.java
    service/
      CreateBookService.java
  adapter/
    in/
      web/
        BookController.java
        BookForm.java
        BookDetailView.java
      api/
        BookRestController.java
        BookDetailResponse.java
    out/
      persistence/
        BookJpaEntity.java
        SpringDataBookRepository.java
        JpaBookRepositoryAdapter.java
        BookPersistenceMapper.java
~~~

Packages are only a way to organize source code. If all packages stay in one module and every class is public, dependency rules can be violated without the compiler stopping them. For large systems, Java modules, Gradle/Maven modules, or architecture testing tools can enforce dependency constraints.

Do not split into many build modules just because a diagram has many boxes. Module boundaries carry configuration, build, and versioning costs. Start with clear packages, then extract modules when independent ownership, building, deployment, or dependency control is genuinely needed.

## 12. Checking for dependency cycles

A dependency cycle occurs when A depends on B and B depends back on A, directly or through a chain of other packages. Example:

~~~mermaid
flowchart LR
    WEB[web] --> APP[application]
    APP --> DOMAIN[domain]
    DOMAIN --> WEB
~~~

In this flawed example, the domain depends on web, making the business core aware of how requests arrive. If the domain needs data currently owned by web, move an appropriate data type into domain/application or define a port on the side needing the abstraction.

Another cycle can occur when an application service calls a concrete adapter, and the adapter imports the service to invoke a callback. Check whether the callback can be replaced with an event, port, or orchestration in the application layer.

Not every runtime call loop is a dependency cycle. Two objects can call each other through interfaces during a workflow, whereas source code dependency cycles are what must be caught when analyzing modules and imports.

## 13. Independent testing as proof of boundaries

Testability is not the sole measure of architecture, but it is a useful way to see whether classes depend on too much.

### Domain unit test

Domain tests do not need a Spring context, database, or HTTP:

~~~java
@Test
void archivedBookCannotBeBorrowed() {
    Book book = BookFixture.archived();

    assertThrows(
            BookNotBorrowableException.class,
            book::ensureBorrowable
    );
}
~~~

If testing a simple invariant requires booting the entire application, check whether the domain depends too deeply on frameworks or persistence.

### Application use case test

The repository port can be substituted with a fake:

~~~java
final class InMemoryBookRepository implements BookRepository {
    private final Map<BookId, Book> data = new HashMap<>();

    @Override
    public boolean existsByIsbn(Isbn isbn) {
        return data.values().stream()
                .anyMatch(book -> book.isbn().equals(isbn));
    }

    @Override
    public Book save(Book book) {
        data.put(book.id(), book);
        return book;
    }

    @Override
    public Optional<Book> findById(BookId id) {
        return Optional.ofNullable(data.get(id));
    }
}
~~~

Use case tests can verify duplicate-ISBN rules and saving behavior without a real database. Fakes must mimic key port semantics accurately; they do not replace integration tests for queries and transactions.

### Web adapter test

Controller tests can mock input ports to verify routes, binding, redirects, and responses. If a test must spin up the entire persistence stack just to verify a redirect, the test boundary may be too wide.

### Persistence integration test

Adapter tests use an appropriate database to verify mappings, constraints, queries, and transactions. This is where JPA/SQL-specific behavior should be verified.

## 14. Automated architecture checks

In large codebases, manual review is insufficient to catch every stray import. ArchUnit can enforce package rules:

~~~java
@AnalyzeClasses(packages = "com.example.book")
class BookArchitectureTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnWeb =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "org.springframework.web..",
                            "jakarta.servlet..",
                            "org.thymeleaf.."
                    );

    @ArchTest
    static final ArchRule webMustNotDependOnPersistence =
            noClasses()
                    .that().resideInAPackage("..adapter.in.web..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..adapter.out.persistence..");
}
~~~

Specific rules need to match the project's real package layout. Checks for dependency cycles, layer access, and naming conventions can also be added. Automated tools prevent regressions, but cannot decide which boundaries carry business meaning; architecture still requires team review.

## 15. Evaluating contract changes

Separating adapters does not mean every change is completely independent. Input ports and output ports are contracts. If a contract changes, both callers and implementations may need to change.

When reviewing a contract change, ask:

- Does the contract describe a business action or HTTP/database details?
- Are names and data types stable across different callers?
- Does it expose entities or framework types outside adapters?
- Can optional fields be added without breaking existing callers?
- Does the change alter action semantics or merely add data?
- Does a public API need versioning or a compatibility window?
- Does an old adapter need to stay supported during transition?

Do not create abstractions solely to avoid every possible change. An interface with one implementation is still useful if it marks a boundary the application needs to control. However, if an interface merely mirrors every method of a concrete class without creating a boundary, it may only add boilerplate.

## 16. Design review workflow by change scenario

When evaluating an MVC design, you can follow this sequence:

1. **Draw the request flow:** from View/browser through Controller, use case, Model, and adapter.
2. **Draw import direction:** identify which class references which types; do not substitute call flow for a dependency diagram.
3. **Locate the business core:** find where invariants, policies, and behaviors that must hold across all adapters reside.
4. **Inspect data boundaries:** check whether Form, Command, Domain Object, Persistence Entity, and Response DTO are conflated.
5. **Find reverse dependencies:** check whether domain/application imports web, database, or framework types.
6. **Find cycles:** check whether packages/modules have circular dependencies.
7. **Test change scenarios:** change template, database, protocol, or policy and list which classes must change.
8. **Evaluate test boundaries:** determine how independently domain, use cases, and adapters can be tested.
9. **Propose minimal fixes:** move interfaces to the caller side needing abstraction, split DTOs, or replace direct dependencies with ports where benefits are clear.
10. **Record trade-offs:** if keeping framework annotations in application or using JPA entities as domain, document why and what limits apply.

A good review points out concrete impacts. Instead of saying "Controller has coupling," state: "BookController imports SpringDataBookRepository and BookJpaEntity; if the persistence adapter changes, the Controller and template must also change. The Controller can instead depend on CreateBookUseCase and return BookDetailView."

## 17. Independence assessment table

You can use this table in a review session:

| Question | Good | Needs review |
| --- | --- | --- |
| Can the domain run unit tests without starting Spring? | Yes | No |
| Does the application call repositories via stable ports? | Yes | Calls concrete Spring Data/JPA directly |
| Does the Controller depend on use case contracts? | Yes | Depends on persistence or internal entities |
| Does the View receive clear presentation data? | Yes | Reads entity graphs or calls services |
| Does changing a template require editing the domain? | No | Yes |
| Does changing the database require editing Controller/View? | No | Yes |
| Can a new API reuse the existing use case? | Yes | Must duplicate business logic |
| Are there dependency cycles between layers? | No | Yes |
| Do contracts reflect caller needs? | Yes | Exposes framework types or schema |

Absolute "zero dependencies" is not required. The goal is intentional dependency on stable contracts and isolating volatile details.

## 18. Common mistakes when applying Dependency Inversion

| Mistake | Consequence | How to address |
| --- | --- | --- |
| Creating an interface for every class | Many pass-through classes with no meaningful boundary | Create ports where dependency inversion is needed |
| Placing the port inside the implementing adapter | Application still depends backward on the adapter | Place abstractions on the caller side that needs them |
| Putting HTTP types in application commands | Use case gets locked to the web framework | Use framework-independent application types |
| Returning JPA entities from Controllers | Web depends on persistence schema | Use response/view DTOs |
| Moving all logic into domain just to avoid frameworks | Domain may absorb orchestration and I/O | Distinguish domain policies from application orchestration |
| Splitting modules too early | Complex build and configuration | Start with packages; split modules when real need arises |
| Using fake tests instead of integration tests | Misses mapping/query/transaction bugs | Keep adapter tests against real infrastructure |
| Trying to make every change touch only one class | Over-abstraction and rigid contracts | Accept propagating changes when semantics or contracts change |

## 19. End-of-review checklist

Before approving a design, confirm:

- Has source code dependency direction been distinguished from runtime execution flow?
- Does the domain avoid depending on View, Controller, HTTP, and persistence adapters?
- Does the application orchestrate through ports instead of calling infrastructure details directly?
- Do adapters implement contracts defined by the inside?
- Does the Controller preserve its role as a request/response adapter?
- Does the View receive appropriate DTOs instead of accessing entities or repositories?
- Are request DTOs, commands, domain objects, persistence entities, and response DTOs distinguished where needed?
- Are there any dependency cycles or reverse layer imports?
- Can domain/use cases be tested without booting the whole application?
- Are there integration tests for database- and framework-specific behavior?
- Have UI, database, and rule-change scenarios been evaluated?
- Are architectural trade-offs documented clearly?

## Conclusion

Reviewing dependency direction determines whether MVC is merely separated by class names or actually has real boundaries. Request flow typically travels from View to Controller and into use cases and Model, whereas source code dependency direction should point inward toward stable contracts. Dependency Inversion and Ports and Adapters prevent the application from being locked to JPA, HTTP, or template engines. Combined with well-placed boundary DTOs, independent testing, and change-scenario reviews, the team can change UI or infrastructure within controlled bounds while keeping business rules consistent.
