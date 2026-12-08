# The Role of the Presentation Model

In an MVC application, the View needs more information than raw business data. A task list page may need a page title, translated status labels, localized dates, currently selected filters, an empty state, pagination info, and whether to display an action button. If the View computes all of these itself, the template gradually accumulates logic and becomes coupled to the structure of the business Model.

A **Presentation Model** is an object that models the state and behavior needed for presentation. It separates decisions about how things are displayed and interacted with from concrete UI code. The View reads the Presentation Model to render; the Controller or presentation layer creates and updates that model based on data from use cases along with interaction state.

The Presentation Model typically lives in the presentation layer of an MVC application. It does not replace the Domain Model, is not a repository, and is not synonymous with Spring MVC's `org.springframework.ui.Model` parameter. The goal is to keep the View simple, allow changing presentation without modifying business rules, and keep display logic explicit enough to be tested independently.

## 1. What Is a Presentation Model?

A Presentation Model is a UI design pattern in which state and behavior serving presentation are grouped into a dedicated object. This object describes what the UI needs to know to render and react to interactions, rather than scattering those decisions across individual widgets or templates.

For example, a task list screen might need:

- A list of rows prepared for display.
- Human-readable status labels instead of internal status codes.
- Due dates formatted for the appropriate locale and timezone.
- Current filter, page, and sort order.
- Whether any data is present.
- Actions that can be shown to the user.
- Validation messages or action outcome notices.
- Loading state, data-load errors, or empty state if the UI supports those states.

Without a Presentation Model, the View might have to call formatting functions itself, compare statuses, check multiple conditions, and combine data from several sources. Templates become hard to read and hard to test.

The Presentation Model moves presentation-level decisions into a clearly structured object. The View primarily reads properties and renders content.

## 2. Where Does Presentation Model Fit in MVC?

The Presentation Model typically belongs to the presentation layer, sitting between application use case results and the View. The Controller receives a request, calls an application service, and uses the result to build a Presentation Model.

~~~mermaid
flowchart TD
    A["HTTP request / UI interaction"] --> B["Controller"]
    B --> C["Application Service / Use Case"]
    C --> D["Domain Model"]
    C --> R["Repository Port / Adapter"]
    D --> C
    R --> C
    C --> E["Application Result / Query DTO"]
    E --> F["Presentation Model"]
    B --> F
    F --> G["View / Template"]
    G --> H["HTML / UI"]
~~~

The data flow typically looks like this:

1. The Controller receives the request and interaction state.
2. The application service executes the use case or queries data.
3. The application returns a UI-neutral result.
4. The presentation layer maps that result into a Presentation Model.
5. The View reads the Presentation Model to render.
6. When the user interacts, the View sends a new command through the Controller or UI command handler.

The Presentation Model can be created inside the Controller, a presenter/assembler, or a factory in the presentation layer. Choose a placement that keeps the Controller from bloating and allows mapping logic to be tested separately.

### 2.1. Presentation Model Is Not a New Business Layer

A Presentation Model handles only UI needs. It can decide how a label is displayed, whether an info panel appears, or how an empty state is represented. It does not own core business rules such as "an order can only be refunded once paid."

For example, a Presentation Model might have a `showRefundButton` property so the View knows whether to render the button. Yet when the user clicks the button, the application service must still verify permissions and order state before issuing a refund. A display flag is not a business protection mechanism.

## 3. Distinguishing Commonly Confused Concepts

The term Model is used at several levels. Distinguish Presentation Model from other objects:

| Concept | Role | Example |
|---|---|---|
| MVC Model | Concept of the data/state that the View presents | Data for a screen |
| Spring `org.springframework.ui.Model` | Container holding attributes passed from Controller to View | `model.addAttribute("page", pageModel)` |
| Domain Model | Models business concepts and rules | `Task`, `Order`, `Account` |
| Application DTO/Result | Input/output data of a use case | `TaskSummary`, `CreateTaskResult` |
| Presentation Model | State and data prepared for the UI | `TaskListPresentationModel` |
| ViewModel | Common name for an object the View binds to | May be equivalent to Presentation Model depending on framework |

Presentation Model is a design pattern for separating presentation logic. ViewModel is a name used across many frameworks and architectures; in some places the two concepts are nearly synonymous, while in others a ViewModel carries additional framework conventions.

In particular, Spring's `org.springframework.ui.Model` parameter is merely a map-like container for adding attributes to the View's model. It does not automatically constitute the Presentation Model pattern. A Controller can place a Presentation Model into Spring's Model:

~~~java
model.addAttribute("page", presentationModel);
~~~

In this example, `presentationModel` is the object modeling UI state; Spring's Model is merely the carrier passing that object to the template.

## 4. What Is the Presentation Model Responsible For?

The primary scope of a Presentation Model is information and behavior meaningful only to how the UI operates.

### 4.1. Display State

Examples:
- Currently selected tab.
- Current filter and sort order.
- Current page and total page count.
- Values currently entered in a form.
- Success or error notifications.
- Loading, empty state, and error display state.
- Expanded or collapsed sections.

These states do not belong on a domain entity. A `Task` does not need to know whether the user is currently viewing the "All" tab or the "In Progress" tab.

### 4.2. Formatted Data

The Presentation Model can prepare:
- Locale-formatted dates.
- Currency-formatted monetary amounts.
- Translated status labels.
- Human-readable descriptive text.
- Fallback display values when optional data is absent.
- URLs or navigation info built by the presentation layer.

Formatting should use an explicit locale and timezone. Never assume the server's timezone is the user's timezone.

### 4.3. Derived State

Some properties are derived from other data:

- `showEmptyState` when the list has no rows.
- `showPagination` when there is more than one page.
- `showClearFilter` when the user has an active filter.
- `hasValidationErrors` when the form contains errors.
- `showCompleteAction` when policy indicates the action can be displayed.

Derived state keeps the View from having to write complex conditionals. If a value can be computed trivially from other fields, expose an accessor or compute it in the factory instead of storing duplicate copies.

### 4.4. Presentation Behavior

In highly interactive UIs, a Presentation Model can hold operations that mutate UI state, such as:
- Selecting a tab.
- Updating a draft filter.
- Opening/closing a panel.
- Computing button state as form inputs change.
- Determining which fields should display errors.

These operations manipulate only presentation state. Business actions such as creating an order, transferring money, or deleting an account must still go through application use cases.

## 5. What Should Not Go into a Presentation Model?

A Presentation Model must not become a dumping ground for the whole application. The following responsibilities belong to other layers:

| Do Not Place in Presentation Model | Appropriate Location |
|---|---|
| Business invariants and state transitions | Domain Model / Domain Policy |
| Multi-step use case orchestration | Application Service |
| Opening transactions and managing commit/rollback | Application layer |
| SQL, JPQL, database queries | Repository / Infrastructure |
| Identity authentication | Security infrastructure |
| Final authorization decision for an action | Authorization policy / Application service |
| Route definitions and HTTP handling | Controller / Web adapter |
| Sending emails or calling external services | Application use case / Infrastructure adapter |

A Presentation Model may carry a flag like `canEdit` to control display. However, it must never replace server-side permission checks. Users can tamper with requests or call endpoints directly.

A Presentation Model should also not hold `HttpServletRequest`, `HttpSession`, `EntityManager`, or a mutable JPA entity solely for the View to read. Those dependencies make the presentation object hard to test and tightly couple it to the framework or request lifecycle.

## 6. Example: Presentation Model for a Task List Page

Suppose an application query service returns UI-neutral data:

~~~java
public record TaskSummary(
    UUID id,
    String title,
    TaskStatus status,
    LocalDate dueDate,
    boolean completionAllowed
) {}

public record TaskListPageData(
    List<TaskSummary> tasks,
    String selectedStatus,
    int page,
    int totalPages
) {}
~~~

This is an application result. It contains the data needed by the query use case, without necessarily having localized status labels or formatted dates for the UI.

The presentation layer defines dedicated types:

~~~java
public record TaskRowPresentation(
    UUID id,
    String title,
    String statusLabel,
    String dueDateText,
    boolean showCompleteAction
) {}

public record TaskListPresentationModel(
    String pageTitle,
    List<TaskRowPresentation> rows,
    String selectedStatus,
    int page,
    int totalPages,
    boolean showEmptyState,
    boolean showPagination,
    boolean showClearFilter
) {
    public TaskListPresentationModel {
        rows = List.copyOf(rows);
    }
}
~~~

A factory maps the data:

~~~java
public final class TaskListPresentationFactory {
    private final MessageSource messages;

    public TaskListPresentationFactory(MessageSource messages) {
        this.messages = messages;
    }

    public TaskListPresentationModel create(
        TaskListPageData data,
        Locale locale
    ) {
        DateTimeFormatter dateFormatter =
            DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
                .withLocale(locale);

        List<TaskRowPresentation> rows = data.tasks().stream()
            .map(task -> new TaskRowPresentation(
                task.id(),
                task.title(),
                statusLabel(task.status(), locale),
                task.dueDate() == null
                    ? "No due date"
                    : task.dueDate().format(dateFormatter),
                task.completionAllowed()
            ))
            .toList();

        boolean hasFilter =
            data.selectedStatus() != null
            && !data.selectedStatus().isBlank();

        return new TaskListPresentationModel(
            "Task List",
            rows,
            data.selectedStatus(),
            data.page(),
            data.totalPages(),
            rows.isEmpty(),
            data.totalPages() > 1,
            hasFilter
        );
    }

    private String statusLabel(
        TaskStatus status,
        Locale locale
    ) {
        String messageCode = switch (status) {
            case OPEN -> "task.status.open";
            case IN_PROGRESS -> "task.status.in-progress";
            case DONE -> "task.status.done";
            case CANCELLED -> "task.status.cancelled";
        };

        return messages.getMessage(messageCode, null, locale);
    }
}
~~~

The example uses Spring's `MessageSource` to resolve labels from a message bundle by locale. The factory can also accept a `Clock`, `ZoneId`, or formatter policy if display depends on time and timezone.

The Presentation Model is constructed from application data and display rules. It does not access repositories, mutate `Task` entities, or decide on its own whether a `Task` is business-eligible for completion. `completionAllowed` is purely an affordance flag for display; the complete use case must still verify permissions and state when invoked.

### 6.1. Controller Builds the Presentation Model

~~~java
@Controller
@RequestMapping("/tasks")
class TaskController {
    private final TaskQueryService taskQueryService;
    private final TaskListPresentationFactory presentationFactory;

    TaskController(
        TaskQueryService taskQueryService,
        TaskListPresentationFactory presentationFactory
    ) {
        this.taskQueryService = taskQueryService;
        this.presentationFactory = presentationFactory;
    }

    @GetMapping
    String list(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "0") int page,
        Locale locale,
        Model model
    ) {
        TaskListPageData data =
            taskQueryService.findPage(status, page);

        TaskListPresentationModel pageModel =
            presentationFactory.create(data, locale);

        model.addAttribute("page", pageModel);
        return "tasks/list";
    }
}
~~~

The Controller receives HTTP, calls the query service, and puts the Presentation Model into Spring's Model. The template does not need to know about application results or domain status enums.

### 6.2. View Only Renders Properties

Thymeleaf example:

~~~html
<h1 th:text="${page.pageTitle}">Task List</h1>

<p th:if="${page.showEmptyState}">
    No matching tasks found.
</p>

<table th:if="${!page.showEmptyState}">
    <tr th:each="task : ${page.rows}">
        <td th:text="${task.title}">Task title</td>
        <td th:text="${task.statusLabel}">Status</td>
        <td th:text="${task.dueDateText}">Due date</td>
        <td>
            <form th:if="${task.showCompleteAction}"
                  th:action="@{/tasks/{id}/complete(id=${task.id})}"
                  method="post">
                <button type="submit">Complete</button>
            </form>
        </td>
    </tr>
</table>

<nav th:if="${page.showPagination}">
    <!-- Pagination links -->
</nav>
~~~

The View focuses on structure and rendering. It does not have to convert enums to labels, format dates, or calculate empty-state conditions itself.

## 7. Presentation Model for Forms

Forms carry more state than a list: in-progress inputs, selections, field-level errors, global messages, and available options to display.

A task creation page can be modeled as:

~~~java
public record FieldMessage(
    String field,
    String message
) {}

public record CreateTaskPageModel(
    String title,
    String dueDate,
    List<String> categories,
    List<FieldMessage> fieldErrors,
    String formError,
    boolean canSubmit
) {
    public CreateTaskPageModel {
        categories = List.copyOf(categories);
        fieldErrors = List.copyOf(fieldErrors);
    }

    public boolean hasErrors() {
        return !fieldErrors.isEmpty()
            || formError != null;
    }
}
~~~

When the user submits the form:
1. The Controller binds data to a Form/Request object.
2. Validation checks formatting and constraints.
3. If there are errors, the Controller maps `BindingResult` into display info.
4. The Presentation Model retains entered values and the list of options.
5. The View re-renders the form with errors next to the right fields.
6. If valid, the Controller creates a command and invokes the use case.

Do not pass raw `BindingResult` or exception objects directly into the Presentation Model. Convert them into stable presentation information such as field names and curated messages.

A form's Presentation Model may keep the date string entered by the user so it can re-render the exact input. The command sent to the application layer should use a business-appropriate type, such as `LocalDate`. The two representations serve different purposes.

### 7.1. Validation Errors and Business Errors

Input validation might say "Due date is not in a valid format." A business error might say "Cannot change due date because the task is locked." Both can appear on the form, yet their origins differ.

The Controller/presentation layer converts errors into `FieldMessage` or `formError`. The domain/application still owns the rules and does not need to know where the template displays the message.

## 8. Presentation Model and Interactive State

A Presentation Model is particularly useful when a screen has rich interactive state:

- The user picks a tab and corresponding content updates.
- A draft filter differs from the currently applied filter.
- A panel opens or closes.
- Whether a form is ready to submit.
- An action is loading and temporarily locks a button.
- A transient notification needs to dismiss after user confirmation.

For example, with a list filter, you can distinguish:
- `draftFilter`: the value the user is currently typing.
- `appliedFilter`: the value already sent to the server and affecting results.
- `selectedTab`: the currently selected tab.
- `resultState`: loading, success, empty, or error.

Do not cram all these states into domain entities. They reflect the UI's interaction progress.

### 8.1. Deriving State Instead of Storing Duplicates

If `showClearFilter` is always equal to `selectedStatus != null`, compute it directly from `selectedStatus`. Storing both fields independently risks them drifting out of sync after an update.

Rules:
- Store source state where needed.
- Compute derived state from that source.
- Cache derived state only when there is a performance reason and a way to keep it synchronized.
- Avoid creating multiple booleans with contradictory relationships like `isLoading`, `isDone`, `hasError` without defining a state machine.

For screens with multiple states, consider an enum or sealed type instead of arbitrary booleans. For instance, `LoadState = Loading | Loaded(data) | Failed(message)` prevents impossible states such as being both loading and failed.

## 9. Presentation Model Lifecycle in Server-Rendered Apps

In server-rendered Spring MVC, each HTTP request typically creates a fresh Presentation Model for that response. Once the View finishes rendering, the object is no longer kept as a long-lived store.

This means:
- Filters that must persist across requests should live in query parameters or resubmitted form state.
- Post-redirect notices can use flash attributes or an appropriate messaging mechanism.
- Data needed across multiple steps can live in a session or an explicitly scoped store.
- Never store a user's mutable Presentation Model in a field of a singleton Controller.

A singleton Controller can serve many concurrent requests. Keeping `currentPageModel` in an instance field would allow one user's request to overwrite another user's state. Create the model in a local variable per request.

### 9.1. Post/Redirect/Get

For successful forms, the Post/Redirect/Get pattern is commonly used:
1. POST receives data and invokes the use case.
2. The server persists changes.
3. The Controller redirects to the result page.
4. GET creates a fresh Presentation Model from the saved data.

This avoids browser POST resubmission on page refresh. To display a notice after redirect, flash attributes can be used, though flash attributes should not be treated as long-term business state storage.

## 10. Presentation Model in SPAs or Client-Side UIs

In an SPA, a Presentation Model can live on the client and persist state across multiple interactions without reloading the entire page. Frameworks may call this object a ViewModel, store, or component state.

Examples:
- Form state.
- Currently displayed list.
- Loading/error state of API calls.
- Filters and sorting.
- Modal or drawer state.
- Selection and pagination state.

A client-side Presentation Model is not an authoritative source for business data. Users can modify state in the browser. The server must still authenticate, authorize, and enforce invariants.

When using React, Vue, Angular, or another framework, state can be managed via components, stores, or reactive models. You do not need a dedicated Presentation Model class for every tiny component; the pattern shines when presentation logic is complex enough or needs reuse and independent testing.

## 11. Presentation Model vs. MVP and MVVM

Presentation Model is closely related to other UI patterns, yet not identical:

| Pattern | Intermediary | How Does the View Interact with Logic? |
|---|---|---|
| MVC | Controller and Model | Controller handles input; View displays data from Model |
| Presentation Model | Object modeling presentation state/behavior | View reads and stays in sync with Presentation Model |
| MVP | Presenter | View is typically passive; Presenter drives View through an interface |
| MVVM | ViewModel | View binds to ViewModel properties/commands, typically via data binding |

### 11.1. Presentation Model and MVC

Traditional MVC does not require a separate Presentation Model. In simple apps, the Controller can prepare a few attributes for the View. As display logic grows, Presentation Model groups that logic into a structured, testable object.

### 11.2. Presentation Model and MVP

In MVP, the Presenter typically controls the View through an interface. A Presentation Model can hold display state observed by the View, while the Presenter coordinates events and updates the model. The two patterns can be combined, but their roles should not be conflated.

### 11.3. Presentation Model and MVVM

MVVM typically uses data binding so the View synchronizes automatically with the ViewModel. The ViewModel can contain observable properties and commands. Presentation Model can be viewed as an idea closely related to ViewModel, though not every Presentation Model has MVVM-style binding or commands.

Terminology depends on frameworks and literature. When reading a codebase, look at what an object actually does rather than relying solely on class names.

## 12. Testing Presentation Model

A major benefit of Presentation Model is the ability to test presentation logic without rendering UI or running a database.

Test groups:

| Test Type | What It Verifies |
|---|---|
| Mapping tests | Application results map accurately to Presentation Model |
| Derived state tests | Empty state, pagination, filter indicators are computed properly |
| Formatting tests | Dates, amounts, status labels match locale/timezone |
| Form state tests | Entered values and validation errors are preserved accurately |
| Interaction state tests | Tab selection, panel toggling, loading/error states transition properly |
| MVC tests | Controller puts the right Presentation Model into the View or response |
| View tests | Template renders properties and states properly |

Example unit test for the factory:

~~~java
@Test
void createsEmptyStateWhenNoTasksExist() {
    TaskListPageData data = new TaskListPageData(
        List.of(),
        null,
        0,
        0
    );

    TaskListPresentationModel model =
        factory.create(data, Locale.forLanguageTag("vi-VN"));

    assertThat(model.rows()).isEmpty();
    assertThat(model.showEmptyState()).isTrue();
    assertThat(model.showPagination()).isFalse();
    assertThat(model.showClearFilter()).isFalse();
}
~~~

This test needs no Spring context or database. It simply verifies presentation rules in the factory.

Example testing labels and dates:

~~~java
@Test
void formatsTaskRowForVietnameseLocale() {
    TaskSummary task = new TaskSummary(
        UUID.fromString("8b1e4f5a-0000-0000-0000-000000000001"),
        "Prepare report",
        TaskStatus.OPEN,
        LocalDate.of(2026, 11, 19),
        true
    );

    TaskListPageData data = new TaskListPageData(
        List.of(task),
        "OPEN",
        0,
        1
    );

    TaskListPresentationModel model =
        factory.create(data, Locale.forLanguageTag("vi-VN"));

    assertThat(model.rows()).hasSize(1);
    assertThat(model.rows().get(0).statusLabel())
        .isEqualTo("Open");
    assertThat(model.rows().get(0).showCompleteAction())
        .isTrue();
}
~~~

Formatted dates can vary by JDK locale provider; if testing exact strings, fix the formatter and locale environment or assert meaningful properties rather than depending on machine configuration.

### 12.1. Do Not Test Permissions Solely Through Presentation Model

A test asserting `showCompleteAction == true` only proves the UI was instructed to display the button. Separate tests on the complete use case are needed to prove the server rejects unauthorized users or tasks in an invalid state.

Presentation tests and authorization tests guard two different responsibilities.

## 13. Accessibility and UI Consistency

Presentation Models also help Views represent state consistently and accessibly:

- Loading states have labels recognizable by assistive technologies.
- Form errors bind to the right fields and carry clear messages.
- Empty states explain why there are no results and how to proceed.
- Disabled buttons include reasons when helpful.
- States are not conveyed by color alone.
- Dates and numbers are locale-formatted while retaining clear semantic meaning.

Do not let the Presentation Model provide only colors or icons without corresponding text labels. Views must still use semantic HTML and proper accessibility attributes; the Presentation Model provides state and content, while the View decides markup structure.

## 14. When to Use a Presentation Model

A Presentation Model is helpful when:
- The View has many conditional display branches.
- Many fields need formatting or label translation.
- A screen combines data from multiple use cases.
- Forms have rich states and error cases.
- Display logic is reused across multiple Views.
- You want to test presentation logic without running the UI.
- Templates or UI components are accumulating too many expressions and conditionals.

You do not need to create a Presentation Model for a static page displaying a single string. If an object merely copies fields one-for-one from a DTO into another object without adding presentation semantics, it creates unnecessary boilerplate.

You can start with a small ViewModel when repeated display logic appears, and expand as actual needs grow.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Confusing Spring Model with Presentation Model | Only an attribute container exists; display logic remains scattered in templates | Create a dedicated object modeling UI state |
| Putting an entire Domain Entity into Presentation Model | UI couples to business and persistence structures | Map to minimal presentation data |
| Putting business rules in Presentation Model | Other callers are not protected by the same rules | Keep invariants in domain/application |
| Accessing repositories from Presentation Model | UI object becomes tied to persistence | Build model from application results |
| Using display flags instead of authorization | Users can still invoke endpoints directly | Check permissions on the server every time |
| Storing mutable models in singleton Controllers | User requests can overwrite each other's state | Create per-request instances or use explicitly scoped stores |
| Duplicating derived state | Displayed properties can contradict each other | Compute derived state from the source |
| Cramming everything into one huge ViewModel | Model becomes hard to understand and test | Split by screen or presentation region |
| Using Presentation Model for overly simple pages | Increases class count and boilerplate | Apply only when presentation logic is substantial |
| Putting HTTP/session/framework objects into the model | Hard to test and tied to external lifecycles | Use framework-independent data types |

## 16. Presentation Model Design Process

When a screen begins to develop complex presentation logic, follow these steps:

1. List the data the View needs to display.
2. List interaction states: filters, tabs, loading, empty, error, and form state.
3. Identify which properties are source data and which can be derived.
4. Identify which data comes from application use cases.
5. Map business data to labels, formats, and presentation structures.
6. Put presentation logic into a factory/assembler or Presentation Model where appropriate.
7. Keep business rules and authorization in the authoritative layers.
8. Pick an appropriate model lifecycle: per request, component, or store.
9. Keep the View focused on rendering and interaction.
10. Write unit tests for mapping, derived state, formatting, and validation display.

If a screen is server-rendered, the model is usually created fresh per request. If the UI runs on the client, state may live longer inside a component or store. In either case, UI state must never become the authoritative source for business data.

## 17. Key Takeaways

A Presentation Model models state and behavior serving the UI. It gives the View prepared data, formatted labels, display states, and interaction info without forcing the View to perform heavy calculations or know domain/persistence details.

In MVC, the Presentation Model typically sits in the presentation layer and is constructed from application use case results. It differs from the Domain Model, application DTOs, and Spring's `org.springframework.ui.Model`; Spring's Model is merely a container passing attributes to the View. ViewModel is a closely related name in many frameworks, though you should examine how an object is actually used.

Keep Presentation Models independent of the database and HTTP, do not place business rules or final permissions inside them, never store per-user mutable state in singleton Controllers, and avoid creating abstractions for trivial screens. Test mapping, formatting, and derived state separately, and test use cases to ensure actions remain authenticated and authorized on the server.

Used in the right place, a Presentation Model establishes a clear contract between application results and the View. The UI can change its layout or presentation framework without dragging unnecessary changes into domain and persistence layers.
