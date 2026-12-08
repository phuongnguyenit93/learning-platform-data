# Evaluating Class Count, Coupling, and Readability After Improvement

## 1. Why Evaluate After Improvement?

Refactoring a Model–View–Controller application typically changes the number of classes, how classes call one another, and where logic resides. A large Controller might be split into a Controller, Application Service, Form/DTO Mapper, and Repository adapter. Class count increases, yet that alone does not prove the design is better.

The goal of design improvement is to make responsibilities easy to recognize, dependencies easy to trace, changes less likely to ripple, and behavior easy to test. Therefore, three aspects should be evaluated together:

- **Class count:** how many new components exist, does each have a clear reason to exist, and were unnecessary intermediary classes introduced?
- **Coupling level:** which class knows which, do dependencies follow intended architectural directions, and are there circular dependencies or unnecessary coupling?
- **Readability:** can a newcomer trace the request flow and find where to change behavior without jumping through too many files?

There is no single ideal class count for every application. A small module may need only a few classes; a large module needs multiple components to separate use cases, persistence, integration, and presentation. Evaluation must be based on change scope, responsibilities, and maintenance cost—not on minimizing class count.

## 2. Establishing a Baseline Before Refactoring

To know whether an improvement worked, record the initial state before making changes. The baseline does not need to be a complex report; it just needs enough data to compare the same use case after refactoring.

For a book-creation feature in MVC, you can record:

| Aspect | Baseline to Record |
|---|---|
| Class count | Existing Controllers, Services, Repositories, DTOs, and adapters |
| Responsibilities | Where binding, validation, business rules, SQL, and mapping live |
| Dependencies | Which components the Controller calls directly; which packages depend on which |
| Complexity | Branch counts, nesting depth, length of critical methods |
| Testability | Whether the Controller can be tested without a database; whether use cases are independently testable |
| Readability | How many files a reviewer must open to trace one request; whether class/method names convey intent |
| Behavior | Existing tests, HTTP responses, validation, errors, and business outcomes |

Pick a few representative changes to evaluate, such as "add unique ISBN rule," "change how books are stored," or "add a form field." A useful question is which classes that change touches after refactoring, and whether unrelated parts must be edited.

## 3. Counting Meaningful Classes, Not Just Files

Class count is a structural signal, not an optimization target by itself. Splitting a 400-line Controller into five classes can be an improvement if each class holds a distinct responsibility. Adding ten classes solely to forward a single call can make code harder to read.

When counting, distinguish:

- **Responsibility-bearing classes:** hold meaningful behavior or policy, such as `BookController`, `CreateBookService`, `BookPolicy`.
- **Data types:** commands, queries, form DTOs, View Models, records used to carry data.
- **Adapters:** classes connecting the application to databases, HTTP clients, message brokers, or frameworks.
- **Pure forwarding classes:** simply accept arguments and call another method without adding rules, conversions, or useful boundaries.

It is not mandatory to split every record into its own file if the language, project conventions, and usage scope allow grouping them sensibly. Conversely, do not cram multiple responsibilities into one class just to reduce file count.

### When Is a New Class Worth Creating?

A new class is usually justified when it:

1. Has a responsibility or policy describable in one clear sentence.
2. Has a different reason to change than the class currently holding that logic.
3. Can be tested or substituted independently.
4. Reduces inappropriate dependencies or caller complexity.
5. Is reused across multiple use cases without losing context.

For example, `BookFormMapper` is worth extracting if form conversion is complex, has multiple normalization rules, or is shared by multiple Controllers. If it merely maps two fields via one constructor, a private method in the Controller or a static factory can be easier to read.

### Signs of Over-Splitting

- A class has a single method that only calls another class without adding meaning.
- Class names are overly generic like `Helper`, `Manager`, or `Processor` without being able to explain their exact responsibility.
- Understanding a simple action requires opening too many files just to trace pass-through classes.
- Multiple interfaces have a single implementation, with no substitution boundary, testing need, or module requiring that abstraction.
- Data is merely passed across multiple identical DTOs with no transformation or distinct contract.

These signs do not mean classes must be merged immediately. Check whether the class creates a useful architectural or testing boundary before deciding.

## 4. Evaluating Cohesion (Focus of Responsibility)

Cohesion describes how closely the attributes and behaviors inside a class serve a single purpose. A class with good cohesion usually has a relatively clear single reason to change.

For example, `BookController` might:

- Receive requests and path/query parameters.
- Bind forms and coordinate input validation.
- Call the use case.
- Choose View, redirect, or response.

These responsibilities all belong to the HTTP boundary. However, if the Controller also holds SQL, pricing calculations, email sending, tenant permission checks, and export file generation, it carries multiple policies with different reasons to change.

Do not interpret the Single Responsibility Principle as "every class has only one method" or "every class does one line of work." A class can have multiple methods if they jointly serve one cohesive responsibility.

### Cohesion Review Questions

- Can the class's purpose be stated in one concrete sentence?
- Do its methods share the same set of reasons to change?
- Are any fields used by only a small subset of methods and belonging to a different responsibility?
- When the database changes, must presentation classes be modified?
- When business rules change, must templates or Controllers be modified beyond necessary contract updates?

## 5. Evaluating Coupling and Dependency Direction

Coupling is the degree to which one component knows about or depends on another. Dependencies cannot be eliminated completely; an application must connect components to do work. The goal is to make dependencies explicit, stable, and pointed toward the right boundaries.

In an MVC structure with an application layer, dependency direction is typically organized as follows:

~~~mermaid
flowchart TD
    B[Browser request] --> C[Controller]
    C --> A[Application Service]
    A --> D[Domain Model]
    A --> P[Repository Port]
    I[Persistence Adapter] -. implements .-> P
    I --> DB[(Database)]
    C -->|View name and View Model| R[View Resolver]
    R --> T[Template]
~~~

The browser sends requests to the Controller; the Controller calls the use case contract and returns a View name plus presentation data so the View Resolver renders the template. The Service coordinates the Domain Model and needed ports; the persistence adapter implements the port and talks to the database. The template uses the View Model to present data, while the Domain Model needs no knowledge of Spring MVC, template engines, or SQL details.

This is a reference dependency direction, not a requirement that every app must have every layer. In a small CRUD app, the Service may depend directly on a Spring Data Repository if that is an intentional architectural choice. What matters is preventing infrastructure details from leaking into domain rules when doing so makes business changes hard to control.

### Types of Coupling to Spot

| Coupling Form | Example | What to Evaluate |
|---|---|---|
| Compile-time | Controller imports Service class | Does it depend on the right abstraction and package? |
| Data coupling | Method takes `CreateBookCommand` | Is only needed data passed, avoiding overly broad objects? |
| Framework coupling | Domain Model imports `HttpServletRequest` | Is the framework leaking where independence is needed? |
| Persistence coupling | Controller uses `JdbcTemplate` | Would SQL or database changes force UI edits? |
| Temporal coupling | Must call `init()` before `save()` | Is call ordering explicit or encapsulated? |
| Shared-state coupling | Multiple classes mutate the same mutable object | Who owns state and is there a race condition risk? |
| Package coupling | Packages A and B reference each other circularly | Can interfaces be extracted or dependency direction inverted? |

## 6. Using Fan-In, Fan-Out, and Dependency Graphs

To evaluate coupling, inspect incoming and outgoing dependencies of a class or package.

- **Fan-in:** number of components depending on a given component. High fan-in usually indicates wide reuse; changing it requires reviewing many callers.
- **Fan-out:** number of components a given component directly depends on. High fan-out can make a class hard to understand, hard to test, and fragile to changes elsewhere.
- **Dependency cycle:** two or more packages depending on each other in a loop, obscuring boundaries and change order.

For example, if `BookController` depends on `BookService`, `BookRepository`, `JdbcTemplate`, `MailClient`, `Clock`, and `PdfRenderer`, the Controller's fan-out is high and responsibilities may be mixed. If the Controller depends only on `BookApplicationService` and a needed mapper, the structure is usually easier to follow.

High fan-in is not automatically bad. A stable interface or shared component can have many callers. However, changing its contract requires careful inspection because the impact radius is large.

### Package-Level Instability Metric

A commonly used architectural metric is Instability:

\[ I = \frac{C_e}{C_a + C_e} \]

Where:

- `C_e` is the number of outgoing dependencies leaving the package (efferent coupling).
- `C_a` is the number of incoming dependencies entering the package from other packages (afferent coupling).

Values near 0 indicate the package is depended upon by many others and has few outgoing dependencies; the package is relatively stable. Values near 1 indicate the package depends on many others and few packages depend on it; the package is relatively easy to change from the outside.

This metric starts conversations, not quality scores. A UI-layer package can have high instability because it depends on the application layer; that can be an entirely proper dependency direction. If `C_a + C_e = 0`, the metric is undefined and should not be assigned an arbitrary value.

## 7. Detecting Dependency Cycles Between Packages

Dependency cycles make changing one package ripple unpredictably into others.

~~~mermaid
flowchart LR
    UI[ui] --> APP[application]
    APP --> DOMAIN[domain]
    DOMAIN --> INFRA[infrastructure]
    INFRA --> APP
~~~

The example above has the cycle `application → domain → infrastructure → application`. One remedy is to define needed contracts on the application/domain side so infrastructure implements them; domain does not import concrete implementations.

Not every class-level cycle carries the same risk, yet package cycles usually signal a need to revisit module boundaries. Dependency analysis tools or rule tests can detect forbidden package dependencies.

## 8. Before Improvement: Controller Holding Multiple Responsibilities

The abbreviated example below shows a Controller handling HTTP, validation, SQL, and notifications together:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final JdbcTemplate jdbc;
    private final MailClient mailClient;

    public BookController(JdbcTemplate jdbc, MailClient mailClient) {
        this.jdbc = jdbc;
        this.mailClient = mailClient;
    }

    @PostMapping
    public String create(
            @ModelAttribute BookForm form,
            BindingResult errors) {
        if (form.getTitle() == null || form.getTitle().isBlank()) {
            errors.rejectValue("title", "required");
            return "books/form";
        }

        Integer count = jdbc.queryForObject(
                "select count(*) from books where isbn = ?",
                Integer.class, form.getIsbn());
        if (count != null && count > 0) {
            errors.rejectValue("isbn", "duplicate");
            return "books/form";
        }

        jdbc.update(
                "insert into books(title, isbn) values (?, ?)",
                form.getTitle(), form.getIsbn());
        mailClient.sendBookCreated(form.getTitle());
        return "redirect:/books";
    }
}
~~~

This Controller has multiple reasons to change: URL and response, input rules, SQL schema, unique ISBN policy, and email integration. It is also hard to test independently because it requires mocking many infrastructure details or spinning up a database.

## 9. After Improvement: More Classes, Clearer Responsibilities

One possible separation is:

- `BookController`: bind requests, invoke the use case, and choose responses.
- `CreateBookService`: orchestrate the use case and transaction.
- `BookRepository`: storage contract needed by the use case.
- `JdbcBookRepository`: implement SQL queries.
- `BookForm`: input data for the UI.

Controller:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final CreateBookService createBook;

    public BookController(CreateBookService createBook) {
        this.createBook = createBook;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") BookForm form,
            BindingResult errors) {
        if (errors.hasErrors()) {
            return "books/form";
        }

        try {
            createBook.execute(
                    new CreateBookCommand(form.getTitle(), form.getIsbn()));
            return "redirect:/books";
        } catch (DuplicateIsbnException exception) {
            errors.rejectValue("isbn", "duplicate");
            return "books/form";
        }
    }
}
~~~

Service:

~~~java
@Service
public class CreateBookService {
    private final BookRepository books;

    public CreateBookService(BookRepository books) {
        this.books = books;
    }

    @Transactional
    public void execute(CreateBookCommand command) {
        Isbn isbn = new Isbn(command.isbn());
        if (books.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException();
        }

        Book book = Book.create(command.title(), isbn);
        books.save(book);
    }
}
~~~

Repository port and adapter:

~~~java
public interface BookRepository {
    boolean existsByIsbn(Isbn isbn);
    void save(Book book);
}

@Repository
public class JdbcBookRepository implements BookRepository {
    private final JdbcTemplate jdbc;

    public JdbcBookRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public boolean existsByIsbn(Isbn isbn) {
        Integer count = jdbc.queryForObject(
                "select count(*) from books where isbn = ?",
                Integer.class, isbn.value());
        return count != null && count > 0;
    }

    @Override
    public void save(Book book) {
        jdbc.update(
                "insert into books(title, isbn) values (?, ?)",
                book.title(), book.isbn().value());
    }
}
~~~

The example assumes `BookForm`, `CreateBookCommand`, `Isbn`, `Book`, `DuplicateIsbnException`, and needed imports are defined. In real implementations, a unique database constraint is still required because two concurrent requests can pass `existsByIsbn` together; the adapter must translate unique constraint errors into an appropriate business error.

This service does not yet show email integration. If sending an email is part of the use case, define a consistency policy and consider events/outbox; do not keep `MailClient` in the Controller just to reduce class count. Similarly, there is no need for a separate `BookFormMapper` if command conversion has only two fields and no meaningful logic.

### Before and After Comparison

| Criterion | Before | After |
|---|---|---|
| Core class count | 1 Controller | Controller, Service, Repository port, JDBC adapter (plus data types) |
| Controller responsibilities | HTTP, validation, SQL, email, business logic | HTTP binding, invoke use case, select View/redirect |
| Controller dependencies | JDBC and Mail client | Application Service |
| Business dependency on SQL | Directly in Controller | Via Repository port/adapter |
| Controller testing | Easily drags in infrastructure | Can mock Service and use MockMvc |
| Use case testing | Mixed with HTTP and JDBC | Can test Service with fake Repository |
| Cost to trace flow | Fewer files, yet one class with many branches | More files, yet clearer boundaries |

The increase in class count is acceptable because each class has a single responsibility and testing boundary. For a very small project, a separate Repository port may not be needed yet; that choice should reflect how strongly persistence needs decoupling from the use case.

## 10. Evaluating Readability After Refactoring

Readability is not merely line count or file length. A 40-line class can still be hard to read if names are unclear, state is hidden, or dependencies are threaded through many layers.

Positive indicators:

- Class, method, and variable names express business intent or concrete technical roles.
- A method has an easily recognizable main flow; error branches and boundary conditions sit in sensible places.
- Constructors reveal required dependencies, without service locators or hidden `new` infrastructure instantiations inside.
- DTOs/commands have clear contracts, without passing entire `HttpServletRequest` objects into Services.
- Business logic is not buried in templates or callbacks.
- A reader can follow from Controller to use case to port without understanding the entire application.
- Comments explain non-obvious rationale or constraints rather than repeating statements.

### Reading Along a Specific Change

Ask a reviewer to perform a small investigation without editing code, such as "find where duplicate ISBN handling is defined." Observe:

1. Does the reviewer start from the endpoint or from the use case name?
2. Can they locate the rule without reading the entire Controller?
3. Do they have to trace through multiple classes that merely forward data?
4. Can they distinguish UI validation from business invariants?
5. Can they tell which test proves that behavior?

This is a much better practical comprehension test than simply counting files or enforcing a fixed LOC cap.

## 11. Quantitative Metrics to Monitor

No single metric measures design quality. Combine the following numbers to identify areas needing review:

| Metric | What It Suggests | Limitation |
|---|---|---|
| Class and package counts | Structural scale | Does not say whether classes have clear responsibilities |
| LOC per class/method | Potentially oversized areas | Short code can still be tightly coupled or obscure |
| Cyclomatic complexity | Approximate number of independent control paths | Does not measure quality of names, abstractions, or domain model |
| Fan-in/fan-out | Reuse level and dependency count | Does not fully reflect contract quality |
| Package cycles | Module boundaries may be tangled | Must check what practical impact the cycle has |
| Framework dependencies in domain | Framework leakage | Some intentional integrations remain valid |
| Test runtime and test scope | Testability, feedback cost | High coverage does not mean tests have useful assertions |
| Files touched per change | Change propagation scope | Large changes naturally touch multiple files |

Metrics should trigger questions, not act as automated thresholds forcing refactors. For instance, a 250-line class can still be readable if it is a cohesive set of rules; a 30-line class can be hard to maintain if it depends on ten services and holds hidden state.

## 12. Evaluating Dependency Direction with Package Rules

In MVC, explicit package conventions can be established:

| Package | Can Depend On | Should Avoid Depending On |
|---|---|---|
| `web` / `controller` | Application API, presentation DTOs, validation framework | JDBC, SQL, persistence implementations |
| `application` | Domain, application ports, transaction boundaries | Servlet API, template engines, database details |
| `domain` | Domain types and minimal foundational libraries | Spring MVC, JPA if domain independence is desired, HTTP clients |
| `infrastructure` | Application/domain ports, drivers, integration frameworks | Controllers and View implementations |
| `templates` | Provided View Models and message keys | Direct Repository access or executing business logic |

This is a reference convention. A project using JPA annotations on Entities may deliberately accept persistence-framework dependencies in the domain model; what matters is that the decision is intentional and applied consistently.

Dependency rules can be checked with ArchUnit or bytecode analysis tools. Conceptual example: the `domain` package must not depend on `web` or `infrastructure`; the `web` package must not import persistence implementation packages. Automated rules prevent refactoring from accidentally inverting dependency directions later.

## 13. Evaluating Changes with Tests and Impact Scope

A refactor is only beneficial if external behavior is preserved or intentionally changed per requirements. Before evaluating structure, verify tests protect critical behaviors:

- Valid requests create data and redirect/respond properly.
- Binding and validation errors do not invoke use cases.
- Business errors map to appropriate notices or statuses.
- Access permissions remain enforced across all entry points.
- Transactions and data constraints maintain consistency.
- Controller tests do not require a database if only checking the HTTP contract.
- Service tests can run with fake/mock ports without starting the web layer.

Assess how many files must be edited for a representative change. If adding a display field requires modifying Domain Entities, SQL, Controllers, templates, email clients, and unrelated tests, revisit data boundaries. If adding a business rule only requires editing a use case/domain policy and its tests, change scope has become more focused.

## 14. Before/After Review Workflow

A short review process can proceed in order:

1. **Select a use case:** identify the endpoint and a representative change.
2. **Record baseline:** class count, responsibilities, dependencies, complexity, and existing tests.
3. **Trace dependency flow:** from View/Controller to Service, Model, and adapters.
4. **Review cohesion:** does each new class have a clear responsibility and reason to change?
5. **Review coupling:** has fan-out dropped in orchestrators; is dependency direction right; are there new package cycles?
6. **Re-read the flow:** can someone else locate logic and understand the request without excessive context?
7. **Run appropriate tests:** unit, MVC slice, and integration tests for affected boundaries.
8. **Compare change scope:** does a follow-up requirement spread less widely?

You do not need to collect every metric for every pull request. Pick metrics proportional to the refactor's size and the module's risk.

## 15. Design Evaluation Scorecard

The following table can structure review discussions. Scores of 0–2 are simply a way to organize discussion, not absolute quality grades.

| Criterion | 0 – Needs Improvement | 1 – Acceptable | 2 – Clear |
|---|---|---|---|
| Class responsibility | Multiple reasons to change mixed together | Split, yet some classes still hold too much | Each class has a clear purpose and boundary |
| New class count | Many pass-through classes with no value | Some useful classes, some redundant ones | Every new class supports a concrete responsibility or boundary |
| Dependencies | High fan-out, reverse dependencies, or cycles | Mostly right direction, some exceptions | Clear contracts, consistent dependency direction |
| Cohesion | Unrelated fields/methods in the same class | Grouped responsibilities, yet some mixing | Data and behavior serve a single purpose |
| Readability | Hard to trace flow and vague names | Main flow understandable, needs broad context | Clear use case flow, easy-to-find names and structure |
| Testability | Needs heavy infrastructure for small logic | Some boundaries tested independently | Controllers, use cases, and adapters have scoped tests |
| Changeability | Small changes ripple to unrelated classes | Change scope partially reduced | Changes localize to the policy owner |

Do not sum scores and use a hard cutoff to conclude. If "dependencies" scores 0 because domain imports Controller, that is an issue needing immediate resolution even if the total score is high. Document concrete evidence and impact rather than just scores.

## 16. Common Evaluation Mistakes

- **Assuming fewer classes is better:** can hide Controllers or Services holding too many responsibilities.
- **Assuming more classes means good architecture:** pointless pass-through classes and abstractions raise reading cost.
- **Setting rigid LOC limits for every class:** size does not fully reflect cohesion or complexity.
- **Counting dependencies while ignoring direction:** few dependencies can still point to the wrong layer.
- **Creating interfaces for every class:** abstractions without substitution boundaries or testing value bloat structure.
- **Extracting Mappers too early:** converting a couple of simple fields may not warrant an extra class.
- **Measuring coverage instead of testability:** tests can execute many lines without asserting important contracts.
- **Evaluating purely by gut feeling:** lacking a use case, baseline, or sample change to compare against.
- **Refactoring multiple things at once:** makes it hard to tell which change improved design or caused regressions.
- **Looking only at package diagrams:** dependency graphs do not show whether method names, contracts, and business flows are easy to understand.

## 17. Conclusion

Evaluating an MVC design after improvement requires looking simultaneously at class count, cohesion, coupling, dependency direction, readability, and testability. Class count can increase when Controllers are separated from business logic and persistence; that is justified when each class creates a meaningful boundary and keeps changes localized.

Start with a baseline and a concrete use case, trace the dependency graph, inspect which classes have multiple reasons to change, and re-read the request flow like a new reviewer. Combine metrics like fan-in/fan-out, package cycles, complexity, and touched-file counts with qualitative assessment. A good refactor lets readers understand faster, test at the right layer, and change a policy with minimal impact on unrelated parts.
