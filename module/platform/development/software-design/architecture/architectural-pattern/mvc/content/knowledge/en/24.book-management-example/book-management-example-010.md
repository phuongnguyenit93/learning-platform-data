# Testing and Tracing a Complete Use Case

A book management application can include many features: catalog lookup, copy management, reader registration, borrowing, renewals, and returns. To test an MVC architecture meaningfully, choose a use case that crosses every boundary instead of testing a single Controller action in isolation.

This lesson uses the **reader borrowing a book copy** use case. A user opens the book page, selects an available copy, and submits the form. The application verifies identity, checks member eligibility, enforces borrowing limits, locks the copy to prevent two people from borrowing it simultaneously, creates a loan in a transaction, and redirects the user to a confirmation page.

Through a concrete flow, we will trace the request from View to Controller, Application Service, Domain Model, and Repository; identify which data is allowed across each layer; and build unit tests, MVC tests, integration tests, security tests, and concurrency tests. The final part explains logging, correlation IDs, and traces for investigating issues in production.

Class names and Spring MVC/JPA snippets below represent an illustrative design. Frameworks or ORMs can be swapped, while responsibilities and invariants to verify remain the same.

## 1. Defining the Use Case and Business Rules

One book title can have multiple physical copies. A reader borrows a specific copy, not an abstract catalog row.

Example:

- Book title: *Object-Oriented Software Design*.
- Copy: COPY-1042.
- Reader: MEMBER-208.
- Loan period: 14 days.
- Active loan limit: 5 copies.

Before writing Controllers or tests, define the rules:

1. The reader must exist and be active.
2. The reader must not exceed the maximum active loan limit.
3. The copy must belong to the requested book title and be in AVAILABLE state.
4. One copy cannot be assigned to two active loans.
5. On successful borrow, the copy transitions to ON_LOAN and an ACTIVE loan is created.
6. If any write step fails, related changes must roll back in the same transaction.
7. Reader identity is taken from the authenticated login session, not from form data.
8. When two requests compete for the same copy, at most one is permitted to succeed.

These rules serve as the use case's acceptance criteria. Tests should assert business outcomes and persisted state, not just that a Controller returned a view-name string.

### 1.1. Copy and Loan States

Copy status can be modeled as:

~~~java
public enum CopyStatus {
    AVAILABLE,
    ON_LOAN,
    MAINTENANCE,
    LOST
}
~~~

Loans have their own lifecycle:

~~~java
public enum LoanStatus {
    ACTIVE,
    RETURNED,
    OVERDUE
}
~~~

Do not use a generic boolean flag such as isBorrowed for all states. A copy under maintenance or lost also cannot be borrowed, yet the reasons and handling differ.

### 1.2. Domain Model Invariants

The Domain Model enforces valid state transitions:

~~~java
@Entity
public class BookCopy {
    @Id
    private UUID id;

    private UUID bookId;

    @Enumerated(EnumType.STRING)
    private CopyStatus status;

    @Version
    private long version;

    protected BookCopy() {}

    public void borrow() {
        if (status != CopyStatus.AVAILABLE) {
            throw new BookCopyUnavailableException(id);
        }

        status = CopyStatus.ON_LOAN;
    }

    public void markReturned() {
        if (status != CopyStatus.ON_LOAN) {
            throw new InvalidCopyTransitionException(id, status);
        }

        status = CopyStatus.AVAILABLE;
    }

    public UUID id() {
        return id;
    }

    public UUID bookId() {
        return bookId;
    }

    public CopyStatus status() {
        return status;
    }
}
~~~

BookCopy.borrow() knows nothing about HTTP statuses, Controllers, or templates. It solely guarantees that a copy transitions only from AVAILABLE to ON_LOAN.

The reader entity can also protect its state:

~~~java
@Entity
public class LibraryMember {
    @Id
    private UUID id;

    private boolean active;

    private int borrowingLimit;

    @Version
    private long version;

    protected LibraryMember() {}

    public void ensureCanBorrow(long activeLoanCount) {
        if (!active) {
            throw new MemberNotActiveException(id);
        }

        if (activeLoanCount >= borrowingLimit) {
            throw new BorrowingLimitReachedException(id);
        }
    }

    public UUID id() {
        return id;
    }
}
~~~

Active loan count is queried from the repository, while the limit policy is enforced via a domain method. If the system stores an active-loan counter on Member for optimization, that counter must be updated atomically and tested consistently against loan records.

A loan holds the details of a borrowing transaction:

~~~java
@Entity
public class Loan {
    @Id
    private UUID id;

    private UUID memberId;
    private UUID bookCopyId;
    private Instant borrowedAt;
    private LocalDate dueDate;

    @Enumerated(EnumType.STRING)
    private LoanStatus status;

    protected Loan() {}

    private Loan(
        UUID id,
        UUID memberId,
        UUID bookCopyId,
        Instant borrowedAt,
        LocalDate dueDate
    ) {
        this.id = id;
        this.memberId = memberId;
        this.bookCopyId = bookCopyId;
        this.borrowedAt = borrowedAt;
        this.dueDate = dueDate;
        this.status = LoanStatus.ACTIVE;
    }

    public static Loan open(
        UUID memberId,
        UUID bookCopyId,
        Instant borrowedAt,
        LocalDate dueDate
    ) {
        if (!dueDate.isAfter(borrowedAt.atZone(ZoneOffset.UTC).toLocalDate())) {
            throw new InvalidLoanPeriodException();
        }

        return new Loan(
            UUID.randomUUID(),
            memberId,
            bookCopyId,
            borrowedAt,
            dueDate
        );
    }

    public UUID id() {
        return id;
    }
}
~~~

In a real project, due-date calculation should live in a separately testable policy/service and explicitly account for time zones, holidays, or library schedules. This example uses UTC to avoid depending on the server's default time zone.

## 2. Defining Data Contracts at Each Boundary

Do not place the entire BookCopy or LibraryMember entity into the form. The user only needs to select a copy. Member ID is obtained from the principal.

Form Model:

~~~java
public record BorrowBookForm(
    @NotNull(message = "Please select a book copy")
    UUID copyId
) {}
~~~

Application Command:

~~~java
public record BorrowBookCommand(
    UUID bookId,
    UUID copyId,
    UUID memberId
) {}
~~~

Use case Result:

~~~java
public record BorrowBookResult(
    UUID loanId,
    LocalDate dueDate
) {}
~~~

Presentation Model for the copy selection page:

~~~java
public record CopyOption(
    UUID id,
    String label
) {}

public record BorrowBookPageModel(
    UUID bookId,
    String bookTitle,
    List<CopyOption> availableCopies
) {
    public BorrowBookPageModel {
        availableCopies = List.copyOf(availableCopies);
    }
}
~~~

The confirmation page response can use a separate model:

~~~java
public record LoanReceiptViewModel(
    UUID loanId,
    String bookTitle,
    String copyLabel,
    String dueDateText,
    String memberDisplayName
) {}
~~~

| Contract | Created By | Used By | Typical Data |
|---|---|---|---|
| BorrowBookForm | MVC binding | Controller | copyId |
| BorrowBookCommand | Controller | Application Service | bookId, copyId, memberId from principal |
| Domain Model | Application/Domain | Business rules | copy state, reader, loan |
| BorrowBookResult | Application Service | Controller | loanId, dueDate |
| BorrowBookPageModel | Query/Presentation Factory | View | book title, selectable copies |
| LoanReceiptViewModel | Query/Presentation Factory | View | formatted receipt details |

Separating contracts restricts writable fields, avoids leaking internal data, and allows UI changes without altering entity structure.

## 3. Tracing the Request Through MVC Architecture

Successful flow:

~~~mermaid
sequenceDiagram
    actor Reader as Reader
    participant View as Thymeleaf View
    participant C as BorrowBookController
    participant A as BorrowBookService
    participant M as Domain Model
    participant R as Repositories
    participant DB as Database

    Reader->>View: Open borrow book page
    View->>C: GET /books/{bookId}/borrow
    C->>R: Load book and AVAILABLE copies
    R->>DB: SELECT
    DB-->>R: Book data
    R-->>C: Query result
    C-->>View: Form Model + Page Model

    Reader->>View: Select copy and submit form
    View->>C: POST /books/{bookId}/borrow
    C->>C: Bind + validate + get principal
    C->>A: BorrowBookCommand
    A->>R: Lock Member
    R->>DB: SELECT FOR UPDATE
    A->>R: Count ACTIVE loans
    A->>R: Lock BookCopy
    R->>DB: SELECT FOR UPDATE
    A->>M: Validate and transition state
    M-->>A: Valid
    A->>R: Save Loan
    A->>DB: UPDATE + INSERT
    DB-->>A: Commit
    A-->>C: BorrowBookResult
    C-->>View: Redirect /loans/{loanId}
    View-->>Reader: Loan receipt
~~~

This flow has three observable boundaries:

- HTTP/presentation: is the request bound accurately and is the user authorized?
- Application/domain: does the use case verify all preconditions and apply rules properly?
- Persistence/transaction: do the copy update and loan creation commit or roll back together?

A test that only invokes `borrowBookService.handle(...)` does not verify routing, CSRF, binding, or response content. Conversely, a test checking only HTTP 302 does not prove the database actually persisted the loan.

## 4. Repositories and Concurrent Data Locking

If you merely read AVAILABLE status and then update, two requests can both observe an available copy and both create loans. This is a race condition.

One implementation option is pessimistic locking inside a transaction. Spring Data JPA example:

~~~java
public interface BookCopyRepository
        extends JpaRepository<BookCopy, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select copy
        from BookCopy copy
        where copy.id = :copyId
        """)
    Optional<BookCopy> findByIdForUpdate(
        @Param("copyId") UUID copyId
    );
}
~~~

The Member repository also locks the record:

~~~java
public interface MemberRepository
        extends JpaRepository<LibraryMember, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select member
        from LibraryMember member
        where member.id = :memberId
        """)
    Optional<LibraryMember> findByIdForUpdate(
        @Param("memberId") UUID memberId
    );
}
~~~

Counting active loans:

~~~java
public interface LoanRepository extends JpaRepository<Loan, UUID> {
    long countByMemberIdAndStatus(
        UUID memberId,
        LoanStatus status
    );
}
~~~

Locking Member before counting serializes concurrent borrow requests from the same reader, provided all borrow flows obey the same locking protocol. This example assumes READ_COMMITTED isolation: after the second transaction waits on the Member lock, its subsequent count query observes the first transaction's committed loan. If using snapshot-stable isolation such as REPEATABLE_READ, verify database semantics; you may need to handle serialization failures or update a limit counter atomically. Locking BookCopy ensures two readers cannot obtain the same copy.

Every use case acquiring multiple locks should follow a consistent lock ordering—for example, Member before BookCopy—to reduce deadlock risk. Verify behavior on the actual database engine; do not extrapolate from mocks or embedded databases.

Another option is optimistic locking with `@Version`. On version conflict, one transaction fails and the application can return a message such as "This copy was just borrowed by someone else." For this workflow, choose the mechanism based on contention levels and retry feasibility.

## 5. Application Service Coordinating the Transaction

The use case opens a transaction, locks required records, verifies policies, and persists changes:

~~~java
@Service
public class BorrowBookService {
    private final MemberRepository members;
    private final BookCopyRepository copies;
    private final LoanRepository loans;
    private final Clock clock;
    private final LoanPeriodPolicy loanPeriodPolicy;

    public BorrowBookService(
        MemberRepository members,
        BookCopyRepository copies,
        LoanRepository loans,
        Clock clock,
        LoanPeriodPolicy loanPeriodPolicy
    ) {
        this.members = members;
        this.copies = copies;
        this.loans = loans;
        this.clock = clock;
        this.loanPeriodPolicy = loanPeriodPolicy;
    }

    @Transactional
    public BorrowBookResult handle(BorrowBookCommand command) {
        LibraryMember member = members
            .findByIdForUpdate(command.memberId())
            .orElseThrow(MemberNotFoundException::new);

        long activeLoans = loans.countByMemberIdAndStatus(
            member.id(),
            LoanStatus.ACTIVE
        );

        member.ensureCanBorrow(activeLoans);

        BookCopy copy = copies
            .findByIdForUpdate(command.copyId())
            .orElseThrow(BookCopyNotFoundException::new);

        if (!copy.bookId().equals(command.bookId())) {
            throw new CopyDoesNotBelongToBookException();
        }

        copy.borrow();

        Instant borrowedAt = clock.instant();
        LocalDate dueDate =
            loanPeriodPolicy.dueDate(borrowedAt);

        Loan loan = Loan.open(
            member.id(),
            copy.id(),
            borrowedAt,
            dueDate
        );

        loans.save(loan);

        return new BorrowBookResult(
            loan.id(),
            dueDate
        );
    }
}
~~~

Points to note:

- Member is loaded with a write lock before counting loans.
- Copy is loaded with a write lock before checking and transitioning state.
- Copy must belong to the Book ID from the URL.
- `copy.borrow()` protects the AVAILABLE state itself.
- Loan is created in the same transaction as updating Copy.
- Clock is injected for deterministic time testing.
- Application Service knows nothing about templates, HTTP redirects, or HTML messages.

If saving Loan fails after Copy already changed state in memory, the transaction must roll back the Copy change. This must be verified via integration tests with a real transaction/database.

Note: repository methods in the example are Spring Data JPA interfaces; lock queries and transactions must execute inside an active transaction. Business exceptions are illustrated as unchecked exceptions so Spring rolls back by default. If using checked exceptions, configure rollback rules accordingly.

## 6. Controller Receiving Form, Extracting Identity, and Routing

The Controller handles only HTTP and contract mapping:

~~~java
@Controller
@RequestMapping("/books")
public class BorrowBookController {
    private final BorrowBookService borrowBook;
    private final BorrowBookPageFactory pageFactory;

    public BorrowBookController(
        BorrowBookService borrowBook,
        BorrowBookPageFactory pageFactory
    ) {
        this.borrowBook = borrowBook;
        this.pageFactory = pageFactory;
    }

    @GetMapping("/{bookId}/borrow")
    public String form(
        @PathVariable UUID bookId,
        @AuthenticationPrincipal LibraryPrincipal principal,
        Model model
    ) {
        model.addAttribute(
            "form",
            new BorrowBookForm(null)
        );
        model.addAttribute(
            "page",
            pageFactory.create(bookId, principal.memberId())
        );
        return "books/borrow";
    }

    @PostMapping("/{bookId}/borrow")
    public String borrow(
        @PathVariable UUID bookId,
        @Valid @ModelAttribute("form") BorrowBookForm form,
        BindingResult errors,
        @AuthenticationPrincipal LibraryPrincipal principal,
        Model model,
        RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            model.addAttribute(
                "page",
                pageFactory.create(bookId, principal.memberId())
            );
            return "books/borrow";
        }

        try {
            BorrowBookResult result = borrowBook.handle(
                new BorrowBookCommand(
                    bookId,
                    form.copyId(),
                    principal.memberId()
                )
            );

            redirect.addFlashAttribute(
                "notice",
                "Book borrowed successfully."
            );

            return "redirect:/loans/" + result.loanId();
        } catch (BookCopyUnavailableException ex) {
            model.addAttribute(
                "page",
                pageFactory.create(bookId, principal.memberId())
            );
            model.addAttribute(
                "businessError",
                "This copy was just borrowed or is no longer available."
            );
            return "books/borrow";
        }
    }
}
~~~

The condensed example illustrates one common business error. Real applications should map each known business error code to a safe message, or use a shared ControllerAdvice/presenter. Do not catch every RuntimeException and turn it into an "unable to borrow" message, as programming or infrastructure errors must be logged and handled as system failures.

Identity is obtained from LibraryPrincipal. Do not add memberId to the form for users to choose themselves. If the library allows staff to borrow on behalf of a reader, that is a separate use case with its own permissions, requiring a command and authorization policy that distinguish the actor and the recipient.

Spring Security configuration must require login for borrow and loan-viewing routes. The Controller uses the authenticated principal; it does not replace authentication filters or authorization policies. If no principal exists, the request must be blocked before the action runs.

## 7. View Rendering the Form and Page Data

The Page Factory constructs currently available options:

~~~java
@Component
public class BorrowBookPageFactory {
    private final BookQueryService books;

    public BorrowBookPageFactory(BookQueryService books) {
        this.books = books;
    }

    public BorrowBookPageModel create(
        UUID bookId,
        UUID memberId
    ) {
        BookBorrowOptions result =
            books.findBorrowOptions(bookId, memberId);

        List<CopyOption> options = result.availableCopies()
            .stream()
            .map(copy -> new CopyOption(
                copy.id(),
                copy.displayLabel()
            ))
            .toList();

        return new BorrowBookPageModel(
            result.bookId(),
            result.bookTitle(),
            options
        );
    }
}
~~~

The query service must scope data by permission and return copies selectable at page load time. This list is purely a UI convenience; it may become stale by the time the user submits. The Application Service still re-checks state under a database lock.

Thymeleaf View:

~~~html
<h1 th:text="'Borrow: ' + ${page.bookTitle}">Borrow Book</h1>

<p th:if="${businessError}"
   th:text="${businessError}"
   role="alert"></p>

<form th:action="@{/books/{id}/borrow(id=${page.bookId})}"
      th:object="${form}"
      method="post">
    <label for="copyId">Select copy</label>

    <select id="copyId" th:field="*{copyId}">
        <option value="">Select a copy</option>
        <option th:each="copy : ${page.availableCopies}"
                th:value="${copy.id}"
                th:text="${copy.label}">
        </option>
    </select>

    <p th:if="${#fields.hasErrors('copyId')}"
       th:errors="*{copyId}"></p>

    <button type="submit"
            th:disabled="${#lists.isEmpty(page.availableCopies)}">
        Confirm Borrow
    </button>
</form>
~~~

When using Thymeleaf–Spring Security integration, CSRF tokens are typically added automatically to POST forms. If the application customizes configuration, verify that the token is still sent. User-supplied content must be rendered with default escaping; never mark untrusted content as safe HTML.

## 8. The Receipt Page Is a Separate Query

After a successful borrow, the Controller redirects to `GET /loans/{loanId}`. The receipt page loads committed data and creates a ViewModel:

~~~java
public record LoanReceiptViewModel(
    UUID loanId,
    String bookTitle,
    String copyLabel,
    String memberName,
    String borrowedAtText,
    String dueDateText,
    String statusLabel
) {}
~~~

Do not reuse BorrowBookResult directly as the receipt if the page also needs the book title, copy label, and reader name. The Result only needs to return minimal data for the Controller to route or continue the use case.

The query service must verify that the logged-in user has permission to view that loan. Knowing a loanId does not imply permission to access it.

## 9. Defining Tests by Boundary

A complete use case needs multiple test layers with distinct goals:

| Test Type | Real Components | What to Prove |
|---|---|---|
| Domain unit test | Domain Model | Invariants and state transitions |
| Application unit test | Service + mock ports | Orchestration order, policies, and error branches |
| MVC slice test | Spring MVC + Controller | Binding, validation, principal, redirect, and View |
| Repository integration test | ORM + database | Queries, mapping, locks, and constraints |
| Application integration test | Service + transaction + database | Commit, rollback, and atomicity |
| MVC end-to-end integration | HTTP pipeline + database | Request actually persists the right loan |
| Concurrency test | Real database + multiple transactions | Never assigns the same copy twice |
| Security test | Security filter + use case | Cannot impersonate or access another user's loans |

There is no need to repeat every assertion across all test types. Each test should guard a specific boundary and be named after the behavior it verifies.

## 10. Unit Tests for the Domain Model

Domain tests do not need a Spring context or database.

~~~java
class BookCopyTest {
    @Test
    void availableCopyCanBeBorrowed() {
        BookCopy copy = availableCopy();

        copy.borrow();

        assertThat(copy.status()).isEqualTo(CopyStatus.ON_LOAN);
    }

    @Test
    void copyAlreadyOnLoanCannotBeBorrowedAgain() {
        BookCopy copy = onLoanCopy();

        assertThatThrownBy(copy::borrow)
            .isInstanceOf(BookCopyUnavailableException.class);
    }

    @Test
    void copyInMaintenanceCannotBeBorrowed() {
        BookCopy copy = maintenanceCopy();

        assertThatThrownBy(copy::borrow)
            .isInstanceOf(BookCopyUnavailableException.class);
    }
}
~~~

Fixtures like `availableCopy()` should create objects in deterministic states without touching a database. If entities have private constructors/factories, provide suitable domain factories or use test fixture builders.

Testing Member:

~~~java
class LibraryMemberTest {
    @Test
    void memberCanBorrowBelowLimit() {
        LibraryMember member = activeMemberWithLimit(5);

        assertThatCode(() -> member.ensureCanBorrow(4))
            .doesNotThrowAnyException();
    }

    @Test
    void memberCannotBorrowAtLimit() {
        LibraryMember member = activeMemberWithLimit(5);

        assertThatThrownBy(() -> member.ensureCanBorrow(5))
            .isInstanceOf(BorrowingLimitReachedException.class);
    }

    @Test
    void inactiveMemberCannotBorrow() {
        LibraryMember member = inactiveMember();

        assertThatThrownBy(() -> member.ensureCanBorrow(0))
            .isInstanceOf(MemberNotActiveException.class);
    }
}
~~~

These tests verify domain rules independently of the Controller. They do not prove database locking or transactions; that requires integration tests.

## 11. Unit Tests for the Application Service

Application unit tests use mocks to verify orchestration:

- Load Member using the locking method.
- Count ACTIVE loans.
- Load Copy using the locking method.
- Check Book ID and status.
- Save Loan when valid.
- Do not save Loan when any precondition fails.

Success example:

~~~java
@Test
void createsLoanForEligibleMemberAndAvailableCopy() {
    given(members.findByIdForUpdate(memberId))
        .willReturn(Optional.of(member));
    given(loans.countByMemberIdAndStatus(
        memberId,
        LoanStatus.ACTIVE
    )).willReturn(1L);
    given(copies.findByIdForUpdate(copyId))
        .willReturn(Optional.of(copy));

    BorrowBookResult result = service.handle(
        new BorrowBookCommand(bookId, copyId, memberId)
    );

    verify(copies).findByIdForUpdate(copyId);
    verify(loans).save(any(Loan.class));
    assertThat(result.loanId()).isNotNull();
}
~~~

Limit-exceeded example:

~~~java
@Test
void doesNotLoadOrSaveCopyWhenMemberReachedLimit() {
    given(members.findByIdForUpdate(memberId))
        .willReturn(Optional.of(member));
    given(loans.countByMemberIdAndStatus(
        memberId,
        LoanStatus.ACTIVE
    )).willReturn(5L);

    assertThatThrownBy(() ->
        service.handle(
            new BorrowBookCommand(bookId, copyId, memberId)
        )
    ).isInstanceOf(BorrowingLimitReachedException.class);

    verify(copies, never()).findByIdForUpdate(any());
    verify(loans, never()).save(any());
}
~~~

Mocks verify orchestration flow; they do not prove `PESSIMISTIC_WRITE` actually locks rows or transactions roll back. Do not use application unit tests as a substitute for repository/database integration tests.

## 12. MVC Tests for Binding, Principal, and Response

With Spring Boot, `@WebMvcTest` can test the Controller and MVC infrastructure without starting the entire database:

~~~java
@WebMvcTest(BorrowBookController.class)
class BorrowBookControllerTest {
    @Autowired
    MockMvc mvc;

    @MockitoBean
    BorrowBookService borrowBook;

    @MockitoBean
    BorrowBookPageFactory pageFactory;

    @Test
    void rejectsMissingCopyIdWithoutCallingUseCase() throws Exception {
        UUID authenticatedMemberId = UUID.randomUUID();
        LibraryPrincipal principal = principalFor(authenticatedMemberId);

        given(pageFactory.create(bookId, authenticatedMemberId))
            .willReturn(pageModelWithAvailableCopies());

        mvc.perform(post("/books/{id}/borrow", bookId)
                .with(authentication(authenticationFor(principal)))
                .with(csrf())
                .param("copyId", ""))
            .andExpect(status().isOk())
            .andExpect(view().name("books/borrow"))
            .andExpect(model().attributeHasFieldErrors(
                "form",
                "copyId"
            ));

        verifyNoInteractions(borrowBook);
    }
}
~~~

The mock bean annotation name depends on the Spring Boot version; older projects may use `@MockBean`. Tests must configure a test principal compatible with `@AuthenticationPrincipal LibraryPrincipal`.

In the example, `authenticationFor(...)` is a helper building an `Authentication` whose principal has the exact `LibraryPrincipal` type; this ensures `@AuthenticationPrincipal` receives the right object instead of an incompatible test `UserDetails`.

Testing success and identity:

~~~java
@Test
void usesAuthenticatedMemberIdInsteadOfFormValue() throws Exception {
    UUID copyId = UUID.randomUUID();
    UUID authenticatedMemberId = UUID.randomUUID();

    given(borrowBook.handle(any(BorrowBookCommand.class)))
        .willReturn(new BorrowBookResult(loanId, dueDate));

    mvc.perform(post("/books/{id}/borrow", bookId)
            .with(authentication(
                authenticationFor(principalFor(authenticatedMemberId))
            ))
            .with(csrf())
            .param("copyId", copyId.toString()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/loans/" + loanId));

    ArgumentCaptor<BorrowBookCommand> captor =
        ArgumentCaptor.forClass(BorrowBookCommand.class);

    verify(borrowBook).handle(captor.capture());

    assertThat(captor.getValue().memberId())
        .isEqualTo(authenticatedMemberId);
    assertThat(captor.getValue().copyId()).isEqualTo(copyId);
}
~~~

The key point is that the command receives `memberId` from the principal. Even if a client sends an extra `memberId` parameter, the Controller must never use it to override the authenticated identity.

For security testing, send a request without a CSRF token and verify the POST is rejected when CSRF protection is enabled. Also test that unauthenticated users are redirected to the login page or receive 401/403 per the application contract.

## 13. Integration Tests for Transactions and Database

Repository integration tests should use the same database type as production when query behavior, constraints, or locking matter. Testcontainers can spin up PostgreSQL for the suite:

~~~java
@Testcontainers
@SpringBootTest
class BorrowBookIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Datasource is configured to point to the container
    // via @ServiceConnection or DynamicPropertySource.
}
~~~

Full configuration depends on Spring Boot and Testcontainers versions. Flyway/Liquibase migrations should run during tests to verify the real schema rather than relying solely on Hibernate auto-DDL.

### 13.1. Verifying Results After Commit

If you want to verify that the application service commits transactions itself, the test must not have an outer wrapping transaction:

~~~java
@SpringBootTest
class BorrowBookCommitTest {
    @Autowired
    BorrowBookService service;

    @Autowired
    LoanRepository loans;

    @Autowired
    BookCopyRepository copies;

    @Test
    void commitsLoanAndCopyStatusTogether() {
        SeedData seed = seedAvailableCopyAndActiveMember();

        BorrowBookResult result = service.handle(
            new BorrowBookCommand(
                seed.bookId(),
                seed.copyId(),
                seed.memberId()
            )
        );

        Loan saved = loans.findById(result.loanId())
            .orElseThrow();

        BookCopy savedCopy = copies.findById(seed.copyId())
            .orElseThrow();

        assertThat(savedCopy.status()).isEqualTo(CopyStatus.ON_LOAN);
        assertThat(saved.id()).isEqualTo(result.loanId());
        assertThat(savedCopy.id()).isEqualTo(seed.copyId());
    }
}
~~~

The example assumes `seedAvailableCopyAndActiveMember()` creates committed data prior to the service call. Because the service is called through a Spring proxy with no outer test transaction, the use case's transaction completes before the test reads back the data.

If the test method is annotated with `@Transactional`, the service may join the test's transaction via `REQUIRED` propagation; in that case, the method returning does not prove the transaction committed. Understand transaction boundaries clearly before drawing conclusions.

### 13.2. Verifying Rollback

Create a scenario where writing Loan fails after Copy has already transitioned state—for example, using a real constraint or a test persistence adapter that throws. After the exception escapes the service, read back in a new transaction:

- No new Loan exists.
- Copy remains AVAILABLE.
- Related data has not been partially written.

Do not merely assert that an exception was thrown. Verify the database state after rollback. If using checked exceptions, tests must verify the corresponding `rollbackFor` configuration.

### 13.3. Verifying Migrations and Constraints

Schema tests should verify:
- Foreign keys from Loan to Member and BookCopy.
- Unique constraint or mechanism ensuring two ACTIVE loans cannot exist for the same copy, if the database schema is designed that way.
- Indexes for querying ACTIVE loans by member.
- Enum/status mappings match the schema.
- Migrations run cleanly from an empty database and from previous schema versions.

If using a partial unique index to restrict one ACTIVE loan per copy, syntax and features are database-dependent. Test against the actual production engine.

## 14. Concurrency Test: Two Readers Competing for One Copy

This test is especially important because sequential unit tests cannot detect race conditions. Create two active Members, one AVAILABLE BookCopy, and submit two borrow commands nearly simultaneously.

Scenario:
1. Two threads wait on the same latch.
2. When the latch opens, each thread calls the use case in its own transaction with a different member but the same copyId.
3. One transaction locks the copy first and creates the Loan.
4. The other transaction waits for the lock; after the first commits, it reads the new state and receives `BookCopyUnavailableException`.
5. Re-query the database and verify only one ACTIVE loan exists for the copy.

Coordination pseudocode:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<BorrowOutcome> attempt(UUID memberId) {
    return () -> {
        ready.countDown();
        start.await();

        try {
            BorrowBookResult result = service.handle(
                new BorrowBookCommand(bookId, copyId, memberId)
            );
            return BorrowOutcome.success(result.loanId());
        } catch (BookCopyUnavailableException ex) {
            return BorrowOutcome.unavailable();
        }
    };
}

Future<BorrowOutcome> first = pool.submit(attempt(memberA));
Future<BorrowOutcome> second = pool.submit(attempt(memberB));

ready.await();
start.countDown();

BorrowOutcome a = first.get();
BorrowOutcome b = second.get();
~~~

This is an illustrative skeleton; real tests need `try`/`finally` to shut down the `ExecutorService`, timeouts on every `await`/`get`, and cleanup if a thread fails.

Final assertions:

~~~java
assertThat(List.of(a, b))
    .filteredOn(BorrowOutcome::isSuccess)
    .hasSize(1);

assertThat(loanRepository.countActiveByCopyId(copyId))
    .isEqualTo(1);

assertThat(copyRepository.findById(copyId).orElseThrow().status())
    .isEqualTo(CopyStatus.ON_LOAN);
~~~

Run this test against a production-compatible database. Do not use `Thread.sleep` to guess thread timing; latches/barriers and timeouts make tests more reliable. If the database uses an isolation level stricter than READ_COMMITTED, serialization failures can occur; the application must define appropriate retries or conflict outcomes.

Also add a concurrency test for the same Member borrowing two different copies simultaneously if the book limit is a critical invariant. Locking BookCopy does not solve that case; locking Member and querying loan count after acquiring the lock is what protects the reader's limit.

## 15. End-to-End Testing Through HTTP

An MVC integration test can send requests via MockMvc and inspect the database after the request completes:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BorrowBookHttpIntegrationTest {
    @Autowired
    MockMvc mvc;

    @Autowired
    LoanRepository loans;

    @Autowired
    BookCopyRepository copies;

    @Test
    void authenticatedReaderCanBorrowAvailableCopy() throws Exception {
        SeedData seed = seedAvailableCopyAndActiveMember();

        MvcResult response = mvc.perform(
                post("/books/{id}/borrow", seed.bookId())
                    .with(authentication(
                        authenticationFor(principalFor(seed.memberId()))
                    ))
                    .with(csrf())
                    .param("copyId", seed.copyId().toString())
            )
            .andExpect(status().is3xxRedirection())
            .andReturn();

        assertThat(response.getResponse().getRedirectedUrl())
            .contains("/loans/");

        assertThat(copies.findById(seed.copyId()).orElseThrow().status())
            .isEqualTo(CopyStatus.ON_LOAN);

        assertThat(loans.countByMemberIdAndStatus(
            seed.memberId(),
            LoanStatus.ACTIVE
        )).isEqualTo(1);
    }
}
~~~

When using MockMvc, the request runs through the Spring test pipeline without necessarily having an outer transaction like a direct service call. To prove commit behavior, avoid placing `@Transactional` on the test method and read data back after the response in an independent transaction.

HTTP tests should also verify:
- Missing CSRF token causes POST rejection.
- Unauthenticated users cannot borrow.
- Inactive members receive an appropriate error.
- Members at their limit do not create a Loan.
- A copy not belonging to the Book ID in the URL is rejected.
- A copy no longer AVAILABLE displays a business error.
- Users cannot view another member's receipt.

## 16. Testing Errors Against Contracts

Each error should produce an observable result at the right layer:

| Scenario | Detection Layer | Suggested HTTP/UI Result | Invariant to Verify |
|---|---|---|---|
| copyId missing or malformed | Binding/validation | Re-render form with field error | Use case not called |
| Member does not exist | Application | 404 or invalid account notice | No Loan created |
| Member locked | Domain/Application | 403 or explanation page | Copy state unchanged |
| Borrowing limit reached | Domain/Application | Limit notice | No Loan created |
| Copy does not belong to Book | Application | 404/400 per policy | No data written |
| Copy already borrowed | Domain/persistence | Unavailable notice | At most one ACTIVE Loan |
| Database unavailable | Infrastructure | Safe 5xx | No SQL details exposed |
| Deadlock/serialization failure | Database/transaction | Bounded retry or temporary error | No partial data committed |

Do not use a single status code for every scenario. For instance, 404 may be chosen to avoid revealing the existence of out-of-scope resources; 409 fits state conflicts; and 422 can be used for syntactically valid inputs that violate rules per API contract. For HTML, render an error page instead of returning JSON.

## 17. Tracing in Production

Tests show that the system works in controlled scenarios. Observability helps investigate a specific request in production.

A useful trace for the borrow-book use case can include these spans:

~~~mermaid
flowchart TD
    A["HTTP POST /books/{id}/borrow"] --> B["MVC binding + validation"]
    B --> C["BorrowBookService.handle"]
    C --> D["Lock member"]
    D --> E["Count active loans"]
    E --> F["Lock book copy"]
    F --> G["Domain: copy.borrow"]
    G --> H["Insert loan + update copy"]
    H --> I["Transaction commit"]
    I --> J["HTTP 302 /loans/{loanId}"]
~~~

Attributes to attach to traces/logs:
- requestId or traceId.
- useCase = BorrowBook.
- bookId and copyId.
- internal memberId if logging policy permits.
- loanId upon successful creation.
- outcome or errorCode.
- duration and transaction result.

Do not log passwords, session cookies, access tokens, CSRF tokens, or full form payloads. If memberId can be linked to personal data, apply appropriate log access restrictions, retention policies, and masking.

### 17.1. Structured Logging

Example use case completion log:

~~~java
log.info(
    "book.borrow.completed requestId={} memberId={} copyId={} loanId={}",
    requestId,
    member.id(),
    copy.id(),
    loan.id()
);
~~~

Expected business errors can be logged at a level matching the outcome, along with a stable error code. There is no need to log a stack trace every time a reader selects a copy that was just borrowed by someone else; that is an expected business conflict.

Database errors, timeouts, or unexpected failures require logging the internal exception with the trace ID for investigation. Responses sent to users contain only safe messages.

Only log success events after the transaction commits. Log at the caller after the proxied service method returns, or use transaction synchronization/after-commit events. Logging "completed" inside the transactional method before commit risks reporting success even if commit later fails.

### 17.2. Correlation IDs and Distributed Tracing

Correlation IDs connect logs of a single request across the Controller, Application Service, and adapters. If the application uses OpenTelemetry or equivalent tracing, each step can be a child span within the HTTP request's trace.

When a request calls an external system, propagate the trace context to link services. Do not generate a fresh trace ID at every layer; preserve the request's trace context and add spans for measured operations.

### 17.3. Useful Metrics

Relevant metrics include:
- library_borrow_attempts_total by outcome.
- library_borrow_duration_seconds.
- library_borrow_lock_wait_seconds.
- Count of ACTIVE loans.
- Count of deadlock/serialization retries.
- Count of unavailable-copy submissions.

Do not put memberId, loanId, or copyId into metric labels because cardinality grows unboundedly. Use small-cardinality labels such as outcome, errorCode, or operation type; specific IDs belong in controlled logs/traces.

## 18. Minimum Test Matrix for the Borrow-Book Use Case

| Group | Case | Key Assertion |
|---|---|---|
| Domain | AVAILABLE -> ON_LOAN | State transitions accurately |
| Domain | ON_LOAN -> borrow again | Throws exception |
| Domain | Inactive member | Disallows borrowing |
| Domain | Member at limit | Disallows borrowing |
| Application | Valid borrow | Creates expected Loan |
| Application | Copy belongs to another Book | Does not save Loan |
| MVC | Missing copyId | Renders error, use case not called |
| MVC | Valid request | Command uses memberId from principal |
| Security | Unauthenticated | Rejected |
| Security | Missing CSRF token | POST rejected |
| Integration | Success | Loan committed and Copy ON_LOAN |
| Integration | Failure saving Loan | Copy rolls back to AVAILABLE |
| Concurrency | Two Members same copy | Only one ACTIVE Loan |
| Concurrency | One Member borrows two copies concurrently | Does not exceed limit |
| Observability | Success/failure | Trace and errorCode can be correlated |

It is not necessary to run every concurrency test on every local build if they are slow. Place them in a dedicated database concurrency suite, but run them regularly in the appropriate pipeline and before releasing transaction/locking changes.

## 19. Preparing Test Data and Keeping Tests Independent

Fixtures should clearly express preconditions:
- ACTIVE Member below limit.
- INACTIVE Member.
- Member with ACTIVE Loans equal to limit.
- Book with multiple Copies in various states.
- AVAILABLE, ON_LOAN, and MAINTENANCE Copies.
- ACTIVE and RETURNED Loans.

Each test should create its own data and not rely on execution order. Avoid hard-coding auto-increment IDs or sharing mutable entities across test methods.

Options include:
- Transaction rollback for simple repository tests.
- Deleting data by test ID for tests requiring real commits.
- Separate databases/schemas for parallel test suites.
- Testcontainers for a database engine close to production.

When verifying transaction commit/rollback, do not wrap the test in an outer transaction that auto-rolls everything back and conclude the service committed. When verifying migrations, let Flyway/Liquibase create the schema instead of relying solely on Hibernate create-drop.

## 20. Common Design and Testing Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Test asserts redirect only | Unknown whether Loan was actually persisted | Read database back after request |
| Mocking repository only | Fails to verify SQL, locks, or constraints | Add database integration tests |
| Reading AVAILABLE then saving without locking | Two requests can borrow the same copy | Pessimistic/optimistic locking and constraints |
| Taking memberId from form | Allows borrowing under another user's identity | Obtain from principal |
| Hiding borrowed copies only in View | Stale forms can still submit that copyId | Re-check inside use case under transaction |
| Putting `@Transactional` on commit tests | Test transaction hides service commit | Call service with no outer transaction |
| Asserting exception without reading data | Unknown whether rollback was complete | Check state in a new transaction |
| Using sleep for concurrency | Flaky tests | Latches/barriers and timeouts |
| Logging full requests | Risks leaking sensitive data | Selective structured logging |
| Using IDs as metric labels | Unbounded cardinality growth | Keep IDs in traces/logs; use bounded metric labels |

## 21. Process for Tracing a New Use Case

When implementing another feature such as loan renewal or return, repeat this process:

1. Write business rules and invariants before designing endpoints.
2. Identify aggregates/entities and allowed state transitions.
3. Design Form/Input DTO, Command, Result, and Presentation Model.
4. Trace the request flow from route to response.
5. Place transactions at the application use case.
6. Identify which data needs locking or versioning to protect concurrency.
7. Write domain unit tests for state transitions.
8. Write application tests for orchestration and error branches.
9. Write MVC tests for binding, principal, CSRF, and responses.
10. Write integration tests for commit, rollback, queries, and migrations.
11. Write concurrency tests for contested invariants.
12. Add traces/logs/metrics with correlation IDs and minimal data.
13. Inspect traces and database state to cross-check both successful and failed requests.

Each use case varies in complexity. A read-only book search page may need no write locks; borrowing, returning, or renewing requires verifying state, transactions, and data contention.

## 22. Key Takeaways

Testing a complete MVC use case requires following both the data passing through layers and the final state in the database. In the borrow-book case, the Controller receives the Form Model and extracts `memberId` from the principal; the Application Service orchestrates the transaction; the Domain Model protects copy state and reader eligibility; the Repository executes queries and locks data; and the View receives a Page Model or separate receipt.

Unit tests verify rules and orchestration. MVC tests verify binding, validation, principal handling, CSRF, and responses. Integration tests verify SQL, commit, rollback, and migrations. Concurrency tests verify that two requests cannot assign the same copy or let a reader exceed their limit. No single test type completely replaces the others.

In production, correlation IDs, structured logs, traces, and metrics connect a request to its use case, transaction, and outcome. Log only necessary data, never secrets or sensitive form contents. Combining boundary-specific testing with structured tracing helps teams pinpoint faults in the right layer and explain why any use case succeeded, failed, or was rejected.
