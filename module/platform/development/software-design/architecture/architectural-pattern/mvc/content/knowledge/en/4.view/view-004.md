# View Querying Model or Receiving Prepared Data

In MVC, the View needs data to present application state. There are two common ways for the View to obtain that data: the View actively queries the Model when needed, or the Controller fetches data first and passes a prepared structure to the View. Both approaches can appear across MVC variants; the choice depends on runtime environment, update management, and the level of coupling the team is willing to accept.

What matters is understanding which direction data flows and which component is responsible for preparing data. The View needs data meaningful for presentation, but should not take on business rules, arbitrary persistence queries, or authority over valid application state.

## Data Needs of the View

A View usually needs more than a single value. A task detail page might need title, status, assignee, due date, comment list, and the actions the current user is allowed to perform. A list page might need data rows, pagination metadata, active filters, and total result count.

This data can be read directly from Model objects or aggregated into a structure tailored to the UI. Either way, the View needs to know the data contract: field names, data types, meanings, optionality, and how empty or error states are represented.

For example, a task list View might need data such as:

| Data | Presentation purpose |
|---|---|
| `title` | Display task name |
| `statusLabel` | Display readable status |
| `assigneeName` | Display assignee |
| `dueDateText` | Display due date in appropriate format |
| `canEdit` | Decide whether to show the edit action |
| `pageNumber`, `totalPages` | Render pagination navigation |

Some fields are direct business data; some fields are formatted or derived for presentation needs. Distinguish them so UI logic is not pushed into domain objects and the View does not end up performing excessive calculations itself.

## Approach 1: View Actively Queries the Model

In this approach, the View knows a read contract of the Model and requests data when it needs to render. The View may call query methods, subscribe to change notifications and read updated state, or hold a reference to an observable Model object.

This pattern is common in traditional MVC variants, desktop applications, or long-lived interactive UIs in memory. When the Model changes, it emits a notification or event; the View is notified and queries the state slice it needs to display.

```mermaid
sequenceDiagram
    actor User as User
    participant Controller
    participant Model
    participant View
    User->>Controller: Perform action
    Controller->>Model: Request state change
    Model-->>View: Notify state changed
    View->>Model: Query data needed for display
    Model-->>View: Return state or read data
    View-->>User: Update presentation
```

In this design, the View can pull only the data it needs. An overview screen can read aggregate metrics, while a detail View reads additional attributes of an object. When multiple Views observe the same Model, each View can update its own presentation upon notification.

### Example with an Observable Model

The abbreviated Java example below illustrates a Model exposing read-only data and notifying listeners when state changes:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class TaskModel {
    private String title;
    private boolean completed;
    private final List<Consumer<TaskModel>> listeners = new ArrayList<>();

    public TaskModel(String title) {
        this.title = title;
    }

    public String getTitle() {
        return title;
    }

    public boolean isCompleted() {
        return completed;
    }

    public void addListener(Consumer<TaskModel> listener) {
        listeners.add(listener);
    }

    public void complete() {
        if (!completed) {
            completed = true;
            listeners.forEach(listener -> listener.accept(this));
        }
    }
}
```

The View registers for notifications and reads back the required data:

```java
TaskModel model = new TaskModel("Write MVC documentation");

model.addListener(changedModel -> {
    String status = changedModel.isCompleted() ? "Completed" : "Open";
    render(changedModel.getTitle(), status);
});

model.complete();
```

This snippet illustrates only the observation and state-reading mechanism. Real applications must manage listener lifecycles, prevent memory leaks, handle updates on the proper UI thread, and protect state with business rules. The View only reads data to render; state-changing operations are still coordinated through the Controller or controlled business actions.

### Benefits and Limitations

Having the View query the Model offers several benefits:

- The View fetches only the data it actually needs, at the time needed.
- When the Model supports observation, the View can update incrementally on changes without waiting for a full-page reload request.
- Multiple Views can read from the same Model and present different perspectives.
- The Controller does not have to forward every data field solely so the View can read state.

However, this approach also introduces constraints:

- The View depends on the Model's read interface and can become harder to change if the Model changes structure.
- If the View queries too many objects or runs heavy computations, presentation logic becomes hard to govern and performance hard to predict.
- If the View queries the database or infrastructure repositories directly, MVC boundaries break down and the UI couples to storage.
- In server-side web applications, each request usually has a short lifecycle; holding long-lived Model references and updating Views via observers is often impractical.

Therefore, “View queries Model” should be understood as the View reading through an intentional Model contract. It does not mean templates are free to run SQL, open database connections, or execute arbitrary business queries.

## Approach 2: Controller Prepares Data and Passes It to View

In this approach, the Controller or application service retrieves data from the Model before rendering. Then, the Controller puts the data into a structure tailored for the View, commonly called a view model, presentation model, or DTO. The View simply reads that structure to render.

This is very common in server-side web MVC. The browser sends a request; the Controller invokes the Model or business service; results are converted into render data; the template generates HTML and the response is sent back to the browser.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller
    participant Model
    participant View
    User->>Browser: Open task page
    Browser->>Controller: GET /tasks/42
    Controller->>Model: Fetch task data
    Model-->>Controller: Objects and business results
    Controller->>Controller: Prepare View Model
    Controller->>View: Pass prepared data
    View-->>Browser: HTML response
    Browser-->>User: Display page
```

The View receives data already structured for display needs. The template does not need to know whether data came from one entity, multiple repositories, or an external service. The Controller or application service is responsible for combining data and handling not-found or unauthorized cases.

### View Model Example in Spring MVC

A DTO for a detail page can be defined as follows:

```java
public record TaskDetailsView(
        long id,
        String title,
        String statusLabel,
        String assigneeName,
        String dueDateText,
        boolean canEdit) {
}
```

The Controller retrieves data and prepares the presentation object:

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final TaskQueryService taskQueryService;

    public TaskController(TaskQueryService taskQueryService) {
        this.taskQueryService = taskQueryService;
    }

    @GetMapping("/{id}")
    public String details(
            @PathVariable long id,
            Principal principal,
            Model model) {

        TaskDetailsView details =
                taskQueryService.getDetails(id, principal.getName());
        model.addAttribute("task", details);
        return "tasks/details";
    }
}
```

In this example, `TaskQueryService` is responsible for retrieving necessary data and determining what information may be shown to the current user. `org.springframework.ui.Model` is the attribute container used to pass `TaskDetailsView` into the template; it is not a business domain entity.

The template only reads prepared fields:

```html
<h1 th:text="${task.title}">Task title</h1>
<p th:text="${task.statusLabel}">Status</p>
<p th:text="${task.assigneeName}">Assignee</p>
<p th:text="${task.dueDateText}">Due date</p>

<a th:if="${task.canEdit}"
   th:href="@{/tasks/{id}/edit(id=${task.id})}">
  Edit
</a>
```

The template does not query repositories and does not decide permission rules itself. The `canEdit` field only assists presentation decisions. The edit endpoint must still verify permissions on the server when receiving requests; users can enter the URL directly even if the link is not rendered.

### Benefits and Limitations

Preparing data before rendering offers these advantages:

- The View receives a clear, readable, and easily testable contract.
- Templates are loosely coupled to entity structure, ORMs, or repositories.
- Data can be formatted, aggregated from multiple sources, and stripped of unnecessary fields before reaching the View.
- Querying and permission checks can happen in the application layer, where transactions, errors, and performance are easier to control.
- The View can be rendered with sample data without initializing the entire Model or database.

On the other hand, the Controller or data-preparing service must accurately capture what the View needs. If each View has many distinct fields, numerous DTOs or mappings may arise. Keep structures concise and avoid creating classes solely to rename a few attributes without real benefit.

## Comparing the Two Data-Provisioning Approaches

| Criterion | View queries Model | Controller passes prepared data |
|---|---|---|
| Who initiates data retrieval? | View | Controller or application service |
| View's dependency | Knows the Model's read contract | Knows the View Model/DTO structure |
| UI updates | Can re-read when Model notifies changes | Usually re-renders or receives a new response |
| Query control | Must explicitly restrict read APIs usable by View | Centralized in query/service layer |
| Testing the View | Requires mock or observable Model | Can pass DTOs or sample data directly |
| Common fit | Desktop MVC, long-lived UIs, observer/pull | Server-side web MVC, per-request template rendering |

The two approaches are not mutually exclusive. An application can use prepared data for HTML pages while having an interactive View use read APIs to update a region of the screen. The key is defining clear contracts and boundaries for each flow.

## Choosing Based on Environment

### Desktop Applications or Long-Lived UIs

In desktop applications, View and Model can coexist in memory. The View subscribes to change notifications and reads new state from the Model to update part of the UI. This fits well when state changes frequently and multiple Views observe the same data.

When applying it, pay attention to UI thread synchronization, managing listener registration/unregistration, and avoiding keeping View references to the Model after a screen closes.

### Server-Side Web MVC Applications

In server-side web MVC, each request typically begins an independent processing cycle. The Controller invokes a query service, maps display data into a View Model, and renders the template. This makes clear what data is used in the response and prevents templates from depending on the persistence layer.

If a page needs to update data after loading, the browser can send asynchronous requests to read endpoints returning JSON. The endpoint should still prepare clear response DTOs. Browser code updates the UI from that data; it does not need direct access to the application's database.

### When the View Needs Multiple Data Sources

Suppose a dashboard needs project name, open task count, overdue tasks, and user info. Rather than letting the template call multiple separate sources, the query layer can aggregate them into a single View Model. This keeps query count, data limits, and error handling controlled in one place.

Do not use this as an excuse to create one giant DTO shared across every page. Each View Model should reflect one presentation need or a group of screens with genuinely identical contracts.

## Principles When the View Reads Data

Whether the View queries the Model or receives prepared data, follow these principles:

1. **Read-only during presentation:** rendering the View must not silently mutate business state. State-changing operations must go through controlled actions.
2. **Never access persistence directly from templates:** the View should not know SQL, entity managers, JDBC connections, or infrastructure repositories.
3. **Supply the right amount of data:** avoid sending whole entities or large object graphs when the View only needs a few fields.
4. **Keep business rules in the Model or business service:** the View can format and choose display styles, but does not decide whether an action is valid.
5. **Enforce permissions before exposing data:** do not send sensitive fields and rely on the View to hide them. Supply only data the user is allowed to view.
6. **Encode output:** user-supplied data must be context-encoded when rendering HTML to mitigate XSS risk.
7. **Define behavior when data is absent:** the View must know how to handle empty lists, missing fields, non-existent resources, and query errors.

### Avoiding Over-Fetching and N+1 Queries

If the View reads related attributes across many entities, rendering can inadvertently trigger multiple database queries. For example, a list page of 50 tasks displaying each assignee's name may cause one query for the list plus one query per assignee if lazy relationships are loaded improperly. This is commonly known as the N+1 query problem.

The solution is preparing data tailored to the page's needs: using projections, fetch joins, batch fetching, or an appropriate aggregate query. The View should read ready-to-use data, not dictate ORM relationship-loading strategies.

## Common Mistakes

- **Letting templates call repositories:** couples the View to infrastructure and makes query cost hard to determine. Move querying to the application layer.
- **Passing full entities to the View:** can expose internal fields, create ORM coupling, or trigger unexpected data loading. Use DTOs when a stable presentation contract is needed.
- **Putting business rules in templates:** e.g., inferring whether a user has delete permission or which status transitions are allowed. Let the Model/business service make those decisions.
- **Putting all formatting in the Model:** the Model should not know column names, HTML structure, or locale-specific date formatting for a screen. Put presentation formatting in the View or a View-oriented converter.
- **Using one View Model for every screen:** causes DTOs to accumulate unrelated fields and become hard to evolve. Design structures for real needs.
- **Treating View-hidden data as secure:** hiding buttons or fields does not replace server-side authorization and data access controls.

## Testing How the View Receives Data

Each boundary can be tested independently:

- **Testing Model queries:** verify read APIs return correct data and do not alter business state.
- **Testing View Model preparation services:** verify mapping, formatting, allowed fields, and missing-data handling.
- **Testing the View:** pass sample data and verify content, empty state, error messages, and output encoding.
- **Integration testing:** verify the Controller fetches data from the service, sets the right attributes, and selects the right View or response.

For example, on the task detail page, you can verify that `TaskDetailsView` contains the formatted status label, appropriate assignee name, and `canEdit` computed for the current user. A separate View test can use a prebuilt DTO to confirm the edit link renders only when `canEdit` is `true`.

## Self-Check Questions

When designing data for a View, ask yourself:

1. Which fields does the View actually need to present the feature properly?
2. Will the View read through a Model contract or receive a prepared View Model?
3. If the View queries the Model, is the read API clearly bounded and prevented from arbitrary persistence access?
4. If the Controller prepares data, does the DTO structure accurately match the View's needs?
5. Is any sensitive data or internal field being sent unnecessarily?
6. Does data loading risk N+1 queries or over-fetching?
7. Can the View be tested independently with sample data?

The View needs data to present meaningful state. Either letting the View read from the Model or receiving prepared data can be a sound choice, provided the contract is clear, queries are controlled, and business rules remain protected in the proper layer.
