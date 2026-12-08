# Passing Persistence Objects Directly to the UI Without Control

In a **Model–View–Controller (MVC)** application, data from the database typically passes through a repository, service, or use case before being presented to the user. A common design mistake is passing persistence objects (such as JPA entities) straight into templates or returning entities directly from REST endpoints. This looks fast because no conversion classes are needed, yet it accidentally turns the database structure into the UI contract and can leak internal data, open the door to unintended updates, trigger hard-to-control ORM queries, or create circular dependencies between classes.

This lesson belongs to the **Common Pitfalls** chapter. Its focus is identifying and fixing the uncontrolled passing of persistence objects directly to the UI. We will distinguish persistence entities from domain models, request DTOs, response DTOs, and ViewModels; analyze risks around security, binding, serialization, lazy loading, N+1 queries, performance, and coupling; and build clear data boundaries using projections, DTOs, and mapping. Examples use Java, Spring MVC, Spring Data JPA, and Jackson.

## 1. Distinguishing Persistence Objects from Presentation Data

A persistence object is designed to represent data in the way the persistence layer needs. With JPA, an entity usually has:

- An identifier key and properties mapped to columns.
- `OneToMany`, `ManyToOne`, `OneToOne`, or `ManyToMany` relationships.
- State managed by a persistence context.
- Annotations and lifecycle rules serving the ORM.
- Internal-only fields such as tenant ID, audit fields, or processing states.

The UI has a different purpose. A book detail screen might only need title, author, description, and publication date. A public API might need book code, title, price, and purchasable status. An update form might only allow editing the title and description. These contracts do not necessarily match the entity structure.

| Data Type | Purpose | Example |
|---|---|---|
| Persistence Entity | Map and manage stored data | `BookEntity` |
| Domain Model | Express business concepts and rules | `Book`, `Money`, `ISBN` |
| Request DTO | Receive data from a form or API | `UpdateBookRequest` |
| Response DTO | Expose data via an API | `BookResponse` |
| ViewModel | Provide data for a single screen | `BookDetailViewModel` |
| Projection | Read only a subset of required fields from a query | `BookSummary` |

These types may share some values, yet they have different lifecycles and responsibilities. You should not assume one entity can simultaneously act as request, response, and ViewModel without introducing risk.

### 1.1. Spring MVC's Model Is Not a JPA Entity

Spring MVC provides `org.springframework.ui.Model` for Controllers to pass data to Views:

~~~java
model.addAttribute("book", book);
~~~

Here, `Model` is an attribute container for the render request. `book` is the value placed inside it; it could be an entity, a DTO, or a ViewModel.

The fact that Spring calls this container `Model` does not mean an entity passed into it automatically becomes a safe presentation model. You must consider the concrete data type and which fields the View can access.

## 2. Why Does Passing Entities Straight to the UI Seem Convenient?

A Controller can be written very concisely:

~~~java
@GetMapping("/books/{id}")
public String detail(@PathVariable UUID id, Model model) {
    BookEntity book = bookRepository.findById(id)
        .orElseThrow(BookNotFoundException::new);

    model.addAttribute("book", book);
    return "books/detail";
}
~~~

The template can access properties directly:

~~~html
<h1>BOOK_TITLE</h1>
<p>AUTHOR_NAME</p>
<p>BOOK_PRICE</p>
~~~

The placeholders above represent values bound by the template from the object. By passing the entity, the template knows the entity structure and ORM relationships. If the entity changes, the template may have to change with it. If the template accesses a lazy relationship, rendering can trigger database queries. If the entity gains an internal field, that data can become accessible from the View or serializer.

Similarly, a REST Controller returning an entity directly:

~~~java
@GetMapping("/api/books/{id}")
public BookEntity getBook(@PathVariable UUID id) {
    return bookRepository.findById(id)
        .orElseThrow(BookNotFoundException::new);
}
~~~

Jackson can serialize the properties it sees. The API contract then becomes tightly coupled to the entity and ORM mappings.

The core issue is not line count. The issue is that **the data boundary between persistence and presentation is not clearly defined**.

## 3. Risk of Leaking Internal Data

Entities often hold more attributes than the UI needs. An example:

~~~java
@Entity
public class BookEntity {
    @Id
    private UUID id;

    private String title;
    private String description;
    private BigDecimal price;
    private String currencyCode;
    private boolean published;

    private UUID tenantId;
    private String internalReviewNote;
    private String supplierReference;
    private Instant createdAt;
    private Instant updatedAt;
}
~~~

A buyer screen only needs `id`, `title`, `description`, `price`, and `published`. If the entire entity is returned, internal fields can end up in HTML or JSON when the template or serializer accesses them.

Fields prone to leakage include:

- Internal notes or moderation comments.
- Tenant ID, owner ID, or authorization metadata.
- Supplier reference codes.
- Internal processing statuses.
- Audit data not meant for users.
- Credentials or sensitive data if the entity is poorly designed.

Not every field appears automatically in HTML. The risk depends on the template, serializer, getters, configuration, and how data is passed. Still, passing entities across the boundary enlarges the accessible surface and makes field control dependent on each call site.

### 3.1. Output Data Allowlist Principle

Decide upfront which fields a screen or API is permitted to expose. For example:

~~~java
public record BookDetailViewModel(
    UUID id,
    String title,
    String description,
    BigDecimal price,
    boolean published
) {}
~~~

The ViewModel has only the needed attributes. `tenantId`, `internalReviewNote`, and `supplierReference` are not in the contract, so they cannot be accidentally rendered through this object.

An allowlist approach is safer than trying to block individual sensitive fields on a growing entity.

## 4. Risk of Mass Assignment and Unintended Updates

Passing entities directly to the View already creates coupling; binding form input directly into an entity adds the risk of **mass assignment** (over-posting).

An example to avoid:

~~~java
@PostMapping("/books/{id}")
public String update(
    @PathVariable UUID id,
    @ModelAttribute BookEntity book
) {
    bookRepository.save(book);
    return "redirect:/books/" + id;
}
~~~

A client can submit extra fields that the form does not display, if the binder allows binding them:

~~~text
title=Java
published=true
tenantId=another-tenant
internalReviewNote=approved
~~~

User-controlled data can then overwrite internal state or attributes they are not authorized to update. Hiding an input with CSS or omitting it from the form is not an authorization measure.

### 4.1. Using a Request DTO Containing Only Editable Fields

~~~java
public record UpdateBookRequest(
    @NotBlank
    @Size(max = 160)
    String title,

    @Size(max = 4000)
    String description
) {}
~~~

The Controller receives the DTO:

~~~java
@PostMapping("/books/{id}")
public String update(
    @PathVariable UUID id,
    @Valid @ModelAttribute("form") UpdateBookRequest form,
    BindingResult errors,
    RedirectAttributes redirectAttributes
) {
    if (errors.hasErrors()) {
        return "books/edit";
    }

    updateBookUseCase.update(
        new UpdateBookCommand(id, form.title(), form.description())
    );

    redirectAttributes.addFlashAttribute("message", "Book has been updated.");
    return "redirect:/books/" + id;
}
~~~

The use case loads the existing object, verifies permissions, and updates only permitted attributes:

~~~java
public record UpdateBookCommand(
    UUID bookId,
    String title,
    String description
) {}

@Transactional
public void update(UpdateBookCommand command) {
    BookEntity book = repository.findById(command.bookId())
        .orElseThrow(BookNotFoundException::new);

    authorization.requireCanEdit(book);

    book.changeDetails(command.title(), command.description());
}
~~~

This example illustrates the concept. The entity is not constructed anew from the entire request and saved over the existing record. The server determines the tenant, owner, publication status, and protected fields.

### 4.2. DTOs Do Not Replace Authorization

A DTO only excludes unaccepted fields. It does not prove that the user has permission to edit the resource.

The use case still needs to:

- Verify identity and roles.
- Verify the user has permission on the specific record.
- Check tenant or data scope.
- Check whether business state permits the update.
- Apply changes through an appropriate behavior/domain method.

Do not rely on the user not seeing a button or field on the form to protect an endpoint.

## 5. ORM Relationships Can Cause Serialization Loops

Entities often have bidirectional relationships:

~~~java
@Entity
public class AuthorEntity {
    @OneToMany(mappedBy = "author")
    private List<BookEntity> books;
}

@Entity
public class BookEntity {
    @ManyToOne
    private AuthorEntity author;
}
~~~

When the serializer traverses `AuthorEntity`, it can follow `books`, each `BookEntity` points back to `author`, and the cycle continues. Outcomes can include:

- Reference cycle detection errors.
- Deeply nested JSON or huge payloads.
- Loading unnecessary data.
- API contracts changing whenever ORM relationships change.
- Unintended leakage of related objects' information.

Annotations like `JsonManagedReference`, `JsonBackReference`, or `JsonIgnore` can adjust Jackson's behavior in a specific case. They do not fundamentally solve the issue of an entity serving as an API contract. Adding or altering relationships can still change JSON output in unpredictable ways.

### 5.1. Designing Intentional Response Shapes

Instead of returning full `Author` and `Book` entities, the API can return a clear structure:

~~~java
public record AuthorSummaryResponse(
    UUID id,
    String name
) {}

public record BookDetailResponse(
    UUID id,
    String title,
    AuthorSummaryResponse author
) {}
~~~

If the screen only needs the author's name, there is no need to return the author's list of books. The response includes only the data the client needs for that use case.

## 6. Lazy Loading and Queries Triggered During Rendering

JPA/Hibernate can load relationships lazily. When an entity leaves the repository, a relationship property may not yet be loaded. If the template or serializer reads that property, the ORM may execute an extra query.

For example, a template iterating over books and reading author names:

~~~html
<ul>
  <li>
    <span>BOOK_TITLE</span>
    <span>AUTHOR_NAME</span>
  </li>
</ul>
~~~

If `author` is a lazy relationship and each book has a different author, rendering can trigger many queries. This is a form of the N+1 query problem: one query to fetch the list and many additional queries to fetch related data.

### 6.1. Open Session in View Does Not Eliminate the Risk

Some applications enable Open Session in View (OSIV), keeping the persistence context open throughout response rendering. This can allow templates to access lazy relationships without hitting `LazyInitializationException`, yet it also permits database queries to fire during presentation.

Consequences:

- Query count depends on templates and how serializers traverse objects.
- Response times become hard to predict.
- N+1 queries may appear only for specific data or screens.
- The View inadvertently becomes a trigger for persistence calls.
- Database errors can happen late during rendering.

Disabling OSIV can surface unplanned lazy accesses, though it does not automatically solve everything. You must define what data is loaded in the use case/query layer and return a structure ready for presentation.

### 6.2. Using Projections or Explicit Fetch Plans

If a screen needs book titles and author names, the query can select just those fields:

~~~java
public record BookRow(
    UUID id,
    String title,
    String authorName
) {}
~~~

~~~java
@Query("""
    select new com.example.books.BookRow(
        b.id,
        b.title,
        a.name
    )
    from BookEntity b
    join b.author a
    where b.published = true
    order by b.title asc, b.id asc
    """)
List<BookRow> findPublishedBookRows();
~~~

The query returns a projection rather than an entity with lazy relationships. The View cannot accidentally trigger loading the entire entity graph.

When an entity is needed to perform business updates, you can use the repository/entity inside a transaction and convert the result into a DTO before leaving the application boundary.

## 7. Coupling Between Database Schema and UI

If a template accesses `book.author.name` directly, the UI depends on the entity's relationship structure. When changing how authors are stored, splitting tables, renaming attributes, or changing ORMs, templates may have to change even though business requirements did not.

Similarly, if a REST API serializes entities directly, persistence changes can inadvertently alter:

- JSON field names.
- Data types.
- Nested relationships.
- Null values or date/time representations.
- The amount of data returned.
- Behavior when new relationships are added.

### 7.1. DTOs Establish a Stable Contract

ViewModels and response DTOs let the UI keep names and structures aligned with use case semantics:

~~~java
public record BookDetailViewModel(
    UUID bookId,
    String displayTitle,
    String authorDisplayName,
    String formattedPrice,
    boolean canEdit
) {}
~~~

Persistence can change from one table to multiple tables or from JPA to another data source. As long as mapping still produces a compatible ViewModel, the template does not need to know those details.

Do not put all display formatting into the domain model. Formatted currency strings can belong in the ViewModel; canonical monetary values should remain numeric amounts with currency codes in the business layer.

## 8. Distinguishing Input Models and Output Models

Another mistake is sharing one DTO for both requests and responses. Input and output serve different purposes:

- Input describes what the client is permitted to request or change.
- Output describes what the server decides to expose.
- ViewModel describes the data a screen needs in order to render.

Example:

~~~java
public record CreateBookRequest(
    @NotBlank String title,
    @NotBlank String isbn
) {}

public record BookResponse(
    UUID id,
    String title,
    String isbn,
    String status
) {}

public record BookEditViewModel(
    UUID id,
    String title,
    String isbn,
    List<String> validationMessages
) {}
~~~

`CreateBookRequest` has no `id`, `tenantId`, `createdAt`, or `status` because the server decides those values. `BookResponse` can expose status per the API contract. `BookEditViewModel` can include extra data to support the form.

### 8.1. Why Not Use One Shared DTO?

A shared DTO tends to accumulate optional fields:

~~~java
public class BookDto {
    private UUID id;
    private String title;
    private String isbn;
    private UUID tenantId;
    private String internalNote;
    private Boolean published;
    private Instant createdAt;
    private String formattedPrice;
}
~~~

The same class gets reused across create, update, detail, list, and admin flows. Over time, it becomes hard to tell which fields are allowed on input, which on output, and which are restricted to admin roles.

Splitting DTOs by use case keeps contracts small, clear, and easier to test. You do not need a new class for every endpoint if semantics truly match, but avoid one giant data type representing every flow.

## 9. Mapping Data at the Right Boundary

Mapping converts data from one model to another. The mapping location should reflect responsibility:

| Conversion | Appropriate Location |
|---|---|
| HTTP request → Request DTO | Web adapter / binding |
| Request DTO → Command | Controller or request mapper |
| Command → Domain behavior | Application service |
| Persistence Entity → Projection/DTO | Query adapter or repository |
| Use case result → ViewModel | Presentation adapter or mapper |
| Use case result → Response DTO | REST adapter |

Do not let templates turn entities into responses or call repositories themselves. Likewise, do not let domain entities know how to render HTML, JSON, or locale-specific formats.

### 9.1. Manual Mapping

With a small number of fields, manual mapping is usually easy to read:

~~~java
BookDetailViewModel toViewModel(BookEntity book, boolean canEdit) {
    return new BookDetailViewModel(
        book.getId(),
        book.getTitle(),
        book.getAuthor().getName(),
        priceFormatter.format(book.getPrice()),
        canEdit
    );
}
~~~

This function should run when needed data is already loaded and within an appropriate transaction if still accessing managed entities. Better yet, the query can return a projection so the mapper never needs to traverse lazy relationships.

### 9.2. Using MapStruct When Mapping Is Repetitive

MapStruct can generate mapping code at compile time. It is helpful when many DTOs share similar structures and mapping rules are clear.

~~~java
@Mapper(componentModel = "spring")
public interface BookResponseMapper {
    BookResponse toResponse(BookEntity entity);
}
~~~

Do not let a mapper automatically copy sensitive fields just because property names match. Explicitly configure which fields are mapped and review the generated behavior. For permissions, tenant, or business state fields, automatic mapping does not replace authorization.

## 10. Complete Example: HTML MVC with a ViewModel

A query service can return a projection for a screen:

~~~java
public record BookDetailData(
    UUID id,
    String title,
    String description,
    String authorName,
    BigDecimal price,
    String currencyCode,
    boolean published
) {}
~~~

The repository fetches the required fields:

~~~java
public interface BookQueryRepository extends Repository<BookEntity, UUID> {
    @Query("""
        select new com.example.books.BookDetailData(
            b.id, b.title, b.description, a.name,
            b.price, b.currencyCode, b.published
        )
        from BookEntity b
        join b.author a
        where b.id = :id
          and b.tenantId = :tenantId
        """)
    Optional<BookDetailData> findDetail(
        @Param("id") UUID id,
        @Param("tenantId") UUID tenantId
    );
}
~~~

The application service checks data scope and produces the result:

~~~java
@Service
public class GetBookDetailService {
    private final BookQueryRepository books;
    private final CurrentUser currentUser;

    public GetBookDetailService(
        BookQueryRepository books,
        CurrentUser currentUser
    ) {
        this.books = books;
        this.currentUser = currentUser;
    }

    @Transactional(readOnly = true)
    public BookDetailData get(UUID id) {
        return books.findDetail(id, currentUser.tenantId())
            .orElseThrow(BookNotFoundException::new);
    }
}
~~~

The Controller simply orchestrates and prepares data for the View:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final GetBookDetailService getBookDetail;

    public BookController(GetBookDetailService getBookDetail) {
        this.getBookDetail = getBookDetail;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        BookDetailData book = getBookDetail.get(id);
        model.addAttribute("book", book);
        return "books/detail";
    }
}
~~~

The template uses only the exposed fields:

~~~html
<article>
  <h1>BOOK_TITLE</h1>
  <p>AUTHOR_NAME</p>
  <p>BOOK_DESCRIPTION</p>
  <p>BOOK_PRICE</p>
</article>
~~~

The placeholders represent bindings in a real template. In this example, `BookDetailData` is a read-only projection/DTO. It is not a JPA-managed entity. The template cannot traverse persistence relationships outside the contract.

`Transactional(readOnly = true)` is placed on the use case/query service according to the application's transaction policy. If the repository returns a complete projection, rendering does not require an open persistence context to load further relationships.

## 11. REST API Example with a Response DTO

A REST adapter also needs its own output contract:

~~~java
public record BookResponse(
    UUID id,
    String title,
    String authorName,
    BigDecimal price,
    String currency,
    boolean published
) {}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/api/books")
public class BookApiController {
    private final GetBookDetailService getBookDetail;

    public BookApiController(GetBookDetailService getBookDetail) {
        this.getBookDetail = getBookDetail;
    }

    @GetMapping("/{id}")
    public BookResponse get(@PathVariable UUID id) {
        BookDetailData data = getBookDetail.get(id);

        return new BookResponse(
            data.id(),
            data.title(),
            data.authorName(),
            data.price(),
            data.currencyCode(),
            data.published()
        );
    }
}
~~~

This example illustrates data transformation. In a real application, currency must come from business data or valid configuration; do not hardcode a currency if products support multiple currencies. The `published` state must also reflect real business rules rather than mechanically equating it with purchasability.

A Response DTO establishes an intentional JSON contract. You can version the API or add fields without forcing changes to entities or database schemas.

## 12. Security at the Presentation Boundary

DTOs help restrict fields, yet data safety still depends on how queries and authorization are applied.

### 12.1. Filtering by Permissions Before Returning Data

Do not fetch an arbitrary entity and merely hide a few fields in the template if the user is not allowed to view that record. The use case must check record access permissions or scope the query.

Example:

~~~sql
SELECT id, title, description
FROM books
WHERE id = :book_id
  AND tenant_id = :current_tenant;
~~~

`current_tenant` must come from the server-side authenticated context. Do not use a tenant ID sent by the client as the sole authority. For missing or unauthorized resources, apply a consistent 403/404 policy.

### 12.2. Field-Level Authorization

Some admin screens may be permitted to see internal data that regular user screens are not. You can create separate response/ViewModels per use case or role instead of passing the entire entity and hoping the template omits sensitive fields.

If sensitive fields are never queried or included in the DTO, the risk of accidental rendering drops. Even so, viewing permissions still must be checked on the server.

### 12.3. Output Escaping and XSS Prevention

Using DTOs does not automatically prevent Cross-Site Scripting (XSS). User-entered data still needs context-appropriate encoding when rendered into HTML.

With Thymeleaf, prefer `th:text` for plain text content; avoid `th:utext` unless HTML has been sanitized under a clear policy. Never treat the fact that data came from an entity or DTO as proof that it is safe to inject into HTML, JavaScript, or URLs.

## 13. Performance and Payload Size

Passing full entities can bloat payloads, pull in unnecessary relationships, and increase serialization overhead. DTOs/projections help select the right fields, provided queries are designed appropriately.

Guidelines:

- Select only the columns the screen needs.
- Use pagination for large lists.
- Avoid fetching an entire collection just to display a count.
- Use aggregate queries when only a count or sum is needed.
- Define clear fetch plans per use case.
- Measure query counts and detect N+1 issues.
- Do not return blobs or large content unless the UI needs them.
- Avoid serializing deep entity graphs.

For example, if a screen only needs the number of books by an author, query `COUNT` instead of loading the entire book list and calling `size()`.

### 13.1. A Projection Does Not Automatically Mean a Fast Query

A DTO mapped from an entity after loading the full graph can still incur similar costs. To reduce I/O, project at the query layer or use a measured, controlled fetch plan.

Inspect the generated SQL, query count, rows read, and execution time. Do not judge performance solely by the number of fields in the DTO.

## 14. Caching and Data Contracts

If caching responses or ViewModels, the cache key needs to include all factors affecting the published data:

- Resource ID.
- Tenant or permission scope.
- Locale if data is translated or formatted.
- Role or permission group if output differs by permission.
- Representation version when the contract changes.

Never cache a sensitive response across multiple users if content depends on permissions. DTOs do not automatically make caching safe; caching must still respect authorization and data privacy policies.

## 15. Insufficient Workarounds

Some workarounds reduce symptoms without replacing the need for defined data contracts.

| Approach | Why It Falls Short | Better Fix |
|---|---|---|
| Adding `JsonIgnore` field by field | Easy to miss new fields and couples API config to entity | Use an allowlist Response DTO |
| Using `JsonManagedReference`/`JsonBackReference` | Solves only part of reference cycles | Design an explicit response graph |
| Enabling OSIV so templates read lazy relations | Can mask N+1 and trigger queries during render | Query projection/fetch plan before rendering |
| Hiding fields with CSS or omitting form inputs | Clients can still submit fields directly | Request DTO and server-side authorization |
| Using only `@Valid` on the entity | Validation does not decide which fields clients may change | Use-case-specific input DTO |
| Copying entity to DTO after loading full graph | Can still trigger many queries and large payloads | Projection or fetching only needed data |
| Using one DTO for every endpoint | Input/output fields and permissions get mixed | Contract- and use-case-specific DTOs |
| Using an unconfigured automatic mapper | Can copy sensitive or unintended fields | Allowlist mapping and tests |

## 16. Testing the Persistence-Presentation Boundary

Tests should verify which fields are accepted, which fields are returned, and that rendering does not trigger unexpected queries.

### 16.1. Testing Request DTOs and Mass Assignment

- Send requests with `tenantId`, `ownerId`, `published`, or internal fields outside the DTO.
- Verify that out-of-contract fields cannot alter entity state.
- Verify that unauthorized users cannot edit the record.
- Verify field validation and appropriate error messages.
- Verify that server-managed values are generated or preserved on the server.

Do not test only HTML forms; send direct HTTP requests with an HTTP client to simulate malicious clients.

### 16.2. Testing Response DTOs and Data Exposure

- Verify JSON contains only public fields.
- Verify there are no password hashes, internal notes, tenant secrets, or audit data.
- Verify the ViewModel contains only fields needed by the screen.
- Verify the response does not inadvertently serialize entity relationships.
- Verify data from two tenants is never mixed.
- Verify sensitive fields are excluded at the query/mapping layer.

You can use JSONPath or schema assertions to verify the allowlist. Tests should check both that sensitive fields are absent and that expected fields are present.

### 16.3. Testing ORM Behavior and Performance

- Count queries for list screens.
- Detect N+1 queries when rendering related properties.
- Verify query projections select only needed columns.
- Verify templates do not access repositories or lazy relationships.
- Verify large responses do not load entire collections.
- Verify behavior with OSIV enabled/disabled matching deployment configuration.
- Use representative data to measure query plans and response times.

### 16.4. Example Test Ensuring No Internal Fields Leak

~~~java
@Test
void responseDoesNotExposeInternalFields() throws Exception {
    mockMvc.perform(get("/api/books/{id}", BOOK_ID))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.title").exists())
        .andExpect(jsonPath("$.tenantId").doesNotExist())
        .andExpect(jsonPath("$.internalReviewNote").doesNotExist())
        .andExpect(jsonPath("$.supplierReference").doesNotExist());
}
~~~

This illustrative test verifies the JSON contract. The fixture must be configured so those internal fields actually exist on the entity, ensuring the test confirms the response does not leak them.

## 17. When Can an Entity Be Used Directly?

Not every direct entity pass carries the same risk. In a small internal tool, on a read-only screen with non-sensitive data and an entity tailored for that scope, using the entity directly can be a deliberate temporary choice.

However, before choosing this option, confirm that:

- The entity contains no sensitive fields or fields outside the user's permissions.
- The View does not trigger unexpected lazy loading.
- There are no circular relationships or large graphs during serialization.
- Requests are never bound directly into the entity for updates.
- The UI does not become a public contract dependent on the schema.
- Tests exist to protect against entity changes.
- Maintenance cost is lower than the benefit of creating dedicated DTOs.

For public APIs, multi-tenant data, screens with field-level authorization, update forms, or systems with multiple client types, DTOs/ViewModels/projections are usually the clearer and safer choice.

You do not need to create DTOs for every internal object. Create boundaries where data crosses an external contract: HTTP requests/responses, templates, messages, or shared caches.

## 18. Checklist Before Sending Data to the UI

- [ ] Identify whether the data being passed is an entity, domain object, DTO, or ViewModel.
- [ ] Expose only the fields required by the screen or API.
- [ ] Never output passwords, tokens, tenant secrets, internal notes, or audit fields.
- [ ] Never bind requests directly into a persistence entity.
- [ ] Separate input DTOs and output DTOs according to their contracts.
- [ ] Enforce resource and sensitive-field authorization on the server.
- [ ] Never let templates or serializers traverse an uncontrolled entity graph.
- [ ] Avoid lazy loading and N+1 queries during rendering.
- [ ] Use query-appropriate projections/fetch plans.
- [ ] Place mapping at the respective web, application, or persistence boundary.
- [ ] Context-encode output to reduce XSS risk.
- [ ] Ensure cache keys respect tenant, role, locale, and representation version.
- [ ] Include tests for mass assignment, data exposure, circular relationships, and query counts.
- [ ] Review DTO contracts whenever schemas or UIs change.

Passing persistence objects directly to the UI without control blurs the boundary between the database and presentation. It can leak internal data, let clients update unintended fields, trigger ORM queries during rendering, and lock the UI to persistence structure. By using request DTOs, response DTOs, ViewModels, and projections tailored to each use case, an MVC application keeps data contracts small, clear, and testable. Entities continue serving persistence and domain behavior on the server; the View receives only the data it needs for presentation.
