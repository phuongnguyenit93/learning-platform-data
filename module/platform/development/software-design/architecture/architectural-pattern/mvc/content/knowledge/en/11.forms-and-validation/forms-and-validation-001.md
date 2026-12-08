# Form Lifecycle from Display to Submission

## 1. Forms in the Web MVC Flow

In a Model–View–Controller application, a form is a way for users to submit data into the application. The View renders input fields and instructions; the browser collects values and sends an HTTP request; the Controller receives the request, binds data into an input object, coordinates validation and business logic, and then selects an appropriate response.

A book creation form typically goes through two main requests:

- `GET /books/new`: retrieves the form page and displays the initial fields.
- `POST /books`: submits the user-entered data for the application to validate and create the book.

If the data is invalid, the server returns the form page along with the entered values and error messages. If the operation succeeds, the server redirects to a result page. This is the basic lifecycle from display to submission.

## 2. The Complete Form Lifecycle

~~~mermaid
flowchart TD
    A[Browser sends GET /books/new] --> B[Controller prepares Form DTO and reference data]
    B --> C[View renders HTML form]
    C --> D[User enters and submits form]
    D --> E[Browser sends POST /books]
    E --> F[Routing and security checks]
    F --> G[Bind request into Form DTO]
    G --> H[Input data validation]
    H -->|Has errors| I[Return View with values and errors]
    I --> C
    H -->|Valid| J[Service enforces business rules]
    J -->|Business rule rejected| I
    J -->|Success| K[Persist data]
    K --> L[Redirect to GET]
    L --> M[Browser loads result page]
~~~

This flow can be extended for editing, searching, or multi-step processes. However, three layers of checks must be distinguished:

1. **Binding:** converting string-based data from the request into the data types expected by the application, such as `String` to `LocalDate` or UUID.
2. **Input validation:** checking required fields, length, format, and relationships between fields.
3. **Business rules:** checking conditions that depend on domain state or existing data, such as whether an ISBN is already in use or whether a book can be borrowed.

Binding and validation typically occur before calling the Service. Business rules must still be enforced in the Model/Service because data may arrive from an API, a background job, or another flow that does not use the form.

## 3. The GET Step: Preparing and Displaying the Form

When the user opens the book creation page, the Controller creates an empty or default-initialized Form DTO, loads reference data for selection fields, and returns the logical View name.

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookService bookService;

    public BookController(BookService bookService) {
        this.bookService = bookService;
    }

    @GetMapping("/new")
    public String showCreateForm(Model model) {
        model.addAttribute("form", new CreateBookForm());
        return "books/form";
    }
}
~~~

`form` is the attribute name the template will use. This object describes the input data to be collected; it is not an Entity persisted directly. For an edit form, the Controller usually loads the Entity or query data, maps it to a Form DTO, and places it in the model so the View displays the current values.

For example, a book edit form can be populated using `bookFormMapper.toForm(book)`. Avoid passing an entire Entity with persistence relationships into the form if the user is only allowed to edit a few fields.

## 4. Designing the Form DTO

A Form DTO (Data Transfer Object) defines the data contract that a form request is allowed to submit. It separates input data from the Domain Entity and prevents users from submitting internal properties such as `id`, `status`, `createdAt`, or `approvedBy` to modify them unintentionally.

For example, a book creation form only accepts title, author, ISBN, and publication date:

~~~java
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class CreateBookForm {
    @NotBlank(message = "Title must not be blank")
    @Size(max = 200, message = "Title must be at most 200 characters")
    private String title;

    @NotBlank(message = "Author name must not be blank")
    @Size(max = 120, message = "Author name must be at most 120 characters")
    private String authorName;

    @NotBlank(message = "ISBN must not be blank")
    private String isbn;

    @NotNull(message = "Please select a published date")
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate publishedDate;

    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }

    public String getAuthorName() { return authorName; }
    public void setAuthorName(String authorName) { this.authorName = authorName; }

    public String getIsbn() { return isbn; }
    public void setIsbn(String isbn) { this.isbn = isbn; }

    public LocalDate getPublishedDate() { return publishedDate; }
    public void setPublishedDate(LocalDate publishedDate) {
        this.publishedDate = publishedDate;
    }
}
~~~

`@NotBlank` checks that the string has content after trimming whitespace; `@Size` limits length; `@NotNull` requires a publication date value. `@DateTimeFormat` instructs Spring to convert a date string in ISO format `yyyy-MM-dd`, matching the value submitted by an HTML `input type="date"` field.

The example uses a JavaBean with a default constructor and getters/setters to illustrate property-based binding. A record or immutable DTO with a constructor binding mechanism appropriate for the Spring version can be used; what matters is explicitly defining which fields are allowed to bind.

## 5. The View Step: Binding HTML Fields to the Form DTO

Thymeleaf supports `th:object` to select the form object and `th:field` to bind each field to its corresponding property. The framework automatically generates `name`, `id`, and the display value by convention, and can re-display bound values after validation fails.

~~~html
<form th:action="@{/books}" th:object="${form}" method="post">
  <div>
    <label for="title">Title</label>
    <input id="title" type="text" th:field="*{title}"
           aria-describedby="title-error" />
    <p id="title-error" th:if="${#fields.hasErrors('title')}"
       th:errors="*{title}">Title error</p>
  </div>

  <div>
    <label for="authorName">Author</label>
    <input id="authorName" type="text" th:field="*{authorName}"
           aria-describedby="author-error" />
    <p id="author-error" th:if="${#fields.hasErrors('authorName')}"
       th:errors="*{authorName}">Author error</p>
  </div>

  <div>
    <label for="isbn">ISBN</label>
    <input id="isbn" type="text" th:field="*{isbn}"
           aria-describedby="isbn-error" />
    <p id="isbn-error" th:if="${#fields.hasErrors('isbn')}"
       th:errors="*{isbn}">ISBN error</p>
  </div>

  <div>
    <label for="publishedDate">Published Date</label>
    <input id="publishedDate" type="date"
           th:field="*{publishedDate}"
           aria-describedby="published-date-error" />
    <p id="published-date-error"
       th:if="${#fields.hasErrors('publishedDate')}"
       th:errors="*{publishedDate}">Published date error</p>
  </div>

  <button type="submit">Save Book</button>
</form>
~~~

`th:field="*{title}"` binds the field to `form.title`; `th:errors` displays errors attached to that property. Keep `id` and `label` associated so keyboard users and screen readers can identify the field.

For general errors not attached to a single field, a global error area can be displayed:

~~~html
<div th:if="${#fields.hasGlobalErrors()}" role="alert">
  <p th:each="error : ${#fields.globalErrors()}"
     th:text="${error}">Form error</p>
</div>
~~~

The browser may perform some checks such as `required`, `maxlength`, or `type="date"`. This assists user experience; requests can still be sent using other tools, so the server must re-validate.

## 6. The POST Step: Binding the Request to the Object

When the user submits the form, the browser sends name/value pairs in the request body. For example:

~~~http
POST /books
Content-Type: application/x-www-form-urlencoded

title=Clean+Architecture&authorName=Robert+Martin&isbn=9780132350884&publishedDate=2008-08-11
~~~

Spring MVC uses `@ModelAttribute` to bind request parameters into the Form DTO. This process includes reading values, finding matching properties, and converting to target types.

For example, `publishedDate=2008-08-11` is converted to `LocalDate`. If the client sends `publishedDate=tomorrow`, conversion fails and a binding error is recorded in `BindingResult`.

### Controller Receiving the Form

~~~java
import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@PostMapping
public String create(
        @Valid @ModelAttribute("form") CreateBookForm form,
        BindingResult bindingResult,
        Model model,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        return "books/form";
    }

    bookService.create(form);
    redirectAttributes.addFlashAttribute(
            "successMessage", "Book created successfully.");
    return "redirect:/books";
}
~~~

`BindingResult` must immediately follow the parameter being bound and validated (`form`) so Spring supplies errors for the right object. If omitted or placed incorrectly, binding/validation errors may be thrown as exceptions instead of allowing the Controller to return the form.

The example above assumes the method is inside `BookController` with `bookService` injected via constructor. If there is reference data such as a list of categories, the Controller must reload that data before returning `books/form`; attributes added only in GET do not automatically exist in POST.

## 7. Validation and Re-displaying Errors

Once binding finishes, Bean Validation checks the constraints declared on the Form DTO. If one or more constraints fail, `BindingResult` contains field-level errors and the Controller returns the form template.

Returning the View directly is crucial: the form object and `BindingResult` remain in the current request's model, allowing Thymeleaf to display the values entered by the user along with the corresponding errors.

Do not redirect immediately when validation fails. A redirect creates a new request, so the POST request's `BindingResult` is no longer available for the template to display. For validation errors, typically return the same View; for successful operations, redirect following PRG.

### Distinguishing Binding Errors from Validation Errors

| Error Type | Example | How to Respond |
|---|---|---|
| Binding/conversion | Date string cannot be converted to `LocalDate`; malformed UUID | Identify the field with invalid format and ask for re-entry |
| Validation | Blank title; author name exceeds length | Display error attached to the corresponding field |
| Business rule | ISBN already belongs to another book; status does not allow update | Display an appropriate business message, either attached to a field or as a global error |
| System | Database or dependent service unavailable | Return a safe system error and log details for investigation |

Do not turn system errors into validation errors or empty lists. Users cannot fix input data to resolve a database connection failure.

### Adding Business Errors to the Form

Suppose the ISBN must be unique. The form may be structurally valid, yet the Service discovers the ISBN already exists. The Controller can attach a business error to the ISBN field:

~~~java
try {
    bookService.create(form);
} catch (DuplicateIsbnException exception) {
    bindingResult.rejectValue(
            "isbn",
            "book.isbn.duplicate",
            "This ISBN is already in use.");
    return "books/form";
}

redirectAttributes.addFlashAttribute(
        "successMessage", "Book created successfully.");
return "redirect:/books";
~~~

This snippet is additional handling in the POST action after checking `bindingResult.hasErrors()`. Ensure `DuplicateIsbnException` is a defined business exception and only catch errors recoverable through the form. Do not catch a generic `Exception` and display it as an ISBN error.

Checking for duplicates before saving provides a friendly message, but it is not enough to protect uniqueness under concurrent requests. The Service and database still need transactions and a unique constraint; constraint violation errors must be mapped to an appropriate business error.

## 8. Restricting Bindable Fields and Preventing Over-Posting

Do not bind requests directly into a Domain Entity with many properties. Users can add parameters that the UI does not display, such as `status=APPROVED`, `createdBy=admin`, or `role=MANAGER`. If the binder updates those properties, it is a form of over-posting / mass assignment.

The primary defense is using a Form DTO containing only allowed input fields. With Spring MVC, bindable properties can be further restricted using `@InitBinder`:

~~~java
@InitBinder("form")
public void configureFormBinder(WebDataBinder binder) {
    binder.setAllowedFields(
            "title",
            "authorName",
            "isbn",
            "publishedDate");
}
~~~

The allowlist must match the property names of the Form DTO. If a request sends extra fields outside the list, the binder will not bind them. This is an additional defense layer; a dedicated DTO and authorization checks in the Service are still required.

Do not use client-submitted data to determine creator identity, ownership, approval status, or server-controlled values. Those fields must come from the security context or business rules.

## 9. Protecting Forms and Requests

HTML forms typically send data via GET or POST. Choose the method based on purpose:

- **GET** is suitable for searching, filtering, and queries that do not mutate state. Data appears in the URL, so do not send passwords or sensitive information via query string.
- **POST** is suitable for creation or state-changing operations. Do not use GET to perform actions with business side effects.

For applications using cookie/session authentication, POST forms must be protected against Cross-Site Request Forgery (CSRF). Spring Security typically enables CSRF protection for state-changing requests and provides a token to include in forms. When using standard Thymeleaf–Spring Security integration, the token can be added automatically for forms with `th:action`; if no automatic mechanism is present, include the token in a hidden field according to application configuration.

~~~html
<input type="hidden"
       th:if="${_csrf != null}"
       th:name="${_csrf.parameterName}"
       th:value="${_csrf.token}" />
~~~

Use only one token-injection mechanism matching the configuration to avoid sending duplicate token fields. Do not disable CSRF just to make a form work in a session-cookie environment; verify the token and security configuration instead.

Validation also does not replace authentication and authorization. The Controller or security layer must verify that the user is logged in and authorized to create/edit the resource. Hiding the submit button in the View does not prevent direct requests.

## 10. After Success: Post/Redirect/Get

If POST succeeds and the server returns HTML directly, refreshing the page may prompt the browser to resend the POST request. The **Post/Redirect/Get (PRG)** pattern solves this problem:

1. The browser sends POST to perform the action.
2. The server processes successfully and returns a redirect response, usually `302` or `303` depending on configuration.
3. The browser sends GET to the target URL.
4. The server returns the result page; refreshing only repeats the GET.

In Spring MVC, the Controller can add a short-lived message via `RedirectAttributes.addFlashAttribute` and return `redirect:/books`. Flash attributes are carried across to the next request and are usually consumed once.

Do not use redirects to pass an entire Form DTO or sensitive data in the URL. If multi-step progress needs to be preserved, design server-side state with a clear lifecycle and access control.

## 11. Forms with Multiple Field Types

HTML provides many input types, and each has its own binding rules:

| Field Type | Typical Submitted Value | Binding Notes |
|---|---|---|
| `text` / `email` | String | Check blankness, length, format, and apply appropriate normalization |
| `number` | Numeric string representation | Convert to numeric type; check min/max and precision |
| `date` | `yyyy-MM-dd` | Use `LocalDate` and configure matching format |
| `checkbox` | Value when checked; parameter may be omitted when unchecked | Clearly define the false convention when parameter is absent |
| `select` | Option value | Verify server-side that the value belongs to the valid set of choices |
| `file` | Multipart part | Verify size, actual content type, filename, and storage permissions |

In particular, do not trust an option value merely because it was generated from a list rendered by the View. A client can submit an ID that does not exist or is not allowed; the Service must verify that value against current data and permissions.

For checkboxes, some Spring/Thymeleaf configurations generate a hidden field to submit `false` when the checkbox is unchecked. Understand the actual request structure produced by the template and binder to avoid confusing "parameter absent" with "false".

For file uploads, the endpoint should accept `MultipartFile`, enforce size limits at both the web server and application levels, verify the content type appropriately, generate a server-controlled storage filename, and never store uploaded files in a directly executable location. Do not rely solely on the file extension or client-declared `Content-Type`.

## 12. Edit Forms and Initial Values

Edit forms include an extra step to load existing data. The Controller retrieves the book by ID, converts it to a Form DTO, and renders the template. On POST, the ID or resource identifier must be resolved from the route and checked for authorization; do not trust a hidden ID inside the form as proof that the user is allowed to edit.

~~~java
@GetMapping("/{id}/edit")
public String showEditForm(@PathVariable UUID id, Model model) {
    Book book = bookService.getBook(new BookId(id));
    model.addAttribute("form", bookFormMapper.toForm(book));
    model.addAttribute("bookId", id);
    return "books/form";
}

@PostMapping("/{id}")
public String update(
        @PathVariable UUID id,
        @Valid @ModelAttribute("form") UpdateBookForm form,
        BindingResult bindingResult) {
    if (bindingResult.hasErrors()) {
        return "books/form";
    }

    bookService.update(new BookId(id), form);
    return "redirect:/books/" + id;
}
~~~

This is a conceptual example; reload reference data for the form on error and check update permissions in the Service or security layer. Separate `CreateBookForm` and `UpdateBookForm` if the two use cases have different sets of modifiable fields.

## 13. Common Mistakes in the Form Lifecycle

- **Using an Entity as the form object:** may allow unintended binding of internal fields.
- **Validating only in the browser:** requests can be sent directly, bypassing client-side validation.
- **Placing `BindingResult` in the wrong position:** the Controller will not receive errors tied to the right Form DTO.
- **Redirecting when validation fails:** loses errors and bound values from the current request.
- **Forgetting to reload reference data:** option lists or navigation data disappear when returning the error form.
- **Confusing binding errors with business errors:** a malformed date string is different from an already existing ISBN.
- **Using GET to mutate data:** can be triggered unintentionally via links, prefetching, or caching.
- **Missing CSRF protection:** POST requests using session cookies can be forged from another site.
- **Trusting hidden fields or client-sent options:** hidden fields and select inputs are not security boundaries.
- **Omitting PRG after success:** refreshing the page may resubmit the POST action.
- **Exposing technical exceptions:** leaks internal structure and does not help users fix their input.

## 14. Testing the Form Lifecycle

Testing should cover both the display request and the submission request, rather than checking only a single Controller method.

| Test Case | What to Verify |
|---|---|
| GET create form | Returns the right View and an empty Form DTO with required reference data |
| Valid POST | Binds types correctly, Service is called, response redirects via PRG |
| Required field left blank | Returns form, error appears on the right field, Service is not called |
| Invalid value format | Binding error is displayed and business logic is not invoked |
| Recoverable business error | Attaches error to field or global error and preserves user input |
| Field outside allowlist | Not bound into the DTO |
| Missing or invalid CSRF token | Request is rejected per security configuration |
| Unauthorized user | Server rejects even if request is sent directly |
| Successful POST then reload GET | Does not repeat data creation |
| Edit form | Correct initial values and only allowed fields can be modified |

With Spring MVC, `MockMvc` can send GET/POST requests and assert view name, model attributes, `BindingResult`, status, and redirect. Unit tests for the Service verify business rules. Integration tests verify the CSRF filter, binder, template engine, and transactions in a realistic configuration.

## 15. Conclusion

The form lifecycle begins when the Controller prepares the Form DTO and the View renders the input fields. When the user submits the form, Spring MVC binds the request into the DTO, converts types, and runs validation. The Controller calls the Service only when input passes the appropriate checks; if errors occur, the application returns the form with entered values and messages so the user can correct them. On success, PRG and flash attributes provide a clean response flow.

When designing forms in MVC, define the input contract, which fields are allowed to bind, whether an error belongs to binding, validation, or business rules, what data must be reloaded on render, and how requests must be protected. Making each step explicit keeps forms usable, secure, and consistent with the business domain.
