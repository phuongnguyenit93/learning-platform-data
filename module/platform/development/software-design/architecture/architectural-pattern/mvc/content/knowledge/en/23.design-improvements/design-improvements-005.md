# Separating Form Data and Presentation Data

In an MVC application, the data users submit and the data the UI needs to display often have different shapes. A task-creation form only needs fields the user is allowed to enter, such as title, due date, and category. The display page may additionally need status labels, category lists, instructional text, button-visibility permissions, pagination information, and error messages.

If the same object is used for both directions, the application easily runs into problems: clients can send extra internal fields, the View becomes coupled to entity structure, display data gets mixed with write data, validation becomes hard to control, and UI changes can affect API contracts or business logic.

The design improvement is **separating form data (Form/Input Model) from presentation data (Presentation Model/ViewModel)**. The Form Model describes what clients are allowed to send for an operation. The Presentation Model describes what the View needs to render a screen. The Application Command and Domain Model continue to hold responsibility for executing the use case and protecting business rules.

In the **MODEL_VIEW_CONTROLLER** module, this separation clarifies the request flow, data contracts, form handling, error handling, security, and testing. The Controller receives the Form Model, converts valid data into a command, invokes the use case, and then prepares the Presentation Model for the View.

## 1. Why Should One Object Not Be Used for Both Form and View?

Suppose an edit-task page displays:

- Title.
- Due date.
- Category.
- Current status.
- Creator.
- Creation and update timestamps.
- Translated status label.
- List of selectable categories.
- A "Complete" or "Cancel" button depending on permissions and status.

The user is only allowed to edit the title, due date, and category. Fields such as creator, creation timestamp, status, or action permissions are managed by the server.

If a request binds directly into an entity containing all attributes, clients can attempt to send extra `ownerId`, `status`, `createdAt`, or other internal fields. This is a form of mass assignment/overposting. Even if the framework ignores certain fields, using an entity as the request contract leaves the update scope unclear.

If the form object itself is used for rendering, it lacks UI-only data such as status labels, option lists, or pagination info. Presentation attributes then tend to creep into the input object, tightly coupling two responsibilities.

Separating the two types of data clarifies:

- Form Model: what is the user allowed to enter?
- Presentation Model: what does the screen need to display?
- Application Command: what does the use case need to execute?
- Domain Model: how are business rules and state protected?

## 2. Map of Object Types in an MVC Flow

Naming may vary across frameworks, but an MVC application typically has these data contracts:

| Object | Data Direction | Responsibility |
|---|---|---|
| Form Model / Input DTO | Client → Controller | Holds allowed submitted fields and input validation |
| Application Command | Controller → Application | Expresses the use case request after adding trusted context |
| Domain Model / Entity | Inside business logic | Holds state and protects invariants |
| Query DTO / Application Result | Application → Presentation | Returns required data from a query use case |
| Presentation Model / ViewModel | Controller/Presenter → View | Holds data prepared for display |
| Response DTO | Server → API client | Defines public JSON or response contracts |

These objects do not necessarily have to be separate classes in every application. For a very simple screen, a single DTO may suffice. Separation should reflect real differences in responsibility, data ownership, and lifecycle.

### 2.1. Overall Data Flow

~~~mermaid
flowchart TD
    A["View: form and display data"] --> B["HTTP request"]
    B --> C["Controller: bind Form Model"]
    C --> D{"Valid input?"}
    D -->|No| E["Keep Form Model + errors"]
    E --> F["Build Presentation Model for screen"]
    F --> G["Re-render View"]
    D -->|Yes| H["Build Application Command"]
    H --> I["Application Service / Use Case"]
    I --> J["Domain Model + Repository"]
    J --> K["Application Result"]
    K --> L["Build Presentation Model or Response DTO"]
    L --> M["View / API response"]
~~~

In this flow, the Form Model never goes straight into the database. The Controller or application boundary converts it into a command. The application service checks permissions and orchestrates business logic. The Domain Model protects invariants. The result is then mapped into presentation data tailored to the screen.

## 3. Form Model Only Contains Data the Client Is Allowed to Send

A Form Model describes the input contract for a specific operation. Example of creating a task:

~~~java
public record CreateTaskForm(
    @NotBlank(message = "Title must not be blank")
    @Size(max = 120, message = "Title must be at most 120 characters")
    String title,

    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    LocalDate dueDate,

    @NotNull(message = "Please select a category")
    UUID categoryId
) {}
~~~

These fields are what the user is allowed to enter. The form does not have `ownerId`, `status`, `createdAt`, or `isAdmin`. The server takes the owner from the authenticated principal and applies default status according to business rules.

The Form Model can contain validation annotations to check syntax and input bounds. However, form validation does not replace domain rules. For example, a `categoryId` in valid UUID format does not mean that category exists or that the user is allowed to use it.

### 3.1. Form Models per Operation

You do not have to use one Form Model for every operation. Creating and editing may have different fields:

~~~java
public record CreateTaskForm(
    @NotBlank @Size(max = 120) String title,
    LocalDate dueDate,
    @NotNull UUID categoryId
) {}

public record UpdateTaskForm(
    @NotBlank @Size(max = 120) String title,
    LocalDate dueDate,
    @NotNull UUID categoryId
) {}
~~~

If two operations share the same contract and rules, they can share a type. If permissions, editable fields, or rules differ, separating them prevents accidentally widening write privileges.

For instance, a profile update screen should not accept role, account status, or email-verified flags just because the `User` entity has those properties.

### 3.2. Do Not Bind Directly into a Domain Entity

Error-prone approach:

~~~java
@PostMapping("/tasks")
String create(@ModelAttribute Task task) {
    taskRepository.save(task);
    return "redirect:/tasks";
}
~~~

Here, the framework can bind writable properties of the entity from the request. The scope of updatable data becomes dependent on the entity structure and binding mechanism.

Clearer approach:

~~~java
@PostMapping("/tasks")
String create(
    @Valid @ModelAttribute("form") CreateTaskForm form,
    BindingResult errors
) {
    // Check errors, construct command, and invoke use case
}
~~~

The Controller only receives the fields defined in the Form Model. The application service must still verify permissions and business rules before saving.

## 4. Presentation Model Only Contains Data Needed to Render

The Presentation Model describes the screen, not what the client is allowed to write. For example, a task creation page needs the page title, category list, help text, and display state:

~~~java
public record CategoryOption(
    UUID id,
    String label
) {}

public record CreateTaskPageModel(
    String pageTitle,
    List<CategoryOption> categories,
    String dueDateHelp,
    String submitLabel
) {
    public CreateTaskPageModel {
        categories = List.copyOf(categories);
    }
}
~~~

A Presentation Model can contain:
- Translated labels.
- Formatted date/money values.
- Option lists for selects.
- Empty/loading/error states.
- Pagination info.
- Instructional notices.
- Visibility flags for UI components.
- Prepared links or action labels.

These fields are not meant to be sent back to the server on submit. They are output data for the View to render.

### 4.1. ViewModel Is Not Where Business Rules Are Stored

For example, a Presentation Model may contain `showCompleteButton` so the View knows whether to show the complete button. Yet when the user clicks the button, the application service must still check permissions and Task status. Clients can forge requests even when buttons are hidden.

Display flags are UI hints, not security controls.

### 4.2. Derived State and Source Data

A Presentation Model can compute `showEmptyState` from the list of rows or `showPagination` from `totalPages`. When easily derived from source data, there is no need to store extra booleans that can contradict one another.

Example:

~~~java
public record TaskListPageModel(
    List<TaskRowViewModel> rows,
    int page,
    int totalPages
) {
    public boolean isEmpty() {
        return rows.isEmpty();
    }

    public boolean showPagination() {
        return totalPages > 1;
    }
}
~~~

If screen state is more complex, model explicit states instead of combining several disconnected flags like `isLoading`, `hasError`, and `isComplete` without defining valid transitions.

## 5. Distinguishing Form Model, Command, Domain Model, and ViewModel

Four objects can describe the same task while each answers a different question:

~~~java
// Data the user is allowed to enter.
public record CreateTaskForm(
    String title,
    LocalDate dueDate,
    UUID categoryId
) {}

// Application request to execute; owner is supplied by the server.
public record CreateTaskCommand(
    String title,
    LocalDate dueDate,
    UUID categoryId,
    UUID ownerId
) {}

// Query result data serving the screen.
public record TaskDetailQueryResult(
    UUID id,
    String title,
    TaskStatus status,
    LocalDate dueDate,
    String categoryName
) {}

// Data prepared for rendering.
public record TaskDetailViewModel(
    String title,
    String statusLabel,
    String dueDateText,
    String categoryLabel,
    boolean showCompleteAction
) {}
~~~

The Domain Model can be a separate class with state transition methods and invariants. It does not have to match `TaskDetailQueryResult` or `TaskDetailViewModel`.

| Question | Answering Object |
|---|---|
| What is the user allowed to enter? | Form Model |
| Which use case does the server want to execute? | Application Command |
| What is the valid business state? | Domain Model |
| What does the screen need to display? | Presentation Model |
| What data does the public API return? | Response DTO |

This separation is especially useful when forms and screens have different lifecycles or when the API contract differs from the HTML UI.

## 6. Complete Example with Spring MVC

Consider a task creation page. The user enters a title, due date, and category. The server must supply the list of active categories, preserve form data if validation fails, and assign the owner from the principal.

### 6.1. Form Model and Presentation Model

~~~java
public record CreateTaskForm(
    @NotBlank(message = "Title must not be blank")
    @Size(max = 120, message = "Title must be at most 120 characters")
    String title,

    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    LocalDate dueDate,

    @NotNull(message = "Please select a category")
    UUID categoryId
) {}

public record CategoryOption(
    UUID id,
    String label
) {}

public record CreateTaskPageModel(
    String heading,
    List<CategoryOption> categories,
    String dateHint,
    String submitLabel
) {
    public CreateTaskPageModel {
        categories = List.copyOf(categories);
    }
}
~~~

The Form Model only has `title`, `dueDate`, and `categoryId`. The Page Model holds auxiliary data to display the form. They can be created and passed to the template together, but should not be merged into a single input object.

### 6.2. Factory Creating Presentation Data

~~~java
@Component
class CreateTaskPageFactory {
    private final CategoryQueryService categories;
    private final MessageSource messages;

    CreateTaskPageFactory(
        CategoryQueryService categories,
        MessageSource messages
    ) {
        this.categories = categories;
        this.messages = messages;
    }

    CreateTaskPageModel create(UUID ownerId, Locale locale) {
        List<CategoryOption> options =
            categories.findAvailableFor(ownerId).stream()
                .map(category -> new CategoryOption(
                    category.id(),
                    category.displayName()
                ))
                .toList();

        return new CreateTaskPageModel(
            messages.getMessage("task.create.heading", null, locale),
            options,
            messages.getMessage("task.create.due-date-hint", null, locale),
            messages.getMessage("task.create.submit", null, locale)
        );
    }
}
~~~

The factory groups page-specific data preparation. The example uses Spring `MessageSource` to look up content by locale; message codes are declared in the application's message bundle. The factory can call a query service to fetch option lists and format labels. It should not save `Task` directly or enforce state transition rules.

If fetching options requires extensive data or access rules, the query service must scope results by user/tenant. Do not fetch all categories and merely hide disallowed ones in the template.

### 6.3. Application Command and Use Case

~~~java
public record CreateTaskCommand(
    String title,
    LocalDate dueDate,
    UUID categoryId,
    UUID ownerId
) {}

public record CreateTaskResult(UUID taskId) {}

public interface CreateTaskUseCase {
    CreateTaskResult handle(CreateTaskCommand command);
}
~~~

The Controller builds the command after validating the Form Model. `ownerId` comes from the principal, not from the form.

The application service can verify the category is within allowed scope, create the domain object, and save inside a transaction:

~~~java
@Service
class CreateTaskService implements CreateTaskUseCase {
    private final TaskRepository tasks;
    private final CategoryRepository categories;

    CreateTaskService(
        TaskRepository tasks,
        CategoryRepository categories
    ) {
        this.tasks = tasks;
        this.categories = categories;
    }

    @Transactional
    public CreateTaskResult handle(CreateTaskCommand command) {
        Category category = categories
            .findAvailableForOwner(
                command.categoryId(),
                command.ownerId()
            )
            .orElseThrow(CategoryNotAvailableException::new);

        Task task = Task.create(
            command.title(),
            command.dueDate(),
            category.id(),
            command.ownerId()
        );

        tasks.save(task);
        return new CreateTaskResult(task.id());
    }
}
~~~

The example assumes the repository provides a method scoping categories by owner. Domain rules such as valid title or initial status must still be protected inside `Task`. The transaction wraps the use case because that is the boundary orchestrating write operations.

### 6.4. Controller Combining the Two Contracts

~~~java
@Controller
@RequestMapping("/tasks")
class TaskController {
    private final CreateTaskUseCase createTask;
    private final CreateTaskPageFactory pageFactory;

    TaskController(
        CreateTaskUseCase createTask,
        CreateTaskPageFactory pageFactory
    ) {
        this.createTask = createTask;
        this.pageFactory = pageFactory;
    }

    // These routes are protected by the application's authentication policy.
    @GetMapping("/new")
    String newForm(
        @AuthenticationPrincipal AppPrincipal principal,
        Locale locale,
        Model model
    ) {
        model.addAttribute("form", new CreateTaskForm("", null, null));
        model.addAttribute(
            "page",
            pageFactory.create(principal.userId(), locale)
        );

        return "tasks/new";
    }

    @PostMapping
    String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        Locale locale,
        Model model,
        RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            model.addAttribute(
                "page",
                pageFactory.create(principal.userId(), locale)
            );
            return "tasks/new";
        }

        CreateTaskResult result = createTask.handle(
            new CreateTaskCommand(
                form.title(),
                form.dueDate(),
                form.categoryId(),
                principal.userId()
            )
        );

        redirect.addFlashAttribute(
            "notice",
            "Task created."
        );

        return "redirect:/tasks/" + result.taskId();
    }
}
~~~

Several important points:

- `BindingResult` immediately follows the `@Valid` parameter whose errors it captures.
- When validation fails, the Controller keeps the bound Form Model and rebuilds the Page Model needed for rendering.
- When valid, the Controller maps the Form Model into an Application Command.
- `ownerId` is taken from the authenticated principal.
- The use case decides whether data is created.
- On success, the Controller redirects to apply Post/Redirect/Get.

Business errors such as a category having just been deactivated can happen after validation. The Controller or exception handler must translate that error into an appropriate form message; never assume syntactically valid data is always business-valid.

### 6.5. View Receiving Separate Form Model and Page Model

Thymeleaf example:

~~~html
<h1 th:text="${page.heading}">Create task</h1>

<form th:action="@{/tasks}" th:object="${form}" method="post">
    <label for="title">Title</label>
    <input id="title" type="text" th:field="*{title}" />
    <p th:if="${#fields.hasErrors('title')}"
       th:errors="*{title}"></p>

    <label for="dueDate">Due date</label>
    <input id="dueDate" type="date" th:field="*{dueDate}" />
    <small th:text="${page.dateHint}"></small>
    <p th:if="${#fields.hasErrors('dueDate')}"
       th:errors="*{dueDate}"></p>

    <label for="categoryId">Category</label>
    <select id="categoryId" th:field="*{categoryId}">
        <option value="">Select a category</option>
        <option th:each="category : ${page.categories}"
                th:value="${category.id}"
                th:text="${category.label}">
        </option>
    </select>
    <p th:if="${#fields.hasErrors('categoryId')}"
       th:errors="*{categoryId}"></p>

    <button type="submit" th:text="${page.submitLabel}">Create task</button>
</form>
~~~

Form binding uses `form`; auxiliary page data uses `page`. The View does not need to know Application Commands or Domain Entities. With Thymeleaf–Spring Security integration, a CSRF token is usually added automatically to POST forms; if the application customizes this mechanism, ensure the form sends the token per security configuration.

## 7. Handling Validation Without Mixing the Two Data Types

There are at least three distinct error groups:

1. **Binding error:** cannot convert a request string into the expected type, such as a malformed date.
2. **Input validation:** data does not satisfy form constraints, such as blank title or exceeding max length.
3. **Business validation:** data is properly formatted but invalid given current state or business rules, such as a closed category or the user not being allowed to create tasks in that project.

The Form Model and `BindingResult` support the first and second groups. Application/Domain is responsible for the third group. The presentation layer converts errors into user-understandable messages.

### 7.1. Preserving Form Data on Error

For validation errors, you typically re-render the same template in POST to keep entered values and errors. Auxiliary data such as category lists, country lists, or reference choices must be reloaded. Returning the template without the Page Model can prevent the form from rendering even though the error was caught properly.

Avoid redirecting when you want to keep the default `BindingResult` because a redirect creates a new request and error state does not persist automatically. If redirecting after an error is required, design an explicit mechanism to store errors and form data; this is more complex and can leak data if stored improperly.

### 7.2. Do Not Pass Raw Exceptions to the View

A Presentation Model can contain `formError` or a list of `FieldMessage`:

~~~java
public record FieldMessage(
    String field,
    String message
) {}

public record FormFeedback(
    List<FieldMessage> fieldErrors,
    String formError
) {}
~~~

The Controller translates known business exceptions into safe messages. Do not pass raw exception messages, SQL, or stack traces into templates. If a trace ID is needed for support, display a short reference code and log details internally.

## 8. Separating Form Data from Display Data on Edit Pages

An edit page usually needs both initial editable data and additional presentation data:

~~~java
public record EditTaskForm(
    @NotBlank @Size(max = 120) String title,
    LocalDate dueDate,
    @NotNull UUID categoryId,
    long version
) {}

public record EditTaskPageModel(
    String heading,
    String statusLabel,
    List<CategoryOption> categories,
    String createdAtText,
    boolean showDeleteAction
) {}
~~~

The form holds editable fields. `version` can be used as an optimistic concurrency token if the app wants to detect stale forms; it is not access permission, and the server must verify the version on update.

The Page Model holds read-only state such as status labels and creation time. Do not put `createdAt` in the form and allow clients to modify it. If a field must not be changed, it should not appear as a writable value in the input contract.

### 8.1. Initializing the Form Model from Existing Data

GET edit can load a query result and map it into two objects:

~~~java
@GetMapping("/{id}/edit")
String editForm(
    @PathVariable UUID id,
    @AuthenticationPrincipal AppPrincipal principal,
    Locale locale,
    Model model
) {
    EditTaskQueryResult result =
        taskQueryService.getEditableTask(id, principal.userId());

    model.addAttribute(
        "form",
        new EditTaskForm(
            result.title(),
            result.dueDate(),
            result.categoryId(),
            result.version()
        )
    );

    model.addAttribute(
        "page",
        editTaskPageFactory.create(result, principal.userId(), locale)
    );

    return "tasks/edit";
}
~~~

The query service must verify that the resource belongs to the user's allowed scope. Do not load an arbitrary entity and rely on the View hiding buttons to protect data.

POST update receives the Form Model, checks validation, and converts it into an `UpdateTaskCommand`. The application service checks permissions, version, and status before saving.

## 9. Form Model and API Request DTO

HTML forms and JSON APIs can invoke the same use case without necessarily sharing the same request class.

For example:
- Forms use date strings matching HTML date input format.
- APIs may use ISO-8601 or a timestamp with timezone.
- Forms may submit `categoryId` as a string.
- APIs may include metadata, idempotency keys, or nested structures.
- Forms need to preserve entered values and per-field messages.
- APIs need stable error codes for clients.

If the two contracts differ, create separate Form Models and API Request DTOs and map both to the same Application Command. If the contracts are genuinely identical, sharing a type can reduce duplication; do not split classes solely because of naming differences.

### 9.1. Do Not Return the Form Model as a Default Response

A Form Model is designed to receive input. It may contain fields unsuitable to expose in responses, or lack data needed by the UI. Response DTOs should be designed for client needs and not accidentally mirror the entire request structure.

Similarly, do not return Domain Entities straight as JSON just because a serializer can read their properties. Response contracts should be stable and contain only fields allowed to be exposed.

## 10. Security During Binding and Mapping

Separating data reduces risk but does not guarantee safety automatically. Control the following points:

- Declare in the Form Model only fields users are allowed to submit.
- Never take `ownerId`, `role`, `tenantId`, or trusted status from the form.
- Obtain identity from the authenticated security principal.
- Check permissions per resource inside the use case.
- Scope option lists by owner/tenant.
- Verify referenced IDs like `categoryId` belong to allowed scope.
- Do not serialize internal fields or sensitive data into ViewModels/Response DTOs.
- Use CSRF protection for cookie-session-based forms.
- Use output encoding when rendering user-entered data.

A Form Model containing only `categoryId` does not prove the user is allowed to select that category. The server must load or verify the category within the corresponding permission scope.

### 10.1. Mapping Is Not Validation

The mapping:

~~~java
new CreateTaskCommand(
    form.title(),
    form.dueDate(),
    form.categoryId(),
    principal.userId()
)
~~~

merely transfers data between contracts. It does not prove `categoryId` is valid, the user has permission, or `title` satisfies all business rules. Checks must sit at the authoritative layer.

### 10.2. Do Not Use Hidden Fields as a Trusted Source

A hidden field is still client-submitted data. Hidden fields may be used for an ID or version as part of the contract, but the server must verify both values and permissions. Do not use hidden fields to trust `ownerId`, `role`, `price`, or server-decided status.

## 11. Data Lifecycle and Post/Redirect/Get

A Form Model typically lives within a single request. When validation fails and the server re-renders the same response, it preserves values and `BindingResult` for that request. On successful submission, Post/Redirect/Get issues a new GET to display saved data.

~~~mermaid
sequenceDiagram
    actor User
    participant View
    participant Controller
    participant UseCase
    User->>View: Open form
    View->>Controller: GET /tasks/new
    Controller-->>View: Empty Form Model + Page Model
    User->>View: Enter and submit
    View->>Controller: POST /tasks
    Controller->>Controller: Bind + validate
    alt Has errors
        Controller-->>View: Entered Form Model + BindingResult + Page Model
        View-->>User: Re-render form and errors
    else Valid
        Controller->>UseCase: Application Command
        UseCase-->>Controller: Creation result
        Controller-->>View: Redirect
        View->>Controller: GET /tasks/{id}
        Controller-->>View: New Presentation Model
        View-->>User: Detail page
    end
~~~

Never store a mutable Form Model in a singleton Controller field or a variable shared across users. A Controller can handle multiple concurrent requests; form data must be request-scoped or stored in a user/session-keyed store with clear security policies.

Flash attributes can carry brief notices across redirects. They do not replace databases or application state and are unsuitable for storing long-lived business data.

## 12. Where Should Mapping Live?

Mapping can live in the Controller, a factory/assembler, or the application layer depending on data direction and responsibility:

| Mapping | Usually Appropriate Location |
|---|---|
| Form Model → Application Command | Controller or request mapper in presentation |
| Domain Entity → Application Result/Query DTO | Application/query service or repository projection |
| Query DTO → Presentation Model | Presenter, factory, or assembler in presentation |
| Domain Entity → Persistence Entity | Infrastructure mapper if separating domain from ORM |
| Application Result → API Response DTO | API adapter/presenter |

Do not create a monolithic mapper that knows every layer and every object type. Mapping should be explicit per use case or screen so readers know which data is permitted to cross boundaries.

For simple mappings of a few fields, writing directly in the Controller can be easy to read. When mappings repeat, involve many formatting rules, or are shared across screens, a dedicated factory/assembler adds value.

## 13. Testing the Two Contracts Independently

Separating Form Model and Presentation Model creates small, clear test points:

| Scope | What to Verify |
|---|---|
| Form Model | Binding, validation, allowed accepted fields |
| Form → Command mapper | Correct value transfer and server-supplied principal/tenant |
| Application service | Permissions, business rules, transactions |
| Presentation factory | Labels, formatting, options, derived state |
| Controller MVC test | Invalid request returns form with errors; valid request calls use case and redirects |
| View test | Template reads expected properties from Form Model and Page Model |
| Security integration | Client cannot spoof owner, role, or access out-of-scope data |

Example Form Model test:

~~~java
class CreateTaskFormTest {
    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void rejectsBlankTitle() {
        CreateTaskForm form =
            new CreateTaskForm(" ", LocalDate.now(), UUID.randomUUID());

        Set<ConstraintViolation<CreateTaskForm>> violations =
            validator.validate(form);

        assertThat(violations)
            .extracting(ConstraintViolation::getPropertyPath)
            .extracting(Object::toString)
            .contains("title");
    }
}
~~~

Example Presentation Factory test:

~~~java
@Test
void createsPageModelWithAvailableCategories() {
    Locale locale = Locale.forLanguageTag("vi-VN");
    given(categoryQueryService.findAvailableFor(ownerId))
        .willReturn(List.of(category));
    given(messages.getMessage("task.create.heading", null, locale))
        .willReturn("Create task");
    given(messages.getMessage("task.create.due-date-hint", null, locale))
        .willReturn("Leave blank if due date is not set");
    given(messages.getMessage("task.create.submit", null, locale))
        .willReturn("Create task");

    CreateTaskPageModel page =
        factory.create(ownerId, locale);

    assertThat(page.heading()).isEqualTo("Create task");
    assertThat(page.categories())
        .extracting(CategoryOption::id)
        .containsExactly(category.id());
}
~~~

An MVC test for validation should verify:
- POST with blank title returns the create template.
- `BindingResult` has an error on `title`.
- Page Model still includes the category list.
- The use case is not invoked.
- User input in valid fields is preserved.

A valid request test should verify the command receives `ownerId` from the principal rather than from form data. Security tests should submit spoofed fields like `ownerId` or `status` and prove they cannot overwrite server-managed data.

## 14. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using a JPA Entity as the Form Model | Clients can bind internal fields; form depends on persistence | Use a Form/Input DTO limiting fields |
| Using the same object for input and output despite different contracts | Mixes write data with display data | Separate Form Model and Presentation Model |
| Putting option lists into the Form Model | Input contract contains server-only reference data | Place options in Page/ViewModel |
| Putting `ownerId` or `role` in the form | Risk of mass assignment / privilege spoofing | Take from principal and check on server |
| Thinking form validation protects all rules | Other callers can bypass forms | Protect invariants in domain/application |
| Presentation Model accessing repositories | Presentation logic depends on persistence | Use query services/factories |
| View formatting and deriving complex state itself | Templates bloat and become hard to test | Prepare a Presentation Model |
| Redirecting on validation error without saving state | Loses entered input and errors | Re-render form or design explicit state transfer |
| Storing mutable Form Model in a singleton Controller | Concurrent requests can overwrite each other's data | Keep state request-scoped |
| Splitting too many DTOs with no differences | Unnecessary boilerplate and mapping | Only split when contracts/lifecycles/responsibilities differ |

## 15. Process for Refactoring a Screen Sharing a Single Model

You do not need to rewrite the whole application to apply this separation. You can refactor screen by screen:

1. List the fields the client is actually allowed to edit.
2. Create a Form Model / Input DTO containing only those fields.
3. Remove owner, role, internal status, and timestamps from the input contract.
4. Create a Presentation Model for options, labels, auxiliary data, and display state.
5. Move repeated formatting or conditional logic out of the template.
6. Map the Form Model into an Application Command after binding/validation.
7. Obtain identity and tenant from the principal or trusted context.
8. Keep business rules and authorization in application/domain.
9. Re-test POST validation to preserve form values and auxiliary data.
10. Add binding, mapping, ViewModel, and access-control tests.
11. Remove unneeded entity attributes or template logic after verifying all callers.

If a screen has only a single input field and no extra presentation data, creating two classes may not bring benefits yet. Split when there are real differences in write permissions, data sources, formatting, or lifecycles.

## 16. Key Takeaways

Form Model and Presentation Model serve two different directions. The Form Model describes the data clients are allowed to send; the Presentation Model describes the data the View needs to display. The Application Command expresses the use case after the server adds trusted context; the Domain Model protects business state and rules.

Do not bind Domain/JPA Entities directly to forms, do not pass client-supplied owner or role into commands as trusted data, and do not treat display flags as authorization. When validation fails, keep the Form Model with errors and rebuild auxiliary page data. On success, convert the form to a command, invoke the use case, and use an appropriate redirect or response DTO.

Separating the two contracts keeps the View independent of storage structure, prevents forms from accidentally widening write permissions, and lets presentation logic be tested independently. Create only as many objects as actual screen differences require; the goal is clear boundaries, not a higher class count.
