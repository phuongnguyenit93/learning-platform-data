# Separation of Responsibilities Goal of MVC

Model–View–Controller (MVC) is an architectural pattern that organizes the interface portion of an application into three groups of responsibilities: managing state and business logic, presenting information, and receiving and coordinating interactions. The core goal of this organization is to give each part an understandable role with relatively clear boundaries that can be changed and tested with minimal cascading impact on the rest.

In a web application, a request typically goes through multiple steps: receiving the HTTP request, reading form data or URL parameters, validating data, executing business logic, fetching data to display, and creating the HTTP response. If all steps sit in the same block of code, UI handling easily gets mixed with business rules and data access. MVC provides a division so that this processing flow is better structured.

## Why Separate Responsibilities?

Imagine a task management page. When the user opens the page, the application must fetch the task list, sort the data, and build HTML. When the user submits the task creation form, the application must read the title, validate the data, determine whether the user has permission to create, save the task, and respond with the result.

If a single class reads the request, runs SQL statements, checks business rules, concatenates HTML strings, and handles error messages, that class has many reasons to change. A small UI change can break a data query; changing a business rule can force editing HTML generation code. As more features are added, understanding and testing this class becomes increasingly difficult.

MVC aims for the following goals:

1. **Separation of concerns:** each component focuses on one kind of work. Presentation code is not where business decisions are made; business code is not where HTML is built.
2. **Reduced dependencies between parts:** changes to presentation or request reception can be made without rewriting business domain rules.
3. **Increased reusability:** the same Model can serve multiple screens or presentation styles; the same View can display data from different processing flows if the data contract fits.
4. **Clearer code placement:** when looking for calculation rules, form processing, or UI rendering, the development team can start from the component responsible for that concern.
5. **Support for testing and collaboration:** business logic can be tested independently of HTTP and HTML; UI can be developed against sample data; teams can work in parallel on parts with clear contracts.

Separating responsibilities does not mean the three components never communicate. They must exchange data along an intentional flow. What must be avoided is letting one component do the core work of another or depend too deeply on its implementation details.

## The Three Responsibilities in MVC

### Model: Application State and Rules

The Model represents data and behavior related to the business domain that the application manages. In the task management example, the Model may include tasks, completion status, valid title rules, and the task completion operation.

The Model is typically responsible for:

- representing state and business concepts;
- protecting invariants, such as a task title must not be blank;
- executing or coordinating business operations;
- providing necessary data to the processing flow;
- coordinating with the persistence component to read and write data.

In a large application, the Model portion can be organized into domain objects, business services, repositories, and data access components. A repository is a way to separate persistence details from domain rules; it does not alter MVC's goal of dividing responsibilities.

The Model is not synonymous with a database table or an ORM mapping class. A domain object can have behavior and rules, whereas a storage record only reflects data structure. Nor should the Model be turned into a catch-all dumping ground: HTTP handling code and HTML generation code still belong to other parts.

### View: Presenting Data to the User

The View decides how information is presented. In web applications, the View is typically an HTML template, UI component, or page built from data provided by the processing flow.

The View is typically responsible for:

- displaying data and states appropriate for the user;
- arranging content, forms, links, and messages;
- representing empty states, error states, or success states;
- formatting data for readability, such as dates or currency amounts;
- encoding output data in the proper context to reduce the risk of injecting malicious code into the page.

The View should focus on presentation. A template may use conditionals to show or hide a part of the UI, but it should not decide business rules such as whether a user is eligible for a refund or whether an order can be canceled. Those decisions need to be determined in the Model or business layer.

The View should also not query the database itself. Instead, it receives a prepared dataset under a clear contract, such as a list of tasks along with pagination info and messages to display.

### Controller: Receiving and Coordinating Interactions

The Controller is the entry point for user interactions or application requests. In web MVC, a Controller is usually tied to a group of URLs or a group of actions.

The Controller is typically responsible for:

- receiving requests and determining the action to perform;
- reading URL parameters, form data, and request context information;
- validating input structure at the HTTP boundary, then converting data into an appropriate command or object;
- calling the Model or business service to perform the work;
- selecting a View, passing data to the View, or creating an appropriate response;
- mapping business results and errors into suitable HTTP responses.

The Controller should maintain a coordinating role. If a Controller method contains many business calculations, complex data queries, or HTML construction via string concatenation, responsibility boundaries are blurring. Business logic can be moved into the Model or a business service, while the Controller keeps reception and routing.

### Responsibility Distinction Table

| Component | Key Question | Example in Task Management App | What to Avoid |
|---|---|---|---|
| Model | What are the application's data and rules? | Creating a task, validating title, marking complete | Reading HTTP requests directly, generating HTML |
| View | How is the result presented? | Displaying task list, forms, and input errors | Running business rules, querying the database |
| Controller | How are interactions received and coordinated? | Receiving POST, calling task-creation service, selecting response page | Containing all business logic or presentation logic |

## Request Flow in an MVC Web Application

A common flow begins when the browser sends a request to the Controller. The Controller calls the Model to retrieve or modify data. Then, the Controller selects a View and supplies the necessary data. The View creates the response content to send back to the browser.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller
    participant Model
    participant View
    User->>Browser: Open list page
    Browser->>Controller: GET /tasks
    Controller->>Model: Get task list
    Model-->>Controller: Task data
    Controller->>View: Select page and pass data
    View-->>Browser: HTML response
    Browser-->>User: Display list
```

When the user submits a form, the flow adds data validation and result handling steps:

```mermaid
flowchart TD
    A[Browser sends POST /tasks] --> B[Controller reads form data]
    B --> C{Is input data valid?}
    C -- No --> D[Return View with field errors]
    D --> E[User corrects form]
    C -- Yes --> F[Controller calls Model or business service]
    F --> G{Business logic succeeded?}
    G -- No --> H[Map error to appropriate response]
    H --> D
    G -- Yes --> I[Save changes]
    I --> J[Redirect or return success response]
```

In practice, frameworks may add routers, middleware, filters, data mappers, and global error-handling mechanisms. Those components support the MVC flow without eliminating the three foundational responsibilities.

## Example: Creating a Task

Suppose the user enters a task title into a form. A design with clear boundaries divides the work as follows:

1. The View displays the form and submits the `title` field via HTTP POST.
2. The Controller receives the data, checks input errors, and calls the task-creation service.
3. The Model protects domain rules, such as the normalized title must not be empty.
4. The persistence component saves the task.
5. The Controller chooses the response: re-display the form on error or redirect to the list on success.

The Java example below illustrates a domain object enforcing its own rules:

```java
public final class Task {
    private final String title;
    private boolean completed;

    public Task(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.title = title.trim();
        this.completed = false;
    }

    public String title() {
        return title;
    }

    public boolean isCompleted() {
        return completed;
    }

    public void complete() {
        this.completed = true;
    }
}
```

The `Task` object does not need to know which URL the request came from, which template renders the form, or whether data was sent over HTTP. It focuses on task state and rules.

A Spring MVC-style Controller can coordinate the request as follows:

```java
@PostMapping("/tasks")
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors) {

    if (errors.hasErrors()) {
        return "tasks/new";
    }

    taskService.create(form.title());
    return "redirect:/tasks";
}
```

The snippet above only illustrates the Controller's role. `CreateTaskForm` is the structure receiving form data; `taskService` coordinates business logic and persistence; the `tasks/new` View displays the form along with errors if data is invalid. In a real application, business error handling and access authorization must be added per feature requirements.

A simple View can present the form:

```html
<form action="/tasks" method="post">
  <label for="title">Task name</label>
  <input id="title" name="title" type="text" required>
  <button type="submit">Create task</button>
</form>
```

The `required` attribute helps the browser assist with input validation, but it does not replace server-side validation. Requests can be sent without going through this UI, so the Controller and Model must still protect data and business rules.

## Data Contracts Between Components

Separation is only useful when components agree on the data they exchange. The Controller needs to know which fields the View requires; the Model needs to receive business data in an appropriate shape; the View needs to know the names and meanings of the data provided.

Some useful principles:

- Use a request-receiving object or form object to represent input data. Do not necessarily bind an entire database entity directly to a form.
- Use a DTO or view model to provide just the data the View needs. Do not force the View to understand the internal structure of the entire business domain.
- Clearly define required fields, data types, length limits, and how errors are represented.
- Keep field names and data semantics consistent across the form, Controller, and View.
- Do not trust data from the browser. All data affecting state or access permissions must be validated on the server side.

Separating the form object from the entity helps prevent users from submitting extra fields they are not allowed to modify, such as `role`, `ownerId`, or `approved`. The Controller only passes allowed fields into the business command.

## Error Handling, Security, and Testing Along Boundaries

Separating responsibilities helps identify where to handle each kind of issue:

| Issue | Appropriate Handling Location | Example |
|---|---|---|
| Missing field or malformed request | Controller boundary / input validation | Title left blank, date in wrong format |
| Business rule violation | Model or business service | Cannot complete a locked task |
| Resource not found | Business flow and Controller result mapping | Returning a 404 page or 404 response |
| Unauthorized action | Authentication/authorization mechanism and necessary business checks | User cannot edit another user's task |
| Unsafe data on display | View and output encoding mechanism | Encoding user-entered content before placing it into HTML |

MVC does not automatically make an application secure. The application still needs to authenticate identity, check permissions on the server side, protect state-changing requests against CSRF, validate data, and encode output. The View can hide action buttons for unauthorized users, but hiding buttons does not replace permission checks in the Controller or business layer.

MVC boundaries also suggest how to organize tests:

- **Model tests:** verify rules and state, such as blank titles being rejected or completion updating state properly.
- **Controller tests:** send requests with valid and invalid data, verify the service is called properly, and verify HTTP status or redirect target is appropriate.
- **View tests:** verify data is presented, error messages appear, and user-entered content is safely encoded.
- **Integration tests:** check the complete flow from request through business logic and persistence to response.

Not every application needs a separate test suite for every template. Choose testing levels based on risk and behavior to protect; the goal is to test each responsibility without having to boot the entire system for every case.

## Signs That a Design Is Drifting Away from MVC

Some common signs show that responsibilities are not well divided:

- **Oversized Controller:** request handler methods contain many business branches, calculations, queries, and data formatting. Move the business portion to the Model or an appropriate service.
- **View containing business logic:** templates decide prices, permissions, or valid states themselves. Move those decisions to the business layer and pass only the result to display.
- **Model depending on UI:** domain objects contain template names, HTML code, or request-specific details. Keep the Model independent of how users interact.
- **View accessing data directly:** templates call repositories or trigger queries. Let the processing flow fetch data first and pass the result to the View.
- **Using entities as form data for every case:** users can submit internal attributes that the feature does not intend to allow editing. Define a form object or command with an explicit field scope.

Do not create extra classes or layers just to make a diagram look like MVC. For a small application, a simple Controller, Model, and View may be enough. As business logic, team size, or testing needs grow, you can separate services, repositories, and DTOs to keep responsibilities clearer.

## How to Self-Evaluate an MVC Design

When reviewing a feature, trace an actual request and ask yourself:

1. Which entry point receives the request and is responsible for reading input data?
2. Which rules determine whether the operation is valid from a business standpoint?
3. Which component saves or retrieves state?
4. What data does the View receive, and is it executing business logic or querying data itself?
5. How are input errors, business errors, and resource-not-found errors distinguished?
6. Where are access permissions checked on the server side?
7. Can business rules be tested without setting up the UI or sending HTTP requests?

If each question has a clear answer and the data flow between parts is easy to follow, the design has achieved the main goal of MVC. The value of MVC lies in controlling complexity through meaningful responsibility boundaries; class names or folder structures are merely ways to express those boundaries.
