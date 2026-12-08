# Relationship Between View and Controller When Receiving Interactions

In MVC, the View is where the user observes information and performs actions; the Controller receives that intent, interprets it as an application action, and coordinates processing. The two components are closely linked within an interaction cycle, yet hold two distinct responsibilities: the View describes how the interaction is presented, while the Controller decides how the application must handle that interaction.

In web applications, this relationship is usually expressed through HTTP requests and responses. A user clicks a link, submits a form, or selects an action on the UI. The browser sends a request to the corresponding URL; the router dispatches the request to a Controller; the Controller validates inputs, calls the Model or business service, and returns a View, redirect, or data response. The View then presents the result so the user can continue interacting.

## Role of the View in Generating Interactions

The View provides elements the user can interact with, such as links, buttons, forms, search boxes, filters, and pagination controls. Each element should clearly express the action the user wants to perform and supply the necessary input data.

For example, a task list page might provide the following interactions:

| Element in View | User intent | Common request |
|---|---|---|
| "View details" link | Open a task | `GET /tasks/42` |
| Search form | Search tasks by keyword | `GET /tasks?q=report` |
| Create task form | Submit data to create a new task | `POST /tasks` |
| Complete button | Change task status | `POST /tasks/42/complete` or appropriate method per API |
| Pagination link | View another page of results | `GET /tasks?page=2` |

The View can check certain conditions to assist user experience, such as marking required fields or disabling a button when a form is empty. These UI-side checks help users catch mistakes early, but they are not a trustworthy source of validation. Requests can be crafted manually or sent without going through the UI, so the Controller and business layer must still validate data and permissions to perform the action.

The View needs to know the address or mechanism for sending actions according to the contract provided by the application. The View does not need to know SQL statements, how data is persisted, or the business steps behind that action.

## Role of the Controller When Receiving Interactions

The Controller is the entry point of the interaction-handling flow. In web applications, a request usually passes through a router before reaching a Controller method. The Controller reads the necessary information from the request, converts the data into an appropriate form, invokes the business layer, and decides what type of response to return.

Responsibilities commonly belonging to the Controller include:

- receiving requests routed to the corresponding action;
- reading needed path variables, query parameters, headers, session values, or form data;
- checking formats and input constraints at the HTTP boundary;
- identifying user context and coordinating permission checks according to the application's security policy;
- calling the Model or business service to perform the action;
- translating results, errors, and processing statuses into an appropriate response;
- selecting a View and supplying data to it, or returning a redirect, JSON, or another response format.

The Controller acts as a coordinator. It should not turn into a place holding all business rules, complex queries, or UI-building code. When the Controller has to know too many internal details of the Model or View, the two sides have become overly coupled.

## Interaction Cycle Between View and Controller

A typical interaction cycle can be divided into two directions. The first carries user intent and data from the View to the Controller. The second carries processing results from the Controller back to the View via the response.

```mermaid
sequenceDiagram
    actor User as User
    participant View as View in Browser
    participant Router
    participant Controller
    participant Model as Model / business service
    User->>View: Enter data and submit form
    View->>Router: HTTP POST /tasks
    Router->>Controller: Dispatch request to create()
    Controller->>Controller: Read and validate input
    Controller->>Model: Request task creation
    Model-->>Controller: Business result
    Controller-->>View: Redirect or View with data
    View-->>User: Display result and message
```

In server-side web architecture, the initial View is usually rendered HTML. When the user interacts, the browser sends a new request. The Controller does not necessarily hold a direct reference to the currently displayed View object; both sides communicate through URLs, HTTP methods, request data, and responses. This is an important difference to remember when comparing web MVC with some desktop MVC applications, where the Controller may subscribe to events directly from the View.

### Direction: View Sends Action to Controller

The View expresses an action through a link, form, or HTTP call from JavaScript. The destination and outgoing data form the input contract of the Controller action.

Example of a task creation form:

```html
<form action="/tasks" method="post">
  <label for="title">Task name</label>
  <input id="title" name="title" type="text" required>
  <button type="submit">Create task</button>
</form>
```

When the user submits the form, the browser sends the `title` field to `POST /tasks`. The View does not decide whether creating the task is valid from a business perspective; it only collects and submits data according to the contract.

### Direction: Controller Returns Result to View

After processing, the Controller chooses how to respond based on the result and application type:

- **Return a View:** the Controller provides data for a template to build an HTML page, commonly used when displaying a form with errors or a result page.
- **Redirect:** the Controller returns a redirect response so the browser sends a request to another URL, commonly used after a data-modifying operation succeeds.
- **Return data:** the Controller returns JSON or another format when the View is a JavaScript application or a separate client.
- **Return an HTTP error:** the Controller or a global error-handling mechanism returns status codes such as 400, 401, 403, 404, or 500 when appropriate.

Not every action requires a new HTML page. A JavaScript-powered UI can send asynchronous requests and update part of the screen from JSON. Regardless of the approach, the View remains responsible for presenting results; the Controller remains responsible for receiving and coordinating the action.

## Designing the Contract Between View and Controller

The contract between the two components should clearly describe how to invoke an action, what data is sent, and what results can be received. A clear contract keeps the View less dependent on internal Controller details, while allowing the Controller to change how it processes requests without forcing the UI to know the entire workflow.

A request contract typically specifies:

1. **Destination:** the URL or route receiving the action.
2. **HTTP method:** `GET` for retrieving data; `POST`, `PUT`, `PATCH`, or `DELETE` for state-changing operations depending on API design and framework support.
3. **Input data:** field names, data types, required fields, limits, and encoding.
4. **Context:** authentication details, session, or request protection tokens if needed.
5. **Result:** target View or URL, response data, HTTP status, and error structure.

For example, the task creation contract can be described as follows:

| Property | Convention |
|---|---|
| Route | `POST /tasks` |
| Input | `title`: string, required, length limited per application rules |
| Success | Create task and redirect to `GET /tasks` |
| Input error | Return the form along with errors attached to corresponding fields |
| Permission error | Return a denied response per access policy |
| System error | Handled by common error mechanism and logged appropriately |

Field names in the View must match the input structure supported by the Controller. Changing `name="title"` to `name="taskTitle"` without updating the server-side contract may cause the Controller to receive an empty value or fail to bind the data. Therefore, changing a route or form structure must be treated as changing the contract between the two components.

### Using a DTO or Form Object for Input Data

Do not force the View to submit an entire domain object or persistence entity just because a form needs to update a few fields. A form object limits the data the action accepts and clarifies the meaning of the input.

```java
public class CreateTaskForm {
    @NotBlank
    @Size(max = 120)
    private String title;

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
```

This form object accepts only the title. The user cannot use the same form to set internal attributes such as `ownerId`, `completed`, or `role` on their own. The business layer must still determine the owner and status based on identity, permissions, and application rules.

## Example Controller Receiving a Form in Spring MVC

The following snippet illustrates how a Controller receives data from a View, validates it, and selects a response:

```java
@Controller
@RequestMapping("/tasks")
public class TaskController {
    private final TaskService taskService;

    public TaskController(TaskService taskService) {
        this.taskService = taskService;
    }

    @GetMapping("/new")
    public String showCreateForm(Model model) {
        model.addAttribute("form", new CreateTaskForm());
        return "tasks/new";
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateTaskForm form,
            BindingResult errors) {

        if (errors.hasErrors()) {
            return "tasks/new";
        }

        taskService.create(form.getTitle());
        return "redirect:/tasks";
    }
}
```

In this example, `GET /tasks/new` asks the Controller to prepare the form and return the `tasks/new` View. When the user submits the form, `POST /tasks` is routed to the `create` method. Spring binds request data into `CreateTaskForm` and evaluates the constraints declared with `@Valid`. If there are errors, the Controller returns the same View to display them. If the data is valid, the Controller calls `TaskService` and then redirects to the task list.

The View can bind fields and error messages to the form object using the template engine's binding mechanism. Syntax details depend on the template engine, but the principle remains the same: the View submits data per the contract and displays errors provided by the Controller.

## Data Validation and Error Feedback

The relationship between View and Controller is clearest when data is invalid. The View can support quick checks in the browser, but the Controller must validate again on the server side. Validation should distinguish two groups:

- **Input structure or format errors:** missing required fields, wrong types, exceeding length limits, or invalid formats. The Controller can return the View with field-specific errors or a 400 response for APIs.
- **Business rule errors:** data has the right format, but the action is not allowed in the current state—for example, the task is locked. The Model or business service identifies the error; the Controller translates it into an appropriate message or HTTP status.

Messages sent back to the View should be specific enough for the user to know how to fix the issue, without leaking internal details such as SQL statements, stack traces, server paths, or sensitive data. For APIs, use a stable error structure so clients can handle errors consistently.

## Security at the Interaction Boundary

Because the View and Controller participate together in an interaction flow, they must coordinate to protect data and actions:

- **Authentication and authorization:** the View can hide actions the user is not permitted to perform to make the UI easier to understand. The Controller and business layer must still enforce server-side permissions for every request.
- **CSRF:** for applications using cookies and sessions, state-changing requests must be protected with an appropriate anti-CSRF mechanism. The View must send the token as required by the framework; the Controller or middleware verifies the token.
- **XSS:** the View must encode output data contextually. Never insert user-supplied content directly into HTML or JavaScript while bypassing encoding mechanisms.
- **Mass assignment:** bind only allowed fields from a form object or command. Do not arbitrarily bind requests onto entities containing sensitive attributes.
- **HTTP methods:** read-only operations should use `GET`; do not perform state changes through GET links. This prevents browsers, proxies, and automated tools from accidentally triggering data-modifying actions.

Hiding a button in the View only improves UX. Users can still call the URL directly, so security decisions must be enforced on the server side.

## Connection Patterns That Create Overly Tight Coupling

Certain implementation patterns make View and Controller difficult to change independently:

- **View executes business logic itself:** a template decides whether a resource can be deleted based on a condition it derives on its own. Let the business layer make the decision and supply the corresponding result to the View.
- **View accesses the database:** a template invokes a repository or triggers queries. Let the Controller coordinate fetching data before rendering.
- **Controller builds HTML manually:** a Controller method concatenates HTML strings for each response. Use a View or dedicated response mechanism to keep presentation in the right place.
- **Controller contains JavaScript or DOM manipulation:** a server-side Controller should not know the page's DOM structure. Browser-side code handles local interactions; requests sent to the server go through defined endpoints.
- **Unstable contracts:** View and Controller use inconsistent field names, routes, or error structures. Document and test input/output contracts.
- **Using data sent by the View as authorization proof:** such as trusting `userId` or `isAdmin` from a form. The Controller must obtain identity from the authenticated context and check permissions against trustworthy data.

Not every application implements MVC in the same way. In some client-side frameworks, the Controller can register callbacks or listen to events directly from the View. In server-side web MVC, events usually travel over HTTP. Regardless of the connection mechanism, the principle remains that the View initiates interactions and presents results; the Controller receives, coordinates, and decides responses.

## Testing the Relationship Between View and Controller

The contract between the two components can be tested at multiple levels:

1. **Controller tests:** send requests with valid data, missing fields, invalid formats, and insufficient permissions; verify the handler method, response, View, or redirect.
2. **View tests:** verify forms point to the right route, field names match the contract, errors are displayed, and content is safely encoded.
3. **Integration tests:** send requests through the router and Controller, verify data reaches the service, results are saved, and the appropriate response is returned.
4. **User flow tests:** interact in a browser like a real user to catch bugs in links, forms, navigation, or UI updates.

For example, a test for creating a task should verify that `POST /tasks` with a valid title invokes the task creation service and redirects to `/tasks`; a request missing a title must return the form with errors. These two cases verify both the direction where the View sends data and the direction where the Controller returns results.

## Checklist When Designing an Action

Before completing an interactive feature, walk through these questions:

- Which element does the View use to represent the action, and can the user understand that action?
- To which route and with which HTTP method does the element send the request?
- Does the outgoing data have clear field names, types, limits, and meanings?
- Does the Controller receive the data properly and validate it on the server side?
- Are business rules and access permissions enforced in the appropriate layer?
- On success, does the Controller return a View, redirect, or data; how does the View handle that result?
- On error, does the user receive a helpful message without exposing internal information?
- Are there tests covering the contract between View and Controller to detect incompatible changes?

When you can answer these questions, the interaction flow is usually easier to trace and maintain. The View gives users a way to express intent; the Controller turns that intent into application processing and returns the result to the UI through a clear contract.
