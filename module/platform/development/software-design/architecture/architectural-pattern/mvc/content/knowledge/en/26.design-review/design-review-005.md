# Reviewing Errors, Security, and Feedback Experience

## 1. Goal of an MVC review pass

A solid Model–View–Controller design must handle both the success path and failure scenarios properly. Users can submit invalid data, lack permissions, act on deleted resources, resubmit forms multiple times, or encounter database and external-service failures. Reviewing only the happy path misses the highest-impact risks.

A review should answer three groups of questions:

- **Errors:** How does the system classify, handle, and translate errors into responses? Are errors swallowed, turned into false successes, or leaking internal details?
- **Security:** Where are identity and permissions verified? Is input constrained, output encoded for the right context, and resource access protected against privilege escalation?
- **Feedback experience:** Do users understand what happened, what to fix, and how to proceed? Are messages timely, consistent, and suited to HTML or API clients?

In web MVC, the Controller is the boundary receiving requests and producing responses. The Model/Application layer executes business rules and permissions. The View presents results. A review must verify contracts across layers so errors are handled at the right place and final responses remain safe.

## 2. Starting from request flow and trust boundaries

Before reading individual classes, trace the request flow of the feature under review:

~~~mermaid
flowchart TD
    U[Browser or API client] --> N[Network / Reverse proxy]
    N --> F[Filter chain and Security]
    F --> D[DispatcherServlet / Routing]
    D --> B[Binding and Validation]
    B --> C[Controller]
    C --> A[Application Service]
    A --> P[Authorization Policy and Domain Rules]
    P --> R[Repository / External Gateway]
    R --> A
    A --> C
    C --> H[Exception Handler / Response Mapping]
    H --> V[View or JSON response]
    V --> U
~~~

At each boundary, identify which data is trusted and which responsibilities must execute:

| Boundary | Review question |
|---|---|
| Browser → server | Can requests be tampered with, replayed, or sent directly bypassing the UI? |
| Security filter → Controller | Are authentication, CSRF, and request-level authorization applied? |
| Binding → Controller | Are types, sizes, formats, and permitted fields constrained? |
| Controller → Service | Are a clear command and verified identity passed? |
| Service → Model/Repository | Are object-level permissions and invariants checked before side effects? |
| Server → View/client | Do responses have safe status codes, content, encoding, and messages? |

Never treat hidden form fields, disabled buttons, or hard-to-guess URLs as security proof. Clients can craft arbitrary requests. The server must enforce every safeguard on every call path.

## 3. Classifying errors before choosing how to respond

Do not handle every error with a 500 page or a generic "Something went wrong" notice. Error classification determines the right HTTP status, message, and next action.

| Error category | Example | Typically appropriate handling |
|---|---|---|
| Binding / validation | Missing title, malformed date, string exceeds limit | Re-render form with field-specific errors; API returns 400 or 422 per contract |
| Authentication | Not logged in or invalid token | Prompt login or return 401 for APIs |
| Authorization | Logged in but lacks permission | Return 403; may use 404 if policy hides resource existence |
| Not found | ID does not exist or is outside visible scope | Return 404 with appropriate content |
| Business conflict | Duplicate ISBN, invalid state transition | Return business error; APIs often use 409 for state conflicts |
| Rate limit / payload too large | Too many requests or oversized payload | Return 429 or 413 respectively |
| Dependency failure | Database timeout, partner service unavailable | Safe response such as 503/502 depending on cause and gateway; log/trace |
| Unexpected failure | Unexpected null, programming bug | Return generic 500, record correlation ID, investigate internally |

HTTP statuses must reflect real contracts. Never pick a status just to make tests pass. For HTML forms, validation errors typically re-render the same page with 200 or 400 depending on product convention; what matters is showing errors clearly without causing side effects. For APIs, choose 400 or 422 for validation and apply it consistently.

## 4. Distinguishing input validation from business invariants

Input validation catches data users can immediately fix at the UI boundary: required fields, lengths, date formats, email formats, or page limits. Business invariants protect domain state regardless of whether commands come from web, API, batch jobs, or message consumers.

Example:

- The form validates `title` is non-blank so users get feedback right next to the field.
- The Domain Model ensures a `Book` cannot be constructed with a blank title.
- The Application Service verifies the ISBN is unused and handles conflicts.
- The database enforces a unique constraint to protect uniqueness under concurrent requests.

Do not put validation solely in JavaScript or HTML `required`; client-side validation only aids UX. The server must validate again because requests can be sent directly.

### Example Form DTO and Controller

~~~java
public record CreateBookForm(
        @NotBlank(message = "Title must not be blank")
        @Size(max = 200, message = "Title must be at most 200 characters")
        String title,

        @NotBlank(message = "ISBN must not be blank")
        String isbn
) {}

@Controller
@RequestMapping("/books")
public class BookController {
    private final BookService books;

    public BookController(BookService books) {
        this.books = books;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateBookForm form,
            BindingResult errors,
            RedirectAttributes redirect) {
        if (errors.hasErrors()) {
            return "books/form";
        }

        try {
            books.create(new CreateBookCommand(form.title(), form.isbn()));
            redirect.addFlashAttribute("message", "Book created successfully.");
            return "redirect:/books";
        } catch (DuplicateIsbnException exception) {
            errors.rejectValue(
                    "isbn", "book.isbn.duplicate",
                    "This ISBN is already in use.");
            return "books/form";
        }
    }
}
~~~

`BindingResult` must immediately follow the validated parameter so Spring attaches errors to the right form. `BookService` must still protect invariants without assuming the Controller is its sole caller. Imports and domain classes are omitted in this example.

The review must also verify that database unique-constraint failures translate into controlled business errors. Calling only `existsByIsbn()` before inserting still allows two concurrent requests to see the ISBN as unused.

## 5. Reviewing exception handling

Exceptions are a technical mechanism for signaling conditions; they are not user-facing responses. Controllers or exception handlers convert exceptions into appropriate HTTP/HTML contracts.

For HTML pages, `@ControllerAdvice` can handle shared errors:

~~~java
@ControllerAdvice
public class WebExceptionHandler {
    @ExceptionHandler(BookNotFoundException.class)
    public ModelAndView handleNotFound(BookNotFoundException exception) {
        ModelAndView result = new ModelAndView("errors/404");
        result.setStatus(HttpStatus.NOT_FOUND);
        result.addObject(
                "message", "Book not found or you cannot view this resource.");
        return result;
    }
}
~~~

The message intentionally excludes IDs, query details, or internal context. If policy avoids distinguishing "does not exist" from "unauthorized," a unified 404 response prevents leaking resource existence.

For REST APIs, `ProblemDetail` can be returned:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(BookNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound() {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Resource not found");
        problem.setDetail("The book does not exist or cannot be accessed.");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
~~~

Do not force the same response format on every client when product contracts differ. HTML needs Views, field errors, and guidance to continue; APIs need status codes, stable error codes, and machine-readable structures.

### Signs of problematic exception handling

- `catch (Exception)` returning "success" or an empty response.
- Catching an exception without logging, rethrowing, or notifying the caller.
- Returning `exception.getMessage()` directly to users.
- Exposing stack traces, SQL, table names, file paths, or internal hostnames.
- A catch-all `@ControllerAdvice` turning programming bugs into 400.
- Using exceptions for normal control flow, such as search returning zero matches.

Catch only error types the current layer can meaningfully handle. If recovery is impossible here, let the exception propagate to the appropriate handler and record it thoroughly on the server.

## 6. Reviewing authentication and authorization

Authentication answers "who is calling?" Authorization answers "what is this caller allowed to do on which resource?" These two checks are independent and must be reviewed separately.

At each endpoint, check:

1. Does the endpoint require login?
2. Is action-level permission verified on the server?
3. Is object-level permission verified on the specific resource?
4. Are queries scoped by tenant/owner where needed?
5. Do side effects occur only after permission checks succeed?

For example, `BOOK_EDIT` may grant the general ability to edit books; it does not prove the user may edit every book. The Application Service needs to check ownership, tenant, or management policies on the loaded object.

~~~java
@PreAuthorize("hasAuthority('BOOK_EDIT')")
public void rename(Actor actor, BookId id, RenameBookCommand command) {
    Book book = books.findByIdAndTenantId(id, actor.tenantId())
            .orElseThrow(BookNotFoundException::new);
    bookPolicy.requireCanEdit(actor, book);
    book.rename(command.title());
    books.save(book);
}
~~~

This illustrates method-level action permissions and object-level policy. `Actor` must come from the authenticated identity, never trusting `userId` or `tenantId` from hidden fields or query parameters. Repository scoping reduces the risk of loading across tenants; the policy still checks concrete permissions.

### Checking for IDOR

Insecure Direct Object Reference occurs when a client modifies an ID in the URL or body and the server acts on an object the client is not authorized to access.

Cases to inspect closely:

- Does `GET /orders/{id}` check owner/tenant?
- Does `POST /books/{id}/publish` check permissions on that specific book?
- Do export endpoints scope data by actor?
- If the service is invoked from a job or another API, does it still enforce the policy?

Never rely on hard-to-guess UUIDs, hidden buttons, or JavaScript permission checks. Permission checks must execute on the server for every protected read or write.

## 7. Checking CSRF, XSS, and injection

Three vulnerability classes closely tied to Views and Controllers:

| Risk | Review checkpoints |
|---|---|
| CSRF | Are state-changing requests protected with tokens or appropriate mechanisms? Do cookies/sessions use SameSite and sound security settings? |
| XSS | Is user data output-encoded for HTML, attribute, URL, or JavaScript contexts? Do any templates render raw/unescaped HTML? |
| SQL injection | Do queries use parameter binding/prepared statements? Is user input concatenated into SQL or non-allowlisted column names? |

For applications using session cookies, keep CSRF protection on state-changing operations. Never convert POST to GET just to sidestep CSRF errors. If an API endpoint uses bearer tokens not sent automatically by browsers, protections may differ; base decisions on the real threat model and configuration.

In templates, prefer default escaping. Render unescaped HTML only when content has been cleaned by an appropriate sanitizer for a clear product reason. Never place user strings into JavaScript bodies or navigation URLs without validation/controls.

For databases, use query parameters. If sort columns or directions are user-selectable, map inputs against an allowlist of column names and enums; parameter placeholders cannot replace SQL identifiers.

## 8. Checking mass assignment and overly broad input

Never bind requests directly onto Domain Entities or persistence entities with sensitive fields. Clients can supply extra fields not rendered in the UI, such as `role`, `ownerId`, `tenantId`, `approved`, `price`, or `createdBy`.

Use a Form DTO or Command containing only fields allowed to change:

~~~java
public record UpdateBookForm(
        @NotBlank String title,
        @Size(max = 5000) String description
) {}
~~~

The Controller converts permitted fields into a command; the Service obtains Actor, owner, and tenant from trusted sources, then checks policy. Never call `BeanUtils.copyProperties(request, entity)` blindly if the request can carry privileged attributes.

Reviews must also check bounds on body size, collection element counts, query length, page size, and upload file types. Bounds protect both correctness and resistance to resource exhaustion.

## 9. Evaluating user responses and messages

A good response tells users:

- Whether the operation succeeded.
- Which fields need fixing and why.
- Whether data was saved.
- How to retry, log in, or contact support.
- Whether an operation is still running or completed.

Messages should be specific without exposing internal information. Examples:

| Situation | Poor feedback | Helpful feedback |
|---|---|---|
| Missing title | "Invalid input" | "Enter a book title." and focus the title field |
| Duplicate ISBN | "Operation failed" | "This ISBN is already in use. Check the ISBN or open the existing book." |
| Expired session | "403 error" | Prompt to log in again and preserve form data if safe |
| Unauthorized | "Access denied: role BOOK_ADMIN missing" | "You do not have permission to perform this action." |
| Service unavailable | "NullPointerException" | "Unable to complete right now. Try again later." with a reference ID |

Do not include internal role names, other users' IDs, stack traces, or security details in messages. Avoid confirming whether an email/account exists if that enables account enumeration.

### Preserving form input on errors

On validation errors, users should not have to re-enter the entire form. Return the View with the bound form and field-level errors. Do not store passwords, verification codes, or sensitive data in flash/session unnecessarily.

On success, Post/Redirect/Get prevents page refresh from resubmitting POST:

~~~java
redirectAttributes.addFlashAttribute(
        "message", "Book updated successfully.");
return "redirect:/books/" + id;
~~~

Flash attributes live briefly for the next navigation only. Never pass secrets or sensitive personal data in query strings.

## 10. Considering retries, duplicate submissions, and side effects

Users can double-click buttons, browsers can resend requests after timeouts, or proxies can retry calls. The review should ask whether an operation can run twice.

For creating orders, payments, invitations, or publishing documents:

- Submit buttons should show a processing state to reduce accidental double clicks.
- The server still needs idempotency protection; client-side disabled states are insufficient.
- Use idempotency keys or unique business keys where appropriate.
- Transactions must protect related data updates.
- Sending emails or publishing messages should consider outbox/after-commit to avoid side effects if a transaction rolls back.
- Never auto-retry non-idempotent operations without knowing whether the prior call succeeded.

A "try again" message should only appear when retrying is safe or the user is guided on checking status before resubmitting.

## 11. Feedback for asynchronous operations

For exports, imports, or large file processing, the HTTP request may create a job and return a tracking ID. The UI needs clear states such as queued, running, succeeded, and failed.

The review should verify:

- Is the Job ID bound to owner/tenant and checked for permission when reading status?
- Can users see progress or last updated timestamp?
- Do failures show safe messages and next actions?
- Can jobs be submitted or executed redundantly?
- Can users cancel tasks; does cancellation actually stop the worker?
- Do tasks hold onto `HttpServletRequest`, sessions, or mutable singleton state after the request finishes?

Avoid infinite loading spinners. If exact progress cannot be determined, show an in-progress state and provide refresh or completion notification mechanisms.

## 12. Logging, correlation IDs, and sensitive data

User-facing responses should be concise; internal logs need enough context to investigate. Both sides can be linked via a request ID or trace ID.

Logs should record:

- Correlation/trace ID.
- Normalized route or operation.
- Actor ID in a privacy-compliant form if needed for investigation.
- Error category, status, and originating component.
- Processing duration and involved dependencies.
- Outcome or stable error code.

Never log passwords, tokens, cookies, session IDs, API keys, card details, or full request bodies by default. Mask/redact personal data and restrict log access.

When logging untrusted data, strip or encode newlines and control characters to prevent log injection. Do not put arbitrary user strings into metric labels, as cardinality can explode.

## 13. Evaluating errors across HTML and API experiences

HTML and API share the same business rules but differ in response contracts:

| Situation | HTML MVC | REST API |
|---|---|---|
| Validation failure | Re-render form, preserve safe values and field errors | 400/422 with per-field error list |
| Unauthenticated | Redirect to login or appropriate page | 401 with challenge/response per auth scheme |
| Forbidden | 403 or 404 page per policy | 403 or 404 per policy |
| Not found | 404 View | 404 JSON error |
| Business conflict | Render form/conflict notice | 409 with stable error code |
| Unexpected error | Generic 500 page with request reference | 500 with safe Problem Details |

Do not redirect API clients to an HTML login page when the API contract requires 401. Do not return a JSON stack trace to browsers just because a server error occurred. The same exception can map differently by client type, while causes and security policies remain consistent.

## 14. Building a scenario-based review matrix

Instead of reading classes in isolation, enumerate success, failure, and attack scenarios:

| Scenario | Expected behavior | Evidence to look for |
|---|---|---|
| Valid request | Use case runs once and returns proper response | Controller, Service tests, integration test |
| Missing required field | No side effects; error bound to right field | Form validation test and verify Service uncalled |
| Wrong data type | Clear binding error, contract-compliant response | MockMvc test |
| Unauthenticated | Request blocked per policy | Security integration test |
| Missing action permission | Rejected before side effects | Method/request authorization test |
| ID belongs to another user/tenant | Cannot read or modify resource | Object policy and tenant-scoped repository test |
| Missing/invalid CSRF token | POST rejected when CSRF enabled | Security MockMvc test |
| XSS payload | Content encoded, scripts do not execute | Template test and security review |
| Duplicate ISBN | Conflict mapped to field error or 409 | Service/repository test |
| Database timeout | Safe response, error logged | Exception mapping and observability test |
| Double submit | Does not create two unintended results | Idempotency/concurrency test |
| Background job failure | Job transitions to failed, user knows next steps | Job status test and ownership check |

Reviews should link each risk to a test, code path, or documented risk acceptance. If evidence cannot be found, record an open question rather than assuming protection exists.

## 15. Classifying findings by severity

Not every issue should block a release. Evaluate by impact, exploitability, user scope, and recoverability.

| Severity | Example | Review action |
|---|---|---|
| Critical | Cross-tenant data leak, authorization bypass on sensitive actions, credential exposure | Block merge/release until fixed |
| High | IDOR, CSRF on critical actions, mass assignment changing role/owner | Require fix before release |
| Medium | Business errors returning wrong status, missing notices causing users to resubmit | Fix before release or define clear mitigation plan |
| Low | Unclear wording, minor accessibility issue, non-essential log field missing | Log and prioritize per schedule |

Severity depends on context. A minor messaging defect becomes severe if it causes users to repeat financial transactions; a distinct 404 can leak sensitive resource existence in multi-tenant systems.

## 16. Pre-merge review checklist

### Errors and consistency

- [ ] Binding errors and validation errors are distinguished from business errors.
- [ ] Invariants are enforced in Model/Application layers, not only in the View.
- [ ] Exceptions map to contract-compliant statuses and responses.
- [ ] Exceptions are never swallowed or turned into false successes.
- [ ] Unexpected errors never expose stack traces, SQL, or internal details.
- [ ] Side effects do not happen when validation or authorization fails.

### Security

- [ ] Authentication and action authorization are enforced on the server.
- [ ] Object-level authorization and tenant scoping are enforced.
- [ ] Form DTOs allow only necessary fields; no mass assignment.
- [ ] CSRF is protected according to the authentication model.
- [ ] Output encoding and parameterized queries are used.
- [ ] Payload sizes, page sizes, uploads, and request rates are bounded.
- [ ] Logs and responses exclude secrets and sensitive data.

### Feedback experience

- [ ] Messages state clearly what happened and how to proceed.
- [ ] Validation errors attach to the right fields and preserve safe input.
- [ ] Success flows use PRG where appropriate.
- [ ] Loading, empty, success, and failure states are designed.
- [ ] Retries are safe; non-idempotent operations guard against duplicate submissions.
- [ ] HTML and APIs receive appropriate response types.
- [ ] Error messages are keyboard-accessible and screen-reader friendly.

### Testing evidence

- [ ] Tests exist for valid paths and invalid inputs.
- [ ] Tests cover missing authentication/permissions and cross-object access.
- [ ] CSRF tests exist if session cookies are used.
- [ ] Exception mapping and response format tests exist.
- [ ] Concurrency/idempotency tests exist for operations at risk of repeat execution.

## 17. Examples of actionable review comments

Good comments specify location, risk, and acceptance conditions:

**Finding:** Endpoint `POST /books/{id}/publish` checks only `BOOK_PUBLISH`, then loads the book via `findById(id)`. There is no visible tenant or object-level permission check.

**Impact:** Users with publish permission on some books could guess IDs of books belonging to another tenant. If policy is not enforced in the use case, the endpoint risks IDOR.

**Required:** Load the book by ID and the authenticated Actor's tenant, enforce object policy before transitioning state, and add a two-tenant test proving cross-tenant requests are rejected with no side effects.

**Finding:** On duplicate ISBN, the Controller returns a generic 500 error page.

**Impact:** Users do not know which field to fix; routine business errors get logged as system errors.

**Required:** Map `DuplicateIsbnException` to a field error or API 409 per contract, preserve safe form values, and test concurrent creation requests.

## 18. Common review mistakes

- **Checking only the happy path:** skipping error branches and attack conditions.
- **Treating client-side validation as security:** direct requests can send arbitrary payloads.
- **Checking only roles without object checks:** leads to IDOR or cross-tenant access.
- **Using catch-all handlers for generic responses:** hides bugs and corrupts statuses.
- **Displaying exception messages to users:** can leak SQL, paths, or internal details.
- **Disabling submit buttons and assuming no double submits:** clients can send multiple requests.
- **Returning 200 for every error:** clients, monitoring, and users cannot tell outcomes apart.
- **Returning 403 in every case:** sometimes leaks resource existence that policy meant to hide.
- **Logging full requests:** risks exposing tokens, passwords, and personal data.
- **Judging UX solely by wording:** ignoring focus, accessibility, loading states, and recovery.

## 19. Conclusion

Reviewing errors, security, and feedback experience must begin from the full request lifecycle, from trust boundaries to final responses. Proper error classification guides exception handlers, status codes, and messages. Authentication, action permissions, object-level authorization, CSRF, output encoding, input constraints, and tenant scoping protect resources on the server. The View must provide clear feedback, preserve safe input, support controlled retries, and avoid exposing internal details.

A good review always ties findings to concrete scenarios, impact, responsible locations, and test evidence. When error paths and security boundaries are verified alongside the happy path, an MVC application becomes both more reliable and clearer for users recovering from failures.
