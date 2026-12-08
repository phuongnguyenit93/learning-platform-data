# Relationship Between MVC and Hexagonal Architecture

In the **MODEL_VIEW_CONTROLLER** module, MVC helps organize the interactive part of an application into Model, View, and Controller. As an application grows, a common question arises: how do we keep business logic from becoming tightly coupled to Spring MVC, template engines, databases, or external services? **Hexagonal Architecture** (also known as Ports and Adapters) addresses that concern by placing the application core at the center and requiring external technologies to communicate with the core through ports.

MVC and Hexagonal Architecture address two different design axes and can be combined. MVC organizes how an application receives interaction and presents results; Hexagonal Architecture organizes dependency boundaries between the business core and external actors or systems. This lesson clarifies the role of each model, how to map Controllers and Views into adapters, how to design ports, request flows in a Spring MVC application, and how to test each boundary.

## 1. Two models solving two different problems

MVC is a pattern for organizing UI and interaction flows. It separates receiving actions, managing data for presentation, and rendering results. Hexagonal Architecture is an architectural style for organizing applications to shield the business core from external technology dependencies.

| Perspective | MVC | Hexagonal Architecture |
|---|---|---|
| Key question | Who receives interaction, coordinates, and displays? | Through which boundaries does the application core communicate with the outside? |
| Scope | Primarily UI/request flow | The entire application and its integrations |
| Core components | Model, View, Controller | Core, Port, Adapter |
| Primary focus | Separating interaction intake from presentation | Inverting dependencies, isolating business logic |
| External parties | Users through UI | Users, databases, message brokers, APIs, filesystems, schedulers |
| Notable benefit | Clear Controller and View responsibilities | Adapters can be swapped with minimal impact on core |
| Typical testing | Controller, View, and request flow | Use cases via ports, adapters, and integration contracts |

An application can use MVC without Hexagonal Architecture. For example, a Controller calls a service directly, the service calls a Spring Data repository, and a JPA entity is passed straight to a template. This can suffice for small applications, though business logic gradually becomes tied to frameworks and storage structures.

An application can also use Hexagonal Architecture without MVC. For instance, a message worker or CLI application has its own inbound adapter, calls a core use case, and writes results via an outbound adapter.

When a web application needs both clear MVC flows and an independent business core, the two approaches complement each other.

## 2. Understanding the Model in MVC properly

The term "Model" in MVC easily causes confusion because frameworks and references use it with varying scopes. In web apps, Model may refer to the data a Controller passes to a View; in application design, it is sometimes used for the domain model, application model, or all data/business logic.

Do not assume that the **MVC Model is the Hexagonal Core**.

An application can have multiple kinds of models:

- **Domain Model:** represents business concepts, state, and rules.
- **Application Model:** represents use cases, commands, queries, and processing results.
- **Persistence Model:** entity or record structures used for storage.
- **Request DTO:** input data bound from HTTP.
- **ViewModel:** data prepared specifically for a screen or template.
- **Response DTO:** the data contract returned via an API.

These types can be mapped between one another. They do not need to be the same Java class.

### 2.1. Why shouldn't everything be put into one Model?

If a single class acts as a JPA entity, a request object, holds business logic, and is passed straight to the View, it accumulates multiple responsibilities:

- Persistence annotations couple the core to JPA.
- Client-submitted fields may be bound unintentionally.
- Views depend on table structures or entity relationships.
- Template changes may inadvertently alter API contracts.
- Business rules become difficult to test independently of the database.
- Entities can be recursively serialized via bidirectional relationships or leak internal fields.

Hexagonal Architecture encourages separating the business core from adapters. In MVC, ViewModels and Request DTOs give presentation its own contracts, while the domain model preserves business semantics.

## 3. Basic structure of Hexagonal Architecture

Hexagonal Architecture is commonly described using three concepts:

- **Core:** the application and business part to be protected from external details.
- **Port:** an interface describing how the core receives requests or requires a capability from the outside.
- **Adapter:** a component converting a specific protocol/technology into port calls or implementing a port required by the core.

The name "hexagon" is a conceptual diagramming convention, not a requirement that the system have exactly six sides or six adapters. An application can have many inbound and outbound adapters.

### 3.1. Inbound ports and outbound ports

**Inbound ports (primary/driving ports)** describe actions the application allows external actors to request. For example:

- Register a member.
- Search for books.
- Place an order.
- Cancel an appointment.
- Generate a report.

**Outbound ports (secondary/driven ports)** describe capabilities a use case requires from the external environment. For example:

- Find a member in a data store.
- Save an order.
- Send an email.
- Fetch exchange rates from an external service.
- Publish a message to a broker.

| Port | Who defines it? | Who calls / implements it? | Example |
|---|---|---|---|
| Inbound port | Application core | Inbound adapter calls; application service implements | `RegisterMemberUseCase` |
| Outbound port | Application core | Application service calls; infrastructure adapter implements | `SaveMemberPort` |

The key point is that the port interface belongs to the core that needs the capability. Adapters depend on this contract and implement the technical details.

### 3.2. Dependency direction

Adapters know about ports and call into the core. The core does not import Controllers, Spring MVC, Thymeleaf, JPA repositories, or external vendor clients.

~~~mermaid
flowchart TB
    subgraph Outside["External actors and technologies"]
      Browser["Browser"]
      REST["REST Client"]
      DB["Database"]
      Mail["Email Provider"]
      Broker["Message Broker"]
    end

    subgraph Adapters["Adapters"]
      Web["MVC Controller"]
      Api["REST Adapter"]
      Jpa["JPA Repository Adapter"]
      Email["Email Adapter"]
      Events["Message Adapter"]
    end

    subgraph Core["Application Core"]
      InPort["Inbound Ports / Use Cases"]
      App["Application Services"]
      Domain["Domain Model"]
      OutPort["Outbound Ports"]
      InPort --> App
      App --> Domain
      App --> OutPort
    end

    Browser --> Web
    REST --> Api
    Web --> InPort
    Api --> InPort
    OutPort --> Jpa
    OutPort --> Email
    OutPort --> Events
    Jpa --> DB
    Email --> Mail
    Events --> Broker
~~~

The diagram shows communication direction at a conceptual level. In source code, port interfaces are declared in the core; adapters implement those interfaces. Source-code dependency arrows point from adapters inward toward core abstractions, even though runtime calls flow from services to adapters via interfaces.

### 3.3. Dependency Inversion Principle

The Dependency Inversion Principle (DIP) encourages high-level modules and low-level modules to depend on abstractions; abstractions do not depend on implementation details. Hexagonal Architecture applies this principle at integration boundaries.

For example, a use case needs to save a book. It depends on the `SaveBookPort` interface. A JPA adapter implements that interface using Spring Data and `EntityManager`. If switching databases or ORMs, the use case still calls the same port as long as the business contract remains unchanged.

DIP does not mean creating an interface for every class. Ports should represent meaningful core needs, not mechanical copies of every method on a framework repository.

## 4. Mapping MVC into Hexagonal Architecture

In a server-rendered MVC application, components can be mapped as follows:

| MVC component | Role in Hexagonal Architecture | Notes |
|---|---|---|
| Browser/form | Driving actor | Actor initiating the request |
| Controller | Inbound adapter | Translates HTTP/form into a use case call |
| Inbound port | Application contract | Describes the use case provided by the core |
| Application service | Use case implementation | Orchestrates business logic and outbound ports |
| Domain model | Business core | Holds business rules and invariants |
| Outbound port | Required capability | Core declares storage/messaging needs |
| JPA repository adapter | Outbound adapter | Converts port calls into persistence operations |
| ViewModel + View renderer | Presentation/output adapter | Converts use case results into UI |
| Template engine | Presentation technology | Detail outside the core |

The Controller is the web inbound adapter. It is not where all business logic lives. The View is part of the presentation adapter: it renders data prepared for the UI. Application services should not know whether the template uses Thymeleaf, JSP, or another UI.

### 4.1. Controller is not synonymous with inbound port

The Controller is a concrete adapter for HTTP. The inbound port is the use case contract. A use case can be invoked from multiple adapters:

- MVC Controller for HTML forms.
- REST Controller for APIs.
- Message consumer for events.
- CLI adapter for administrative operations.
- Scheduled job for periodic tasks.

These adapters can call the same inbound port without duplicating business logic.

### 4.2. View is not the domain core

The View receives data for presentation. It can use a ViewModel containing formatted strings, labels, display states, and form options. This data serves the UI and should not become the authoritative source for business decisions.

For example, a ViewModel may contain `canCancelOrder` to decide whether to display a cancel button. However, when the user submits a cancel request, the use case must still check permissions and order status on the server. A hidden button does not guarantee a user cannot hit the endpoint.

### 4.3. MVC can be one adapter among many

If an application has both HTML web and a REST API, both are inbound adapters. If there is a worker consuming messages, the worker is also an inbound adapter. These adapters can share application services and the domain model.

This keeps business logic from being locked to one UI. An order creation use case can be invoked from a checkout page, a partner API, or an internal workflow using the same core rules.

## 5. Request flow when combining MVC and Hexagonal Architecture

Consider a book search feature. The user submits filters from an HTML page; the Controller binds parameters and calls an inbound port; the use case applies rules and calls an outbound port to query; the JPA adapter translates the query to the database; the result is converted into a ViewModel for the template to render.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant Controller as MVC Controller
    participant InPort as SearchBooksUseCase
    participant Service as SearchBooksService
    participant OutPort as LoadBooksPort
    participant Adapter as JPA Adapter
    participant DB as Database
    participant View as Template View

    User->>Browser: Enter keyword and submit form
    Browser->>Controller: GET /books?keyword=java
    Controller->>Controller: Binding and validation
    Controller->>InPort: search(query)
    InPort->>Service: Execute use case
    Service->>OutPort: load(criteria)
    OutPort->>Adapter: Call via interface
    Adapter->>DB: Parameterized query
    DB-->>Adapter: Results
    Adapter-->>Service: Book summaries
    Service-->>Controller: Use case result
    Controller->>View: ViewModel
    View-->>Browser: HTML
    Browser-->>User: Display results
~~~

At compile time, `Service` only knows the outbound port. The JPA adapter is wired in via dependency injection at the composition root or application configuration. Swapping the adapter does not force modifying use case logic as long as the port still accurately describes the need.

## 6. Example designing ports and use cases in Java

The examples below use book search for illustration. Snippets are split by responsibility; a real project can add richer types, error handling, and detailed validation.

### 6.1. Inbound port

The inbound port describes a capability the application provides:

~~~java
public interface SearchBooksUseCase {
    SearchBooksResult search(SearchBooksQuery query);
}

public record SearchBooksQuery(
    String keyword,
    int page,
    int size
) {}

public record SearchBooksResult(
    List<BookSummary> items,
    int page,
    int size,
    boolean hasNext
) {}

public record BookSummary(
    UUID id,
    String title,
    String authorName
) {}
~~~

Query and result belong to the application contract. They do not need to include `HttpServletRequest`, Spring MVC `Model`, or Spring Data `PageRequest`. As a result, the inbound port can be called from other adapters.

### 6.2. Outbound port

The use case needs a capability to load books. The core defines the port according to that need:

~~~java
public interface LoadBooksPort {
    List<BookSummary> load(BookSearchCriteria criteria);
}

public record BookSearchCriteria(
    String keyword,
    int offset,
    int limit
) {}
~~~

In larger applications, the port can return a `Slice` or an internal page structure to pass metadata. You do not need to use Spring Data's `Page` type directly in the core, as it can pull framework dependencies into the core.

### 6.3. Application service implementing the inbound port

~~~java
public class SearchBooksService implements SearchBooksUseCase {
    private final LoadBooksPort loadBooks;

    public SearchBooksService(LoadBooksPort loadBooks) {
        this.loadBooks = loadBooks;
    }

    @Override
    public SearchBooksResult search(SearchBooksQuery query) {
        int page = Math.max(query.page(), 0);
        int size = Math.min(Math.max(query.size(), 1), 100);
        int offset = Math.multiplyExact(page, size);

        var criteria = new BookSearchCriteria(
            normalize(query.keyword()),
            offset,
            size + 1
        );

        var loaded = loadBooks.load(criteria);
        boolean hasNext = loaded.size() > size;

        var items = loaded.stream()
            .limit(size)
            .toList();

        return new SearchBooksResult(items, page, size, hasNext);
    }

    private String normalize(String keyword) {
        if (keyword == null || keyword.isBlank()) {
            return null;
        }
        return keyword.trim();
    }
}
~~~

The service normalizes the query, enforces limits, and determines `hasNext`. In this example, the port requests one extra row to detect the next page. For very deep offsets or large feeds, a keyset cursor can be used instead. In a real system, check for offset overflow and define how out-of-bounds parameters are handled according to the API contract.

### 6.4. Outbound adapter using Spring Data JPA

The adapter implements the port using persistence technology:

~~~java
@Repository
public class JpaLoadBooksAdapter implements LoadBooksPort {
    private final BookJpaRepository repository;

    public JpaLoadBooksAdapter(BookJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public List<BookSummary> load(BookSearchCriteria criteria) {
        return repository.searchSummaries(
            criteria.keyword(),
            criteria.offset(),
            criteria.limit()
        );
    }
}
~~~

The adapter calls a custom repository to apply offset and limit directly. Details of Spring Data, `EntityManager`, or SQL stay inside the adapter and do not enter the application service.

Custom repository example:

~~~java
@Repository
public class BookSearchJpaRepository {
    @PersistenceContext
    private EntityManager entityManager;

    public List<BookSummary> searchSummaries(
        String keyword,
        int offset,
        int limit
    ) {
        var query = entityManager.createQuery("""
            select new com.example.books.BookSummary(
                b.id, b.title, b.authorName
            )
            from BookJpaEntity b
            where (:keyword is null
                or lower(b.title) like lower(concat('%', :keyword, '%')))
            order by b.title asc, b.id asc
            """, BookSummary.class);

        query.setParameter("keyword", keyword);
        query.setFirstResult(offset);
        query.setMaxResults(limit);
        return query.getResultList();
    }
}
~~~

Package names and the projection constructor must match the project. In practice, escape wildcards if performing literal search, apply tenant/authorization scoping in the query, and verify JPQL syntax for your framework version.

### 6.5. MVC Controller calling the inbound port

The Controller does not need to know about the JPA adapter or persistence entity:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final SearchBooksUseCase searchBooks;

    public BookController(SearchBooksUseCase searchBooks) {
        this.searchBooks = searchBooks;
    }

    @GetMapping
    public String list(
        @RequestParam(defaultValue = "") String keyword,
        @RequestParam(defaultValue = "0") int page,
        Model model
    ) {
        var result = searchBooks.search(
            new SearchBooksQuery(keyword, page, 20)
        );

        var viewModel = new BookListViewModel(
            result.items(),
            result.page(),
            result.hasNext(),
            keyword
        );

        model.addAttribute("books", viewModel);
        return "books/list";
    }
}
~~~

The Controller is an inbound adapter translating HTTP into the use case contract. It can perform binding, validation, and HTTP error mapping; it does not write queries or hold search business rules itself.

### 6.6. ViewModel and View

The ViewModel has a structure tailored to the template:

~~~java
public record BookListViewModel(
    List<BookSummary> items,
    int currentPage,
    boolean hasNext,
    String keyword
) {}
~~~

The template renders the list and navigation links:

~~~html
<h1>Book List</h1>

<form method="get" action="/books">
  <label for="keyword">Keyword</label>
  <input id="keyword" name="keyword" value="java" />
  <button type="submit">Search</button>
</form>

<ul>
  <li>System Design</li>
  <li>Java Programming</li>
</ul>
~~~

The HTML example only illustrates structure. In a real template, input values and list items are bound from the ViewModel; the template engine must escape output appropriately. The View does not access repositories or call domain services directly.

## 7. Boundaries between DTOs, Domain Model, and Persistence Model

Combining MVC with Hexagonal Architecture often requires mapping across multiple data types. This is not useless duplication if each type protects a distinct boundary.

| Data type | Belongs to | Purpose | Example |
|---|---|---|---|
| Request DTO | Web adapter | Binding HTTP data | `SearchBooksRequest` |
| Inbound query/command | Application core | Contract for invoking a use case | `SearchBooksQuery` |
| Domain entity/value object | Domain core | State and business rules | `Book`, `ISBN` |
| Outbound result/record | Application port | Result or data provided by adapter | `BookSummary` |
| Persistence entity | Persistence adapter | Mapping tables and ORM relationships | `BookJpaEntity` |
| ViewModel | MVC presentation adapter | Data needed by templates | `BookListViewModel` |
| Response DTO | REST adapter | Public JSON contract | `BookResponse` |

You do not have to create a new class in every case. If two boundaries share the same semantics and lifecycle, they can share a type. However, do not let framework annotations dictate the domain structure merely for annotation convenience.

### 7.1. Where should mapping live?

- The web adapter converts Request DTOs into inbound commands/queries.
- The application service orchestrates and invokes domain behavior.
- The persistence adapter converts persistence entities into types published by outbound ports.
- The web adapter converts use case results into ViewModels or Response DTOs.

Mapping should live near the conversion boundary. Avoid letting domain entities know how to render HTML or letting templates invoke persistence mappers.

### 7.2. Validation across layers

Input validation such as data types, lengths, and formats typically lives in the web adapter or Request DTO. Business rules and invariants must be protected in the application/domain core.

For example, a form can check that an ISBN has a valid format; the domain object must still guarantee a valid ISBN when created from any adapter. Never let a REST adapter or message consumer bypass rules just because form validation already ran.

## 8. Transactions and error handling in the combined model

The application service is typically where a use case is orchestrated and the transaction boundary is defined. It calls domain logic and outbound ports within a meaningful business flow.

Example order creation:

1. Controller receives the request and converts it into `PlaceOrderCommand`.
2. Inbound port receives the command.
3. Application service verifies context and starts the use case.
4. Domain checks order invariants.
5. Outbound port saves the order and records required operations.
6. Use case result returns to the Controller.
7. Controller converts the result into a redirect, ViewModel, or response DTO.

Do not place transactions in the Controller merely because it receives the request. Transactions should align with use case boundaries. With Spring, `@Transactional` can be used on the appropriate adapter/service implementation, keeping in mind that framework annotations should not pull Spring dependencies into the domain core if the goal is keeping the core pure.

### 8.1. Errors are mapped at the inbound adapter

The core should represent errors in application terms, such as `BookNotFound`, `DuplicateEmail`, or `OrderCannotBeCancelled`. The MVC adapter translates them into HTTP statuses, error pages, or form errors. A REST adapter can translate the same errors into JSON Problem Details.

Do not put `HttpStatus`, `ModelAndView`, or HTML messages into the domain model. That couples the core to the presentation protocol.

### 8.2. Errors from outbound adapters

A database timeout or unavailable email provider is a technical error of the adapter. The adapter can translate technical errors into infrastructure errors with semantics suited to the port; the application service decides whether to retry, fall back, or fail the use case. An MVC Controller should not catch `SQLException` to decide business logic.

For operations with side effects such as payments or sending messages, idempotency, transaction/outbox, or appropriate guarantees are needed. Simply wrapping calls in `try/catch` does not ensure operations are not duplicated when responses are lost.

## 9. Suggested package structure

A package layout organized by use cases and adapters can look like:

~~~text
com.example.library
  domain/
    model/
      Book.java
      ISBN.java
    policy/
      BookPublicationPolicy.java

  application/
    port/
      in/
        SearchBooksUseCase.java
        RegisterBookUseCase.java
      out/
        LoadBooksPort.java
        SaveBookPort.java
    service/
      SearchBooksService.java
      RegisterBookService.java
    model/
      SearchBooksQuery.java
      SearchBooksResult.java

  adapter/
    in/
      web/
        mvc/
          BookController.java
          BookListRequest.java
          BookListViewModel.java
          BookExceptionHandler.java
        rest/
          BookRestController.java
    out/
      persistence/
        BookJpaEntity.java
        BookJpaRepository.java
        JpaLoadBooksAdapter.java
      notification/
        SmtpEmailAdapter.java

  bootstrap/
    LibraryApplication.java
    BeanConfiguration.java
~~~

Package names are suggestions, not mandatory standards. Projects can organize by feature such as `books`, `orders`, `members` and place `domain/application/adapter` inside each feature. That often helps teams working on a business area find related components more easily.

What must be preserved is dependency direction: adapters may depend on application/domain; application/domain must not depend back on adapters.

## 10. Composition root and Dependency Injection

The core defines ports; adapters provide implementations. The application needs a place to wire them together. This place configuring the object graph is commonly called the composition root.

With Spring, component scanning and dependency injection can wire implementations automatically:

~~~java
@Service
public class SearchBooksService implements SearchBooksUseCase {
    private final LoadBooksPort loadBooks;

    public SearchBooksService(LoadBooksPort loadBooks) {
        this.loadBooks = loadBooks;
    }
}
~~~

~~~java
@Repository
public class JpaLoadBooksAdapter implements LoadBooksPort {
    // Implemented with Spring Data JPA
}
~~~

Spring creates beans and injects adapters into use cases. However, Spring annotations do not have to spread into the domain model. Configuration can live in the `bootstrap` module and use constructor injection to make dependencies explicit.

### 10.1. Avoid depending on concrete implementations

Do not let a Controller inject `JpaBookRepository` if the Controller only needs book search. The Controller should depend on the inbound port. Do not let an application service call `EntityManager` or `RestTemplate` directly; it should depend on an outbound port.

If a port has only one adapter, the interface can still be useful when it represents a stable core boundary. However, do not create an interface for every class just to increase abstraction count.

## 11. Testing when combining MVC and Hexagonal Architecture

Clear boundaries help pick the right test types.

| Scope | What tests should focus on | Dependencies to fake/mock |
|---|---|---|
| Domain | Invariants, rules, and state transitions | Usually no framework needed |
| Application use case | Orchestration, decisions, and port calls | Fake/mock outbound ports |
| Outbound adapter | Mapping and integration behavior with database/API | Test database or mock server |
| MVC Controller | Binding, validation, navigation, status, and ViewModel | Mock inbound port |
| View/template | Data rendering, escaping, accessibility | Sample model |
| End-to-end | User flow across adapters | Integrated systems per test environment |

### 11.1. Unit testing use cases without a Spring context

Example using a fake outbound port:

~~~java
class SearchBooksServiceTest {
    @Test
    void requestsOneExtraItemToDetectNextPage() {
        LoadBooksPort fakePort = criteria ->
            List.of(
                new BookSummary(UUID.randomUUID(), "A", "Author"),
                new BookSummary(UUID.randomUUID(), "B", "Author"),
                new BookSummary(UUID.randomUUID(), "C", "Author")
            );

        var service = new SearchBooksService(fakePort);
        var result = service.search(new SearchBooksQuery(" java ", 0, 2));

        assertEquals(2, result.items().size());
        assertTrue(result.hasNext());
    }
}
~~~

The test verifies that the use case normalizes and processes results without starting Spring, a database, or a template engine. Real tests should also verify criteria passed to the port, boundary `page/size` values, and appropriate errors.

### 11.2. Controller tests only verify the web adapter

Mock the inbound port to verify the Controller translates requests properly and returns the right view. There is no need to mock JPA repositories if the Controller does not depend directly on repositories.

Scenarios:

- Query parameters are bound properly.
- Invalid values return the form or error per contract.
- The Controller calls the right inbound port.
- The ViewModel contains the required data.
- Use case errors map to the right status/view.
- No internal fields are accidentally exposed in the ViewModel.

### 11.3. Adapter contract tests

Verify that the adapter implements the port contract properly. For example, a JPA adapter must:

- Filter using the right criteria.
- Apply stable sorting.
- Paginate properly.
- Map nulls and data types appropriately.
- Handle database errors according to policy.
- Never return data outside the tenant scope.

If multiple adapters implement the same port, the same contract test suite can be run against each implementation.

## 12. When should you combine MVC and Hexagonal Architecture?

Not every application needs full port/adapter layers. The decision depends on business complexity, number of integrations, system longevity, and likelihood of technology changes.

| Context | Suitable approach |
|---|---|
| Small CRUD, single database, few rules | MVC with simple service/repository |
| Many business rules and states | MVC at the web adapter, clear application/domain core |
| HTML, REST, message consumer calling same use case | Hexagonal allows sharing inbound ports |
| Integrating multiple external providers | Outbound ports isolate APIs and SDKs |
| Need fast business tests without booting framework | Pure core with easily faked ports |
| System with multiple modules and dev teams | Adapter/port boundaries help control dependencies |
| Short-lived prototype | Start simple, extract ports when a real need emerges |

### 12.1. Signs you should extract ports

- Application services directly depend on multiple SDKs or frameworks.
- The same business logic is invoked from web, API, and messaging.
- Testing a use case requires booting a database or Spring context even when checking pure rules.
- Changing a database or integration provider forces edits across many business classes.
- Controllers access repositories and contain complex query/orchestration logic.
- Persistence entities are used all the way through to templates or APIs.

### 12.2. Avoiding overengineering

Creating lots of interfaces, mappers, and packages does not automatically make an architecture better. A port without a meaningful boundary becomes a ceremonial forwarding layer. If a service only calls one repository with the same parameters and has no use case rules, adding extra abstractions can make code harder to read.

Start from a boundary that has a reason: a use case with multiple adapters, a volatile external dependency, or a business rule needing independent testing. Expand the structure when real complexity appears.

## 13. Common design mistakes

| Symptom | Consequence | How to improve |
|---|---|---|
| Equating MVC Model with the entire Hexagonal Core | Mixing ViewModel, persistence, and domain data | Distinguish model types by responsibility |
| Controller calling JPA repository directly | Web adapter depends on infrastructure and may hold business logic | Have Controller call an inbound port |
| Application service importing Spring Data or SDKs | Core becomes locked to technology | Declare outbound ports in the core |
| Port defined in adapter and core depends outward | Dependency direction inverted wrongly | Place abstractions in the core needing the capability |
| Domain entity carrying View or HTTP annotations | Domain depends on presentation/protocol | Perform mapping in adapters |
| Passing JPA entity straight into templates | View depends on persistence and may trigger unintended lazy loading | Use ViewModels or projections |
| One interface for every class | Adds abstractions with no value | Only create ports at meaningful boundaries |
| Controller and REST adapter duplicating use cases | Business logic is duplicated | Share the inbound port |
| Adapter deciding business rules itself | Rules scatter by technology | Move decisions into the application/domain core |
| Mocking everything without testing real adapters | Fails to catch mapping or integration bugs | Add adapter contract and integration tests |
| Attaching transactions to Controllers | Transaction boundaries depend on protocol | Place transactions around use cases |
| Thinking Hexagonal Architecture requires microservices | Unnecessary operational and distributed overhead | Can be used inside a modular monolith |

## 14. Checklist for combining MVC and Hexagonal Architecture

- [ ] Controller is an HTTP adapter focusing on binding, protocol validation, and navigation.
- [ ] Inbound ports describe actions the application provides.
- [ ] Application services implement use cases and orchestrate business logic.
- [ ] Domain model holds invariants and core rules.
- [ ] Outbound ports describe core needs toward databases or external services.
- [ ] Infrastructure adapters implement ports with concrete technologies.
- [ ] Views use ViewModels or appropriate presentation data.
- [ ] Request DTOs, domain models, and persistence entities are not unconditionally conflated.
- [ ] Dependencies point from adapters inward toward core abstractions.
- [ ] Core does not import Spring MVC, template engines, JPA, or integration SDKs.
- [ ] Transactions and errors are handled per use case and adapter boundary.
- [ ] Use cases can be tested independently of frameworks.
- [ ] Controllers, Views, and adapters have tests at the right scope.
- [ ] Ports are created only when representing a meaningful boundary, avoiding ceremonial abstractions.

MVC and Hexagonal Architecture are not mutually exclusive choices. MVC organizes the UI and interaction flow; Hexagonal Architecture protects the business core through ports and adapters. When combined, the Controller becomes an inbound adapter, the View is the outbound presentation part, application services execute use cases, the domain holds rules, and infrastructure adapters implement the capabilities the core requires. This boundary lets an application change its UI or integration technologies without rewriting business logic, while keeping each part independently testable.
