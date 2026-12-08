# Naming Conventions for Actions, Input Data, and Presentation Data

In the **MODEL_VIEW_CONTROLLER** module, the names of classes, methods, and data fields help readers recognize each component's responsibility. A Controller may receive requests, an application service may execute a use case, the Model may protect business rules, and the View may present results. If all of them use generic names like `handle`, `data`, `model`, or `result`, readers must open multiple classes just to understand the processing flow.

This lesson belongs to the **Code Organization** chapter. The focus is naming conventions for three groups that frequently cross MVC boundaries: **actions**, **input data**, and **presentation data**. We will establish consistent naming from URLs and Controller actions to commands/queries, request DTOs, domain objects, view models, and response DTOs, then apply them in a Java Spring MVC example.

## 1. Why Naming Conventions Matter

Names are part of the contract in source code. When a method is named `createBook`, readers expect it to create a book; when a type is named `CreateBookRequest`, readers understand it is data received from outside requesting book creation; when a type is named `BookDetailViewModel`, readers understand it is prepared for a detail screen.

Clear names help:

- Reveal the intent of an action without reading the entire implementation.
- Distinguish client-submitted data from domain data trusted by the system.
- Identify UI-oriented data versus public API data.
- Quickly locate the entry point of a use case in an IDE.
- Reduce accidentally passing the wrong data type across layers.
- Support code review, refactoring, and testing because each component's role is easy to recognize.

For example, the following two methods may call the same service yet express different levels of meaning:

~~~java
public Object handle(Object data) {
    return service.execute(data);
}
~~~

~~~java
public BookDetailViewModel showBook(BookId bookId) {
    var book = books.getDetails(bookId);
    return bookViewMapper.toDetailViewModel(book);
}
~~~

The name in the second example indicates the action, input data, and presentation result. Readers still need to inspect the implementation to understand detailed rules, but do not have to guess the method's purpose.

## 2. General Naming Principles

A useful convention should be consistent across the entire module without turning into a mechanical rule. Start with these principles:

1. **Use business terminology.** If users and domain experts call the operation publishing a book, use `publishBook` or `issueBook` as agreed; do not use vague technical names like `changeStatus`.
2. **Names reflect roles.** Add suffixes such as `Request`, `Command`, `Query`, `Form`, `ViewModel`, or `Response` when they help recognize data boundaries.
3. **One name, one meaning.** Do not use the same `BookModel` type sometimes as a domain entity, sometimes as form data, and sometimes as a view model.
4. **Be specific enough, not excessive.** `BookDetailViewModel` is more useful than `Data`; however, there is no need for a long name like `BookDetailViewModelForBookDetailPage`.
5. **Keep spelling consistent.** The same concept should use the same word in routes, actions, use cases, messages, and documentation.
6. **Prefer full, well-known words.** Only use familiar abbreviations with stable meanings like `id`, `URL`, `DTO`, or `API`; avoid inventing hard-to-guess abbreviations.
7. **Do not encode implementation details into business names.** Use case names should describe what needs to be done rather than depending on JPA, SQL, or framework names.

A good name should help readers predict the responsibility. If a name requires a long comment paragraph to explain, revisit the boundary or wording.

## 3. Naming Conventions for Actions

Action names should begin with a verb and clearly indicate the target object or result acted upon. In Java, methods typically use `lowerCamelCase`; class and record names use `UpperCamelCase`.

### 3.1. Choosing Verbs by Intent

| Intent | Common Verbs | Examples |
|---|---|---|
| Read a single resource | get, find, load | getBook, findBookByIsbn |
| Read a list or search | list, search | listBooks, searchBooks |
| Create a resource | create, register | createBook, registerMember |
| Modify information | update, rename, change | updateBook, renameBook |
| Delete or retire | delete, remove, archive | deleteBook, archiveBook |
| Business state transition | publish, approve, cancel, issue, return | publishBook, approveLoan |
| Check a condition | exists, is, has, can | existsByIsbn, canDeleteBook |
| Perform calculation | calculate, estimate, derive | calculateLateFee |

Verbs should reflect the domain language. For example, if "closing a loan" has different business rules from "deleting a loan," do not use `deleteLoan` for both. A generic technical name like `updateStatus` also fails to express the intent of `approveLoan` or `cancelLoan`.

### 3.2. Distinguishing `get`, `find`, and `search`

An internal convention can be chosen such as:

- **get** when the caller requests a resource by identifier and a missing resource is a use case error.
- **find** when the result may not exist and the method returns `Optional` or an equivalent result type.
- **search** when the caller provides query criteria, filters, or keywords.
- **list** when the goal is retrieving a collection within a defined scope or order.

For example:

~~~java
Book getBook(BookId bookId);

Optional<Book> findBookByIsbn(Isbn isbn);

Page<BookSummary> searchBooks(SearchBooksQuery query);

List<BookSummary> listRecentlyPublishedBooks();
~~~

This is an optional convention for a project; what matters is that the entire team uses it consistently and return types match the name. Avoid having a method named `getBook` that arbitrarily returns `null`, or a method named `findBook` that throws a "not found" error in every case without reason.

### 3.3. Action Names in Controllers

Controller actions are protocol entry points, so method names should help readers understand which operation the endpoint serves:

~~~java
@GetMapping("/{bookId}")
public BookDetailViewModel showBook(@PathVariable UUID bookId) {
    return bookQueries.getDetail(new BookId(bookId));
}

@PostMapping
public ResponseEntity<BookResponse> createBook(
    @Valid @RequestBody CreateBookRequest request
) {
    // Orchestrate book creation use case
}

@PostMapping("/{bookId}/publish")
public ResponseEntity<Void> publishBook(@PathVariable UUID bookId) {
    // Orchestrate book publication use case
}
~~~

Java method names do not necessarily generate URLs. In Spring MVC, annotations determine routes and HTTP methods; action names organize the source code. Therefore, do not name methods after the entire URL, such as `getApiBooksByBookId`. Use names expressing business intent and let annotations express the HTTP contract.

### 3.4. One Action Should Have One Primary Intent

Avoid actions like `process`, `handleRequest`, or `executeAction` if they can create, edit, delete, or publish depending on a `mode` flag. A single action handling multiple unrelated intents typically complicates authorization, validation, and testing.

Instead, split by intent:

- `createBook` for creating a book.
- `updateBook` for updating information.
- `publishBook` for publishing.
- `archiveBook` for archiving.

If multiple actions share technical steps, extract the shared part into an appropriate component. Do not merge multiple business operations into one method just to reduce line count.

## 4. Route Names and Method Names Are Related but Not Identical

A route is a communication contract with clients; a method name is a way to organize source code. In REST-style APIs, routes usually use nouns representing resources, while HTTP methods indicate the type of operation.

| Action | Illustrative Route | Controller Action |
|---|---|---|
| Read list | GET /api/books | listBooks |
| Read details | GET /api/books/{bookId} | showBook |
| Create book | POST /api/books | createBook |
| Update book | PUT /api/books/{bookId} | updateBook |
| Delete book | DELETE /api/books/{bookId} | deleteBook |
| Publish book | POST /api/books/{bookId}/publish | publishBook |

There is no need to put CRUD verbs into every URL like `/getBooks` or `/createBook` if the API follows resource conventions. A business action with distinct meaning such as `publish` or `approve` can have an explicit action endpoint.

Rules to keep consistent:

- Use plural nouns for collections if that is the project's API convention.
- Use path variables named after the object, such as `bookId`.
- Use query parameters for search criteria, filtering, sorting, and pagination.
- Do not use GET for actions that modify state.
- Do not name routes after internal Java class names if those names do not belong to the API language.

If the project follows a different convention, adhere to the published convention rather than mixing two styles.

## 5. Naming Conventions for Input Data

Input data enters the application from an external boundary. In web MVC, it can come from paths, query strings, headers, JSON bodies, or HTML forms. Type names should indicate their origin or purpose.

### 5.1. Request DTO

A Request DTO describes the data a client is permitted to send to an endpoint. Name it after the action or query:

- CreateBookRequest
- UpdateBookRequest
- SearchBooksRequest
- ChangeBookStatusRequest

Do not use a generic `BookRequest` if the application has multiple operations with different field sets. Action-based names tell readers which endpoint the DTO belongs to and prevent accidentally reusing input data with different edit permissions.

~~~java
public record CreateBookRequest(
    String title,
    String author,
    String isbn
) {}

public record UpdateBookRequest(
    String title,
    String author
) {}
~~~

`CreateBookRequest` may accept an ISBN during creation; `UpdateBookRequest` does not necessarily allow modifying the ISBN if business rules disallow it. Separating the two types clarifies the contract and reduces mass assignment risks.

### 5.2. Form Model

In server-rendered MVC, form data can be named after its display and binding purpose:

- CreateBookForm
- EditBookForm
- SearchBooksForm

A form model may hold input values, validation errors, and display options. It belongs to the UI boundary and can differ from an API request DTO. If a form has fields like `confirmPassword` or a locale-formatted date string, do not force it to become a domain object.

### 5.3. Command and Query

A Command represents an intent to change state; a Query represents a request to read data. These are common names in the application layer, though not mandatory for every MVC project.

~~~java
public record CreateBookCommand(
    String title,
    String author,
    Isbn isbn
) {}

public record SearchBooksQuery(
    String keyword,
    String category,
    int page,
    int pageSize
) {}
~~~

Command names should start with a business verb, such as `CreateBookCommand`, `PublishBookCommand`, or `CancelLoanCommand`. Query names can use `GetBookDetailsQuery`, `SearchBooksQuery`, or `ListActiveLoansQuery`.

Do not name every input `Request` once it no longer belongs to the HTTP protocol. When an HTTP DTO is converted into a command, the new name separates the external contract from the intent executed by the application.

### 5.4. Input Field Names

Field names should express data, not UI widgets:

| Prefer | Avoid | Reason |
|---|---|---|
| title | txtTitle | Not tied to control type |
| pageSize | page | Distinguishes rows per page from page number |
| publishedFrom | date1 | States filter meaning clearly |
| includeArchived | checkbox2 | Expresses the option |
| isbn | isbnTextBox | UI-independent |
| confirmPassword | inputPasswordAgain | Expresses confirmation role |

Do not add prefixes like `txt`, `btn`, `ddl`, or `chk` to data property names. Such prefixes describe UI components and couple the data type to the current layout.

Field names must match their type and unit. If a value is a monetary amount, consider using `Money` or specifying currency clearly; if it is a duration, prefer `Duration` or state the unit like `timeoutMs`. Avoid fields like `amount` or `duration` when readers cannot tell the unit or meaning.

## 6. Naming Conventions for Domain Models

A Domain Model describes business concepts, so names are typically nouns or noun phrases in the domain language.

Examples:

- `Book`, `Member`, `Loan`, `Invoice` are concepts with identity or lifecycle.
- `Isbn`, `Money`, `Address`, `DateRange` are meaningful values.
- `BookStatus`, `LoanState`, `PaymentMethod` are types describing states or classifications.
- `PricingPolicy`, `LoanEligibilityPolicy` are business policies if the domain genuinely has those concepts.

Do not name domain objects after screens such as `BookListRow` or `BookEditModel`. Those names are more appropriate for presentation or input types.

### 6.1. Entity and Value Object Names

Entities typically have singular noun names: `Book`, `Member`, `Loan`. Value Objects also use nouns representing values: `Isbn`, `Money`, `EmailAddress`.

Model behaviors should use business verbs:

~~~java
public final class Book {
    public void rename(String newTitle) {
        // Guard renaming rules
    }

    public void publish() {
        // Check conditions and transition state
    }

    public void archive() {
        // Apply archival policy
    }
}
~~~

Do not use `setStatus(String status)` as the primary API for a conditional business transition. A `publish()` method expresses clear intent and can protect invariants inside the object.

### 6.2. Avoiding Persistence-Dependent Names

If `Book` is a domain object, do not rename it to `BookJpaEntity` just because it is persisted with JPA. Suffixes like `Jpa` or `Entity` are appropriate for adapter/persistence classes when there is a separate type dedicated to ORM, such as `BookEntity` or `BookJpaEntity`.

When a single type serves as both domain object and ORM entity in a small application, the name `Book` can still be appropriate. Do not add suffixes solely to describe technology if they do not help distinguish roles.

### 6.3. Naming Identifiers and Collections

Use `BookId` instead of a `String` `id` where identifier types need protection. In parameters, use `bookId` instead of `id` if a method takes multiple ID types.

Collection names should be plural: `books`, `activeLoans`, `publishedBooks`. Single-element names use singular: `book`, `loan`. Avoid generic names like `items` when type or context does not indicate what the elements are.

## 7. Naming Conventions for Presentation Data

Presentation data is prepared for the View to display. It may contain aggregated information, labels, displayable statuses, button visibility permissions, or formatted data. Names should distinguish it from the Domain Model and requests.

### 7.1. ViewModel

A ViewModel is typically named after the screen or presentation purpose:

- BookListViewModel
- BookDetailViewModel
- EditBookPageViewModel
- DashboardViewModel

In Spring MVC, a ViewModel can be placed into the framework's `Model` or returned directly from a controller depending on application organization. The `ViewModel` name avoids confusing it with the `Book` domain object.

Example:

~~~java
public record BookDetailViewModel(
    UUID id,
    String title,
    String authorName,
    String formattedIsbn,
    String publicationLabel,
    boolean canEdit,
    boolean canArchive
) {}
~~~

A ViewModel can hold `canEdit` or `publicationLabel` because that is information needed for presentation. However, the server must still enforce permissions when receiving edit or archive requests; `canEdit` only helps the UI decide whether to display a button.

### 7.2. Response DTO for APIs

A Response DTO is the data contract returned to an API client. It can be named such as:

- BookResponse
- BookSummaryResponse
- BookDetailResponse
- JobStatusResponse

Do not return domain objects or ORM entities directly if doing so exposes internal fields, lazy relationships, or storage structures. A Response DTO should only contain fields allowed to be public.

A response for a list screen can differ from a detail response:

~~~java
public record BookSummaryResponse(
    UUID id,
    String title,
    String authorName
) {}

public record BookDetailResponse(
    UUID id,
    String title,
    String authorName,
    String isbn,
    String status,
    Instant publishedAt
) {}
~~~

Split types when read contracts have different scopes or lifecycles. If two endpoints genuinely share the same contract and meaning, a single response type can be reused instead of duplicating needlessly.

### 7.3. View Data and Property Names

ViewModel property names should express the content needed by the template:

| Property Name | Meaning |
|---|---|
| pageTitle | Page title |
| books | List of books to display |
| emptyMessage | Message when there is no data |
| selectedCategory | Currently selected category |
| currentPage | Current page |
| totalPages | Total number of pages |
| canEdit | Whether the edit action can be displayed |
| createdAtLabel | Formatted creation date for presentation |

Avoid names like `data1`, `object`, `model`, or `value` when specific names can be used. A template containing many generic properties forces readers to trace back through the Controller or mapper to understand the data.

## 8. Conventions for Mappers and Data Conversion

Mapper names should clearly indicate both sides of the conversion. Methods can be named:

- toCommand(CreateBookRequest request)
- toDomain(BookEntity entity)
- toEntity(Book book)
- toDetailViewModel(Book book)
- toResponse(Book book)

Example:

~~~java
public final class BookViewMapper {
    public BookDetailViewModel toDetailViewModel(Book book) {
        return new BookDetailViewModel(
            book.id().value(),
            book.title(),
            book.author().displayName(),
            book.isbn().value(),
            book.status().displayName(),
            false,
            false
        );
    }
}
~~~

In a real application, display permissions may need user context; in that case, the mapper receives a view context or the application service prepares the `canEdit`/`canArchive` fields. Do not let a mapper silently access the database or execute business rules.

If there are multiple data sources, method names should clearly state the direction of conversion. Avoid contextless `map()`, `convert()`, or `transform()` when a class has multiple responsibilities.

## 9. Rules for Booleans, Predicate Methods, and Special Values

Boolean names should read like a question or state:

- isPublished
- hasActiveLoan
- canDelete
- requiresApproval
- supportsArchive

With Java records, component names can be `published`, `active`, or `archived`; the accessor method will be `published()`. If a project wants to keep the `is` prefix for boolean fields, use it consistently and pay attention to binding/serialization framework conventions.

Predicate names should return `boolean` and express a condition:

~~~java
boolean isPublished();
boolean hasActiveLoan(BookId bookId);
boolean canArchive(Book book, UserId actorId);
boolean existsByIsbn(Isbn isbn);
~~~

Avoid double negatives like `isNotUnavailable`. Use `available` or `isAvailable` to express a positive state. If a condition is complex, name it after the business rule such as `isEligibleForPublication`.

For numeric values, add units if the name does not self-explain:

- `timeoutMs` for milliseconds.
- `retryCount` for number of attempts.
- `pageSize` for elements per page.
- `amountVnd` if representing an amount in VND without a `Money` type yet.

Where possible, use domain types like `Duration`, `Money`, or `PageRequest` to avoid confusing units and ranges.

## 10. Consistency Across Layers

The same business intent should have a related and easily traceable chain of names. Example for creating a book:

| Boundary | Suggested Name | Role |
|---|---|---|
| API route | POST /api/books | HTTP contract |
| Controller | createBook | Receive and orchestrate |
| Request DTO | CreateBookRequest | Client-submitted data |
| Command | CreateBookCommand | Application intent |
| Application Service | createBook | Execute use case |
| Domain Model | Book.register | Create valid object |
| Repository | save | Persist object |
| Response DTO | BookResponse | API return data |
| ViewModel | BookDetailViewModel | Data for detail page |

Not every layer needs its own separate class. The table simply shows how to name them when those boundaries exist. If a small application does not need a separate command yet, the Controller can pass the Request DTO to an application service with an appropriate type. Do not create classes just to make naming look complete.

### 10.1. Do Not Let One Name Serve Multiple Roles

For example, a `BookModel` type could be interpreted as:

- Domain Model.
- Spring MVC model attribute.
- Page ViewModel.
- ORM-mapped Entity.
- API Request body.

When multiple meanings exist, use specific names such as `Book`, `BookEntity`, `CreateBookRequest`, or `BookDetailViewModel`. Adding suffixes is not a goal in itself; the goal is eliminating ambiguity at boundaries.

### 10.2. Business Names Over Technical Names

Suppose the UI has a "Publish" button. Use the same terminology in documentation, actions, and use cases if they describe the same intent:

- publishBook
- PublishBookCommand
- publishBook in the application service
- Book.publish()

Do not switch back and forth between `activate`, `enable`, `approve`, and `publish` if those words do not carry the same meaning in the domain. Conversely, if `approve` is an approval step and `publish` is a public release step, keep two distinct names to represent two distinct actions.

## 11. Package and File Names in Java Projects

Packages should be lowercase, organized by responsibility group or feature. Java class and file names use `UpperCamelCase` and match the public type name.

A feature-based structure can look like:

~~~text
book/
  web/
    BookController.java
    CreateBookRequest.java
    UpdateBookRequest.java
    BookResponse.java
    BookDetailViewModel.java
    BookRequestMapper.java
  application/
    CreateBookCommand.java
    SearchBooksQuery.java
    BookApplicationService.java
  domain/
    Book.java
    BookId.java
    Isbn.java
    BookRepository.java
  infrastructure/
    BookJpaEntity.java
    JpaBookRepository.java
    BookPersistenceMapper.java
~~~

The actual structure can be organized by layer or feature depending on scale. Whichever is chosen, package names should indicate roles, and you should avoid creating a single `model` package containing all unrelated requests, entities, responses, and view models.

If using `controller`, `service`, `repository` package names, ensure the group of classes inside has a consistent scope. For large applications, organizing by feature can keep related changes close together; inside each feature, you can still separate `web`, `application`, `domain`, and `infrastructure`.

## 12. Complete Example: From Form to ViewModel

Suppose a user creates a book in a library management application. Types are named according to their roles:

~~~java
public record CreateBookForm(
    String title,
    String authorName,
    String isbn
) {}

public record CreateBookCommand(
    String title,
    String authorName,
    Isbn isbn
) {}

public record BookDetailViewModel(
    UUID id,
    String title,
    String authorName,
    String isbn,
    String statusLabel
) {}
~~~

The Controller handles protocol details and chooses the View:

~~~java
@Controller
@RequestMapping("/books")
public class BookPageController {
    private final BookApplicationService books;
    private final BookViewMapper viewMapper;

    public BookPageController(
        BookApplicationService books,
        BookViewMapper viewMapper
    ) {
        this.books = books;
        this.viewMapper = viewMapper;
    }

    @GetMapping("/new")
    public String showCreateBookForm(Model model) {
        model.addAttribute("form", new CreateBookForm("", "", ""));
        return "books/new";
    }

    @PostMapping
    public String createBook(
        @Valid @ModelAttribute("form") CreateBookForm form,
        BindingResult errors,
        RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            return "books/new";
        }

        var command = new CreateBookCommand(
            form.title(),
            form.authorName(),
            new Isbn(form.isbn())
        );

        var bookId = books.createBook(command);
        redirect.addFlashAttribute("message", "Book created " + bookId);
        return "redirect:/books/" + bookId;
    }

    @GetMapping("/{bookId}")
    public String showBook(
        @PathVariable UUID bookId,
        Model model
    ) {
        var book = books.getBook(new BookId(bookId));
        model.addAttribute("book", viewMapper.toDetailViewModel(book));
        return "books/detail";
    }
}
~~~

The example illustrates naming and conversion flow. In a real application, business errors, not-found errors, and validation errors need to be mapped consistently. Creating `Isbn` can raise a domain error; that error can be translated into an appropriate form validation error.

Names make boundaries explicit:

- `CreateBookForm` belongs to the HTML UI and model binding.
- `CreateBookCommand` expresses the application layer's intent.
- `Isbn` is a domain type protecting ISBN format and meaning.
- `Book` is the domain object created and saved by the application service.
- `BookDetailViewModel` is data prepared for the template.
- `showCreateBookForm`, `createBook`, and `showBook` describe distinct actions.

## 13. Common Naming Anti-Patterns

| Name or Naming Style | Problem | Improvement |
|---|---|---|
| handle, process, execute | Does not express business intent | Use createBook, publishBook, or searchBooks |
| data, info, object, result | Too generic, hard to know contents | Use CreateBookRequest, BookSummary, or JobStatus |
| BookModel for all layers | Mixes domain, form, ORM, and ViewModel | Name by role and boundary |
| txtTitle, btnSave | Ties data to UI controls | Use title, saveBook |
| getBooks for a search operation with many filters | Does not reflect query criteria | Use searchBooks |
| updateStatus | Hides the specific business action | Use publishBook, archiveBook, or approveBook |
| isNotInvalid | Double negative | Use isValid |
| id when there are multiple identifier types | Easy to pass the wrong ID | Use bookId, memberId, or a BookId type |
| BookDTO for all requests/responses | Does not show direction and purpose | Use CreateBookRequest, BookResponse |
| JpaBookService in the domain layer | Name couples business logic to storage technology | Keep JpaBookRepository in infrastructure |
| custom invented abbreviations | Hard to read and hard to search | Use agreed full terms |
| single action branching by mode | Mixes multiple intents and permissions | Split actions by business action |

A long name is not automatically a good name. A name like `processBookData` may be longer than `createBook` yet remain vague. Choose names carrying enough semantics to distinguish responsibilities, without adding words merely to look detailed.

## 14. Reviewing and Maintaining Naming Conventions

Naming conventions need to be upheld during code reviews and refactoring, not just written in documentation. A checklist can be used when adding an endpoint or data type:

- Does the action name start with a verb and express one primary intent?
- Does the route name follow the project's HTTP/API convention?
- Does the Request DTO contain only fields the client is allowed to send?
- Does the Command/Query accurately express the application intent?
- Does the Domain object use business terminology?
- Do the ViewModel and Response DTO clearly indicate presentation purpose or API contract?
- Do field names clearly state meaning, type, and required units?
- Do mapper names show the direction of conversion?
- Is there any type or method with a generic name because multiple responsibilities are being mixed?

Automated checks can be added for package conventions, class suffixes, or dependencies across code groups. However, tools cannot decide whether a verb carries the right business meaning; that part must be agreed through team language and design reviews.

### 14.1. Safe Name Refactoring

When renaming, use the IDE's Rename Symbol feature to update references in source code. If a route name or JSON field is a public contract, renaming can break external clients; versioning, aliases, or a compatibility plan are needed before changing.

For serialized field names, check Jackson configuration or related annotations. Java property names and JSON names do not have to be identical if the API needs to preserve an old contract. Similarly, renaming template attributes can affect View files using them.

Refactor boundary by boundary, run relevant tests, and search for remaining references. Do not bulk-replace generic keywords like `model` or `data` without verifying what each occurrence means.

## 15. Naming Convention Checklist for MVC

- [ ] Controller actions use verbs expressing clear intent.
- [ ] Route names and HTTP methods follow a consistent API convention.
- [ ] Request DTOs / Form models are named after the action or query.
- [ ] Commands and Queries distinguish write intents from read requests.
- [ ] Domain Models use business terminology, independent of screen names.
- [ ] ViewModels and Response DTOs clearly express presentation purpose or API contract.
- [ ] Booleans use names readable as a state or question.
- [ ] IDs, collections, and units are named specifically.
- [ ] Mappers express conversion direction and do not silently contain business logic.
- [ ] Do not reuse one generic type across multiple boundaries with different meanings.
- [ ] Renaming public contracts includes compatibility checks and testing.

A good naming convention helps readers trace the MVC flow from request to action, from input data to use case, and from business result to presentation data. When names accurately reflect intent and boundaries, source code becomes easy to find, easy to review, and easy to change without relying on implicit conventions inside individual team members' heads.
