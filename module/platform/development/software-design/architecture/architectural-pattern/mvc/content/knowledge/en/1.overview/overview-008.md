# Coordination Overhead and Limitations of Splitting into Three Components

MVC (Model–View–Controller) organizes an application into three groups of responsibilities: the Model manages application state and rules, the View presents data, and the Controller receives interactions and coordinates the processing flow. This division helps ensure UI changes cause minimal disruption to business logic while making individual parts easier to test.

However, splitting into three components introduces coordination overhead. A request must cross boundaries, data must conform to shared contracts, and a change may require updating multiple places. Therefore, MVC is a way to manage complexity rather than a rule requiring every feature to have exactly three separate classes or files. Designers must balance the benefits of separation against the cost those boundaries create.

## 1. What Are the Responsibilities of the Three Components?

In a web application, the three components can be understood as follows:

| Component | Primary Responsibility | Examples |
|---|---|---|
| **Model** | Represents state, data, and business rules; provides operations the application needs to execute | Order object, total calculation rules, order-creation service, data store |
| **View** | Renders data into content readable by users or clients | HTML page, list display template, JSON structure returned by API |
| **Controller** | Receives requests, converts input data, calls appropriate business logic, and selects the response | Reads parameters from HTTP request, calls order-creation service, returns result page or redirects |

The Model does not have to be a single class. In a real application, the Model portion can include domain objects, application services, and data access components. Together these components serve the application's state and behavior, even though each has its own internal responsibility.

Similarly, the View does not have to be just an HTML file. In a web application returning JSON, the response representation still takes on the role of presenting data. Nor should the Controller become a place holding all business logic: its job is to coordinate requests at the communication boundary.

Pay attention to how a framework names things. For instance, the **Model** parameter in Spring MVC is typically where the Controller places data for the UI template to use. That object is a data carrier for the View within a single request; it is not synonymous with the entire Model in the MVC architectural sense.

## 2. Where Does Coordination Overhead Appear?

### 2.1. A Request Must Cross Multiple Boundaries

A request typically starts at the Controller, travels to business processing in the Model, may access the database, and then returns to the Controller to build a response for the View.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Controller"]
    B --> C["Model / use case"]
    C --> D["Repository / data"]
    D --> C
    C --> B
    B --> E["View / response"]
    E --> F["HTTP response"]
~~~

Each handoff requires specifying what data is passed, what operation is invoked, and what errors may occur. In a small application, the number of handoffs can outweigh the actual business logic to be processed. When that happens, the structure becomes verbose: the Controller merely forwards a single call, the Model merely wraps a data object, and the View merely displays one field.

The largest cost is usually not the runtime of an internal function call. The more significant cost is the time spent reading and understanding the processing flow, tracing data across multiple layers, and keeping contracts between them consistent.

### 2.2. Components Must Agree on Data Contracts

Controller, Model, and View often use different data shapes for different purposes:

- Form data describes what the user submits.
- Commands or business parameters describe the operation the application needs to perform.
- Domain objects represent business state and rules.
- View data contains only the information needed for presentation.

Converting between these data shapes prevents each component from depending directly on the internal structure of another. Yet each conversion also adds code and adds another contract to maintain.

For example, if the View needs to display the customer name, the Controller must supply that field in the View data. If the field name changes or its meaning changes, both the producer and consumer of the data must be updated in sync. An unclear contract easily leads to bugs such as the View reading a nonexistent field, the Controller passing unnormalized data, or the Model receiving malformed input.

### 2.3. A Single Change Can Ripple Across Multiple Components

Suppose a task creation form renames the **title** field to **summary**. This change may impact:

1. View: input field name and error messages.
2. Controller: form-receiving object and binding rules.
3. Model or application service: how the create-task command is accepted.
4. Persistence layer: property name or data mapping, if the storage schema also changes.

Not every change needs to touch all three components. Changing UI colors may affect only the View; changing a fee rule may affect only the Model. However, if the data contract between parts changes, all involved sides must be updated together.

This is the core coordination cost: components are separated to reduce coupling, yet they still must collaborate through stable contracts.

### 2.4. Duplicate Conversions and Validations Easily Arise

If boundaries are not clearly designed, the same data may be validated or converted in multiple places. For instance, the Controller checks for a non-empty string, the service checks again for a non-empty string, and the View writes extra logic to decide whether to allow submitting the form.

Some validation across multiple layers is necessary because they protect different boundaries. Input format validation gives early feedback to users; rules in the Model protect business validity whether an action arrives from a web UI, an API, or a background job. Nevertheless, copying the exact same rule in many places causes versions to gradually diverge.

### 2.5. Testing and Debugging Must Consider Boundaries

Separating components makes unit testing more focused, but does not remove the need for integration testing. A correct Model can still fail to work with a Controller if the Controller passes the wrong data. A Controller returning the right View name can still fail if the View expects an attribute the Controller did not provide.

When debugging, developers must identify whether the error arose during request intake, input validation, business processing, data access, or response building. If the call flow is split into too many thin layers, tracing the bug can take more time than the structure saves.

## 3. Common Limitations of MVC Division

### 3.1. Over-Splitting Simple Features

A feature that only reads a configuration value and displays it on a page may not need multiple intermediate layers. If every action creates a separate Controller, Model class, service, repository interface, and mapper even without independent responsibilities, file count grows rapidly without a proportional increase in safe changeability.

Signs of over-splitting:

- The Controller calls just one method and returns the result, with no meaningful coordination.
- Intermediate layers add no useful rules, contracts, or test points.
- Readers must open many files just to understand a simple operation.
- Every small change requires editing multiple classes merely to pass the same data along.

You can start with a simple structure and split further when a responsibility genuinely grows or needs reuse. Class count is not a measure of architectural quality.

### 3.2. Controller Bloat When Business Logic Is Misplaced

Controllers typically know a great deal about the HTTP protocol: paths, parameters, sessions, status codes, and response types. If a Controller simultaneously decides business policies, calculates prices, enforces domain permission rules, and manipulates data directly, it becomes hard to test and hard to reuse.

For example, the rule "do not allow canceling a shipped order" should be protected in the business logic of the Model or application service. If checked only in a web page's Controller, an API or background job could inadvertently bypass that rule.

The Controller should handle request-bound tasks and coordinate operations. Rules determining valid business states should be protected in the Model portion, where all call flows can share them.

### 3.3. Views Containing Business Logic

Views need a certain amount of presentation logic, such as formatting dates, displaying statuses, or choosing a display branch when data is absent. However, if a View calculates purchase eligibility, decides discounts, or changes order status itself, business responsibility has been pushed onto the UI.

Such logic is hard to reuse when the application adds another View, such as an admin page or an API. The View should focus on how prepared results are presented; it should not be the place deciding business correctness.

### 3.4. Model Becoming Overly Broad or UI-Dependent

A Model containing everything from business rules and database queries to HTML details creates a monolith with many reasons to change. Conversely, if the Model is merely a bag of data fields with nowhere protecting rules, business logic can scatter into Controllers and Views.

Nor should the Model be forced to know details of a specific page. Passing a persistence object straight out to the View can inadvertently expose internal fields or couple the UI to database structure. Data for the View should be selected according to presentation needs.

### 3.5. MVC Does Not Solve All Architectural Problems

MVC primarily organizes responsibilities within an application. It does not decide how to split a system into microservices, how to deploy across multiple servers, how to handle queues, data consistency, or caching strategies. Dividing an application into Model, View, and Controller does not mean deploying three independent services.

MVC also does not guarantee security on its own. Controllers must handle requests properly and integrate with authentication and authorization mechanisms; Models must protect rules and permissions tied to business logic; Views must escape output by context to avoid untrusted content being interpreted as executable code. Security must be designed across the entire processing flow.

## 4. Example: Creating a Task from a Web Form

Consider a feature allowing users to enter a title to create a new task. Each component can take on the following work:

- **View** displays the form, title field, and input errors.
- **Controller** receives the request, binds data into a form object, checks input errors, and invokes the task-creation operation.
- **Model** executes task-creation rules, protects validity conditions, and saves data.

The example below uses Spring MVC style to illustrate responsibility boundaries. Imports and application configuration are omitted to focus on the processing flow.

~~~java
record CreateTaskForm(
    @NotBlank
    @Size(max = 120)
    String title
) {}

@Controller
@RequestMapping("/tasks")
class TaskController {
    private final TaskService taskService;

    TaskController(TaskService taskService) {
        this.taskService = taskService;
    }

    @GetMapping("/new")
    String newForm(org.springframework.ui.Model viewModel) {
        viewModel.addAttribute("form", new CreateTaskForm(""));
        return "tasks/new";
    }

    @PostMapping
    String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors
    ) {
        if (errors.hasErrors()) {
            return "tasks/new";
        }

        taskService.create(form.title());
        return "redirect:/tasks";
    }
}
~~~

The Controller understands request structure and form validation results. When data fails input requirements, it returns the View so the user can correct it. When data is valid, it hands the operation to the business service. The Controller does not decide how tasks are persisted.

The Model side can protect task rules and coordinate persistence:

~~~java
final class Task {
    private final String title;

    Task(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.title = title;
    }

    String title() {
        return title;
    }
}

interface TaskRepository {
    void save(Task task);
}

@Service
class TaskService {
    private final TaskRepository repository;

    TaskService(TaskRepository repository) {
        this.repository = repository;
    }

    void create(String rawTitle) {
        String normalizedTitle = rawTitle == null ? "" : rawTitle.trim();
        Task task = new Task(normalizedTitle);
        repository.save(task);
    }
}
~~~

In this example, **@NotBlank** enables early form error feedback at the web boundary. The check inside **Task** protects the domain object's invariant, even if a task is created from another flow bypassing this Controller. The two checks have different purposes; if the rule changes, they must be reviewed together to avoid contradictions.

The View can render the form and errors as follows:

~~~html
<form method="post" th:action="@{/tasks}" th:object="${form}">
    <label for="title">Task title</label>
    <input id="title" type="text" th:field="*{title}">
    <span th:if="${#fields.hasErrors('title')}"
          th:errors="*{title}"></span>
    <button type="submit">Create task</button>
</form>
~~~

The flow shows both the benefit and the cost of MVC appearing together. The View does not need to know how data is saved; the Model does not need to know how the form is rendered; the Controller connects both sides. Changing form layout may leave the Model untouched. Yet if the input contract changes from **title** to a different structure, Controller and View must be updated together.

This example also shows the name **viewModel** in the Controller is used intentionally: it is Spring MVC's data-carrying object for the View, not the entire Model holding business rules.

## 5. How to Reduce Coordination Overhead

### 5.1. Place Boundaries by Responsibility and Reason to Change

Before creating a new class, determine which decision that class owns. If a piece of code changes because business rules change, it usually belongs in the Model portion. If it changes because of presentation, it usually belongs in the View. If it changes because of how requests are received or responses selected, it usually belongs in the Controller.

A new class is useful when it establishes a meaningful boundary: having a clear responsibility, being independently testable, or being used by multiple flows. If a class only forwards data without creating any benefit, consider keeping the structure simpler.

### 5.2. Design Small and Clear Contracts

Data crossing boundaries should reflect exactly what the receiver needs. Use form objects or DTOs to receive request data; use domain objects to protect rules; use View data for presentation. Do not expose entire persistence objects merely for convenience.

Contracts should clarify field names, data types, required fields, value semantics, possible errors, and error-handling responsibilities. When contracts are small, internal changes in one component minimally affect the rest.

### 5.3. Distinguish Input Validation from Business Rules

Input validation focuses on whether incoming data is properly formatted and sufficient to process. Business rules determine whether an operation is valid in the application's current state.

For example, a non-blank title string is a condition that can be checked in the form for fast user feedback while also being protected in the domain object. However, the condition "a completed task cannot have its title edited" must be checked in business logic because it depends on the task's state.

### 5.4. Keep Errors Structured and Handle Them at the Right Layer

The Model or business service should return outcomes or raise errors meaningful to the operation. The Controller translates those errors into protocol-appropriate responses: re-displaying the form, returning a status code, redirecting, or showing an error page. The View presents prepared messages.

Do not let the View parse technical error messages itself, nor return internal exception details to users. User-facing messages need to be clear; technical diagnostic information should be logged appropriately.

### 5.5. Test at Boundaries and Test Complete Flows

Tests can be divided by responsibility:

| Test Scope | What to Verify |
|---|---|
| Model / business service | Rules, valid states, rejection conditions, and data operations |
| Controller | Routing, binding, input error handling, authorization, and response types |
| View | Required data is displayed, empty states and untrusted content handled safely |
| Integration | Actual requests pass through components and produce correct responses |

Unit tests help catch bugs within a single responsibility. Integration tests verify contracts between responsibilities. Some critical flows still require request-to-response testing to catch configuration, binding, or data-mapping errors.

## 6. When Do the Benefits of MVC Outweigh the Overhead?

Splitting into three components is typically beneficial when an application has multiple interaction flows, significant business rules, multiple presentation styles, or parts changing at different paces. In those situations, clear boundaries limit change impact and support testing.

Conversely, for a very small feature with few rules and only one presentation, creating too many intermediate layers can increase reading and maintenance effort. You can start with a minimal structure while keeping the principles intact: the UI does not own business logic, requests do not directly dictate domain state, and data travels through understandable contracts.

Some useful questions before splitting out additional components:

- Does the new component have a distinct responsibility and its own reason to change?
- Does it reduce dependencies or make testing easier?
- Is the data contract between sender and receiver clear?
- When a field or rule changes, can the places needing updates be pinpointed accurately?
- Does the number of intermediate layers make a simple flow hard to trace?
- Are business rules protected even when requests come from multiple different interfaces?

If answers to these questions indicate that boundaries help control change, separation is valuable. If classes exist only as formalities and do not clarify responsibilities, simplify them.

## 7. Key Takeaways

MVC reduces direct dependencies between data and business logic, presentation, and interaction handling. In return, components must coordinate through data contracts, call flows, and error handling. That cost appears in conversion code, synchronized updates, integration tests, and time spent tracing requests.

The quality of MVC depends on responsibility boundaries, not on the number of classes or folders. The Model must protect application rules; the View must focus on presentation; the Controller must coordinate requests and responses. When one component absorbs another's responsibilities or when an application is split too finely, the benefits of separation diminish.

Use MVC to make changes easy to locate, contracts easy to understand, and behavior easy to test. Add new boundaries only when they solve a real problem in the application.
