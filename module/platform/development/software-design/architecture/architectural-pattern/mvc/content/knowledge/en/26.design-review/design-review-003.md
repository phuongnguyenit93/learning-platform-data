# Reviewing Data Contracts and Business Boundaries

An MVC design can work properly in happy paths and still harbor defects at the boundaries between HTTP, application services, domain models, and the database. A Controller might accept extra fields the client should not modify; a response might inadvertently expose internal properties; a business rule might be enforced only in the UI; or a transaction might commit before related updates are fully persisted.

A design review needs to check two things simultaneously:

1. **Data contracts:** What does the client send, what does the server accept, what does the server return, and what guarantees must remain stable?
2. **Business boundaries:** Which component has authority to decide an action is valid, which state may change, and which changes must remain consistent together?

These two questions are tightly linked. The HTTP contract is the communication surface; it must not become the place that decides business rules. The Controller transfers data across the boundary, the application service orchestrates the use case, the domain model protects invariants, and repositories and adapters perform persistence. A good review ensures each part has clear responsibilities, avoiding checking the same rule inconsistently across multiple places.

This lesson uses a book-borrowing registration example in a library management application. A user submits a request to borrow a book; the system verifies the borrower, checks book availability, creates a loan record, and returns the result. This example is concrete enough to examine DTOs, access control, domain invariants, transactions, concurrency, and response contracts.

## 1. Distinguishing data contracts from business boundaries

A data contract describes how two components exchange information. In an MVC application, there are multiple contracts:

- HTML forms send data to a Controller.
- REST requests send JSON to an API Controller.
- The Controller converts data into a command for a use case.
- The use case calls a repository or gateway through an interface.
- The use case returns an application result.
- A presenter transforms the result into a ViewModel or response DTO.
- A persistence adapter maps domain objects to storage structures.

Business boundaries define where an authoritative rule is enforced. Examples:

- A user cannot borrow a book if their account is suspended.
- A single copy of a book cannot be loaned to two people simultaneously.
- The due date must be after the borrow date and within policy limits.
- Active loans must not exceed the member's borrowing limit.
- A closed loan cannot be closed again.

| Review question | Data contract | Business boundary |
|---|---|---|
| Who decides? | API/adapter publishing schema and communication rules | Authoritative domain policy/use case |
| What data is involved? | Requests, responses, fields, types, nullability | Aggregate state, actor, resource, and conditions |
| Who is affected by changes? | Clients, forms, API consumers, integrations | Users, business operations, data, and dependent systems |
| Where to test? | Contract/MVC tests, serialization tests | Domain/application tests, integration tests |
| Common pitfalls | DTO leaks internal details or breaks schema compatibility | Skipped invariants, UI-only permission checks, or non-atomic updates |

Do not reuse one object for every contract just to reduce class count. Request DTOs, commands, domain entities, persistence entities, and response DTOs may share similar fields, yet have different lifecycles and ownership.

## 2. Mapping a request before reviewing

Before reading individual classes, pick a concrete use case and trace the path from request to persisted data and returned response.

~~~mermaid
flowchart TD
    A[HTTP Request] --> B[Controller: bind and validate structure]
    B --> C[Request DTO]
    C --> D[Map to Command]
    D --> E[Application Use Case]
    E --> F[Authorization and Business Policy]
    F --> G[Domain Model: enforce invariants]
    G --> H[Repository/Gateway Port]
    H --> I[Persistence Adapter and Database]
    I --> J[Application Result]
    J --> K[Presenter/Response Mapper]
    K --> L[Response DTO or ViewModel]
    L --> M[HTTP Response or View]
~~~

Review each step with these questions:

1. Which data comes from the client and which comes from trusted server context?
2. Are any fields bound that the client should not control?
3. Are structural validation and business rules clearly separated?
4. Does the use case accept framework-independent data types?
5. Are rules enforced where sufficient information and authority exist?
6. Which changes must sit within the same transaction?
7. Does the response expose only authorized, stable data?
8. Are there tests at each critical boundary?

Do not start a review by counting classes or demanding extra interfaces. First establish the data flow and decision authority.

## 3. Example contract for creating a loan

A loan creation API might receive:

~~~http
POST /api/loans
Content-Type: application/json
Authorization: Bearer <token>

{
  "bookId": 42,
  "dueDate": "2026-12-03"
}
~~~

The request contains only the data the user is allowed to propose: the book to borrow and the desired due date. The following fields should not be decided by the client:

- `memberId`: borrower identity taken from the authenticated principal.
- `status`: loan status decided by the use case/domain.
- `approvedBy`: approver taken from the workflow and server identity.
- `borrowedAt`: timestamp determined by the system clock.
- `fineAmount`: fine calculated from authoritative rules and data.

The response might be:

~~~http
HTTP/1.1 201 Created
Location: /api/loans/9001
Content-Type: application/json

{
  "id": 9001,
  "bookId": 42,
  "dueDate": "2026-12-03",
  "status": "ACTIVE"
}
~~~

This is an illustrative contract. In a real project, statuses, fields, types, and error codes must be determined from product requirements and active clients. Do not take this example as a default for every library.

### 3.1. Request DTO as the communication boundary

~~~java
public record CreateLoanRequest(
        @NotNull @Positive Long bookId,
        @NotNull LocalDate dueDate
) {
}
~~~

This DTO reflects the HTTP schema. It can use Bean Validation to check that `bookId` is positive and `dueDate` is present. However, annotations do not prove the due date falls within borrowing policy; that is a rule that must be checked in application/domain logic.

Do not add `memberId`, `status`, `borrowedAt`, or `fineAmount` to the request and hope the Controller ignores them. Omitting those fields from the DTO immediately clarifies the contract of what the client is permitted to send.

### 3.2. Controller converting request to command

~~~java
@RestController
@RequestMapping("/api/loans")
public class LoanController {
    private final CreateLoanUseCase createLoan;
    private final LoanResponseMapper responseMapper;

    public LoanController(
            CreateLoanUseCase createLoan,
            LoanResponseMapper responseMapper
    ) {
        this.createLoan = createLoan;
        this.responseMapper = responseMapper;
    }

    @PostMapping
    public ResponseEntity<LoanResponse> create(
            @Valid @RequestBody CreateLoanRequest request,
            @AuthenticationPrincipal CurrentUser currentUser
    ) {
        CreateLoanCommand command = new CreateLoanCommand(
                currentUser.memberId(),
                request.bookId(),
                request.dueDate()
        );

        CreateLoanResult result = createLoan.execute(command);
        LoanResponse response = responseMapper.toResponse(result);

        URI location = URI.create("/api/loans/" + result.loanId());
        return ResponseEntity.created(location).body(response);
    }
}
~~~

The Controller acts strictly as an adapter: it receives HTTP, reads the actor from the principal, converts to a command, calls the use case, and builds the response. It does not query entities directly and mutate loan state.

In an application using Spring Security, configure the principal to the proper `CurrentUser` type. If the endpoint uses cookies/sessions, apply CSRF protection per security configuration. Never trust a `memberId` sent in the body or query string to replace the authenticated identity.

## 4. Reviewing differences between Request, Command, Domain, and Response

A flow typically has distinct data types:

| Type | Owner | Purpose | Should it depend on Spring/HTTP? |
|---|---|---|---|
| `CreateLoanRequest` | Web/API adapter | Client-submitted schema | May use Bean Validation |
| `CreateLoanCommand` | Application layer | Request for use case execution | No |
| `Loan` | Domain | Loan state and rules | No |
| `LoanJpaEntity` | Persistence adapter | Database mapping | May use JPA |
| `CreateLoanResult` | Application layer | Use case result | No |
| `LoanResponse` | API adapter | Schema published to clients | May use serialization metadata |
| `LoanViewModel` | HTML adapter | Data for the screen | May contain localized labels |

Types may overlap in small applications, but a review must confirm that sharing does not expose fields, pull frameworks into the domain, or cause a UI change to break API contracts.

Example command:

~~~java
public record CreateLoanCommand(
        long memberId,
        long bookId,
        LocalDate dueDate
) {
}
~~~

A command expresses business intent. It does not contain `HttpServletRequest`, `BindingResult`, `Model`, `ResponseEntity`, or JPA entities.

Input port and use case result:

~~~java
public interface CreateLoanUseCase {
    CreateLoanResult execute(CreateLoanCommand command);
}

public record CreateLoanResult(
        long loanId,
        long bookId,
        LocalDate dueDate,
        LoanStatus status
) {
}
~~~

Response:

~~~java
public record LoanResponse(
        long id,
        long bookId,
        LocalDate dueDate,
        String status
) {
}
~~~

The response includes only approved public fields. Never serialize `LoanJpaEntity` directly because entities can contain lazy relations, audit fields, internal data, or circular references.

## 5. Reviewing validation at the right layer

Validation is not a single operation. Classify it by the question it answers:

| Kind | Example | Appropriate location |
|---|---|---|
| Binding/conversion | Valid JSON, `bookId` parses as a number | HTTP adapter/framework |
| Structural validation | `bookId` required and positive | Request DTO/Bean Validation |
| Use case validation | Does the member still have borrowing privileges? | Application service/policy |
| Domain invariant | Due date must be after borrow date; new loan starts ACTIVE | Domain model/value object |
| Persistence constraint | Cannot create two active loans for the same book copy | Database and persistence adapter |

### 5.1. Controller validation does not replace domain rules

`@NotNull` and `@Positive` protect request structure. However, the use case can be invoked from REST, HTML, message consumers, batch jobs, or tests. Therefore, business rules must be protected inside application/domain boundaries.

For example, do not check the due date only inside the Controller:

~~~java
if (request.dueDate().isAfter(LocalDate.now())) {
    // Allow
}
~~~

This snippet relies on the system clock, may be inconsistent across time zones, and does not check maximum loan duration policy. Bring the clock and policy into the use case/domain:

~~~java
public record LoanPeriod(LocalDate borrowedAt, LocalDate dueDate) {
    public LoanPeriod {
        if (borrowedAt == null || dueDate == null
                || !dueDate.isAfter(borrowedAt)) {
            throw new InvalidLoanPeriodException();
        }
    }
}
~~~

For borrowing dates, holidays, and maximum duration policies, a `LoanPolicy` can accept a `Clock` or business date as input. Tests can fix time deterministically without depending on the machine clock.

### 5.2. Checking binding errors before calling the use case

With Spring MVC, when using `BindingResult`, it must immediately follow the validated parameter:

~~~java
@PostMapping
public ResponseEntity<?> create(
        @Valid @RequestBody CreateLoanRequest request,
        BindingResult errors
) {
    if (errors.hasErrors()) {
        return ResponseEntity.badRequest().body(
                ApiValidationError.from(errors)
        );
    }

    // Call use case after request is valid
    ...
}
~~~

This sketches the handling boundary; with `@RequestBody`, many applications let `MethodArgumentNotValidException` be handled centrally via `@RestControllerAdvice`. Whichever approach is chosen, the review must confirm invalid requests do not enter the use case and error responses follow a stable schema.

## 6. Reviewing business boundaries and decision authority

A rule needs one primary owner. If a Controller checks active loan count, another service checks it differently, and the database saves without concurrency protection, the system can produce inconsistent results.

For the loan creation use case, review these conditions:

- The member exists and is active.
- The member is not suspended from borrowing.
- The book exists and the copy is available for circulation.
- The book copy is not already borrowed or reserved by someone else.
- The member has not exceeded their borrowing limit.
- The due date falls within policy range.
- The loan is created in a valid initial state.

A policy can coordinate rules spanning multiple objects:

~~~java
public class BorrowingPolicy {
    public void ensureCanBorrow(
            Member member,
            BookCopy copy,
            int activeLoanCount
    ) {
        if (!member.isActive()) {
            throw new MemberNotActiveException();
        }
        if (!member.canBorrow()) {
            throw new BorrowingNotAllowedException();
        }
        if (!copy.isAvailable()) {
            throw new BookCopyUnavailableException();
        }
        if (activeLoanCount >= member.borrowingLimit()) {
            throw new BorrowingLimitExceededException();
        }
    }
}
~~~

The policy example shows decisions do not live in the View. In a real system, some rules may belong to the `Member`, `BookCopy`, or `Loan` aggregate; the policy merely coordinates conditions across multiple objects. Avoid creating a central service that knows all data and contains every rule.

### 6.1. Aggregates and invariants

An aggregate is the consistency boundary a domain model protects during state changes. A review should ask:

- Which aggregate root is permitted to change state?
- Can child entities be modified directly from outside?
- Which invariants must hold after every command?
- Are transactions or locks needed to protect invariants under concurrent requests?

For example, `Loan` can protect state transitions:

~~~java
public class Loan {
    private LoanStatus status;
    private LocalDate borrowedAt;
    private LocalDate dueDate;

    public static Loan start(
            LocalDate borrowedAt,
            LocalDate dueDate
    ) {
        if (borrowedAt == null || dueDate == null
                || !dueDate.isAfter(borrowedAt)) {
            throw new InvalidLoanPeriodException();
        }
        Loan loan = new Loan();
        loan.borrowedAt = borrowedAt;
        loan.dueDate = dueDate;
        loan.status = LoanStatus.ACTIVE;
        return loan;
    }

    public void close(LocalDate returnedAt) {
        if (status != LoanStatus.ACTIVE) {
            throw new LoanCannotBeClosedException();
        }
        if (returnedAt == null || returnedAt.isBefore(borrowedAt)) {
            throw new InvalidReturnDateException();
        }
        status = LoanStatus.CLOSED;
    }
}
~~~

This snippet illustrates loan invariants. If book-copy availability must stay consistent simultaneously with loan creation, the use case needs to coordinate the related aggregates and an appropriate persistence transaction.

## 7. Reviewing authorization: who can do what to which resource?

Authentication establishes who the caller is; authorization decides whether that caller has permission to perform an action on a specific resource.

The review needs to distinguish:

- **Function-level authorization:** Is the user allowed to invoke the loan-creation feature?
- **Resource-level authorization:** Is the user allowed to view or modify a specific loan?
- **Tenant/organization scope:** Which library or organization does the data belong to?
- **Field-level authorization:** Is the user allowed to see internal information such as admin notes or fines?

Do not check only roles at the route level. Someone with the `LIBRARIAN` role may still be scoped by branch; a member may only view their own loans.

Example:

~~~java
public LoanDetails getLoanForMember(long memberId, long loanId) {
    Loan loan = loans.findById(loanId)
            .orElseThrow(LoanNotFoundException::new);

    if (!loan.belongsTo(memberId)) {
        throw new LoanNotAccessibleException();
    }

    return mapper.toDetails(loan);
}
~~~

Whether the policy returns 403 or 404 depends on the contract and requirements around hiding resource existence. What matters is checking on the server using the authenticated identity. Hiding links in the View is not a security mechanism.

### 7.1. Do not trust authorization data sent by clients

These fields require special scrutiny:

- `memberId`, `ownerId`, `tenantId`.
- `role`, `isAdmin`, `approved`.
- `status`, `createdBy`, `updatedBy`.
- `price`, `fineAmount`, `discount`.

If the client can send these fields and a mapper automatically binds them onto an entity, the application risks mass assignment. Use allowlist DTOs and assign authoritative values on the server.

## 8. Reviewing transactions and data consistency

A use case may need to update multiple pieces of data:

1. Mark the book copy as on loan.
2. Create the loan record.
3. Increment the member's active loan count or update the corresponding projection.
4. Write an audit/outbox event.

If changes in the same database must succeed or fail together, the transaction needs to encompass the proper unit of work. Do not let a Controller call separate repositories across separate transactions without a consistency design.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant U as CreateLoan Use Case
    participant DB as Database Transaction
    participant O as Outbox
    C->>U: CreateLoanCommand
    U->>DB: Begin transaction
    U->>DB: Lock/check book copy
    U->>DB: Check member limit
    U->>DB: Create Loan + update copy
    U->>O: Insert LoanCreated event
    U->>DB: Commit
    DB-->>U: Commit successful
    U-->>C: CreateLoanResult
    Note over O: Publisher sends event after commit
~~~

The outbox event is recorded inside the same transaction as the business changes; an external publisher reads and sends it after commit. This reduces the risk of the database committing while the event is lost due to a process crash before sending. Consumers still need idempotency because messages may be redelivered.

### 8.1. Do not execute non-rollbackable side effects before commit

If an email is sent or an external service is called before the database commits, the transaction may roll back after the email has already been sent. The recipient will see information about a loan that does not exist.

Options:

- Write to an outbox inside the transaction and send after commit.
- Use `AFTER_COMMIT` transaction events for simple in-application cases, keeping event durability in mind.
- Use a saga or compensating workflow when coordinating multiple services.
- Design idempotent commands so retries do not create duplicate loans.

Never keep a database transaction open while waiting for user input or a long network call.

## 9. Reviewing concurrency and idempotency

Two requests can arrive almost simultaneously:

1. Request A reads the book copy as AVAILABLE.
2. Request B also reads the same AVAILABLE state.
3. Both create a loan.
4. The system ends up with two ACTIVE loans for one copy.

Checking in Java before writing is not enough to prevent this case. A database or concurrency boundary mechanism is required:

- Pessimistic locking when reading the copy for update.
- Optimistic locking using a version field and retry/conflict handling.
- Conditional update succeeding only while current status is still AVAILABLE.
- Appropriate unique constraint preventing multiple active loans for the same copy, if the data model supports it.

Member borrowing limits can also suffer race conditions: two requests to borrow two different books simultaneously read an active loan count of 4 when the limit is 5, and both create loans. If this invariant must hold strictly, lock or conditionally update at the member scope, use appropriate isolation, or use a database-enforceable reservation/constraint model. Locking only individual book copies does not protect a member's overall borrowing limit.

Example optimistic lock with JPA:

~~~java
@Entity
public class BookCopyEntity {
    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private CopyStatus status;

    @Version
    private long version;
}
~~~

`@Version` detects concurrent updates when a transaction tries to write against a stale version. The application layer should translate optimistic locking failures into an appropriate conflict result, such as HTTP 409, and avoid infinite automatic retries.

An idempotency key can prevent a retried request after a timeout from creating duplicate loans. The key should be stored alongside the result or linked to the processed command within the appropriate actor scope. Do not use idempotency keys in place of authorization or inventory control.

## 10. Reviewing response and error contracts

The response is what the client relies upon. A review should check:

- Do status codes match the action and outcome?
- Are field meanings clear and data types stable?
- Are any internal fields or sensitive data exposed?
- Do null, omitted, and empty values have consistent semantics?
- Are error codes stable for client handling?
- Are debug details, SQL, stack traces, or internal data returned?

A structured error response:

~~~json
{
  "type": "https://api.example.test/problems/book-unavailable",
  "title": "Cannot create loan",
  "status": 409,
  "code": "BOOK_COPY_UNAVAILABLE",
  "detail": "The book copy is currently unavailable."
}
~~~

This follows the Problem Details pattern; URL, status, and code must match the real contract. Clients should rely on a stable `code` or `type`, not parse the `detail` sentence for control logic.

### 10.1. Mapping business errors in the adapter

The domain/application can throw exceptions with business meaning:

- `BookCopyUnavailableException`
- `BorrowingLimitExceededException`
- `MemberNotActiveException`
- `LoanNotAccessibleException`
- `ConcurrentLoanUpdateException`

The web adapter translates those exceptions into HTTP responses:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BookCopyUnavailableException.class)
    ProblemDetail handleUnavailable(BookCopyUnavailableException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.CONFLICT
        );
        problem.setTitle("Cannot create loan");
        problem.setDetail("The book copy is currently unavailable.");
        problem.setProperty("code", "BOOK_COPY_UNAVAILABLE");
        return problem;
    }

    @ExceptionHandler(BorrowingLimitExceededException.class)
    ProblemDetail handleLimit(BorrowingLimitExceededException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.UNPROCESSABLE_ENTITY
        );
        problem.setTitle("Borrowing limit exceeded");
        problem.setProperty("code", "BORROWING_LIMIT_EXCEEDED");
        return problem;
    }
}
~~~

Specific status codes are an API design decision. Choosing 409 for state conflicts and 422 for unprocessable business conditions is common; what matters is consistency, documentation, and tests. Do not return raw internal exception messages if they may contain sensitive data or implementation details.

## 11. Reviewing data contract compatibility and evolution

An API contract may be consumed independently by multiple clients. A seemingly minor change in a DTO can break older clients.

| Change | Compatibility risk | How to review |
|---|---|---|
| Add optional response field | Usually low risk, though strict-parser clients may fail | Check consumers and serializers |
| Remove or rename field | High | Versioning/deprecation and migration |
| Change numeric type to string | High | Keep schema or version contract |
| Add enum value | May break older clients unable to parse it | Define how clients handle unknown values |
| Replace null with omitted | Can change meaning | Define clear semantics |
| Change status code | Can break client handling branches | Contract tests and release notes |
| Tighten validation | May reject previously valid requests | Analyze active client payloads |
| Change timezone or date format | High if clients interpret differently | Standardize ISO-8601 and timezones |

### 11.1. Null, omitted, and empty

Three states can differ:

- Omitted field: client did not send it or server does not expose a value.
- Field with `null`: value is explicitly absent.
- Field with empty string or empty list: value exists but contains zero elements.

For PATCH, specify whether `null` clears a field or skips updating it. Do not leave this to implicit mapper behavior.

### 11.2. Dates, times, money, and enums

- Use `LocalDate` for calendar dates without time-of-day, such as dueDate.
- Use `Instant` or an offset-aware timestamp for absolute points in time.
- Specify the timezone when displaying to users.
- For money, keep amount and currency separate; never use floating-point types for monetary calculations.
- Use stable enum codes in APIs; avoid renaming internal enums if it unintentionally alters responses.

## 12. Reviewing mappings and mass assignment risks

Mappers convert data between contracts. A review must check explicit mappings, especially for sensitive or server-only fields.

Risky example:

~~~java
BeanUtils.copyProperties(request, loanEntity);
~~~

If the request object contains extra fields like `status`, `memberId`, or `fineAmount`, automatic copying can overwrite data the client is not allowed to control.

Explicit mapping:

~~~java
CreateLoanCommand toCommand(
        CreateLoanRequest request,
        CurrentUser user
) {
    return new CreateLoanCommand(
            user.memberId(),
            request.bookId(),
            request.dueDate()
    );
}
~~~

Review mappings on an allowlist basis:

- Which fields may the client send?
- Which fields come from the principal or tenant context?
- Which fields are computed by the domain?
- Which fields are generated by the database?
- Which fields may only be returned to specific roles?
- Which fields must be stripped from responses?

Never treat a mapper as harmless boilerplate. A faulty mapping can become an authorization bypass or break invariants.

## 13. Reviewing repositories and scoped queries

A repository does more than save and read data; it must enforce query scoping per the design.

For instance, querying a member's loan should constrain both loan ID and member ID:

~~~java
Optional<LoanEntity> findByIdAndMemberId(
        long loanId,
        long memberId
);
~~~

This lowers the risk of IDOR when an endpoint accepts resource IDs from the URL. In multi-tenant systems, tenant predicates must also be applied from trusted context.

Review further:

- Do any queries load all data and filter in Java?
- Are there N+1 queries when mappers or Views access lazy relations?
- Is there pagination/limits for large datasets?
- Are unique constraints or indexes backing invariants?
- Do projections expose internal fields?
- Does transaction isolation match concurrent updates?

Do not turn every business rule into a SQL condition. Repositories handle queries and persistence constraints; the domain/application layer remains where business meaning is expressed. Still, database constraints serve as the final safeguard for critical invariants under concurrent load.

## 14. Reviewing events and cross-module contracts

If a use case emits an event such as `LoanCreated`, that is also a data contract. Consumers may run in other services or deploy independently.

The event should carry what consumers need to process it, without necessarily copying the entire domain entity:

~~~java
public record LoanCreatedEvent(
        UUID eventId,
        long loanId,
        long memberId,
        long bookCopyId,
        Instant occurredAt,
        int schemaVersion
) {
}
~~~

Review the event contract:

- Does the event represent a fact that occurred or a command requesting an action?
- Which fields are required and which can be added later?
- Can consumers receive duplicate events?
- Is there an event ordering requirement?
- Does the schema have versioning or a compatibility policy?
- Does it contain unnecessary PII or sensitive data?
- How are retries and dead-letter queues handled?

Event names should describe what happened (`LoanCreated`) rather than imperatives (`CreateLoan`). Never publish mutable domain objects directly as message payloads.

## 15. Required test suite to protect contracts and boundaries

A review does not end with reading code. Check whether critical boundaries have tests proving them.

| Test type | What to verify |
|---|---|
| Request/contract test | Required fields, types, statuses, response schema |
| MVC slice test | Binding, validation, authentication, error mapping |
| Use case test | Actor, policy, command, result, and port interactions |
| Domain unit test | Invariants, state transitions, and calculations |
| Repository integration test | Query scope, unique constraints, optimistic locks |
| Transaction test | Rollback, commit, and outbox |
| Security test | Cannot read/modify resources outside scope |
| Concurrency test | Concurrent requests do not break invariants |
| Consumer contract test | Event schema and consumer behavior |

### 15.1. Testing that requests cannot spoof memberId

A test should verify identity comes from the principal:

~~~java
@Test
void createLoanUsesAuthenticatedMember() throws Exception {
    given(createLoan.execute(any()))
            .willReturn(new CreateLoanResult(
                    9001L, 42L, LocalDate.parse("2026-12-03"),
                    LoanStatus.ACTIVE
            ));

    mockMvc.perform(post("/api/loans")
                    .with(authentication(memberAuthentication(7L)))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {
                              "bookId": 42,
                              "dueDate": "2026-12-03",
                              "memberId": 999
                            }
                            """))
            .andExpect(status().isCreated());

    ArgumentCaptor<CreateLoanCommand> captor =
            ArgumentCaptor.forClass(CreateLoanCommand.class);
    verify(createLoan).execute(captor.capture());
    assertThat(captor.getValue().memberId()).isEqualTo(7L);
}
~~~

This example assumes the DTO lacks a `memberId` field; extra JSON fields are ignored or handled per deserializer configuration. If the API is configured to reject unknown properties, the test can expect 400 instead of proceeding. Under either policy, the client cannot choose the command's memberId.

### 15.2. Testing domain invariants

~~~java
@Test
void cannotCloseAlreadyClosedLoan() {
    Loan loan = anActiveLoan();
    loan.close(LocalDate.parse("2026-11-20"));

    assertThatThrownBy(
            () -> loan.close(LocalDate.parse("2026-11-21"))
    ).isInstanceOf(LoanCannotBeClosedException.class);
}
~~~

This test protects a domain rule without needing Spring MVC or a database.

### 15.3. Testing update conflicts

An integration test should create two concurrent transactions on the same book copy and verify only one operation succeeds. Test synchronization should use a barrier/latch or separate transactions to create a deterministic scenario; do not use `Thread.sleep()` hoping a race condition appears.

## 16. Single-session design review workflow

An effective review session can follow this order:

1. **Identify the use case:** user goal, actor, and resource.
2. **Read the input contract:** route, method, request schema, validation, and identity source.
3. **Read the mapping:** request DTO to command; check which fields are ignored or server-populated.
4. **Trace business rules:** policies, aggregates, invariants, and before/after states.
5. **Trace persistence:** repository queries, transactions, constraints, and concurrency.
6. **Read the output contract:** response DTO, status, error codes, headers, and sensitive fields.
7. **Assess compatibility:** legacy clients, event consumers, nullability, enums, and versioning.
8. **Inspect tests:** confirm tests sit at the right boundaries and cover failure cases.
9. **Record findings:** state evidence, impact, severity, and recommended fixes.

Do not review all files in folder order. Start from a concrete request and follow its path; this catches skipped boundaries much more easily.

## 17. Finding template

A good finding helps the author understand the issue and verify the fix:

~~~text
ID: API-LOAN-01
Location: LoanController.create / CreateLoanRequest
Severity: High
Observation: The request can supply memberId and the mapper copies this field into the command.
Risk: Users can create loans under another member's identity.
Evidence: DTO/mapper accepts memberId from JSON without overriding from the principal.
Recommendation: Remove memberId from the request DTO; obtain the actor from the authenticated principal.
Verification: Send a spoofed memberId in the request and verify the command uses the principal's memberId.
~~~

Severity classification can be based on impact:

| Severity | Example |
|---|---|
| Critical | Cross-tenant access to sensitive data or severe authorization bypass |
| High | Can create/update data under another identity or break critical invariants |
| Medium | Response violates contract or transaction lacks consistency in plausible cases |
| Low | Confusing field names, duplicate mapping, or missing tests for low-risk cases |

Severity must be based on exploitability, blast radius, and business consequences—not line count alone.

## 18. Design signs to scrutinize

| Sign | Risk | Review direction |
|---|---|---|
| Controller accepts JPA entity directly | Mass assignment, exposing internal fields | Use request DTO and allowlist mapping |
| Client sends owner/member/tenant ID | Actor spoofing or cross-scope access | Obtain from trusted principal/context |
| Controller contains all rules | Poor reusability and inconsistent testing | Move to use case/domain policy |
| View hides button to "protect" action | Endpoint can still be called directly | Server-side authorization |
| Response serializes entity | Data leak, lazy loading, circular references | Dedicated response DTO |
| Request updates a raw status field | Bypasses state transitions | Command describes action; domain decides state |
| Validation only in form | API or batch can bypass it | Enforce invariants in inner layers |
| Multi-table writes across unclear transactions | Partial state | Define transaction boundaries |
| Check stock then write without locking | Race condition | Lock, version, conditional update, or constraint |
| Send email before commit | Non-rollbackable side effect | Outbox or send after commit |
| Mapper copies all fields | Overwrites server-managed data | Explicit mapping |
| Error returns stack trace/SQL | Exposes internal details | Stable error contract |
| Change enum or nullability without client review | Breaking change | Contract/version compatibility tests |
| No repository/transaction tests | Mocks only, misses real failures | Integration/concurrency tests |

## 19. Data contract review checklist

**Request**

- Are route, method, and content type clear?
- Are required, optional, null, and default fields defined?
- Are date/time, currency, enum, and ID types stable?
- Does the request DTO include only fields the client is allowed to send?
- Are unknown fields ignored or rejected per policy?
- Are size, length, and count limits enforced?

**Command and mapping**

- Does the command express clear business intent?
- Do actor/tenant come from a trusted source?
- Does the mapper use an allowlist and avoid copying sensitive fields?
- Is the request DTO prevented from being misused as a domain entity?

**Response**

- Do status, headers, and body match the contract?
- Does the response avoid leaking internal fields or sensitive data?
- Do null, omitted, empty, and enums have clear semantics?
- Are error codes stable and free of internal details?
- Is the change backward compatible with existing clients?

## 20. Business boundary review checklist

- Are actor and resource identified from a trusted source?
- Is authorization verified on the server for the specific resource/tenant?
- Does each business rule have a primary owner?
- Does the aggregate root protect invariants?
- Do commands describe actions rather than letting clients set arbitrary state?
- Does the use case coordinate the necessary steps?
- Do repositories apply appropriate query scoping and constraints?
- Do transactions encompass operations requiring atomicity?
- Are side effects emitted at the right time?
- Are concurrency and retries handled?
- Is idempotency addressed for retryable operations?
- Are there tests proving both happy paths and rejected cases?

## 21. Conclusion

Reviewing data contracts and business boundaries is how you check whether an MVC request passes through the right responsibilities. Request DTOs describe what the client may send; the Controller takes identity from the authenticated context and converts the request into a command; the use case orchestrates the action; the domain model protects invariants; the repository and database maintain state; and the presenter creates a contract-compliant response.

A reliable design does not assume users only send data "the way the UI shows it," nor does it assume Controller-level checks are always invoked. It enforces permissions and rules on the server, wraps related changes in appropriate transactions, handles concurrent contention, and publishes schemas that evolve under control. By reviewing end-to-end flows and testing each boundary, the team catches mass assignment, data leaks, broken invariants, and breaking changes early before they become production incidents.
