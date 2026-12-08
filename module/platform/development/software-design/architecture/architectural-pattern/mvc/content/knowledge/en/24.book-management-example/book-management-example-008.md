# Update Flow with Conflict Control

In a book management application, two librarians might open the edit page for the same book at the same time. The first updates the book title and saves successfully. Moments later, the second submits the form opened earlier containing stale data. If the system simply persists whichever write arrives last, the first librarian's changes can be overwritten without anyone noticing.

This is a **concurrent update conflict**. An MVC application needs to detect when the data a user is editing has changed since the form was loaded, and respond clearly so the user can decide whether to reload or merge changes.

This lesson builds the book update flow using Spring MVC and Spring Data JPA. We use optimistic locking with a `@Version` field, pass the version into the form as a concurrency token, check for stale data before updating, and handle races occurring right before transaction commit.

## 1. Scenario: Two People Editing the Same Book

Suppose a book record has ID `42` and current version `7`.

1. Librarian An opens `/books/42/edit` and receives book data at version `7`.
2. Librarian Binh also opens the same page and receives version `7`.
3. An changes the title and saves. The database writes the change and increments version to `8`.
4. Binh, still holding the version `7` form, edits the author name and saves.
5. If the server does not check the version, Binh's data can overwrite what An just updated.

The application must recognize that Binh's form is based on stale data. The server should reject the stale update and display the latest state for Binh to review.

```mermaid
sequenceDiagram
    actor An
    actor Binh as Binh
    participant MVC as Spring MVC
    participant S as BookApplicationService
    participant DB as Database

    An->>MVC: GET /books/42/edit
    MVC->>S: getEditForm(42)
    S->>DB: SELECT book
    DB-->>S: version=7
    S-->>MVC: Form(version=7)
    MVC-->>An: HTML form version=7

    Binh->>MVC: GET /books/42/edit
    MVC->>S: getEditForm(42)
    S->>DB: SELECT book
    DB-->>S: version=7
    S-->>MVC: Form(version=7)
    MVC-->>Binh: HTML form version=7

    An->>MVC: POST form(version=7)
    MVC->>S: update(42, version=7)
    S->>DB: UPDATE ... WHERE id=42 AND version=7
    DB-->>S: 1 row; version becomes 8
    MVC-->>An: Redirect to detail

    Binh->>MVC: POST form(version=7)
    MVC->>S: update(42, version=7)
    S->>DB: Read current book version=8
    S-->>MVC: Conflict: submitted version is stale
    MVC-->>Binh: HTTP 409 with latest data
```

This is the typical flow. Beyond the case where the server reads a version that is already stale, there is a narrower race: two requests both read version `7`, both pass the Service comparison step, and then attempt to update. The database/JPA optimistic locking mechanism handles that second race.

## 2. Distinguishing Data Overwrites from Conflict Control

A system using a *last write wins* strategy allows the latest write to overwrite earlier data. This is simple, but suitable only when overwriting is acceptable and concurrent edits do not need preservation.

For bibliographic details such as title, author, ISBN, publication year, or cataloging notes, silently losing changes is usually unacceptable. Conflict control helps the application:

- Detect forms based on stale data.
- Preserve previously committed updates.
- Inform the user that the data has changed.
- Allow the user to reload, compare, or deliberately merge changes.

Conflict control does not mean automatically merging every field. The server cannot know on its own which change matters most to the user. For independent fields, merge policies can be built, but the safe default is reporting a conflict and letting the user decide.

## 3. Optimistic Locking with `@Version`

Optimistic locking assumes conflicts are infrequent. The system does not lock records for the entire duration a user has a form open. Instead, each update checks the version on which the request was based.

With JPA, a version field can be declared in the entity:

```java
@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 160)
    private String author;

    @Column(nullable = false, length = 20)
    private String isbn;

    protected Book() {
    }

    public void updateDetails(String title, String author, String isbn) {
        this.title = title;
        this.author = author;
        this.isbn = isbn;
    }

    public Long getId() { return id; }
    public long getVersion() { return version; }
    public String getTitle() { return title; }
    public String getAuthor() { return author; }
    public String getIsbn() { return isbn; }
}
```

`@Version` tells JPA that the `version` field is used to detect concurrent updates. The application does not increment this field manually when editing the entity; the provider manages the version upon successful writes.

An update statement has an equivalent form:

```sql
UPDATE books
SET title = ?, author = ?, isbn = ?, version = 8
WHERE id = 42 AND version = 7;
```

If no request modified the record since the entity was read, the `version = 7` predicate matches and one row is updated. If another transaction already bumped the version to `8`, the update targeting version `7` affects zero rows. JPA raises an optimistic locking failure instead of silently overwriting.

The database schema must have the corresponding version column. In applications using migrations, add the column via migration and set an appropriate initial default for existing rows. Do not merely add the annotation to the entity and assume the production schema updates itself.

Example SQL migration for an existing table:

```sql
ALTER TABLE books
    ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
```

Data type names and migration syntax must be adjusted for your DBMS and migration tool.

## 4. Why `@Version` Alone Is Insufficient for MVC Forms

This is a critical point for browser-based editing flows.

Suppose Binh's request submits a form with version `7`, but before the request reaches the server, An updates the record to version `8`. The Service loading the current entity from the database receives an entity at version `8`. If the Service simply mutates that freshly loaded entity with the stale form data and saves it, JPA uses version `8` in its update predicate. The write succeeds, and An's changes are overwritten anyway.

Therefore, the MVC flow must compare two values:

- `submittedVersion`: the version the browser received when opening the form.
- `currentVersion`: the entity's current version when the Service loads the record.

If the two values differ, reject the update immediately. After that comparison, `@Version` continues protecting the window between loading the entity and flushing/committing the write transaction.

The two protection layers address two distinct scenarios:

| Mechanism | Scenario Detected |
|---|---|
| Version comparison in Service | The form was already stale before the update request started |
| JPA `@Version` at flush/commit | Another transaction updated after the current read but before this transaction succeeded |

If you omit comparing the version submitted from the form, the application can still suffer lost updates even with `@Version` declared on the entity.

## 5. Form Object and Command for Update Operations

Do not bind requests directly into the `Book` entity. Entities may hold internal fields, business states, or attributes users have no right to modify. Use a form object for UI data and a command for business intent.

Form object:

```java
public class UpdateBookForm {
    @NotNull
    @Min(0)
    private Long version;

    @NotBlank(message = "Book title must not be blank.")
    @Size(max = 200, message = "Book title must be at most 200 characters.")
    private String title;

    @NotBlank(message = "Author must not be blank.")
    @Size(max = 160, message = "Author name must be at most 160 characters.")
    private String author;

    @NotBlank(message = "ISBN must not be blank.")
    @Size(max = 20, message = "ISBN must be at most 20 characters.")
    private String isbn;

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getAuthor() { return author; }
    public void setAuthor(String author) { this.author = author; }
    public String getIsbn() { return isbn; }
    public void setIsbn(String isbn) { this.isbn = isbn; }
}
```

Command:

```java
public record UpdateBookCommand(
        long version,
        String title,
        String author,
        String isbn) {
}
```

In the form object, `version` uses `Long` with `@NotNull`. If primitive `long` were used, a request missing the version field could bind as `0`; for a record still at version `0`, a missing token could accidentally pass comparison. The nullable type lets validation catch requests that omit the token.

The form object handles web-boundary binding and validation. The command expresses the data the update-book use case needs. `version` in the command is the concurrency token verifying which snapshot the user edited.

A client-submitted version value is not trusted input for authorization. Users can edit hidden fields, so this concurrency token is neither a digital signature nor an anti-tampering mechanism. It primarily detects stale forms during normal usage; it does not stop a malicious client from forging the latest version to overwrite. The server must still authenticate the user, verify permission to edit that exact book, and restrict updates to fields in the contract. If the business needs proof that a token matches the exact version issued for a specific form, sign the token with HMAC or store form state server-side; independent permission checks are still required. Knowing the current version does not imply permission to update.

## 6. Repository and Query to Fetch Edit Data

The repository can use Spring Data JPA:

```java
public interface BookRepository extends JpaRepository<Book, Long> {
}
```

The Service populates form data from the entity:

```java
@Service
public class BookApplicationService {
    private final BookRepository bookRepository;
    private final BookAccessPolicy accessPolicy;

    public BookApplicationService(
            BookRepository bookRepository,
            BookAccessPolicy accessPolicy) {
        this.bookRepository = bookRepository;
        this.accessPolicy = accessPolicy;
    }

    // The update method in the next section belongs to this same service.

    @Transactional(readOnly = true)
    public UpdateBookForm getEditForm(long bookId, long actorId) {
        Book book = bookRepository.findById(bookId)
                .orElseThrow(() -> new BookNotFoundException(bookId));
        accessPolicy.checkCanEdit(actorId, book);

        UpdateBookForm form = new UpdateBookForm();
        form.setVersion(book.getVersion());
        form.setTitle(book.getTitle());
        form.setAuthor(book.getAuthor());
        form.setIsbn(book.getIsbn());
        return form;
    }
}
```

In a large application, an immutable `BookEditView` can be used instead of reusing the form class for GET data. This example reuses `UpdateBookForm` to keep focus on the flow. Whichever type you choose, put only displayable fields and the version token into the Model.

## 7. Service Verifies Submitted Version and Updates Entity

The Service loads the entity inside a transaction, checks permissions, compares the version submitted from the form, and then applies changes:

```java
@Transactional
public void update(long bookId, long actorId, UpdateBookCommand command) {
    Book book = bookRepository.findById(bookId)
            .orElseThrow(() -> new BookNotFoundException(bookId));

    accessPolicy.checkCanEdit(actorId, book);

    if (book.getVersion() != command.version()) {
        throw new BookConflictException(bookId);
    }

    book.updateDetails(
            command.title(),
            command.author(),
            command.isbn());
}
```

The domain exception can be defined simply:

```java
public class BookConflictException extends RuntimeException {
    public BookConflictException(long bookId) {
        super("Book was changed by another request: " + bookId);
    }
}
```

This snippet is a method in `BookApplicationService` from the previous section. The entity is managed in the persistence context, so JPA dirty checking detects changes. When the transaction flushes/commits, `@Version` guards against another request updating after the comparison step.

If the application uses a repository without dirty checking, the Service must invoke the corresponding save operation. If using JPQL bulk updates or direct SQL, you must include the version in the `WHERE` clause, increment the version, and check the updated row count yourself; bulk updates typically bypass automatic entity version management.

Do not call external APIs or send emails directly inside the update transaction just to finish everything in one method. If notifications are needed after an update, write an outbox event in the same transaction and process it separately after commit.

## 8. Controller Coordinating GET Form and POST Update

The Controller holds HTTP responsibilities: retrieve the actor, bind the form, check validation, invoke the use case, and choose the page or redirect.

```java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookApplicationService bookService;

    public BookController(BookApplicationService bookService) {
        this.bookService = bookService;
    }

    @GetMapping("/{id}/edit")
    public ModelAndView edit(
            @PathVariable long id,
            @AuthenticationPrincipal AppUserPrincipal actor) {

        ModelAndView view = new ModelAndView("books/edit");
        view.addObject("bookId", id);
        view.addObject("form", bookService.getEditForm(id, actor.userId()));
        return view;
    }

    @PostMapping("/{id}")
    public ModelAndView update(
            @PathVariable long id,
            @AuthenticationPrincipal AppUserPrincipal actor,
            @Valid @ModelAttribute("form") UpdateBookForm form,
            BindingResult bindingResult) {

        if (bindingResult.hasErrors()) {
            ModelAndView view = new ModelAndView("books/edit");
            view.addObject("bookId", id);
            view.addObject("form", form);
            return view;
        }

        UpdateBookCommand command = new UpdateBookCommand(
                form.getVersion(),
                form.getTitle(),
                form.getAuthor(),
                form.getIsbn());

        try {
            bookService.update(id, actor.userId(), command);
            return new ModelAndView("redirect:/books/" + id);
        } catch (BookConflictException
                 | ObjectOptimisticLockingFailureException exception) {

            ModelAndView view = new ModelAndView("books/edit-conflict");
            view.setStatus(HttpStatus.CONFLICT);
            view.addObject("bookId", id);
            view.addObject("submitted", form);
            view.addObject("latest", bookService.getEditForm(id, actor.userId()));
            return view;
        }
    }
}
```

Important imports in the example:

```java
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.ModelAndView;
```

`BindingResult` is placed right after the form parameter so Spring attaches binding/validation errors to the right object. When validation fails, the Controller returns the form with the user's entered data. When a conflict occurs, a dedicated page receives both the submitted data and the latest data so the user can compare.

In Spring, optimistic locking errors can be thrown at transaction flush or commit—that is, after the Service method body finishes running. Because calls through a Spring transaction proxy return only after the transaction interceptor finishes committing, the Controller can catch exceptions raised at this call boundary. If an outer transaction wraps the Controller or another caller layer, place conflict handling where the commit exception actually surfaces.

`ObjectOptimisticLockingFailureException` is the exception Spring commonly uses to translate optimistic locking failures from the persistence provider. Depending on configuration and operation types, the application may also need to map other optimistic locking exceptions to the same `409 Conflict` domain error.

## 9. Template Sending Version Back to the Server

The `templates/books/edit.html` template uses `th:object` and `th:field` for form binding. The version field is a hidden input:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Edit Book</title>
</head>
<body>
<main>
    <h1>Edit Book</h1>

    <form th:action="@{/books/{id}(id=${bookId})}"
          th:object="${form}"
          method="post">

        <input type="hidden" th:field="*{version}">

        <label for="title">Book Title</label>
        <input id="title" type="text" th:field="*{title}">
        <p th:if="${#fields.hasErrors('title')}" th:errors="*{title}"></p>

        <label for="author">Author</label>
        <input id="author" type="text" th:field="*{author}">
        <p th:if="${#fields.hasErrors('author')}" th:errors="*{author}"></p>

        <label for="isbn">ISBN</label>
        <input id="isbn" type="text" th:field="*{isbn}">
        <p th:if="${#fields.hasErrors('isbn')}" th:errors="*{isbn}"></p>

        <button type="submit">Save Changes</button>
    </form>
</main>
</body>
</html>
```

The hidden field is not visible to the user, yet it is submitted in the POST. It is not a secret and provides no anti-tampering protection. Its sole role is carrying the version the form read back to the server.

If Spring Security enables CSRF, the POST form must also submit a CSRF token. Thymeleaf/Spring Security may add the token automatically in some integrated setups; otherwise, add a hidden `_csrf` field per application configuration. Never use the version token in place of a CSRF token: the two tokens solve two different problems.

## 10. Conflict Response Page

The `templates/books/edit-conflict.html` page should clearly explain what happened and offer safe choices. For example:

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Book Data Changed</title>
</head>
<body>
<main>
    <h1>Unable to Save Changes</h1>
    <p>
        Another user updated this book after you opened the form.
        Your submitted changes were not saved.
    </p>

    <section>
        <h2>Data You Submitted</h2>
        <dl>
            <dt>Book Title</dt>
            <dd th:text="${submitted.title}">Submitted title</dd>
            <dt>Author</dt>
            <dd th:text="${submitted.author}">Submitted author</dd>
            <dt>ISBN</dt>
            <dd th:text="${submitted.isbn}">Submitted ISBN</dd>
        </dl>
    </section>

    <section>
        <h2>Latest Data</h2>
        <dl>
            <dt>Book Title</dt>
            <dd th:text="${latest.title}">Current title</dd>
            <dt>Author</dt>
            <dd th:text="${latest.author}">Current author</dd>
            <dt>ISBN</dt>
            <dd th:text="${latest.isbn}">Current ISBN</dd>
        </dl>
    </section>

    <a th:href="@{/books/{id}/edit(id=${bookId})}">Reload latest form</a>
    <a th:href="@{/books/{id}(id=${bookId})}">Back to book details</a>
</main>
</body>
</html>
```

The conflict page can let users view both what they submitted and the latest version. For complex data, the UI can display field-by-field diffs and allow manually copying changes to keep. When the user chooses to reload the form, the server must issue the latest version.

Do not automatically replace the old hidden version with the new version and re-submit all stale data. Doing so bypasses conflict control and reverts to silent overwriting.

## 11. Why Must Commit-Time Errors Also Be Handled?

Checking `book.getVersion() == command.version()` protects against data that became stale before the Service loaded the entity. However, the following schedule can still occur:

1. Request A loads version `7`.
2. Request B loads version `7`.
3. Both A and B compare form version `7` against entity version `7`, so both pass.
4. A flushes and commits; the database increments version to `8`.
5. B flushes with predicate version `7`; the database updates zero rows.
6. JPA throws an optimistic locking exception; transaction B rolls back.

That is why both the input version check and JPA `@Version` are needed. Checking only in the Service without version locking in persistence still leaves a race condition between reading and writing.

In environments with nested transactions, consider where the exception actually arises. If the Service is called inside a larger transaction, commit may happen at the caller rather than at the Service boundary. Error handling should sit at the transaction completion boundary or use a unified application-wide exception handler.

## 12. APIs Also Need Clear Conflict Responses

If the same use case is exposed through a REST API, the server can return `409 Conflict` with a stable error code. For example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://example.com/problems/book-version-conflict",
  "title": "Book data has changed",
  "status": 409,
  "code": "BOOK_VERSION_CONFLICT",
  "detail": "Please reload the data before saving changes."
}
```

The client can show a message, reload the latest representation, or open a comparison UI. Do not return `200 OK` for an update rejected due to conflict; the client needs to know the operation did not succeed.

With REST, another option is HTTP conditional requests: the server returns an `ETag` representing the version and the client sends `If-Match` when updating. If the representation has changed, the server returns `412 Precondition Failed`. This puts the concurrency token in the HTTP protocol rather than the JSON body.

Example:

```http
GET /api/books/42
```

```http
HTTP/1.1 200 OK
ETag: "book-42-v7"
Content-Type: application/json
```

The client sends the condition when updating:

```http
PUT /api/books/42
If-Match: "book-42-v7"
Content-Type: application/json

{
  "title": "Software Design",
  "author": "Nguyen An",
  "isbn": "9780000000000"
}
```

If the ETag no longer matches, the server returns `412 Precondition Failed`. `409 Conflict` generally fits broader business conflicts; `412` fits when HTTP preconditions like `If-Match` are unmet. Choose one consistent contract and document it clearly for clients.

## 13. Optimistic Locking vs. Pessimistic Locking

Optimistic locking does not hold write locks for the entire time a user keeps a form open. It fits when conflicts are rare and many users read/edit concurrently.

Pessimistic locking asks the database to lock the record within a transaction to block other transactions from updating concurrently. Example with Spring Data JPA:

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select b from Book b where b.id = :id")
Optional<Book> findForUpdate(@Param("id") long id);
```

This is an additional method on `BookRepository` declared earlier; it must be called inside an active transaction.

Pessimistic locking can fit when conflicts are frequent, operations are short, and updates must be serialized. However, do not hold locks while users think or fill out forms. Keeping transactions open for minutes increases lock duration, deadlock risk, and degrades throughput for other requests.

| Criterion | Optimistic locking | Pessimistic locking |
|---|---|---|
| Detection/handling | Compare version at write time | Lock record during transaction |
| Best suited for | Rare conflicts, read-heavy workloads | High contention, short operations |
| On conflict | One transaction fails and must be handled | Other transactions wait or time out |
| Cost | Minimal locking, requires optimistic error handling | Can block requests, requires lock timeout/deadlock handling |
| Long-lived forms | Suitable since no locks held during editing | Unsuitable to lock from form open |

For book management screens, optimistic locking is usually the natural choice: users may keep forms open for long periods and only need version verification upon saving.

## 14. Do Not Automatically Retry a Version-Failed Update

When optimistic locking fails, some backend operations can be retried if state can be reloaded and results safely recomputed. For user-submitted forms, automatically retrying with stale data is usually wrong.

For example, Binh submitted a title and author based on version `7`. If the server automatically loads version `8`, swaps the version in the command, and writes the stale fields, it ignores An's intent and overwrites the newer data.

Instead:

- Return the conflict to the user.
- Display both the submitted version and the latest version.
- Allow the user to reload or merge manually.
- If automatic merge rules exist, apply them only to independent fields with an explicit policy.
- Record the final action as a new request using the latest version.

Do not confuse retry with idempotency. Idempotency protects against duplicate submissions of the same request; optimistic locking protects against updates based on stale state. Both concerns can coexist in the same API.

## 15. Testing the Update and Conflict Flow

A solid test suite must cover normal updates, forms already stale before submission, and races occurring while two transactions update concurrently.

### Unit Test for Stale Version Check

Verify that the Service rejects commands with a mismatched version:

```java
@Test
void rejectsCommandBasedOnOldVersion() {
    Book book = bookWithVersion(8L);
    given(bookRepository.findById(42L)).willReturn(Optional.of(book));

    UpdateBookCommand staleCommand = new UpdateBookCommand(
            7L, "New Title", "New Author", "9780000000000");

    assertThatThrownBy(() -> service.update(42L, 10L, staleCommand))
            .isInstanceOf(BookConflictException.class);

    assertThat(book.getTitle()).isNotEqualTo("New Title");
    then(bookRepository).should().findById(42L);
}
```

`bookWithVersion` is a fixture creating an entity with a controlled version in tests. In real JPA, version fields are provider-managed; unit tests can use specialized fixtures or factories, while integration tests must verify real database versions.

### MVC Test for Conflict Response

Mock the Service to throw `BookConflictException` to verify the Controller returns the conflict page and status `409`:

```java
mockMvc.perform(post("/books/{id}", 42L)
        .with(user("librarian"))
        .with(csrf())
        .param("version", "7")
        .param("title", "Edited Book Title")
        .param("author", "Author")
        .param("isbn", "9780000000000"))
    .andExpect(status().isConflict())
    .andExpect(view().name("books/edit-conflict"))
    .andExpect(model().attributeExists("submitted", "latest"));
```

Tests must configure a principal compatible with the application's `AppUserPrincipal`. `.with(user("librarian"))` works only if the Controller uses a default principal or test setup maps to the expected type. In real applications, use `@WithUserDetails` or custom security test support. The CSRF token is included because this is a POST using session/cookie security.

### Integration Test for Real Optimistic Locking

Unit tests do not prove JPA generates statements with a version predicate. Include integration tests using a production-compatible database and two entity copies loaded in two independent persistence contexts/transactions.

Skeleton example with `TransactionTemplate`:

```java
Book firstCopy = transactionTemplate.execute(status ->
        bookRepository.findById(bookId).orElseThrow());

Book secondCopy = transactionTemplate.execute(status ->
        bookRepository.findById(bookId).orElseThrow());

transactionTemplate.executeWithoutResult(status -> {
    firstCopy.updateDetails("Title edited by An", "Author", "9780000000000");
    bookRepository.save(firstCopy);
    bookRepository.flush();
});

assertThatThrownBy(() -> transactionTemplate.executeWithoutResult(status -> {
    secondCopy.updateDetails("Title edited by Binh", "Author", "9780000000000");
    bookRepository.save(secondCopy);
    bookRepository.flush();
})).isInstanceOf(OptimisticLockingFailureException.class);
```

This is a test skeleton; configure `TransactionTemplate` with the test transaction manager and ensure the test is not wrapped in an outer transaction causing both reads to share the same persistence context. After the first write commits, the second write using the stale version must fail. Verify that the database still retains An's changes.

### Cases to Include in the Test Suite

| Case | Result to Verify |
|---|---|
| Form with current version | Update succeeds, version increments |
| Form stale before POST | Service rejects, data unchanged |
| Two transactions read same version | Only one transaction commits successfully |
| Form missing title | Validation returns form, no update |
| User lacks edit permission | Request rejected, no out-of-scope data leaked |
| Book deleted | Returns `404` or result per application contract |
| Request sends forged version | Does not bypass permission or version checks |
| Browser refresh after successful update | PRG prevents accidental POST resubmission |

## 16. Common Mistakes in Concurrent Update Control

| Mistake | Consequence | Fix |
|---|---|---|
| Declaring `@Version` only, without sending/comparing form version | Stale form data can overwrite a newly loaded entity version | Send concurrency token and compare with current entity |
| Manually incrementing version in Controller or Service | Conflicts with JPA version management | Let the persistence provider manage `@Version` |
| Binding request directly to entity | Mass assignment and unintended field changes | Use allowlisted Form/DTO/Command |
| Catching optimistic locking error but returning `200 OK` | Client thinks update succeeded | Return conflict page or `409`/`412` status per contract |
| Automatically swapping stale version for latest version and saving | Defeats conflict control | Ask user to review and submit a new request |
| Testing only with mocked repositories | Does not verify real version predicates | Add integration tests with JPA and database |
| Using pessimistic locks while users keep forms open | Holds locks long, causing blocking and deadlocks | Use optimistic locking for long-lived forms |
| Using `@Version` while bulk updates skip version updates | Bypasses entity concurrency checks | Add version predicate, increment version, and check row count manually |
| Treating version as authorization proof | Users can forge versions | Check authentication and authorization independently |

## 17. Process for Implementing an Update Flow with Conflict Control

When building a book edit screen, follow this order:

1. Identify fields users are allowed to edit and validation rules.
2. Add the `@Version` field to the entity and database migration.
3. Create form object/command with a concurrency token; do not bind directly to entity.
4. On GET form, load current data and version and place them in the Model.
5. Template submits version via a hidden field alongside editable fields.
6. Controller retrieves actor from security context, validates, and builds the command.
7. Service loads entity in a transaction, checks permissions, and compares the submitted version.
8. Update entity; let JPA re-check version on flush/commit.
9. Map stale version or optimistic locking exceptions into a conflict response.
10. Display submitted and latest data; allow reloading or deliberate merging.
11. Test stale forms and competing transactions against a real database.

Conflict control is part of the update contract, not merely an ORM detail. MVC carries the concurrency token from form rendering to the POST request; the Service verifies which version the user edited; `@Version` protects the window between read and write; and the Controller returns feedback so users can resolve concurrent changes. When all of these steps are clearly designed, a book management application can prevent lost updates without locking records for the entire time users are editing.
