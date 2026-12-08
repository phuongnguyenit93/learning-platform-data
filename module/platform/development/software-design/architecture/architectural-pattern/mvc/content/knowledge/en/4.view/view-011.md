# Boundaries Between View, ViewModel, and Data Mapper

In MVC, the View is responsible for presenting information to users. Yet the data business logic persists is rarely structured for direct display: a domain object may hold internal fields, relationships to other objects, and rules unrelated to the current screen. If the View couples directly to that structure, the UI becomes difficult to evolve and risks exposing unintended data.

A clean way to organize this is placing a presentation model between business logic and the View. This model is commonly called a **ViewModel** or **presentation model**. A **data mapper** converts business-side data into the structure the View needs; on the write side, a mapper can convert form data into application commands. ViewModel and mapper together establish an explicit contract between presentation and the rest of the application.

Distinguish terminology across frameworks. In Spring MVC, **org.springframework.ui.Model** is where the Controller places attributes for the View during a request. It is a data container for the template—not a specific ViewModel class and not the entire Model in the MVC architectural sense. This article uses ViewModel to mean a data model dedicated to a specific screen or response.

## 1. Responsibility Boundaries of View, ViewModel, and Mapper

These three concepts are closely related yet solve distinct problems:

| Component | Responsibility | Should know | Should not own |
|---|---|---|---|
| **View** | Render data and capture interactions | ViewModel structure, display states, user-facing notices | Database queries, business rules, authorization decisions |
| **ViewModel** | Describe data and states needed by a View | Fields required by the screen, presentation data types | Database connections, request orchestration, business persistence behavior |
| **Mapper** | Transform between data structures at two boundaries | Source and target structures, presentation-oriented conversion rules | Core business decisions, data access, bypassing permission checks |

For example, a task detail screen might need title, status label, formatted due date, and whether to display an edit button. The `Task` domain object may contain status codes, creation timestamps, owner metadata, and other internal fields. The ViewModel holds only the fields the detail screen needs.

The View uses the ViewModel to construct UI. The mapper transforms data from business objects into the ViewModel. The Controller or presentation service coordinates components to fetch data and produce responses. This separation gives each party an understandable contract.

### ViewModel Is Not Every Kind of Model

The term “Model” appears at multiple layers:

- **Domain Model** describes business concepts, state, and rules.
- **Persistence Model / Entity** reflects how data is mapped and stored, such as a JPA entity.
- **Request Model / Form Object** describes data received from forms or requests.
- **ViewModel / Presentation Model** describes data a View needs for presentation.
- **org.springframework.ui.Model** in Spring MVC is the attribute container passed to the View for the current request.

These objects may share similarly named fields, yet their purposes and lifecycles differ. Do not reuse a single class just because attributes share names.

The ViewModel discussed here is also not necessarily the ViewModel of the MVVM pattern. In MVVM, a ViewModel typically holds interactive state and behaviors for data binding with the View. In traditional Spring MVC applications, a ViewModel may simply be an immutable DTO built for a single render.

## 2. Why Not Pass Business Objects Directly to the View?

Passing entities or domain objects straight into templates looks convenient because you skip writing intermediate classes. However, doing so creates several risks.

### 2.1. View Couples to Internal Structure

Suppose the `Task` entity renames a field, changes a relationship, or alters how status is stored. If templates access those properties directly, storage changes force UI edits even though presentation needs stayed the same.

A ViewModel establishes a more stable contract. Business internals can reorganize, the mapper updates the conversion, and the View keeps consuming the promised fields.

### 2.2. Risk of Unintended Data Exposure

An entity may carry private emails, internal notes, identifiers, audit metadata, or relationships not meant for the current user. When returning raw entities to a View or serializing them straight to JSON, a newly added field can inadvertently become public data.

A ViewModel enforces an explicit allowlist: declare only fields genuinely needed by the response. Adding a property to an entity does not automatically expose it in the UI or API.

### 2.3. Triggering Unexpected Data Access

With ORMs using lazy relationships, a template reading an associated attribute can trigger extra queries. Iterating over a list can cause N+1 queries or errors if the persistence session has closed. Building a ViewModel at the application boundary fetches the exact needed data prior to rendering and stops templates from accidentally driving database access.

### 2.4. Difficulty Expressing UI Language

Domain objects commonly store status codes like `OPEN`, `IN_PROGRESS`, or `DONE`. The View may need localized labels, dates in the user's time zone, or a flag indicating whether an action button should appear. Those presentation values do not necessarily belong on domain objects.

The ViewModel can expose `statusLabel`, `dueDateText`, and `canEdit`. Thus, the View concentrates on display rather than interpreting business codes itself.

## 3. How Should a ViewModel Be Designed?

A good ViewModel reflects the needs of one View or a group of Views sharing identical contracts. It does not need to mirror every property of an entity.

For example, a task detail screen might use:

~~~java
public record TaskDetailsViewModel(
    String title,
    String statusLabel,
    String dueDateText,
    boolean canEdit
) {}
~~~

Each field carries direct meaning for the screen:

- **title** is the prepared title for display.
- **statusLabel** is the user-friendly status label.
- **dueDateText** is the formatted due date.
- **canEdit** indicates whether the UI should render edit controls.

Another ViewModel can serve a task list table:

~~~java
public record TaskRowViewModel(
    long id,
    String title,
    String statusLabel,
    String dueDateText
) {}
~~~

Both ViewModels may source data from `Task`, yet serve different goals. The detail screen needs editability info; the list table may only need an identifier for linking plus a few concise columns.

Do not build one giant ViewModel shared across all screens when each screen needs distinct fields and meanings. Nor should you create separate classes per View if contracts are genuinely identical and sharing introduces no unwanted field dependencies.

### 3.1. ViewModels Are Typically Immutable Data

A ViewModel is created to describe the output of a UI preparation step. Using records or read-only fields clarifies the contract and prevents the View from accidentally mutating business state.

A View may hold its own interactive state such as active input selection, open tabs, or transient notices. Those temporary UI states do not necessarily belong in server-returned ViewModels. Distinguish browser display state from business state persisted by the application.

### 3.2. Keep Business Behavior Out of the ViewModel

A ViewModel can hold presentation data like labels, display flags, or formatted strings. It should not execute persistence saves, decide selling prices, mutate order statuses, or query repositories.

If a ViewModel contains methods such as `approveOrder()` or `calculateFinalPrice()`, examine whether that behavior belongs in a business service or Model. The ViewModel should help the View present data and wire UI interactions; the Controller or application service handles submitted actions and enforces rules.

## 4. Where Does the Mapper Convert Data?

A mapper converts one data structure into another. In MVC, mappers typically sit at the boundary between business models and presentation models, or between input data and application commands.

You can picture two directions:

~~~mermaid
flowchart TD
    subgraph READ["Read flow: preparing the View"]
        A["Controller"] --> B["Application Service"]
        B --> C["Domain Model"]
        C --> D["View Mapper"]
        D --> E["ViewModel"]
        E --> F["View"]
    end
    subgraph WRITE["Write flow: receiving a form"]
        G["View / Form"] --> H["Form Object"]
        H --> I["Validation"]
        I --> J["Input Mapper"]
        J --> K["Application Command"]
        K --> L["Application Service"]
        L --> M["Domain Model"]
    end
~~~

On the read path, the mapper transforms business data into UI-ready data. On the write path, form data binds into an input object, gets validated, and maps into a command or application parameter. The two directions serve different purposes and usually merit distinct data types.

### 4.1. Mapper for the Read Flow

Example mapper transforming `Task` into `TaskDetailsViewModel`:

~~~java
public class TaskViewMapper {

    public TaskDetailsViewModel toDetails(
        Task task,
        boolean canEdit
    ) {
        String statusLabel = switch (task.getStatus()) {
            case OPEN -> "Not started";
            case IN_PROGRESS -> "In progress";
            case DONE -> "Completed";
        };

        String dueDateText = task.getDueDate() == null
            ? "No due date"
            : task.getDueDate().format(
                DateTimeFormatter.ofPattern("dd/MM/yyyy")
            );

        return new TaskDetailsViewModel(
            task.getTitle(),
            statusLabel,
            dueDateText,
            canEdit
        );
    }
}
~~~

The mapper receives data already fetched by the application and converts values into the shape the View needs. Here, status codes become readable labels and dates are formatted. If date formatting changes later, you update the mapper or a shared formatter without touching the entity.

Production date/time formatting must account for the user's time zone and locale. If due date is a `LocalDate`, it carries no time zone; if the source is an `Instant` or `OffsetDateTime`, convert to the display time zone before formatting. Time zone selection is part of the presentation contract and should not be guessed inside templates.

The `canEdit` flag in this snippet is passed into the mapper after the application layer or authorization component evaluates context. The mapper puts that outcome into the ViewModel, but never decides access rights itself. When a user submits an edit request, the server must still enforce permissions on that request; hiding a UI button is not a security barrier.

### 4.2. Mapper for Form Data

When users submit a form, incoming data is untrusted. Bind it into a form-specific input object:

~~~java
public record UpdateTaskForm(
    @NotBlank
    @Size(max = 120)
    String title
) {}
~~~

After validation succeeds, the mapper converts the form into a command:

~~~java
public record UpdateTaskCommand(String title) {}

public class TaskFormMapper {

    public UpdateTaskCommand toCommand(UpdateTaskForm form) {
        return new UpdateTaskCommand(form.title().trim());
    }
}
~~~

The Controller coordinates the request and forwards the command:

~~~java
@PostMapping("/{id}")
String update(
    @PathVariable long id,
    @Valid @ModelAttribute("form") UpdateTaskForm form,
    BindingResult errors
) {
    if (errors.hasErrors()) {
        return "tasks/edit";
    }

    taskService.update(id, taskFormMapper.toCommand(form));
    return "redirect:/tasks/" + id;
}
~~~

This snippet focuses on data flow; real applications must reload supporting data for the edit page when validation fails, as well as handle business errors and not-found cases per application conventions.

Do not bind request data straight onto an entity and persist it immediately. Doing so lets attackers submit extra fields the form never intended to allow changing, such as `ownerId`, `role`, or approval state. A Form Object restricts accepted input fields; a command states explicitly which operation the application permits.

## 5. Distinguishing Binding, Validation, and Mapping

These three steps happen close together but do not replace one another:

| Step | Question to answer | Example |
|---|---|---|
| **Binding** | Was request data read into the right fields and types? | String from `title` input assigned to `UpdateTaskForm.title` |
| **Validation** | Does the data satisfy input constraints? | `title` is non-blank and at most 120 characters |
| **Mapping** | How is valid data represented for the next step's structure? | `UpdateTaskForm` mapped to `UpdateTaskCommand` |

Input validation does not replace business rules. A form can be validly formatted while the action remains invalid in the current state. For example, a new title meets length rules, yet locked tasks cannot be edited. That rule must be checked in business logic even after validation passes.

Nor should a mapper silently alter data in ways that change business meaning. Trimming whitespace can be an explicit input convention; silently modifying monetary amounts, statuses, or permissions inside a mapper hides business decisions and hurts auditability.

## 6. Error Handling and Messaging for the View

A ViewModel can carry data needed to display error states while keeping error origins clear.

- Binding errors occur when request values cannot convert to target types, e.g., non-numeric text submitted to a numeric field.
- Validation errors occur when bound data violates input rules.
- Business errors occur when an operation is invalid in the current state, e.g., editing a locked task.
- Infrastructure errors occur when data access or dependent services fail.

The Controller maps appropriate errors into user responses. For form errors, the View can re-display entered values alongside field messages. For business errors, the app can return meaningful notices or suitable status codes. Raw exception details, SQL statements, stack traces, or sensitive data must never enter public ViewModels.

When a mapper builds a ViewModel for an error page, it should receive already-classified and filtered error information. Never pass raw exception objects into templates to let Views inspect messages or technical exception classes.

## 7. Security at the ViewModel Boundary

ViewModels and Form Objects support security when designed as explicit allowlist contracts. They do not create security on their own if the Controller still accepts arbitrary parameters or services skip authorization checks.

Key principles to apply:

1. **Expose only necessary data.** ViewModels never include passwords, tokens, personal info, or internal fields merely because entities hold them.
2. **Accept only permitted fields.** Form Objects specify exactly which fields users may submit. Never mass-bind onto entities carrying sensitive attributes.
3. **Enforce permissions on the server.** Flags like `canEdit` only tell the View whether to show a button. Endpoints and services must still authorize every incoming action.
4. **Escape displayed data.** The View must encode output for HTML, attributes, URLs, or JavaScript. ViewModels do not replace template engine escaping.
5. **Never leak internal errors.** Put only user-safe notices into presentation data; record technical logs in controlled storage.
6. **Account for multi-tenant data.** Mappers should only receive data queried within the permitted user or tenant scope. Omitting a field from a ViewModel does not fix a query that fetched the wrong tenant's record.

## 8. Mappers Should Be Simple and Testable

A mapper is typically pure transformation logic. Whenever possible, keep it decoupled from HTTP requests, sessions, template engines, or repositories. A mapper taking inputs and returning clear outputs is easy to test and easy to replace.

Manual functions or classes work well for small mappings. With many types and repetitive mappings, libraries like MapStruct can generate mapping code declaratively. Either way, developers must remain explicit about which fields map, which are ignored, and which conversions carry meaning.

Do not turn a mapper into a catch-all service. If a mapper must call repositories to load relationships, check permissions, compute prices, or mutate state, responsibilities are mixed. Fetch data and apply rules via application services first, then map required outcomes into a ViewModel.

### 8.1. Testing Mappers

Because mappers are usually pure conversions, they are straightforward to unit test:

~~~java
@Test
void mapsTaskStatusAndDueDateForDetailsView() {
    Task task = new Task(
        "Prepare report",
        TaskStatus.IN_PROGRESS,
        LocalDate.of(2026, 12, 5)
    );

    TaskDetailsViewModel result =
        new TaskViewMapper().toDetails(task, true);

    assertEquals("Prepare report", result.title());
    assertEquals("In progress", result.statusLabel());
    assertEquals("05/12/2026", result.dueDateText());
    assertTrue(result.canEdit());
}
~~~

Cases worth testing include:

- Null values or absent optional data.
- Every possible business status.
- Dates and times across day boundaries or time zone shifts.
- Verification that sensitive fields do not appear in ViewModels.
- Input normalization conventions on form data.
- Verification that disallowed input fields cannot enter commands.

Alongside mapper unit tests, still write Controller and View integration tests to verify attribute names, binding, validation, error messages, and HTTP responses. A passing mapper does not guarantee the template uses matching field names.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Passing entities directly to View | UI couples to storage layout and risks leaking internal fields | Create ViewModels tailored to screen needs |
| Reusing one DTO for both request and response | Mixes user-submittable fields with server-output fields | Separate Form Object, Command, and ViewModel when purposes differ |
| Putting business rules in mappers | Rules are hard to reuse and can be bypassed in other flows | Put rules in Model or application services |
| Mapper querying the database itself | Unpredictable performance, hard to test, and prone to N+1 queries | Load data in services/repositories and pass it into mapper |
| Using ViewModel as authorization enforcement | Hiding buttons is mistaken for endpoint protection | Enforce server-side authorization on every action |
| Building oversized shared ViewModels | Every View couples to unrelated fields | Design around actual screen or use case needs |
| Passing raw exceptions to View | Leaks technical details and sensitive info | Map to classified, user-safe notices |

## 10. Workflow for Designing Screen Boundaries

When building a new screen, you can follow these steps:

1. Identify the exact information and states the View needs to display.
2. Design a ViewModel containing only fields serving that contract.
3. Identify data sources and application services responsible for supplying them.
4. Write a mapper converting business outcomes into the ViewModel; handle optional values, labels, and formatting explicitly.
5. For forms, design a separate Form Object and declare permitted input fields.
6. Bind and validate input before constructing commands or invoking business actions.
7. Keep authorization and state-transition rules on the server.
8. Test the mapper, Controller, View, and key request-response flows.

Not every screen needs a dedicated mapper class. If a conversion is just straightforward field copying, placing it somewhere clear and readable may suffice. When conversion logic repeats, involves multiple formatting steps, or merits isolated testing, extracting a mapper pays off. Base the choice on complexity and the value of the boundary.

## 11. Key Takeaways

The View handles presentation; the ViewModel describes UI-oriented data; the mapper translates data across contracts. Together, these three elements decouple the UI from business and persistence internals while clarifying which data may exit or enter.

A ViewModel is not an entity clone, a mapper is not a home for business logic, and UI visibility flags never replace server-side authorization. On the read path, prepare required data and map it into a ViewModel before rendering. On the write path, bind into a Form Object, validate, convert into a command, and let business services execute the operation.

Clean boundaries keep Views readable, data controlled, and internal changes isolated from the UI. Design contracts around real screen needs, keep conversions transparent, and test the seams between components.
