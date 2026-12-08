# Operation Authorization and Handling Non-Existent Data

In a book management example following **MODEL_VIEW_CONTROLLER**, users can view the catalog, search books, create or update book titles, borrow books, and track loans. These operations are not available equally to every user. Unauthenticated guests may view the public catalog; members can borrow books and view their own loans; librarians manage book titles and the borrowing/returning workflow; administrators manage sensitive administrative actions.

An MVC application must check permissions on the server side for every request and every resource. Hiding buttons in the View only improves UI usability; it does not stop users from crafting requests directly. At the same time, when a book ID or loan does not exist, the application must return a consistent result such as **404 Not Found**, rather than returning empty data, null, or an unclear server error.

This lesson explains how to design a permission matrix, protect endpoints and owner-scoped data, retrieve identity from the security context, handle non-existent resources, and test authorized, denied, and not-found scenarios in a Spring MVC application.

## 1. Identifying Roles and Operations in the Book Management System

Before writing annotations or Spring Security configuration, list the operations the system provides. A simple example has three roles:

- **MEMBER:** view public catalog, borrow books, and view own loans.
- **LIBRARIAN:** create and update book titles, manage loanable copy counts, and confirm borrow/return workflows.
- **ADMIN:** manage users, roles, and sensitive administrative operations.

Illustrative permission matrix:

| Operation | Guest | MEMBER | LIBRARIAN | ADMIN |
| --- | --- | --- | --- | --- |
| View public book catalog | Allow | Allow | Allow | Allow |
| View public book details | Allow | Allow | Allow | Allow |
| Create book title | Deny | Deny | Allow | Allow |
| Edit book title information | Deny | Deny | Allow | Allow |
| Delete/hide book title | Deny | Deny | Per policy | Allow |
| Create loan for self | Deny | Allow | Per business rule | Allow |
| View own loans | Deny | Allow | Allow | Allow |
| View another member's loans | Deny | Deny | Per duty | Allow |
| Manage user roles | Deny | Deny | Deny | Allow |

The matrix must be adapted to actual library policy. For instance, some libraries allow librarians to delete book titles only when no copies remain borrowed; some systems only allow hiding books from the catalog. Role permissions define action groups, while business rules determine whether an action is valid given the resource's current state.

## 2. Distinguishing Authentication and Authorization

These two concepts answer different questions:

- **Authentication:** who is the request coming from? For example, which member account is the user signed in with?
- **Authorization:** is that user permitted to perform this specific action on this resource? For example, can the member view loan ID 501 or only their own loans?

A user being successfully logged in does not mean they are permitted to perform every operation. A member may be authenticated yet still lack permission to create book titles or change user roles.

In Spring Security, after successful authentication, identity and authorities are placed in SecurityContext. Controllers can obtain the principal from the context:

~~~java
public record AppPrincipal(
        UserId userId,
        String username
) {}
~~~

~~~java
@GetMapping("/my/loans")
public String myLoans(
        @AuthenticationPrincipal AppPrincipal principal,
        Model model) {
    model.addAttribute(
            "loans",
            loanQuery.findForBorrower(principal.userId())
    );
    return "loans/mine";
}
~~~

userId is taken from the authenticated principal, not from a hidden field or query parameter sent by the browser. This prevents users from altering userId in the request to request another account's data.

## 3. Protecting Routes at the HTTP Boundary

With Spring Security, permissions can be declared by HTTP method and URL pattern in SecurityFilterChain. For example:

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/books", "/books/*")
                            .permitAll()
                        .requestMatchers(HttpMethod.POST, "/books/*/loans")
                            .hasAnyRole("MEMBER", "LIBRARIAN", "ADMIN")
                        .requestMatchers(HttpMethod.POST, "/books/**")
                            .hasAnyRole("LIBRARIAN", "ADMIN")
                        .requestMatchers(HttpMethod.PUT, "/books/**")
                            .hasAnyRole("LIBRARIAN", "ADMIN")
                        .requestMatchers(HttpMethod.DELETE, "/books/**")
                            .hasRole("ADMIN")
                        .requestMatchers("/admin/**")
                            .hasRole("ADMIN")
                        .requestMatchers("/my/loans", "/my/loans/**")
                            .hasAnyRole("MEMBER", "LIBRARIAN", "ADMIN")
                        .anyRequest()
                            .authenticated()
                )
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
~~~

The example permits reading the public catalog, requires librarian or admin for creating/updating books, and allows only admins to delete books. Remaining endpoints require authentication. Applications can replace formLogin with an appropriate authentication mechanism.

hasRole("ADMIN") normally checks authority ROLE_ADMIN; keep role naming consistent when creating accounts. Route configuration is the first layer of defense and makes policy easy to see. However, URL patterns cannot fully express record-level permissions, such as members viewing only loans they created themselves.

## 4. Checking Permissions in Use Cases and Per Resource

Method security can be used to guard business actions:

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

~~~java
@Service
public class BookCommandService {
    private final BookRepository books;

    public BookCommandService(BookRepository books) {
        this.books = books;
    }

    @PreAuthorize("hasAnyRole('LIBRARIAN', 'ADMIN')")
    @Transactional
    public BookId create(CreateBookCommand command) {
        Book book = Book.create(
                command.isbn(),
                command.title(),
                command.author()
        );
        return books.save(book).id();
    }

    @PreAuthorize("hasAnyRole('LIBRARIAN', 'ADMIN')")
    @Transactional
    public void update(BookId id, UpdateBookCommand command) {
        Book book = books.findById(id)
                .orElseThrow(() -> new BookNotFoundException(id));
        book.updateDetails(command.title(), command.author());
        books.save(book);
    }

    @PreAuthorize("hasRole('ADMIN')")
    @Transactional
    public void remove(BookId id) {
        Book book = books.findById(id)
                .orElseThrow(() -> new BookNotFoundException(id));
        book.archive();
    }
}
~~~

Method security ties policies to business operations, even when invoked from another Controller. Secured methods must be called through a Spring proxy; calling a secured method from another method in the same instance (self-invocation) can bypass the proxy. For complex resource-based authorization logic, explicitly call a permission policy/service inside the use case.

Do not rely solely on @PreAuthorize on one Controller and assume every other caller is safe. Use cases may be invoked from another REST controller, a background job, or an internal flow. Permission rules must sit at a boundary that all call paths pass through.

## 5. Role-Based Permissions vs. Object-Level Permissions

Role-based access control (RBAC) answers which group a user belongs to and what kinds of actions that group can perform. Many resources also need object-level permission checks:

- Members can view only their own loans.
- Librarians can operate only within their assigned branch.
- Users can edit only their own profile.
- A book title can be viewed publicly, yet only librarians can edit it.

Example repository providing a query by loan ID and borrower:

~~~java
public interface LoanRepository {
    Optional<Loan> findByIdAndBorrowerId(
            LoanId loanId,
            UserId borrowerId
    );
}
~~~

The query service returns only loans belonging to the currently logged-in member:

~~~java
@Service
public class LoanQuery {
    private final LoanRepository loans;

    public LoanQuery(LoanRepository loans) {
        this.loans = loans;
    }

    @PreAuthorize("#p1 == authentication.principal.userId()")
    public LoanDetailView getMine(LoanId loanId, UserId borrowerId) {
        Loan loan = loans.findByIdAndBorrowerId(loanId, borrowerId)
                .orElseThrow(() -> new LoanNotFoundException(loanId));
        return LoanDetailView.from(loan);
    }
}
~~~

If member A tries swapping the ID to view member B's loan, the query returns no record and the application can return 404. This scoped query avoids revealing whether another user's loan exists.

For librarians or admins permitted to view multiple loans, provide a separate use case protected by role and branch scope. Do not drop the owner condition from the "my loans" endpoint just to reuse it for an admin screen.

## 6. Do Not Trust Client-Supplied IDs or Roles

All of the following values can be altered by users:

- userId, borrowerId, or ownerId in query strings, URLs, or JSON.
- Hidden fields such as role, isAdmin, branchId, or approved.
- Hidden or disabled buttons in the View.
- State displayed in JavaScript.
- A record ID submitted in a form.

The server can accept bookId from the URL because that is the resource the user wants to access, yet it must query and verify permissions on the record. For borrowing a book, the borrower must come from the principal:

~~~java
@PostMapping("/books/{id}/loans")
public String borrow(
        @PathVariable long id,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes flash) {
    loanService.borrow(
            new BookId(id),
            principal.userId()
    );
    flash.addFlashAttribute("message", "Book borrow request created.");
    return "redirect:/my/loans";
}
~~~

The client sends only the book ID. The server determines the borrower from the principal, checks whether the book exists and is available to borrow, and creates the loan tied to the right member.

## 7. Handling Non-Existent Data with Optional and Meaningful Exceptions

When looking up a book by ID, the repository should make absence explicit:

~~~java
public interface BookRepository {
    Optional<Book> findById(BookId id);
}
~~~

Do not return null and force Controllers to check everywhere. Create a domain-meaningful exception:

~~~java
public class BookNotFoundException extends RuntimeException {
    public BookNotFoundException(BookId id) {
        super("Book not found: " + id.value());
    }
}
~~~

The use case or query service converts missing results into exceptions:

~~~java
public BookDetailView getDetail(BookId id) {
    Book book = books.findById(id)
            .orElseThrow(() -> new BookNotFoundException(id));
    return BookDetailView.from(book);
}
~~~

The Controller does not have to repeat `if (book == null)` across every endpoint. An exception handler can map this case into an appropriate response or error page.

Do not return a default object or an empty list when a single resource does not exist. `GET /books/123` means something different from `GET /books?author=...` with no matches:

- Single resource not found by ID: typically 404 Not Found.
- Valid list search with no matching items: typically returns 200 OK with an empty list.

## 8. Distinguishing 401, 403, 404, and 409

Status codes must reflect the exact cause:

| HTTP Code | Meaning | Book Management Example |
| --- | --- | --- |
| 400 Bad Request | Malformed request or invalid data | Missing ISBN or invalid borrow quantity |
| 401 Unauthorized | Unauthenticated or invalid credentials | Guest calling an endpoint requiring login |
| 403 Forbidden | Authenticated but lacking permission | Member calling an API to create a book title |
| 404 Not Found | No resource matches the request | Non-existent book ID |
| 409 Conflict | Resource exists but current state conflicts with action | Book is archived or no copies remain available to borrow |

The name 401 Unauthorized is easily confused: this code usually means the request is unauthenticated. 403 Forbidden indicates the server knows who the caller is but denies permission. In HTML applications using form login, Spring Security typically redirects guests to the login page instead of returning 401 directly; in REST APIs, an entry point can be configured to return 401.

### When to Return 403 vs. 404 for Resources the Caller Cannot View?

If a resource exists but the caller lacks permission, there are two common policies:

- Return 403 when the product permits users to know the resource exists but denies access.
- Return 404 when hiding the resource's existence is desired, such as a loan belonging to another member.

Choose a consistent policy per resource type and ensure responses, timing, or messages do not inadvertently leak data. The `findByIdAndBorrowerId` query is one way to implement the 404 policy for out-of-scope resources.

## 9. Mapping Exceptions to HTTP Responses

For REST APIs, `@RestControllerAdvice` can translate exceptions into structured responses. For example, Spring Framework 6 supports ProblemDetail:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    ResponseEntity<ProblemDetail> handleBookNotFound(
            BookNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Book title not found."
        );
        problem.setTitle("Resource not found");
        problem.setProperty("code", "BOOK_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(BookNotAvailableException.class)
    ResponseEntity<ProblemDetail> handleBookUnavailable(
            BookNotAvailableException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "No copies of this book are currently available to borrow."
        );
        problem.setTitle("Operation cannot be completed");
        problem.setProperty("code", "BOOK_NOT_AVAILABLE");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
~~~

Responses should contain only information needed by the client. Do not expose stack traces, SQL queries, file paths, or internal details in public error payloads. Investigative details should be logged server-side with a correlation ID and stripped of sensitive authentication data.

AccessDeniedException and unauthenticated errors are typically handled in the Spring Security filter chain before reaching the Controller. Therefore, do not assume every 401/403 error is caught by `@RestControllerAdvice`. Configure AuthenticationEntryPoint and AccessDeniedHandler or appropriate form-login handling.

## 10. Returning Error Pages for HTML MVC Applications

For server-rendered pages, return a friendly error template:

~~~java
@ControllerAdvice
public class HtmlErrorHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public ModelAndView bookNotFound() {
        ModelAndView view = new ModelAndView("errors/404");
        view.setStatus(HttpStatus.NOT_FOUND);
        view.addObject(
                "message",
                "The requested book title does not exist or has been removed from the catalog."
        );
        return view;
    }
}
~~~

The errors/404 template should include a link back to the catalog, a clear message, and avoid exposing technical exceptions. The handler explicitly sets the HTTP status to 404; merely naming the View errors/404 does not automatically give the response a 404 status. The two HTML and API examples above show mappings for two endpoint types; if both coexist, scope the advice with basePackages or assignableTypes so they do not compete over the same exception across the whole application. For example, place REST controllers in an api package with `RestControllerAdvice(basePackages = "com.example.web.api")` and HTML controllers in an html package with `ControllerAdvice(basePackages = "com.example.web.html")`.

For successful form requests, the Post/Redirect/Get pattern prevents re-submitting the operation when the user reloads the page:

~~~java
@PostMapping("/books")
public String create(
        @Valid @ModelAttribute("form") BookForm form,
        BindingResult result,
        RedirectAttributes flash) {
    if (result.hasErrors()) {
        return "books/new";
    }
    BookId id = bookCommandService.create(form.toCommand());
    flash.addFlashAttribute("message", "Book title created.");
    return "redirect:/books/" + id.value();
}
~~~

If the book does not exist when opening the detail page, the handler returns the 404 page. If a user submits an update form for an ID that no longer exists, the server must also handle BookNotFoundException; never assume the record still exists simply because the form was previously displayed.

## 11. Handling Deletion and Resource States

In a book management system, hard-deleting a book title may be inappropriate if it already has loan history. Many applications use an archived status (ARCHIVED) or hide it from the catalog instead of deleting the record.

A delete/hide use case needs to verify:

- Whether the caller has the required role.
- Whether the book title exists.
- Whether copies are currently borrowed or open loans remain.
- Whether policy permits archiving or requires closing active transactions first.

Example:

~~~java
@PreAuthorize("hasRole('ADMIN')")
@Transactional
public void archive(BookId id) {
    Book book = books.findById(id)
            .orElseThrow(() -> new BookNotFoundException(id));

    if (loans.existsOpenLoanForBook(id)) {
        throw new BookHasOpenLoansException(id);
    }

    book.archive();
    books.save(book);
}
~~~

If the book exists yet has open loans, this is not a 404 error. The resource exists, but its current state disallows the action, so it can map to 409 Conflict. The check and update must be protected inside a transaction or appropriate concurrency mechanism to prevent a new loan from slipping in right after the check.

## 12. Distinguishing Non-Existent Resources from Empty Lists

In book management, the following cases have distinct meanings:

| Request | Appropriate Result |
| --- | --- |
| GET /books/99999 where ID does not exist | 404 Not Found |
| GET /books?author=Unknown with no matching books | 200 OK with empty list |
| GET /my/loans/501 when loan does not belong to current user | 404 if resource-hiding policy applies |
| GET /books/10 where book is archived and no longer public | 404 for public catalog or response per archive policy |
| POST /books by a member | 403 Forbidden or redirect to access-denied page in HTML apps |
| POST /books/10/loans when no loanable copies remain | 409 Conflict or corresponding business notice |

Do not use one generic empty response for every scenario. Clients need to know whether to display "no results yet", "resource not found", "insufficient permissions", or "current state does not permit this operation".

## 13. Testing Authorization Across Multiple Roles

Tests must verify both permitted paths and denied paths. Checking only that a member can view the catalog is insufficient; verify they cannot create, edit, or delete books.

Spring MockMvc example verifying a member cannot create a book title:

~~~java
@WebMvcTest(BookController.class)
class BookControllerSecurityTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    BookCommandService bookCommandService;

    @Test
    @WithMockUser(username = "member-a", roles = "MEMBER")
    void memberCannotCreateBook() throws Exception {
        mvc.perform(post("/books")
                        .with(csrf())
                        .param("isbn", "9780000000001")
                        .param("title", "Java Programming")
                        .param("author", "Nguyen An"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(bookCommandService);
    }
}
~~~

In real slice tests, import the Security configuration and related beans appropriately. If the application uses form login rather than an API, unauthenticated guest behavior may be a redirect to the login page; tests must match actual configuration.

Another test confirming a librarian can create a book:

~~~java
@Test
@WithMockUser(username = "librarian-1", roles = "LIBRARIAN")
void librarianCanCreateBook() throws Exception {
    given(bookCommandService.create(any())).willReturn(new BookId(42L));

    mvc.perform(post("/books")
                    .with(csrf())
                    .param("isbn", "9780000000001")
                    .param("title", "Java Programming")
                    .param("author", "Nguyen An"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/books/42"));

    verify(bookCommandService).create(any());
}
~~~

## 14. Testing Non-Existent Resources and Owner-Scoped Permissions

Not-found tests should verify status codes and error contracts:

~~~java
@Test
void missingBookReturns404() throws Exception {
    given(bookQuery.getDetail(new BookId(99999L)))
            .willThrow(new BookNotFoundException(new BookId(99999L)));

    mvc.perform(get("/api/books/99999"))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("BOOK_NOT_FOUND"));
}
~~~

For loans, test with two different members:

1. Member A requests A's loan and receives data.
2. Member A changes the ID to B's loan.
3. The query by loanId + borrowerId returns no record.
4. The API returns 404 under the resource-hiding policy.
5. None of B's data appears in the response or public logs.

Beyond MockMvc, include repository integration tests confirming `findByIdAndBorrowerId` genuinely filters by both conditions. A mock test only proves the Controller calls the right method; it does not prove the database query is free of missing predicates.

## 15. Checklist for Each Book Management Endpoint

Before completing an endpoint, check:

- Should the endpoint require login or be public per policy?
- Which roles are permitted to call each HTTP method?
- Are permissions checked per resource, branch, or owner?
- Is user identity retrieved from the principal/security context rather than request fields?
- Can requests contain forged IDs or roles?
- Are non-existent resources represented consistently with 404?
- Are empty lists distinguished from a missing single resource?
- Do conflicting business states return 409 or an appropriate error?
- Do error responses avoid exposing stack traces, SQL, and sensitive data?
- Are there tests for guests, members, librarians, admins, and different owners?
- Do POST forms have CSRF protection when using session cookies?
- Do delete endpoints check loan history and archival policies?

## 16. Process for Implementing Authorization and Not-Found Handling

When building a feature in the book management application:

1. List operations and allowed roles.
2. Identify public resources, owner-scoped resources, and branch-scoped resources.
3. Configure HTTP route permissions to block invalid requests early.
4. Guard use cases with method security or server-side authorization policies.
5. Retrieve user ID and tenant/branch context from authenticated identity.
6. Query resources by ID along with owner/scope predicates when needed.
7. Use Optional and meaningful exceptions to represent missing data.
8. Map errors to 400, 401, 403, 404, or 409 according to the exact cause.
9. Return error pages or ProblemDetail suited to HTML/API.
10. Test allowed roles, denied roles, missing resources, and cross-user access.

## Conclusion

In a book management MVC application, authorization must be defined by operation and resource scope. Spring Security protects routes and identity; use cases or method security control actions; and repositories restrict queries by owner when required. Non-existent data should be clearly represented with 404, empty search lists can still return 200 with an empty list, and conflicting business states can return 409. Combining consistent error responses with multi-role and multi-owner testing prevents unauthorized access and helps users understand the exact outcome of each operation.
