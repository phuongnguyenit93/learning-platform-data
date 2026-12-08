# Reviewing the Responsibilities of Model, View, and Controller

A design review in a Model–View–Controller (MVC) application is not just checking whether the project has three folders named Model, View, and Controller. The goal is to verify that each part does its proper job, data crosses boundaries intentionally, and a UI change does not break business rules or persistence. A project can use an MVC framework correctly and still have a hard-to-maintain design if the Controller contains SQL, templates call repositories directly, or the Model is merely a collection of getters/setters while all rules are scattered elsewhere.

This lesson presents a review approach applicable to a book management web application. The reviewer traces a request from the browser to the database and back, checks each component's responsibilities, identifies signs of improper layering, evaluates security and transactions, and records findings clearly enough for the team to fix by priority.

## 1. Goals of an MVC design review

A good review should answer these questions:

- Does the Controller receive the request, validate input at the boundary, and orchestrate the right use case?
- Does the View focus on presenting data and collecting interaction?
- Does the Model protect state and business rules?
- Does the Repository limit its responsibility to reading/writing data?
- Do classes depend on each other in a sensible direction?
- Are access permissions, transactions, errors, and concurrency handled at the right boundaries?
- Can each behavior be tested without starting the entire application?
- Does a UI change force modifications to the domain or database when the business meaning has not changed?

A review does not aim to impose the same number of layers or architectural patterns on every project. A small CRUD application may need few abstractions; a system with multiple access channels, many rules, and multiple development teams may need clearer application services, repository ports, presenters, and modules. The key criterion is whether responsibilities are clear, verifiable, and appropriate to the system's complexity.

## 2. Distinguishing the three components before reviewing

### Model

The Model represents the data and behavior the application needs to manage. In MVC, the term Model can refer broadly to the application's state/logic; in a layered system, this part may include the domain model, application model, query results, and data access abstractions.

In the book management example:

- The `Book` domain holds the ISBN, title, copy count, and archive status.
- Domain methods validate copy counts and transition states.
- The application service orchestrates actions such as creating a book or adjusting stock.
- The repository reads and saves aggregates.
- Query projections provide the data needed for list views.

Do not equate the Model with a single JPA entity. A persistence entity can be one implementation of a domain model, but the Model also includes the rules and data objects the application needs.

In Spring MVC, the Controller's `org.springframework.ui.Model` parameter is an attribute container for passing data to the View. It is neither the domain Model nor the `Book` entity. When reviewing, distinguish three concepts: the domain model holds rules, the Spring UI model carries data for the current request, and the ViewModel/DTO describes presentation data.

### View

The View presents data to the user. For server-rendered MVC, this is usually an HTML template; for an SPA, it is a component; for an API, the response mapper/serializer is what turns application data into the communication contract.

The View can:

- Display prepared data.
- Iterate over lists, perform simple formatting, and display messages.
- Collect form data.
- Send requests when the user performs an action.
- Show or hide controls based on provided permission data to improve the experience.

The View must not act as the final authority on permissions, query persistence, or perform business side effects simply because a page is rendered.

### Controller

The Controller receives requests and coordinates interactions:

- Reads path variables, query parameters, headers, and the body.
- Binds data into a request DTO/form.
- Triggers validation at the boundary.
- Calls an application service/use case or query service.
- Converts the result into a ViewModel, redirect, or HTTP response.
- Maps application errors into protocol-appropriate responses.

The Controller should not become a place for SQL, business calculations, state rules, or complex transaction orchestration. A Controller may contain a small amount of protocol coordination logic; a "thin Controller" does not mean splitting every line of code into a new class.

## 3. Responsibility diagram to inspect

A flow for reading a book list can pass through the components as follows:

```mermaid
flowchart TD
    B["Browser"] --> C["BookController"]
    C --> Q["SearchBooksUseCase"]
    Q --> P["BookSearchRepository"]
    P --> DB[("Database")]
    DB --> P
    P --> Q
    Q --> DTO["BookListItem / ViewModel"]
    DTO --> C
    C --> V["Book list View"]
    V --> B
```

A flow for updating a book:

```mermaid
flowchart TD
    B["Browser submits form"] --> C["BookController"]
    C --> A["UpdateBookUseCase"]
    A --> AUTH["Authorization policy"]
    AUTH --> R["BookRepository"]
    R --> DB[("Database")]
    DB --> R
    R --> A
    A --> D["Book domain behavior"]
    D --> A
    A --> C
    C --> PRG["Redirect / HTTP response"]
    PRG --> V["View displays new state"]
```

In practice, the repository may load the entity before domain behavior is invoked; the diagram illustrates core responsibilities rather than enforcing a single technical order. What needs verification is that the View does not go straight to the database, the Controller does not execute all rules itself, and the domain does not depend on HTTP.

## 4. Reviewing Controller responsibilities

### Positive signs

A Controller with good boundaries usually:

- Has methods bound to specific routes or protocol actions.
- Accepts DTOs/forms instead of binding an entire persistence entity directly.
- Converts requests into clearly named commands/queries.
- Calls one use case for one business goal.
- Puts results into the model or response DTO.
- Returns the right view, redirect, and HTTP status.
- Lets an exception handler or adapter handle errors consistently.

Example:

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/books")
public class BookController {
    private final SearchBooksUseCase searchBooks;
    private final CreateBookUseCase createBook;

    @GetMapping
    public String list(
            @RequestParam(required = false) String keyword,
            @RequestParam(defaultValue = "0") int page,
            Model model) {

        BookPage result = searchBooks.execute(
            new SearchBooksQuery(keyword, page, 20)
        );
        model.addAttribute("books", result);
        return "books/list";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateBookForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            return "books/new";
        }

        CreateBookResult result = createBook.execute(
            new CreateBookCommand(
                form.isbn(),
                form.title(),
                form.author(),
                form.category(),
                form.publishedYear(),
                form.initialCopies()
            )
        );

        redirect.addFlashAttribute("message", "Book added");
        return "redirect:/books/" + result.bookId();
    }
}
```

This is a condensed example; imports, DTOs, and Spring configuration are omitted. The Controller receives the form, checks binding/validation errors, converts it to a command, and calls the use case. It does not calculate stock itself, check ISBNs with SQL, or save entities.

### Signs a Controller is doing too much

| Sign | Why it warrants scrutiny | How to address |
|---|---|---|
| Calling multiple repositories in sequence | Business workflow lives inside the HTTP adapter | Move orchestration into an application service |
| Containing long state conditionals | Rules are tied to a single route | Move invariants into the domain/use case |
| Opening and committing transactions itself | Hard to reuse from other adapters | Place transaction boundaries at the application boundary |
| Calculating prices, taxes, or stock itself | Business rules get duplicated across Controllers | Create domain behavior/services |
| Returning entities directly as JSON | Exposes fields and couples to ORM | Use a response DTO |
| Having `if (isMobile)`, `if (isAdmin)` branches for multiple responses | One Controller handles multiple protocols and experiences | Split adapters by channel if responsibilities differ |
| Catching all exceptions and returning the same message | Loses error semantics and hides system errors | Map errors intentionally |

Not every repository call from a Controller is automatically a serious flaw in a very small application. Evaluate the number of steps, rules, transactions, reusability, and testability. If a Controller only reads a simple reference list for an internal page, a separate query service class may not add value yet. However, when authorization, pagination, multiple queries, or rules are involved, move that responsibility out of the Controller.

### What can a Controller do with validation?

A Controller/DTO can validate request format and structure: required fields, length, type, element count, or email format. These checks provide early feedback and pinpoint errors on input fields.

Conditions such as "stock cannot be reduced below the number of copies currently on loan," "an archived book cannot be edited," or "only staff of the owning branch can modify the book" belong to application/domain policy. Never let validation annotations or a branch in the Controller be the only place enforcing those rules.

## 5. Reviewing View responsibilities

### Positive signs

The View receives prepared data and focuses on presentation:

```html
<table>
  <tbody>
    <tr th:each="book : ${books.items}">
      <td th:text="${book.title}"></td>
      <td th:text="${book.author}"></td>
      <td th:text="${book.availableCopies}"></td>
    </tr>
  </tbody>
</table>
```

The template reads `books.items` and display fields. It does not know whether the data was fetched via JPQL, JDBC, or another API.

### Signs the View is doing another layer's job

- Calling repositories, `EntityManager`, ORM sessions, or services with side effects.
- Accessing lazy relationships that cause rendering to trigger queries.
- Calculating prices, taxes, stock, or deciding business state.
- Mutating data during rendering.
- Sending emails, creating transactions, or writing audit logs as a consequence of a GET.
- Determining the actor/tenant itself or treating button hiding as authorization.

Example needing a fix:

```html
<tr th:each="book : ${@bookRepository.findAll()}">
    <td th:text="${book.title}"></td>
    <td th:text="${book.author.name}"></td>
</tr>
```

The template is calling a repository and may trigger a lazy query for each author. If there are many books, query count can grow with the number of displayed rows. Move the query to a query service, select only needed fields via a projection/DTO, and pass it into a ViewModel.

### Bounded presentation expressions

There is no need to remove every expression from templates. Iterating lists, displaying labels, choosing CSS classes, simple formatting, and showing/hiding elements based on already-provided data generally belong in the View.

Move an expression out when it:

- Accesses persistence or the network.
- Can mutate data.
- Contains rules deciding business behavior.
- Repeats across multiple Views and can drift out of sync.
- Is hard to test independently or introduces unclear query costs.

A ViewModel can include `canArchive` to decide whether to display a button. However, the archive use case must still check permissions and state on the server when receiving the request.

### Checking GET and side effects

GET must remain safe: opening a detail page, searching, or loading a list must not cancel a book or change stock. Mutating actions use appropriate methods such as POST/PATCH/DELETE, with authentication, authorization, and CSRF protection when cookies/sessions are used.

Post/Redirect/Get prevents refreshing the result page from resubmitting a POST form in normal flows. PRG does not replace idempotency or handling duplicate requests from retries and multiple tabs.

## 6. Reviewing Model responsibilities

### A Model has behavior, not just data

A good Model protects valid state. Example:

```java
public class Book {
    private int totalCopies;
    private int availableCopies;
    private boolean archived;

    public void increaseStock(int quantity) {
        ensureActive();
        if (quantity <= 0) {
            throw new InvalidStockChangeException();
        }
        totalCopies += quantity;
        availableCopies += quantity;
    }

    public void decreaseStock(int quantity) {
        ensureActive();
        if (quantity <= 0 || quantity > availableCopies) {
            throw new InvalidStockChangeException();
        }
        totalCopies -= quantity;
        availableCopies -= quantity;
    }

    private void ensureActive() {
        if (archived) {
            throw new ArchivedBookException();
        }
    }
}
```

This example shows only part of the behavior. A review needs to verify domain-appropriate invariants: non-negative quantities, archived books cannot be modified, books cannot be archived while copies are on loan, unique ISBNs, and valid state transitions.

### Signs a Model is anemic or overloaded

| Sign | Risk | What to inspect |
|---|---|---|
| Only getters/setters, all rules in Controller | Invariants are unprotected when another adapter exists | Move behavior into the domain model or domain service |
| Public setters for every state | Any code can create invalid state | Use methods with business meaning |
| Entity holds `HttpServletRequest`, `Model`, or HTTP status | Domain depends on protocol | Keep protocol data in adapters |
| Model calls templates directly or sends responses | Mixes domain with presentation | Use a presenter/Controller |
| Entity manages persistence while containing too much orchestration | Aggregate boundaries become unclear | Move multi-object orchestration to an application service |
| Model calls other repositories itself to complete a workflow | Transactions and dependencies become hidden | Consider a domain service/application service |

Not every rule has to live inside a single entity. Rules spanning multiple aggregates or application policies may belong in a domain service or application service. The review needs to verify that rules live where sufficient context exists and are enforced across all call paths.

## 7. Reviewing Repository and Application Service boundaries

A repository is a data access abstraction. It can load aggregates, save aggregates, or return projections for queries. A repository should not know about HTML, redirects, JSON schemas, or user permission decisions.

An application service represents a use case and typically:

1. Receives a command/query.
2. Obtains the authenticated actor or context.
3. Checks authorization against the resource/action.
4. Loads the aggregate via the repository.
5. Invokes domain behavior.
6. Saves changes or returns query data.
7. Manages transactions at the required boundary.

A use case for updating book details:

The use case command can be defined as follows:

```java
public record UpdateBookCommand(
    UUID bookId,
    String title,
    String author,
    String category,
    int publishedYear
) {}
```

```java
@Service
@RequiredArgsConstructor
public class UpdateBookService implements UpdateBookUseCase {
    private final BookRepository books;
    private final CurrentActor currentActor;
    private final BookPermissionPolicy permissions;

    @Override
    @Transactional
    public void execute(UpdateBookCommand command) {
        Actor actor = currentActor.get();
        Book book = books.findByIdAndArchivedFalse(command.bookId())
            .orElseThrow(BookNotFoundException::new);

        permissions.ensureCanEdit(actor, book);
        book.reviseDetails(
            command.title(),
            command.author(),
            command.category(),
            command.publishedYear()
        );
    }
}
```

This is an illustrative example. If `Book` is managed by a JPA persistence context, dirty checking can save changes automatically upon transaction commit; repository `save` can be called explicitly if the abstraction or implementation requires it. A review should inspect actual transaction and persistence lifecycle behavior rather than mechanically demanding a `save` call.

The update and stock-increase examples below rely on JPA dirty checking within a transaction. If the repository does not return a managed entity or the persistence adapter does not use JPA, the application service must call an explicit save operation according to the repository contract.

### Reviewing dependency direction and cohesion

Check both dependency direction and cohesion:

- Does the View depend directly on repositories or domain entities unnecessarily?
- Does the domain import Spring MVC, servlet, template engine, or HTTP types?
- Does the application service depend on UI abstractions, or only on commands/queries, policies, and ports?
- Does the persistence adapter implement the repository port defined by the application when dependency inversion is needed?
- Does a class have multiple independent reasons to change—for instance, changing when routes change, when stock rules change, and when the database schema changes?
- Does an HTML change force changes to the domain model? Does a stock rule change force changes to a template?

Not every dependency from application to Spring Data is a blocker in a small Spring MVC application. Record it as an architectural choice and evaluate it based on persistence replacement needs, testing, number of adapters, and desired framework independence.

### Questions when reviewing a Repository

- Do method names clearly express data needs?
- Do queries filter by tenant/owner where required?
- Do list queries use pagination and projections instead of loading entire entities?
- Does the repository return clear `Optional`/results instead of ambiguous `null`?
- Are there unique/check constraints protecting invariants in the database?
- Does the repository avoid sending emails, checking permissions, or orchestrating use cases?
- Are there integration tests for queries and database-dependent behavior?

### Questions when reviewing an Application Service

- Does one service have a clear goal/use case?
- Does it depend directly on `Model`, `HttpServletRequest`, or a template engine?
- Does the transaction cover operations that must be atomic?
- Is authorization checked on the server and tied to the specific resource?
- Are there retries or side effects that require idempotency/outbox?
- Can the service be unit tested with fake dependencies without starting a web server?

## 8. Tracing the request flow end-to-end

Do not review individual files in isolation and draw conclusions. Pick a user journey and trace every step.

Example "add book" journey:

1. Manager opens the create-book page via GET.
2. Controller returns an empty form and View renders it.
3. User enters ISBN, title, author, and copy count, then submits POST.
4. Spring binds the data into `CreateBookForm`.
5. Controller checks binding/validation errors.
6. Controller converts the form into `CreateBookCommand`.
7. `CreateBookUseCase` verifies permissions, normalizes the ISBN, and checks for conflicts.
8. Domain creates a valid `Book`.
9. Repository saves the book inside a transaction.
10. Controller redirects to the detail page.
11. Query service fetches `BookDetailsView` and View renders the result.

For each step, note:

- What data crosses the boundary?
- Who owns the decision?
- Where are permissions or invariants checked?
- What queries or side effects occur?
- If the step fails, who converts the error into a response?
- What tests prove the behavior?

If you cannot clearly identify which layer owns a decision, that is a signal to investigate further.

## 9. Reviewing security and access control

Proper layering supports security, but does not make an application secure automatically. Check:

### Authentication and actor

- Identity is taken from a verified security context/credential.
- Never trust `userId`, `role`, or `tenantId` in the body/query as proof of identity.
- Background tasks have a clear service identity.
- Do not rely on a thread-local security context in async flows unless context is propagated safely.

### Authorization

- Controllers/security filters protect endpoints at the boundary.
- Application/domain policies check permissions on resources and actions.
- Queries scope data by tenant/owner.
- Hiding buttons in the View is solely for UX, not a replacement for server checks.
- 403/404 errors are chosen according to the resource-existence disclosure policy.

### Input and output

- Request DTOs have appropriate validation.
- The domain still protects invariants regardless of which adapter delivers the request.
- Templates escape output by default; untrusted data is never inserted into raw HTML/JavaScript.
- Responses do not leak internal entities, credentials, stack traces, or sensitive fields.
- Forms using cookies/sessions have CSRF protection.

## 10. Reviewing transactions, concurrency, and side effects

An action can modify multiple records. Identify the transaction boundary at the application service and verify all operations that must succeed together.

For example, creating a stock receipt might need to:

- Create the receipt.
- Create the receipt line items.
- Update book quantities.
- Write an audit/event record.

If database operations must be consistent, they need the same transaction or an equivalent consistency design. Do not let a Controller call separate repositories with separate transactions without handling partial failure.

Points to review:

- Optimistic locking/versioning when multiple users edit the same book concurrently.
- Atomic updates or locks when modifying contended quantities.
- Unique constraints for ISBN and receipt codes.
- Rollback when part of a use case fails.
- Idempotency when clients retry create or stock-intake operations.
- Outbox/deduplication if publishing messages or calling external services.
- Never hold transactions open during long network calls or while waiting for user input.

## 11. Reviewing performance and observability

A well-layered design makes queries and costs visible. During review, check:

- Does the template accidentally trigger lazy loading?
- Do list views suffer from N+1 queries?
- Do queries return more fields than the View needs?
- Is pagination applied in the database or after loading all data?
- Do filters/sorts use allowlists and appropriate indexes?
- Are query counts, response times, and logs sufficient to investigate failures?
- Does a correlation/request ID link requests across application and persistence logs?

Do not optimize based on guesswork. Inspect actual SQL, execution plans, query counts, and realistic data sizes. Also avoid adding caching before defining access permissions, data freshness, and invalidation strategies.

## 12. Assessing testability

A review should look for evidence that each responsibility can be tested at the appropriate level:

| Layer | Appropriate testing | Expected evidence |
|---|---|---|
| Domain Model | Unit test | Invariants, state transitions, and domain errors |
| Application service | Unit test | Orchestration, policies, transaction intent, and outcomes |
| Repository | Integration test | Mapping, queries, constraints, locks, and paging |
| Controller | MVC slice test/MockMvc | Binding, validation, status, redirects, and model |
| View | Template/component test | Correct rendering with a ViewModel, no database needed |
| End-to-end | Browser/API test | User journeys and real integration |

There is no need for an end-to-end test for every domain branch. Put tests at the cheapest layer that can prove the behavior; use integration tests for ORM/database behavior and adapter tests for HTTP contracts.

A sign of poor design is needing to start Spring MVC, spin up a database, and render templates just to test a stock rule. Either a domain rule is placed at the wrong boundary or dependencies are too tightly coupled.

## 13. Finding severity scale

To make reviews actionable, classify findings by impact and exploitability:

| Level | Meaning | Example |
|---|---|---|
| Critical | Can cause severe data exposure, unauthorized modification, or widespread data corruption | View/Controller skips tenant check, letting users edit others' data |
| High | Likely business or data bug in a primary flow | Two requests can create duplicate ISBNs due to missing unique constraint |
| Medium | Increases coupling, harms testability, or poses significant performance risk | Template accesses lazy relation causing N+1 |
| Low | Localized issue affecting maintainability or clarity | Unclear Controller naming or minor mapper duplication |
| Suggestion | Optional improvement, not a blocking defect | Could split query DTO as field count grows |

Severity must be based on impact and context. A 100-line Controller is not necessarily a bug; a 20-line Controller can still introduce a vulnerability if it trusts a client-sent `ownerId`. Do not judge solely by line count or class count.

## 14. How to write a high-quality review finding

A useful finding should have four parts:

1. **Location:** specific file, method, or flow.
2. **Issue:** which responsibility is misplaced or lacks protection.
3. **Impact:** potential consequences for data, security, performance, or modifiability.
4. **Recommendation:** concrete enough change for the team to know the next step.

Example finding:

```text
[High] Creating a book can save duplicate ISBNs under concurrent requests

Location: CreateBookService.execute()

Issue:
The service only calls existsByIsbn() before inserting. Two transactions
can both receive false before either transaction writes data.

Impact:
Two books can share the same ISBN if the database lacks a unique constraint.

Recommendation:
Normalize the ISBN before writing, add a unique constraint on the ISBN column,
catch the specific constraint error, and map it to a duplicate ISBN error. Add
an integration test with two concurrent transactions.
```

Example View finding:

```text
[Medium] Template queries authors while rendering the list

Location: books/list.html

Issue:
The template receives the Book entity and reads book.author.name; the author
relation is lazy, so it can issue one query per row.

Impact:
The list page slows down as book count grows and query count becomes unpredictable.

Recommendation:
Create a projection containing title, authorName, and availableCopies; have the
query service return BookListItem and pass it to the template.
```

Avoid vague comments like "Controller is too big" or "not proper MVC." Stating the behavior and consequence helps the author pinpoint exactly what needs to change.

## 15. Example review of a flawed design

Suppose a Controller is written as follows:

```java
@Controller
@RequiredArgsConstructor
public class BookController {
    private final BookRepository books;

    @PostMapping("/books/{id}/stock")
    public String increaseStock(
            @PathVariable UUID id,
            @RequestParam int quantity) {

        Book book = books.findById(id).orElseThrow();
        if (book.isArchived()) {
            throw new IllegalStateException("Archived");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        book.setTotalCopies(book.getTotalCopies() + quantity);
        book.setAvailableCopies(book.getAvailableCopies() + quantity);
        books.save(book);
        return "redirect:/books/" + id;
    }
}
```

Review comments:

- The Controller accesses the repository directly and orchestrates data mutation itself.
- Archived and quantity rules are placed in the Controller and can be bypassed by another adapter.
- Public setters allow other classes to create invalid state.
- There is no visible authorization check for the actor performing the action.
- There is no clear transaction boundary at an application use case.
- There is no evidence of handling concurrent updates.
- Technical errors and business errors are not separated.

A clearer organization:

```java
public record IncreaseBookStockCommand(UUID bookId, int quantity) {}

public interface IncreaseBookStockUseCase {
    void execute(IncreaseBookStockCommand command);
}

@Service
@RequiredArgsConstructor
public class IncreaseBookStockService
        implements IncreaseBookStockUseCase {

    private final BookRepository books;
    private final CurrentActor currentActor;
    private final BookPermissionPolicy permissions;

    @Override
    @Transactional
    public void execute(IncreaseBookStockCommand command) {
        Actor actor = currentActor.get();
        Book book = books.findByIdAndArchivedFalse(command.bookId())
            .orElseThrow(BookNotFoundException::new);

        permissions.ensureCanAdjustStock(actor, book);
        book.increaseStock(command.quantity());
    }
}

@Controller
@RequiredArgsConstructor
public class BookStockController {
    private final IncreaseBookStockUseCase increaseStock;

    @PostMapping("/books/{id}/stock/increase")
    public String increase(
            @PathVariable UUID id,
            @RequestParam int quantity) {
        increaseStock.execute(new IncreaseBookStockCommand(id, quantity));
        return "redirect:/books/" + id;
    }
}
```

In this example, `Book.increaseStock` protects invariants; the use case checks permissions, loads the aggregate, and runs inside a transaction; the Controller turns the request into a command. If the entity is managed, JPA dirty checking can write changes on commit. The repository still needs appropriate versioning/locking if concurrent updates occur.

## 16. Design review workflow

You can use the following workflow for a feature or pull request:

1. **Define the scope.** Pick the journey or use case to review, such as adding, editing, or searching books.
2. **Read the flow before individual classes.** Trace from the route to the View, application service, domain, and repository.
3. **Record the owner of each decision.** Formatting in View, protocol in Controller, rules in Model, orchestration in application service, persistence in repository.
4. **Check dependencies.** Look for direct cross-layer calls and framework dependencies entering the domain.
5. **Check risks.** Authorization, validation, transactions, concurrency, side effects, and N+1.
6. **Inspect tests and runtime evidence.** Identify where behavior is verified; inspect queries/logs/metrics if performance issues exist.
7. **Classify findings.** Critical/High/Medium/Low/Suggestion based on impact.
8. **Propose small incremental changes.** Fix data/security bugs first, then reduce coupling and improve structure.
9. **Verify after fixes.** Check relevant tests and confirm what evidence resolved each finding.

A review can conclude "no changes needed" if boundaries are already sound. Do not refactor merely to increase pattern count.

## 17. Checklist template for review sessions

### Controller

- [ ] Are route and HTTP method appropriate for the action?
- [ ] Are request DTOs/forms separated from persistence entities?
- [ ] Is structural validation performed at the boundary with clear error feedback?
- [ ] Does the Controller call use cases/queries instead of orchestrating repositories itself?
- [ ] Does it avoid containing domain rules or business calculations?
- [ ] Does authorization avoid relying solely on hiding buttons in the View?
- [ ] Do responses, redirects, and statuses match the contract?

### View

- [ ] Does it only render prepared data?
- [ ] Does it avoid calling repositories/ORM or accessing lazy relations?
- [ ] Does it avoid mutating data during render or via GET?
- [ ] Does it avoid containing pricing, stock, state, or permission rules?
- [ ] Is output escaped and free of sensitive fields?
- [ ] Do data-mutating forms have CSRF protection where required?

### Model and application

- [ ] Does the domain protect invariants through clearly named behavior?
- [ ] Is it free of dependencies on HTTP, templates, or web frameworks?
- [ ] Does the use case have a clear goal and command/query contract?
- [ ] Does authorization verify actor, resource, and action?
- [ ] Do transactions cover operations requiring atomicity?
- [ ] Are concurrency and idempotency handled per business requirements?

### Repository and data

- [ ] Is the repository responsible solely for persistence?
- [ ] Do queries filter properly by tenant/owner and use projections where appropriate?
- [ ] Are pagination, indexes, and N+1 avoidance in place?
- [ ] Do constraints/versions protect invariants in the database?
- [ ] Do integration tests verify ORM/database behavior?

### Testing and operations

- [ ] Do domain/application layers have appropriate unit tests?
- [ ] Does the Controller have tests for binding, validation, and responses?
- [ ] Can the View/component render using a sample ViewModel?
- [ ] Do security tests verify unauthorized access is rejected?
- [ ] Are logs/correlation IDs and metrics sufficient for investigation?

## 18. Template for recording review outcomes

A short record after a review session can use this structure:

```text
Scope:
- Use case:
- Related routes/Views:
- Related services/models/repositories:

Summary:
- Critical:
- High:
- Medium:
- Low:
- Suggestions:

What is working well:
- ...

Items required before merge:
- ...

Post-fix verification evidence:
- Tests:
- Observations/logs/queries:
- Reviewer sign-off:
```

Also record what is working well so the team knows which boundaries to preserve. For non-blocking findings, specify the conditions or timeline for follow-up so the review does not become an unordered list of opinions.

## 19. Common mistakes when reviewing MVC

| Mistake | Why it is unhelpful | Better review approach |
|---|---|---|
| Demanding every Controller be only a few lines | Line count does not reflect responsibility | Inspect business decisions and dependencies |
| Requiring an interface for every single class | Creates unnecessary abstraction | Split when there is a clear boundary or testing/replacement benefit |
| Treating every JPA entity as a good domain model | Persistence annotations do not protect invariants | Inspect behavior and state invariants |
| Treating hidden buttons as authorization | Requests can be sent directly | Inspect server-side policies |
| Reviewing only package names | Misses actual data flow | Trace a use case from request to database |
| Demanding only more unit tests | Mocks do not prove constraints or real queries | Add integration tests where needed |
| Refactoring everything at once | Hard to control risk and regressions | Split by use case, preserving tests and behavior |
| Turning personal preference into a blocker | Degrades discussion quality | Tie severity to impact and evidence |

## 20. Design decision checklist

Before approving a design or pull request, ask yourself:

1. If switching from HTML templates to a JSON API, would business rules have to be rewritten?
2. If a batch job needs to adjust stock, can it call the same use case without faking an HTTP request?
3. If a user sends a direct request bypassing the View, does the server still protect permissions and invariants?
4. If the database returns an error or two requests race, are transactions and errors handled clearly?
5. If you need to test a domain rule, can you test it without starting Spring MVC and the template engine?
6. If the list page grows from 20 to 2,000 books, do queries remain controlled?
7. If a presentation field changes, does it force editing an entity or schema when data meaning has not changed?

The answers do not necessarily require a complex multi-tier architecture. They help expose hidden coupling and identify where behavior needs protection.

## Conclusion

Reviewing the responsibilities of Model, View, and Controller means inspecting the path of data and decision-making authority in an application. The View presents data and collects interactions; the Controller handles protocol concerns and invokes use cases; the application service orchestrates actions; the Model protects rules and state; and the repository manages data access. A quality design review traces real use cases, inspects security, transactions, concurrency, performance, and testability, and records findings with specific locations, impacts, and fixes. The goal is to keep boundaries clear enough that an MVC application can evolve without leaking responsibilities across the entire system.
