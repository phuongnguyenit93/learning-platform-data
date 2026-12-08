# Reviewing State, Lifecycle, and Concurrency Safety

An MVC design can separate Model, View, and Controller fairly cleanly and still suffer bugs when multiple requests execute concurrently, a user leaves a form open for a long time, or a background task keeps running after the browser leaves the page. Such bugs usually live not in the class diagram, but in how the application owns state, manages object lifecycles, and synchronizes changes.

When reviewing an MVC feature, answer four questions: **who owns the state, how long does it live, who is permitted to change it, and what happens when multiple actors modify it at once?** Business state can live for years in a database; a form object only needs to live for one request; a session can span multiple requests; a Spring Controller is a singleton shared across threads by default. Treating all kinds of state alike leads to cross-user data leaks, lost updates, race conditions, and hard-to-reproduce defects.

This lesson provides an approach to reviewing state and lifecycles in web MVC applications, focusing on Spring MVC, Java, and common persistence patterns. The principles apply to other MVC frameworks as well: identify state ownership, bound lifecycles, protect invariants, and pick concurrency mechanisms matching the domain.

## Four axes to review

| Review axis | Key question | Risk if unclear |
|---|---|---|
| State ownership | Who is the source of truth and who can modify it? | Conflicting copies, client deciding trusted data |
| Lifecycle | Does state live per request, session, process, or long-term? | Data leakage, retaining objects too long, using expired objects |
| State transitions | Which actions are valid and which conditions must hold? | Impossible states, setters bypassing domain rules |
| Concurrency | If two requests read/write concurrently, what must happen? | Lost updates, duplicate processing, overwrites, or repeated side effects |

Concurrency cannot be reviewed simply by searching for `synchronized`. Many race conditions happen in the database, across multiple application instances, or between independent HTTP requests. Likewise, wrapping code in a transaction does not automatically protect in-memory state or external services.

## Mapping state categories

Before reading code, classify the feature's data. A book management screen may involve these kinds of state:

| State category | Example | Appropriate owner | Typical lifecycle |
|---|---|---|---|
| Persistent business state | Title, ISBN, publication status, book version | Domain Model and database | Across multiple requests and restarts |
| Request state | `BookForm`, `BindingResult`, `Model` | Web adapter/Spring MVC | Single request execution |
| Session state | Login context, intentional multi-page wizard step | Security/session workflow | Multiple requests within a session |
| Flash state | "Book saved" notice after redirect | Flash scope | Typically only the next request |
| Client-side UI state | Open modal, active tab, unsaved input | Browser/component | Page or component lifecycle |
| Derived/cached state | Recent books list, cached search results | Cache/query layer | By TTL or invalidation policy |
| Execution state | Trace context, deadline, cancellation, transaction | Runtime/framework | Per request, transaction, or task |

A value can be copied across multiple layers, but you must identify the source of truth. For instance, the browser may display a book's `AVAILABLE` status, while the database/domain is the source of truth. When the user clicks "Withdraw," the server must read current state and validate the transition; never trust hidden field values or JavaScript state.

### Do not confuse input data with confirmed state

`BookForm` is user-proposed data. It is not yet a valid `Book`. The form may contain an unnormalized ISBN, a nonexistent category ID, or stale data. Only after the server validates, applies rules, and persists successfully can the application treat the change as accepted business state.

Do not use a single object simultaneously as request DTO, JPA entity, domain aggregate, and View Model. Differing lifecycles and write permissions make reusing one object prone to mass assignment or leaking internal state.

## Inspecting request lifecycle in Spring MVC

A synchronous request traverses the main components as follows:

```mermaid
sequenceDiagram
    actor Browser
    participant Filter as Servlet Filters / Security
    participant DS as DispatcherServlet
    participant Controller
    participant Service as Application Service
    participant Repo as Repository
    participant DB as Database
    participant View as View Renderer

    Browser->>Filter: HTTP request
    Filter->>DS: Request passes filter chain
    DS->>Controller: Create/bind params and invoke handler
    Controller->>Service: Command or Query
    Service->>Repo: Read/write data
    Repo->>DB: SQL / ORM
    DB-->>Repo: Result
    Repo-->>Service: Entity / Projection
    Service-->>Controller: Result / DTO
    Controller-->>DS: View name or response body
    DS->>View: Render if server-side View
    View-->>Browser: HTTP response
```

Objects such as `Model`, `BindingResult`, request attributes, and form objects belong to a single request. Spring creates them during request processing; they are not meant for storing long-lived business state. After the response finishes, do not retain references to the request, response, or form object inside a singleton service for use in later requests.

### Controllers are singletons by default

Spring beans default to singleton scope in the ApplicationContext. A `@Controller` is typically created once and handles multiple concurrent requests on different threads. Therefore, Controllers should hold immutable dependencies such as services, mappers, or query handlers; they must not hold user-specific data in mutable fields.

Dangerous design:

```java
@Controller
public class BookController {
    private BookForm currentForm;
    private Long currentUserId;

    @PostMapping("/books")
    public String create(@ModelAttribute BookForm form) {
        currentForm = form;
        // Another user's request can overwrite the field mid-processing.
        return "books/form";
    }
}
```

Two concurrent requests can overwrite each other's `currentForm` or `currentUserId`. One user's data can leak into another's execution. This is both a concurrency bug and a potential information disclosure vulnerability.

Safer design:

```java
@Controller
@RequestMapping("/books")
public class BookController {
    private final CreateBookUseCase createBook;

    public BookController(CreateBookUseCase createBook) {
        this.createBook = createBook;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("bookForm") BookForm form,
            BindingResult errors,
            @AuthenticationPrincipal AppPrincipal principal) {
        if (errors.hasErrors()) {
            return "books/form";
        }

        createBook.handle(toCommand(form, principal.userId()));
        return "redirect:/books";
    }
}
```

`form`, `errors`, and `principal` belong to the current invocation; dependencies stored in fields are shared collaborators with thread-safe contracts. `CreateBookUseCase` itself and its dependencies must also be reviewed for thread safety.

This Controller snippet only illustrates avoiding request data in fields. In a real form, the validation-error branch still needs to reload category lists or reference data needed by the View before returning the template.

### Singleton services must also be stateless

Spring services are also singletons by default. Do not store the current actor, active entity, request DTO, or temporary results in service fields. Use local variables and pass data through parameters.

```java
@Service
public class CreateBookService {
    private final BookRepository books;

    public CreateBookService(BookRepository books) {
        this.books = books;
    }

    public BookId handle(CreateBookCommand command) {
        // Local variable scoped to the current invocation.
        Book book = Book.create(command.title(), command.isbn());
        return books.save(book).id();
    }
}
```

A stateless service can still use caches or stateful collaborators if they are designed thread-safely with clear consistency policies. "No mutable fields" is an easy review rule, though not the sole condition of thread safety.

## Reviewing bean scopes and session state

Spring provides scopes such as singleton, prototype, request, and session in web applications. Scopes alter object lifetimes, but do not automatically guarantee thread safety or valid data.

| Scope | Lifecycle | Appropriate use | Caution |
|---|---|---|---|
| Singleton | One instance in ApplicationContext | Stateless Controllers, services, repositories, immutable mappers | Do not store per-request/per-user state in fields |
| Prototype | New instance each time the container resolves the bean | Objects needing per-creation initialization with clear lifecycle | Injecting directly into a singleton yields only one instance at singleton creation; caller manages subsequent lifecycle |
| Request | One instance per HTTP request | Contexts/holders meaningful only within a request | Do not pass this object to background tasks after the request ends |
| Session | One instance per HTTP session | Multi-step wizards or intentional short-lived UI state | Sessions can live long, consume memory, and receive concurrent requests |
| Application | Bound to ServletContext | Shared app-wide data with clear lifecycle | Like singletons, mutable state requires synchronization and rarely fits domain state |

### Using `@SessionAttributes` intentionally

`@SessionAttributes` can preserve certain model attributes across requests within a Controller workflow, such as a multi-step record creation wizard. When finished or canceled, call `SessionStatus.setComplete()` to end the workflow and clear managed attributes.

Do not use `@SessionAttributes` to cache every form "to avoid querying again." Users can open multiple tabs, submit in parallel, or navigate back to an earlier step. Session attributes can get overwritten or become stale. Keep only small, non-sensitive data with a well-defined lifecycle.

### Sessions are not concurrency-safe storage

A session can receive multiple requests almost simultaneously: two tabs submitting forms, parallel AJAX calls, or a user double-clicking a button. If the session holds a mutable `ArrayList` or a non-thread-safe workflow object, two requests can mutate it concurrently.

Do not assume the servlet container serializes all same-session requests in a way that protects application logic. If session state must be updated, use immutable/copy-on-write structures or scope-appropriate synchronization; better yet, store business state in the database and keep only minimal identity/context in the session.

### Flash attributes vs. request attributes

Flash attributes fit short notices after a redirect, such as "Book saved." They are unsuitable for storing large aggregates or sensitive data across steps. Request attributes are meaningful only within the current request. Do not confuse these two with session workflows or database state.

## Modeling state and valid transitions

State review must examine not only current fields, but also allowed transitions. For example, a library book might have states `DRAFT`, `AVAILABLE`, `WITHDRAWN`, and `ARCHIVED`.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> AVAILABLE: publish
    DRAFT --> ARCHIVED: discard
    AVAILABLE --> WITHDRAWN: withdraw
    WITHDRAWN --> AVAILABLE: restore
    WITHDRAWN --> ARCHIVED: archive
    AVAILABLE --> ARCHIVED: archiveByPolicy
    ARCHIVED --> [*]
```

Not every pair of states can transition. For instance, an `ARCHIVED` book cannot return to `DRAFT` if the business does not support it. Transitions should be expressed as meaningful methods on the Domain Model rather than Controllers assigning state strings.

```java
public class Book {
    private BookStatus status;

    public void publish() {
        if (status != BookStatus.DRAFT) {
            throw new InvalidBookTransitionException(status, BookStatus.AVAILABLE);
        }
        status = BookStatus.AVAILABLE;
    }

    public void withdraw() {
        if (status != BookStatus.AVAILABLE) {
            throw new InvalidBookTransitionException(status, BookStatus.WITHDRAWN);
        }
        status = BookStatus.WITHDRAWN;
    }
}
```

This is a condensed example; real applications may need to check the actor, reason, timestamp, policy, and emit domain events. Domain methods enforce invariants regardless of whether the call comes from web, desktop, batch job, or message consumer.

### Signs of a weak state model

- State stored as arbitrary strings instead of enums/value objects;
- Public setters for every state;
- Controller manually assigning `status = "PUBLISHED"`;
- Multiple overlapping booleans like `published`, `withdrawn`, `archived` creating impossible combinations;
- Unclear which actions are allowed in each state;
- Changing one field requires updating several others without a single method protecting the invariant.

When states are mutually exclusive, an enum is usually clearer than multiple booleans. For complex workflows, consider a state machine or transition service with a tested transition table.

## Separating persistent state from presentation state

A book detail screen might display:

- Persistent data: title, ISBN, status, author;
- Presentation state: active tab, collapsed panel;
- Request state: validation error message or edit form;
- Derived state: whether the current user sees a "Withdraw" button.

Do not persist the active tab in the database if it is strictly a UI choice. Do not store `canWithdraw=true` as a business fact because permissions can change. This flag can be computed when building the View Model to show/hide buttons, while the use case must still verify permissions when the command executes.

| Question | Appropriate storage/check location |
|---|---|
| What status is the book currently in? | Database/Domain Model |
| Which tab does the user have open? | Browser state or URL if shareable |
| Does the current request have an ISBN error? | `BindingResult`/request model |
| Is the user allowed to withdraw the book? | Server-side authorization policy; View Model only reflects it for display |
| Is there a notice after redirecting? | Flash attribute |
| How long can list data be cached? | Query/cache policy with TTL and invalidation |

## Analyzing common race conditions

Race conditions occur when outcomes depend on the order or timing of interleaved operations. In web MVC, each request may run on its own thread; multiple application instances can also modify the same record simultaneously.

### Lost update: two librarians edit the same book

Suppose two librarians open a book titled "Java Programming" at `version=4`.

1. User A loads version 4 and edits the title to "Practical Java."
2. User B also loads version 4 and edits the author.
3. A saves first; the database increments version to 5.
4. B saves later using stale data and silently overwrites A's change if there is no version check.

This is a lost update. User B may have no idea someone else just updated the book.

### Optimistic locking with `@Version`

With JPA, a version field can be used:

```java
@Entity
public class BookEntity {
    @Id
    private Long id;

    @Version
    private long version;

    private String title;
    private String author;
}
```

On update, the ORM checks the current version. If the version in the database has changed since the entity was read, the update fails with an optimistic locking exception. Versions are usually incremented at flush/commit; thus exceptions can surface at transaction end, not necessarily on the `save()` line.

The Controller can accept the form's version to detect stale forms, but must never trust that version as authorization. The application service loads the record and compares `expectedVersion` with the current version before applying changes; afterward, `@Version`/database must still perform an atomic check to protect the window between read and write.

Example command:

```java
public record UpdateBookCommand(
        BookId bookId,
        long expectedVersion,
        UserId actorId,
        String title,
        String author) {
}
```

With JPA managed entities, checking `expectedVersion` only in Java before updating without a database version predicate still leaves a race window between check and write. Use `@Version`, a conditional update `where version = ?`, or an equivalent atomic mechanism.

On conflict, applications typically return a conflict page or HTTP 409, explaining that the record was modified by someone else and asking to reload/compare. Do not automatically overwrite again without safe merge rules.

### Pessimistic locking

Pessimistic locks fit when conflicts are very frequent, data regions require serialization, or short operations require exclusivity. For example, JPA can use `LockModeType.PESSIMISTIC_WRITE` in a repository query.

Drawbacks include lock contention, deadlocks, and reduced throughput. Always keep transactions short, acquire locks in a consistent order, and handle timeouts/deadlocks. Never hold row locks while waiting for a user to fill out a form or calling a network service.

### Choosing optimistic or pessimistic?

| Situation | Usually suitable mechanism | Reason |
|---|---|---|
| Many readers, rare concurrent edits | Optimistic locking | Low overhead when conflicts are rare |
| Many users updating one record in short bursts | Evaluate pessimistic lock or redesign flow | Serialization may reduce retry churn |
| Guaranteeing unique ISBN | Unique constraint/index | Database enforces invariant atomically |
| High-contention stock deduction/reservation | Atomic update, lock, or reservation workflow | Must prevent negative counts and overselling |
| Updating multiple external systems | Saga/outbox/idempotency | Database transactions do not span external services |

Do not pick a lock just because it feels "safer." Base the choice on conflict frequency, severity of consequences, resource hold duration, and retry feasibility.

## Protecting invariants with database constraints

Checking before writing in Java is insufficient to guarantee uniqueness or quantity bounds when multiple transactions run concurrently.

ISBN example:

```sql
CREATE UNIQUE INDEX uq_book_isbn_normalized
    ON books (isbn_normalized);
```

The application can call `existsByIsbn()` for early feedback, but the unique index is the final safeguard against concurrent requests. When a constraint is violated, the adapter should recognize the specific constraint and map it to a business error such as `DuplicateIsbnException`; do not turn every integrity error into an ISBN error.

For stock, reading quantity and subtracting in Java can cause overselling if two requests both read quantity 1. Use an atomic statement like `UPDATE inventory SET quantity = quantity - 1 WHERE id = ? AND quantity > 0` and check the affected row count, or use an appropriate lock/transaction.

### Which protection layers do invariants need?

| Invariant | Application protection | Database protection |
|---|---|---|
| Unique ISBN | Normalize and check before saving | Unique index on normalized value |
| Non-empty title | Domain/Bean Validation per contract | `NOT NULL`/CHECK if schema requires |
| Non-negative quantity | Domain method and use case | CHECK constraint or atomic update |
| Valid category relation | Use case checks active category | Foreign key; active status needs appropriate policy/query |
| Non-overwriting updates | Check version in use case | Optimistic version predicate or locking |
| Tenant isolation | Authorization policy and query scope | Optional RLS/composite keys depending on platform |

Database constraints do not replace business rules, and business rules do not replace atomic database protection. The two layers complement each other.

## Preventing duplicate submissions and idempotent handling

Users can double-click buttons, browsers can retry after timeouts, or proxies can resend requests. Post/Redirect/Get reduces POST resends from refreshing the result page, but does not guarantee an operation executes only once. Two POSTs can reach the server before the redirect occurs.

For repeatable create operations, decide the semantics:

- Should resending the same request return the prior result;
- Or should the second request be rejected because the resource already exists;
- Or is the action safely repeatable because it sets a final target state?

An idempotency key can identify a single submission intent. The server stores the key along with state/result scoped to user and use case; duplicate requests with the same key return the recorded outcome. Keys need a unique constraint so multiple instances do not process them concurrently as distinct intents.

Do not accept a client-sent UUID without binding it to user, endpoint, payload, and retention period. Define how to handle the same key with a different payload, expiration, in-flight requests, and error outcomes.

### Idempotency is not CSRF

CSRF protects requests using automatic credentials such as cookies from being triggered unexpectedly by other sites. Idempotency handles repeated delivery of the same business intent. A form with a CSRF token can still be double-clicked by a user; a request with an idempotency key still requires proper authorization and CSRF protection.

## Asynchronous tasks and post-request lifecycles

A request may enqueue work and return `202 Accepted`; a worker continues processing after the HTTP request ends. Never retain `HttpServletRequest`, `HttpServletResponse`, `BindingResult`, managed JPA entities, or request-scoped beans for arbitrary use in background threads.

Create an immutable command containing minimal required data, e.g., `GenerateBookReportCommand(reportId, actorId, tenantId)`. The worker opens its own transaction, loads fresh data, checks state, and executes the job. Context such as trace IDs can be propagated via metadata propagation mechanisms; do not store mutable security contexts in global fields.

### Task lifecycle

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT: transient error
    RETRY_WAIT --> QUEUED
    RUNNING --> FAILED: non-retryable error
    QUEUED --> CANCELLED
    ACCEPTED --> CANCELLED
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Job state must be stored where both workers and status APIs can read it if progress is shown across multiple instances. Status updates should be conditional so two workers do not claim the same job. Queue acknowledgements, retries, and job handlers must be idempotent because messages can be redelivered.

### Do not hold database transactions during external service calls

If a use case saves a book and then sends an email or calls a publishing service, avoid holding a database transaction open across network latency by default. A common design is the transactional outbox:

1. In one transaction, persist the business changes and an outbox event.
2. A worker reads the outbox and sends the event to the broker/provider.
3. Track delivery status, bounded retries, and idempotency.

Outbox prevents losing events between database commit and publishing, but does not provide exactly-once delivery to external systems. Consumers still need to handle duplicate messages safely.

## Reviewing caches and derived data

A cache is a copy that can go stale. When reviewing caches, know:

- Does the key include tenant/user/locale or permissions affecting results?
- How long is data cached?
- Which write operations invalidate keys?
- Do multiple instances share the cache?
- Is sensitive data cached in a shared space?
- Can stale data cause wrong business decisions or only slightly delayed UI updates?

Never cache user-authorized results under a key containing only `bookId`. Two users with different permissions could receive the same response. For sensitive data, apply appropriate private/no-store cache headers. UI caches are not the source of truth for command decisions.

### Cache invalidation after writes

After changing book status, related detail and list caches may need eviction or refresh. If synchronous invalidation across all instances is not possible, accept a bounded staleness window and do not use cached data to enforce critical invariants. Decisions like "is stock available?" must rely on atomic operations or data with appropriate consistency.

## Transactions and persistence context lifecycles

A JPA persistence context is typically bound to a transaction or EntityManager scope. Managed entities are dirty-checked and flushed at appropriate points. Once the transaction ends, entities become detached; accessing lazy relationships afterward can throw `LazyInitializationException` when no persistence context remains.

Reviews should ask:

- At which use case boundary does the transaction begin?
- Does the transaction span View rendering or HTTP calls?
- Are lazy relationships accessed from templates post-transaction?
- Are entities shared across threads?
- Are exceptions raised at flush/commit mapped properly?
- Can optimistic locks/constraints fail at commit time?

Do not use Open Session in View to mask arbitrary queries triggered inside templates. If a project enables OSIV, audit View queries and consider disabling it to force presentation data to be prepared in the application/query layer. Decisions must reflect actual application behavior and transaction management.

## Request-scoped and thread-bound context

Spring Security typically stores `SecurityContext` in a thread-bound mechanism during synchronous processing, and the filter chain clears it per lifecycle. For async tasks or custom executors, never assume context propagates automatically to other threads. Use framework-supported context propagation or pass actor/context explicitly in commands.

Similarly, MDC logging context and trace context may require propagation. If a thread pool reuses a thread without clearing context, logs from a subsequent request may carry the previous request's trace/user context. Never store the current user in a `ThreadLocal` without guaranteed cleanup.

For async Spring MVC (`Callable`, `DeferredResult`, `WebAsyncTask`), the HTTP request lifecycle can involve multiple dispatches. Do not measure or update state as though a synchronous handler finished the moment the method returns. Background tasks need dedicated cancellation, timeout, and error handling.

## Designing tests for state and concurrency

Standard unit tests check a sequential execution path. They are insufficient to prove the absence of lost updates or race conditions. Choose tests based on invariants and concurrency mechanisms.

| Test type | Target | Example |
|---|---|---|
| Domain unit test | Valid/invalid state transitions | Cannot publish an archived book |
| Service unit test | Orchestration and authorization | Unauthorized actor cannot withdraw a book |
| Controller test | Binding, form state, and HTTP response | Invalid form retains values and returns field errors |
| Repository integration test | Version, unique constraint, transaction | Two inserts with same ISBN allow only one to succeed |
| Concurrent integration test | Real race conditions across transactions | Two updates on same version: one succeeds, one conflicts |
| Async/job test | Retries, duplicate delivery, cancellation | Same message delivered twice causes no duplicate side effects |
| Cache test | Key scope and invalidation | Tenant A cannot read Tenant B's cache |

### Testing optimistic locking

An integration test can open two independent transactions:

1. Transaction A loads the book at version 4.
2. Transaction B loads the same book at version 4.
3. A modifies and commits; database increments version to 5.
4. B modifies and attempts to commit at version 4.
5. Verify B receives an optimistic locking conflict.

Tests must use independent transactions/persistence contexts for the two flows and a database supporting the implemented semantics. If the test runs inside a single overarching test transaction, it may fail to reproduce the race condition accurately.

### Testing concurrent unique constraints

Use two threads or two transactions concurrently inserting a normalized ISBN. Verify only one record exists and the other transaction's failure is mapped properly. Use a barrier/latch to synchronize both transactions past the pre-insert check; avoid tests relying on random `sleep()` calls.

### Testing singletons for state leaks

For singleton Controllers/services, you can run concurrent requests with distinct payloads and verify responses never mix users/forms. However, tests cannot exhaustively prove every interleaving; the primary defense is not storing mutable request state in shared fields.

### Testing state transitions

Write a transition table test covering every pair of state and action. Example:

| Current state | Action | Expected outcome |
|---|---|---|
| `DRAFT` | publish | `AVAILABLE` |
| `DRAFT` | withdraw | Rejected |
| `AVAILABLE` | withdraw | `WITHDRAWN` |
| `WITHDRAWN` | restore | `AVAILABLE` if policy permits |
| `ARCHIVED` | publish | Rejected |

Tests should also assert state after a failed operation to ensure objects are not partially mutated.

## Step-by-step design review workflow

When reviewing an MVC feature, follow this sequence:

1. **List all state:** document relevant fields, DTOs, session attributes, caches, entities, and job states.
2. **Identify the source of truth:** pinpoint where data is validated and durably stored.
3. **Assign ownership:** Controller/request, session, Domain Model, database, browser, or worker.
4. **Define lifecycles:** request, transaction, session, application process, or long-lived.
5. **Check state transitions:** enumerate valid actions, preconditions, and target states.
6. **Find shared mutable state:** singleton fields, static fields, session objects, cache values, and `ThreadLocal`.
7. **Enumerate interleavings:** two concurrent edits, retries, duplicate submits, job reruns, or stale caches.
8. **Choose protection mechanisms:** immutable data, transactions, optimistic/pessimistic locks, unique constraints, atomic updates, or idempotency.
9. **Check async lifecycles:** context propagation, cancellation, timeouts, retries, and separate transactions.
10. **Design tests:** domain transitions, concurrent transactions, security scope, duplicate delivery, and HTTP regressions.
11. **Evaluate observability:** can logs/metrics/traces reveal conflicts, retries, timeouts, and stale state?
12. **Document decisions:** note trade-offs, failure modes, and user behavior when conflicts happen.

## Sample review scenario: two librarians editing a book

A screen lets librarians change title and author. Review notes might record:

| Item | Finding | Recommendation |
|---|---|---|
| Form state | Form has `bookId`, title, author, and version | Keep form per-request; do not store in Controller fields |
| Source of truth | Book record in database | Reload book in use case before updating |
| Lifecycle | Users may keep form open for minutes | Do not hold transactions/row locks during input |
| State transition | Only edit metadata when book is not archived | Domain method/policy verifies current state |
| Concurrency | Two users can edit the same version | Use `@Version` and handle conflicts |
| HTTP response | Stale form can no longer update | Render conflict notice, allow reload/compare |
| Tests | Missing two-transaction test | Add concurrent integration test |

Desired update flow:

```mermaid
sequenceDiagram
    actor A as Librarian A
    actor B as Librarian B
    participant API as MVC Controller
    participant Service as UpdateBookUseCase
    participant DB as Database

    A->>API: GET /books/42/edit
    B->>API: GET /books/42/edit
    API-->>A: Form version 4
    API-->>B: Form version 4
    A->>API: POST update expectedVersion=4
    API->>Service: Update command
    Service->>DB: UPDATE ... WHERE id=42 AND version=4
    DB-->>Service: 1 row; version becomes 5
    Service-->>API: Success
    API-->>A: Redirect
    B->>API: POST update expectedVersion=4
    API->>Service: Update command
    Service->>DB: UPDATE ... WHERE id=42 AND version=4
    DB-->>Service: 0 rows / optimistic conflict
    Service-->>API: Conflict
    API-->>B: HTTP 409 or conflict form
```

The key is that the application never silently overwrites A's data with B's stale form. User B is notified and can reload, review differences, or reapply changes against the new version.

## Warning signs in code review

- Singleton Controller or service has mutable fields holding forms, users, entities, or request results.
- Static collections hold business state in the memory of a single application instance.
- Session holds large mutable objects or JPA entities.
- Public setters for domain state allow impossible combinations.
- Controller assigns status directly or enforces invariants itself.
- Updates lack version, lock, or lost-update rules even though multiple users can edit the same record.
- Uniqueness checked only in Java with no database constraint.
- Using `synchronized` inside one instance to guard data concurrently written to a database by multiple instances.
- Holding transactions/locks while waiting on user form input or external API calls.
- POST lacks duplicate-submission/idempotency policies despite unsafe-to-repeat side effects.
- Workers retain request/session objects after the request ends.
- ThreadLocal/security/MDC context lacks propagation or cleanup.
- Cache keys omit tenant/user when responses depend on permissions.
- Templates access lazy relationships causing unexpected queries.
- Concurrency tests use a single transaction or rely on `sleep()`.

A single sign does not always prove a defect, but warrants asking the author to explain ownership, lifecycle, and consistency guarantees. Reviews should describe the failure scenario and consequence rather than simply asking to add `synchronized` or an annotation.

## Design acceptance checklist

### State and lifecycle

- [ ] Every piece of state has an identified owner and source of truth.
- [ ] Request DTOs, View Models, Domain Entities, and persistence entities are not arbitrarily conflated.
- [ ] Singleton Controllers/services hold no mutable per-request or per-user state.
- [ ] Session state has a clear rationale, size bound, and expiration point.
- [ ] Flash attributes are used only for short-lived post-redirect data.
- [ ] Workers do not retain request-scoped objects after requests finish.

### Rules and state transitions

- [ ] Valid states are explicitly enumerated.
- [ ] Each action defines preconditions and target states.
- [ ] The Domain Model enforces invariants instead of letting Controllers assign arbitrary fields.
- [ ] Failed actions do not leave objects in partially mutated states.
- [ ] Authorization is verified on the server at command execution time.

### Concurrency and persistence

- [ ] Lost updates and duplicate submissions have been analyzed.
- [ ] Optimistic/pessimistic locking or atomic updates are chosen according to conflict patterns.
- [ ] Invariants such as uniqueness are backed by database constraints where needed.
- [ ] Transactions have short boundaries tied to use cases.
- [ ] Locks/transactions are never held while waiting on users or network services.
- [ ] Commit/constraint/optimistic-lock errors are properly mapped.

### Async, caching, and testing

- [ ] Commands dispatched to the background are immutable and minimal.
- [ ] Context propagation and cleanup are defined.
- [ ] Job retries/duplicate deliveries are handled idempotently.
- [ ] Cache keys and invalidation prevent cross-user/cross-tenant leaks.
- [ ] State transition tests and realistic transaction/concurrency tests exist.
- [ ] Security, duplicate-request, and async-lifecycle tests exist where flows use them.

## Self-assessment questions

1. Why should a Spring singleton Controller not store `BookForm` in a field?
2. How do request scope, session scope, and flash attributes differ in lifecycle?
3. Why can a single session receive concurrent requests?
4. How do you distinguish business state from UI state?
5. Why should state transitions be modeled with domain methods instead of public setters?
6. How does a lost update happen when two users edit the same record?
7. How does `@Version` protect updates and at what point can the error occur?
8. When is pessimistic locking more suitable than optimistic locking?
9. Why does checking ISBN before inserting not replace a unique constraint?
10. Which distinct problems do PRG, CSRF, and idempotency solve?
11. Why should request/session objects not be held by background workers?
12. What test is needed to prove two concurrent transactions updating the same version are handled properly?

A sound MVC design must keep state in the right place for the right duration. Singleton Controllers and services must stay stateless or use thread-safe collaborators; request and form state must not outlive their purpose; the Domain Model must protect state transitions; the database needs atomic mechanisms for invariants and concurrent updates; and background tasks need dedicated lifecycles, contexts, and idempotency. When these boundaries are properly reviewed, the application avoids cross-request data leaks, lost updates, and duplicate side effects, while maintaining clear behavior under concurrent interaction.
