# Encapsulating Display Data and Selecting Templates

## 1. Why Encapsulate Display Data?

In web MVC, the Controller receives an HTTP request, invokes business logic, and prepares data for the View. The View uses that data to generate HTML or another representation sent back to the client. Two decisions must be made clear:

- **What data is passed to the View?** The Controller must provide a data contract that is sufficient for presentation, structured, and does not expose internal domain details.
- **Which View will present the data?** The application must select a template or response type suited to the request's purpose.

If the Controller passes an entire Entity or persistence object directly into the template, the View can become coupled to the database schema, accidentally trigger lazy relationships, or expose sensitive fields. If the Controller selects a template by concatenating paths from user input, the application may open up unintended file or template access vulnerabilities.

Encapsulating display data and selecting templates are part of the contract between the Controller and the View. When that contract is clear, the UI or persistence implementation can change with minimal impact on the rest of the application.

## 2. Flow from Request to Template

A request to read a book list can go through these steps:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant R as Router
    participant C as BookController
    participant S as BookQueryService
    participant M as View Model
    participant T as Template Resolver
    participant V as books/list.html
    B->>R: GET /books?q=java
    R->>C: Select list action
    C->>S: Search books by keyword
    S-->>C: Business result
    C->>M: Transform into display data
    C->>T: Logical view name books/list
    T-->>V: Locate matching template
    V-->>B: HTML response
~~~

In this flow, the Service focuses on querying and application rules. The Controller transforms the result into UI-specific data and selects the View name. The framework's Template Resolver maps the logical View name to the actual template file. The View renders the data into HTML.

Not every framework uses the exact same names or components as Spring MVC. However, the conceptual boundary remains similar: presentation data is prepared separately, while the rendering mechanism locates templates according to configured conventions.

## 3. Encapsulating Data with a View Model

A **View Model** is a data structure designed around the needs of a specific screen or response. It answers what the View needs to know in order to present a particular use case.

For example, a book list page might need the title, author name, ISBN, and a status label. The View does not necessarily need the entire `Book` object, transaction history, ORM relationships, or other internal details.

### Java View Model Example

~~~java
import java.util.List;
import java.util.UUID;

public record BookListItemView(
        UUID id,
        String title,
        String authorName,
        String isbn,
        String statusLabel
) {}

public record PaginationView(
        int currentPage,
        int totalPages,
        long totalItems
) {}

public record BookListViewModel(
        String pageTitle,
        String query,
        List<BookListItemView> items,
        PaginationView pagination
) {}
~~~

`BookListViewModel` groups the data serving the list page together. `items` is the list of transformed entries; `pagination` holds navigation details; `query` helps the form redisplay the current search keyword. This structure can evolve independently of Entities and the database schema.

### Principles When Designing a View Model

**Include only data needed for presentation.** If the list page only displays the author's name, pass `authorName` instead of the full `Author` Entity and its relationships.

**Use names meaningful to the UI.** `statusLabel` might be "Available", while the domain status code might be `AVAILABLE`. A View Model can carry both the code and label if the UI needs to represent status or support filtering.

**Normalize empty structures.** Collections should be provided as empty lists rather than `null`; optional fields need clear conventions. That way, templates do not have to handle unnecessary missing-data checks.

**Put presentation metadata in the right place.** Page title, pagination metadata, breadcrumbs, current filters, or allowed actions can belong in the View Model when needed for a screen.

**Do not embed business rules in the View Model.** Converting `AVAILABLE` into a display label is presentation work. Deciding whether a book can be borrowed still belongs in the Model/Service.

**Do not include sensitive data in the response.** Hiding a field with CSS does not make that field secret. If data should not be shown, do not put it in the View Model.

## 4. Distinguishing Domain Model, Request DTO, and View Model

In a web application, the word "Model" can refer to several different kinds of objects. They may overlap in a small app, but their purposes must be distinguished:

| Data Type | Purpose | Example |
|---|---|---|
| Domain Entity/Value Object | Represents concepts, state, and business rules | `Book`, `Isbn` |
| Request DTO/Form | Receives data from clients per input contract | `CreateBookForm` |
| View Model/Response DTO | Provides selected data for a screen or response | `BookListViewModel` |
| Persistence Model | Serves mapping and storage | JPA entity or document |

Request DTOs and View Models generally have opposite data directions. Request DTOs flow from the client into the application; View Models flow from the application out to the UI. Do not reuse a single object for both directions if allowed input fields and allowed display fields differ.

For example, `CreateBookForm` receives `title` and `isbn` from the user. After the Service creates the book, the Controller can convert the Entity into a `BookDetailView` containing only `id`, `title`, `authorName`, `isbn`, and `statusLabel`. The client cannot submit `statusLabel` to dictate business status.

## 5. Populating Spring MVC's Model

In Spring MVC, the `org.springframework.ui.Model` parameter is where the Controller adds attributes for the View to use. The word "Model" here refers to the model map of the current request, not the Domain Model.

### Example Controller Returning a Logical View Name

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
public class BookController {
    private final BookQueryService bookQueryService;
    private final BookViewMapper bookViewMapper;

    public BookController(
            BookQueryService bookQueryService,
            BookViewMapper bookViewMapper) {
        this.bookQueryService = bookQueryService;
        this.bookViewMapper = bookViewMapper;
    }

    @GetMapping("/books")
    public String list(
            @RequestParam(defaultValue = "") String q,
            Model model) {
        var result = bookQueryService.search(q);
        var page = bookViewMapper.toListView(result, q);

        model.addAttribute("page", page);
        return "books/list";
    }
}
~~~

`model.addAttribute("page", page)` creates the `page` attribute for the template. The returned string `books/list` is a **logical View name**, not a client-provided file path. With Thymeleaf and standard configuration, this name can map to `templates/books/list.html`.

The template can read the data as follows:

~~~html
<h1 th:text="${page.pageTitle}">Book List</h1>

<form method="get" th:action="@{/books}">
  <label for="q">Search books</label>
  <input id="q" name="q" th:value="${page.query}" />
  <button type="submit">Search</button>
</form>

<p th:if="${#lists.isEmpty(page.items)}">
  No matching books found.
</p>

<ul th:if="${!#lists.isEmpty(page.items)}">
  <li th:each="book : ${page.items}">
    <a th:href="@{/books/{id}(id=${book.id})}"
       th:text="${book.title}">Book title</a>
    <span th:text="${book.authorName}">Author</span>
    <span th:text="${book.statusLabel}">Status</span>
  </li>
</ul>
~~~

The Controller and template must agree on attribute names and data structure. If the Controller renames `page` to `bookPage` while the template still reads `${page...}`, the UI will miss data or fail to render. The View Model is a contract, so structural changes must be treated as internal API changes between the Controller and View.

### Adding Shared Attributes with `@ModelAttribute`

If many pages require the same data such as application name or navigation details, a Controller can use a `@ModelAttribute` method to add attributes before running handlers:

~~~java
@Controller
public class BookPageController {

    @ModelAttribute("navigation")
    public NavigationView navigation() {
        return new NavigationView("Library", "/books");
    }

    @GetMapping("/books")
    public String list(Model model) {
        model.addAttribute("books", bookQueryService.findAll());
        return "books/list";
    }
}

public record NavigationView(String label, String href) {}
~~~

In this abbreviated example, `bookQueryService` must be declared and injected as a dependency of the Controller. The `@ModelAttribute` method is invoked to prepare attributes for matching requests within the Controller's scope. For global data used across many Controllers, `@ControllerAdvice` with `@ModelAttribute` can be used, though only truly necessary data should be added to avoid repeated queries or coupling every page to unrelated data.

## 6. Combining Data and View with `ModelAndView`

Spring MVC also supports `ModelAndView`, an object combining a View name and model attributes. This is useful when returning both data and View from a single method:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.servlet.ModelAndView;

@Controller
public class BookDetailController {
    private final BookQueryService bookQueryService;
    private final BookViewMapper bookViewMapper;

    public BookDetailController(
            BookQueryService bookQueryService,
            BookViewMapper bookViewMapper) {
        this.bookQueryService = bookQueryService;
        this.bookViewMapper = bookViewMapper;
    }

    @GetMapping("/books/featured")
    public ModelAndView featured() {
        var book = bookQueryService.findFeatured();
        var viewModel = bookViewMapper.toDetailView(book);

        return new ModelAndView("books/detail", "book", viewModel);
    }
}
~~~

Here, `books/detail` is the logical View name; `book` is the model attribute name; `viewModel` is the data used by the template. You can use `Model` with a `String` return type or use `ModelAndView`; pick one consistent style following project conventions.

`ModelAndView` does not mean the Controller builds HTML itself. The framework still uses a View Resolver to locate and render the template.

## 7. Selecting Templates by Logical View Name

In server-side MVC, Controllers typically return a logical View name. The View Resolver or Template Resolver uses configuration to map this name to a template.

Example template directory structure:

~~~text
src/main/resources/
└── templates/
    ├── books/
    │   ├── list.html
    │   ├── detail.html
    │   └── form.html
    └── errors/
        ├── 404.html
        └── 500.html
~~~

The Controller can return:

| Logical View Name | Mapped Template under Example Config | Purpose |
|---|---|---|
| `books/list` | `templates/books/list.html` | Book list |
| `books/detail` | `templates/books/detail.html` | Book details |
| `books/form` | `templates/books/form.html` | Create or edit book |
| `errors/404` | `templates/errors/404.html` | Resource not found |

With Thymeleaf in Spring Boot, the resolver is typically auto-configured around the `templates` directory and `.html` extension convention. Projects can change the prefix, suffix, or configure another resolver. Thus, logical View names must follow the application's conventions.

### Selecting a Template Based on Use Case Outcome

The Controller can choose a template based on a determined business result:

~~~java
@GetMapping("/books/{id}")
public String detail(@PathVariable UUID id, Model model) {
    var result = bookQueryService.findDetail(id);

    if (result.isEmpty()) {
        model.addAttribute("message", "Book does not exist.");
        return "errors/404";
    }

    model.addAttribute(
            "book", bookViewMapper.toDetailView(result.get()));
    return "books/detail";
}
~~~

This example assumes the Service returns an `Optional` and required types are declared. In Spring applications, you can also throw `BookNotFoundException` and use `@ControllerAdvice` for centralized error handling. Avoid returning a detail template with `null` data, as users might mistakenly think the resource still exists.

### Do Not Derive Template Names Directly from Input

Never write:

~~~java
return request.getParameter("template");
~~~

or concatenate template names from query parameters, uploaded filenames, or user-controlled values. If input can become a logical View name, users could attempt to access templates outside the intended scope.

If the UI has multiple variants, map a validated selection onto a fixed set of View names:

~~~java
String viewName = switch (layout == null ? "" : layout) {
    case "compact" -> "books/list-compact";
    case "detailed" -> "books/list-detailed";
    default -> "books/list";
};
return viewName;
~~~

In this example, `layout` is checked against an allowlist; the default option is used for any invalid value. The View name remains a constant controlled by the application.

## 8. Choosing HTML or JSON

Not every web request needs an HTML template. An application can return HTML to browsers and JSON to APIs. The response mechanism must match the endpoint contract.

**Server-side HTML:** Controller uses `@Controller`, adds attributes to `Model` or returns `ModelAndView`, then returns a logical View name.

**JSON API:** Controller uses `@ResponseBody`, `@RestController`, or returns `ResponseEntity<DTO>`. Data is serialized to JSON; no HTML template selection is needed.

Example separating endpoints by purpose:

~~~java
@Controller
public class BookPageController {
    @GetMapping(value = "/books", produces = MediaType.TEXT_HTML_VALUE)
    public String listPage(Model model) {
        model.addAttribute("page", bookQueryService.listView());
        return "books/list";
    }
}

@RestController
public class BookApiController {
    @GetMapping(value = "/api/books", produces = MediaType.APPLICATION_JSON_VALUE)
    public BookListResponse listApi() {
        return bookQueryService.listResponse();
    }
}
~~~

This snippet is illustrative, assuming dependencies, DTOs, and Spring imports are declared. `produces` describes the representation type the endpoint creates. If the same URL must serve multiple representations, content negotiation based on `Accept` or separate `produces` mappings can be used; test how clients sending `Accept: */*` behave and clearly define the default representation.

Do not return JSON by rendering an HTML template and asking the client to parse it. Nor should you return a logical View name from an API endpoint simply because a Controller method must return data.

## 9. Data Across Redirects and Flash Attributes

When a form is submitted successfully, HTML applications commonly use the **Post/Redirect/Get (PRG)** pattern:

1. Browser sends POST to execute the action.
2. Server processes and redirects using a 3xx response.
3. Browser sends a new GET to load the result page.

PRG prevents page reloads from making the browser resubmit the POST. If a one-time notice needs to be shown after the redirect, Spring MVC provides `RedirectAttributes` and flash attributes:

~~~java
@PostMapping("/books")
public String create(
        @Valid @ModelAttribute("form") CreateBookForm form,
        BindingResult errors,
        RedirectAttributes redirectAttributes) {
    if (errors.hasErrors()) {
        return "books/form";
    }

    bookService.create(form);
    redirectAttributes.addFlashAttribute(
            "successMessage", "Book created successfully.");
    return "redirect:/books";
}
~~~

Flash attributes are stored temporarily for the request after a redirect per Spring MVC's mechanism, typically used for success notices or short-lived errors. Do not use flash attributes to store long-lived business state or large payloads. For validation errors, typically return the form template directly with `BindingResult` to preserve field-level errors.

## 10. Controlling Data Scope and Lifecycle

Regular Model attributes are prepared for the current request being processed. They suit data needed only during response rendering, such as View Models, notices, and pagination info.

Do not store per-request data in mutable fields of a singleton Controller. In Spring, Controllers are typically singletons; multiple requests can invoke the same instance concurrently. Display data should be created as local variables and placed into the request's `Model`.

Scopes must also be distinguished:

| Scope | When to Use | Example |
|---|---|---|
| Request model | Data serving only the current response | `BookListViewModel` |
| Flash attribute | Short-lived notice or data crossing a redirect | `successMessage` |
| Session | User state intentionally spanning multiple requests | Multi-step wizard or session preferences |
| Persistent storage | Business data needing durable persistence | Books, borrowing records in database |

Do not put entire View Models into the session just to avoid re-querying. Sessions outlive requests, consume memory, and can produce stale data. Store state in the narrowest scope that meets requirements.

## 11. Testing the Data Contract and Template Selection

Tests must verify both the encapsulated data and the selected logical View. Key cases include:

| Scenario | What to Verify |
|---|---|
| List with results | Model contains `page` with accurate items, metadata, and query |
| Empty list | Template receives an empty collection and displays empty state |
| Existing detail | Controller selects `books/detail` and passes the matching View Model |
| Missing detail | Selects `errors/404` or `404` response per designed mechanism |
| Invalid form | Returns `books/form`, preserves `BindingResult`, and does not call creation Service |
| Successful POST | Redirects to GET and flash message appears once |
| JSON API | Returns JSON DTO, matching content type, and does not render HTML template |
| Invalid layout input | Falls back to default template from allowlist |

**Unit tests for mappers** check that Entity/Service results convert into View Models properly without extraneous fields. **Controller tests** verify View names, model attributes, status codes, and redirects. **Integration tests** can render actual templates to catch mismatched attribute names or invalid template paths.

With Spring MVC, `MockMvc` is commonly used to send requests and inspect view names, models, status codes, headers, and response content. If verifying rendered HTML, configure the template engine in the test context or run appropriate integration tests.

## 12. Common Mistakes

- **Passing entire Entities into templates:** Views become coupled to persistence, risk lazy loading issues, and expose unnecessary fields.
- **Sharing Request DTOs and View Models:** input and output data have different purposes, easily introducing unsafe fields or confusing contracts.
- **Putting business logic into templates:** Views become hard to test and other flows may bypass rules.
- **Confusing logical View names with file paths:** the framework resolver handles mapping logical names per configuration.
- **Taking template names from requests:** can open access to templates outside the permitted list.
- **Mixing HTML and JSON in one handler without a clear contract:** clients cannot reliably predict content types and response structures.
- **Using session for all display data:** keeps stale state alive too long and increases memory usage.
- **Failing to test view names and model attributes:** templates may render incorrectly even when Services return valid data.

## 13. Conclusion

Encapsulating display data lets Controllers provide Views with an explicit contract, typically via View Models or response-specific DTOs. Selecting templates by logical View names decouples presentation decisions from physical file locations and leverages the framework's resolver mechanism. For APIs, Controllers can return JSON DTOs instead of HTML templates; for forms, redirects and flash attributes support the PRG flow.

When designing web MVC, determine which data needs to be displayed, its lifetime scope, which logical View matches each use case outcome, and which representation clients expect. Keeping the Controller–View contract explicit makes UIs easier to evolve, keeps data safe, and makes testing targeted.
